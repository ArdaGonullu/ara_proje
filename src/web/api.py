"""
src/web/api.py — MOTOR API: garsonun olaylarını HTTP üzerinden akış (SSE) olarak verir.

Yalnızca 127.0.0.1'de dinler; dışarıdan doğrudan erişilmez. Geliştirmede Mac'ten SSH tüneliyle,
ileride yalnızca "kapı" (VPS) üzerinden kullanılır. Kullanıcıya neyin gösterileceğine kapı karar verir;
motor her şeyi tam verir (parça metinleri, ham reranker puanları, token sayıları).

Uç noktalar
  GET  /api/saglik   -> {"hazir", "sunucular", "model", "talimat_surumu", "ayar_parmak_izi", "kuyruk"}
  POST /api/sor      gövde: {"soru": "...", "model": null | "<ad>"}  ->  text/event-stream
       (model yoksa bizim model; ikinci model adları dis_model.py'de. Kimin seçebileceğine kapı karar verir.)
       olaylar: sira → durum → kaynaklar → sahne(arama) → metin … → sahne(tamam) → bitti   (ya da hata)
                (sahne = sahne arkası; ayrıntı garson.py başında)
         sira      {"onunde": 2, "tahmini_sn": 16}   — sıra gelene kadar saniyede bir
         durum     "araniyor"
         kaynaklar [...]  (kapsam dışı sorularda gelmez)
         metin     "…"
         bitti     {...}  (garson._ozet)
         hata      {"tur": "yogun" | "gecersiz_soru" | "zaman_asimi" | "baglanti" | "ic_hata" | "dis_*", "mesaj"}

Aynı anda yalnızca BİR soru işlenir (tek yuvalı sohbet sunucusu); diğerleri sırada bekler.
uvicorn TEK işçiyle çalışmalıdır (kuyruk bu sürecin belleğinde): bkz. sunucu/web/baslat.sh

Elle çalıştırma (🔴 TITAN, proje klasöründe, venv açık):
  python -m uvicorn api:app --app-dir src/web --host 127.0.0.1 --port 8090
"""
import asyncio
import json
import logging
import sys
import time
from collections import deque
from contextlib import asynccontextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from fastapi import FastAPI, Request                       # noqa: E402
from fastapi.responses import JSONResponse, StreamingResponse   # noqa: E402

import garson                                              # noqa: E402

SURUM = "motor-0.2"
EN_FAZLA_BEKLEYEN = 8          # sırada bekleyebilecek en fazla soru (işlenen hariç)
OLAY_ZAMAN_ASIMI = 120         # iki olay arasında en fazla bekleme (sn); aşılırsa 'zaman_asimi'
SORU_EN_AZ, SORU_EN_FAZLA = 3, 500

LOG = logging.getLogger("motor")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


class Sira:
    """Gelen sorular için bilet sırası (bu sürecin belleğinde; uvicorn tek işçi olmalı)."""

    def __init__(self):
        self.biletler = []
        self._degisti = asyncio.Event()
        self.sureler = deque(maxlen=20)        # son cevap süreleri → tahmini bekleme
        self.isleme_basi = None                # öndeki sorunun işlenmeye başladığı an

    def al(self):
        if len(self.biletler) > EN_FAZLA_BEKLEYEN:
            return None
        bilet = object()
        self.biletler.append(bilet)
        return bilet

    def konum(self, bilet):
        return self.biletler.index(bilet)

    def birak(self, bilet):
        if bilet in self.biletler:
            self.biletler.remove(bilet)
        self._degisti.set()
        self._degisti = asyncio.Event()

    async def degisiklik_bekle(self, en_fazla):
        try:
            await asyncio.wait_for(self._degisti.wait(), en_fazla)
        except asyncio.TimeoutError:
            pass

    def ortalama_sure(self):
        """Ortanca (önbellekten çok hızlı dönen ya da çok uzun cevaplar tahmini fazla oynatmasın).
        3'ten az örnek varsa en az 8 sn varsayılır."""
        if not self.sureler:
            return 8.0
        sirali = sorted(self.sureler)
        ortanca = sirali[len(sirali) // 2]
        return ortanca if len(sirali) >= 3 else max(8.0, ortanca)

    def tahmini_bekleme(self, onunde):
        """Öndeki sorunun kalan süresi (geçen süre düşülür) + aradaki soruların süresi. Her saniye azalır."""
        ort = self.ortalama_sure()
        gecen = time.time() - self.isleme_basi if self.isleme_basi else 0.0
        kalan_ilk = max(2.0, ort - gecen)       # öndeki uzarsa "birkaç saniye" olarak kalır
        return round(kalan_ilk + (onunde - 1) * ort)


mutfak = None
sira = None


@asynccontextmanager
async def omur(_app):
    global mutfak, sira
    mutfak = garson.Mutfak()          # indeks + ayarlar bir kez yüklenir (ağ gerekmez)
    sira = Sira()
    LOG.info(f"Motor hazır: talimat {mutfak.ayarlar['rag'].get('talimat_surumu')}, "
             f"ayar parmak izi {mutfak.parmak_izi}")
    yield


app = FastAPI(title="FBE soru-cevap motoru", version=SURUM, lifespan=omur,
              docs_url=None, redoc_url=None, openapi_url=None)


def sse(tur, veri):
    return f"event: {tur}\ndata: {json.dumps(veri, ensure_ascii=False)}\n\n"


@app.get("/api/saglik")
async def saglik():
    durum = await asyncio.to_thread(mutfak.saglik)
    durum.update({"surum": SURUM, "dis_modeller": list(garson.dis_model.MODELLER) if garson.dis_model.anahtar_var() else [],
                  "kuyruk": {"isleniyor_veya_bekleyen": len(sira.biletler),
                                             "ortalama_sure": round(sira.ortalama_sure(), 1)}})
    return JSONResponse(durum, status_code=200 if durum["hazir"] else 503)


async def olay_akisi(request: Request, soru: str, model=None):
    bilet = sira.al()
    if bilet is None:
        yield sse("hata", {"tur": "yogun", "mesaj": "Şu an çok yoğun; birkaç dakika sonra tekrar deneyin."})
        return
    t0, ozet = time.time(), None
    try:
        # 1) Sıra bekleme
        while True:
            onunde = sira.konum(bilet)
            if onunde == 0:
                break
            yield sse("sira", {"onunde": onunde, "tahmini_sn": sira.tahmini_bekleme(onunde)})
            if await request.is_disconnected():
                return
            await sira.degisiklik_bekle(1.0)

        # 2) Garson: olayları birer birer al (her biri ayrı bir iş parçacığında beklenir)
        sira.isleme_basi = time.time()
        olaylar = mutfak.servis(soru, model=model)
        while True:
            try:
                olay = await asyncio.wait_for(asyncio.to_thread(next, olaylar, None), OLAY_ZAMAN_ASIMI)
            except asyncio.TimeoutError:
                yield sse("hata", {"tur": "zaman_asimi", "mesaj": f"{OLAY_ZAMAN_ASIMI} sn içinde yanıt gelmedi."})
                return
            if olay is None:
                return
            yield sse(olay["tur"], olay["veri"])
            if olay["tur"] == "bitti":
                ozet = olay["veri"]
                if not ozet.get("dis_model"):            # bekleme tahmini bizim modelin sürelerinden
                    sira.sureler.append(ozet["sure"])
                return
            if olay["tur"] == "hata":
                ozet = {"hata": olay["veri"].get("tur")}
                return
    finally:
        sira.birak(bilet)
        # İşletme kaydı: soru METNİ yazılmaz (asıl kayıt kapıda, KVKK netleşince)
        if ozet is None:
            LOG.info(f"istek bitti: yarıda kaldı ({time.time() - t0:.1f} sn)")
        elif "hata" in ozet:
            LOG.info(f"istek bitti: hata={ozet['hata']} ({time.time() - t0:.1f} sn)")
        else:
            LOG.info(f"istek bitti: {time.time() - t0:.1f} sn toplam, cevap {ozet['sure']:.1f} sn, "
                     f"kapsam_disi={ozet['kapsam_disi']}, bilgi_yok={ozet['bilgi_yok']}, "
                     f"kisaltildi={ozet['kisaltildi']}, model={ozet['model']}")


@app.post("/api/sor")
async def sor(request: Request):
    try:
        govde = await request.json()
        soru = " ".join(str(govde.get("soru", "")).split())
        model = govde.get("model") or None
    except Exception:                                   # noqa: BLE001
        soru, model = "", None
    if model is not None and model not in garson.dis_model.MODELLER:
        return JSONResponse({"hata": "bilinmeyen_model"}, status_code=400)
    basliklar = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
    if not (SORU_EN_AZ <= len(soru) <= SORU_EN_FAZLA):
        async def gecersiz():
            yield sse("hata", {"tur": "gecersiz_soru",
                               "mesaj": f"Soru {SORU_EN_AZ}–{SORU_EN_FAZLA} karakter olmalı."})
        return StreamingResponse(gecersiz(), media_type="text/event-stream", headers=basliklar)
    return StreamingResponse(olay_akisi(request, soru, model), media_type="text/event-stream", headers=basliklar)
