"""
web/kapi.py — KAPI: kullanıcının gördüğü taraf. Sayfa dosyalarını sunar ve /api isteklerini motora iletir.

Tarayıcı yalnızca kapıyla konuşur (aynı köken, CORS gerekmez). Kapı, motorun ayrıntılı olaylarını
öğrenciye gerekenlere indirir (süzgeç). Erişim kodu ve hız sınırı: web/erisim.py (kodlar: web/kod_yonet.py).

Geliştirme (🖥️ MAC):  bash web/baslat_mac.sh   → http://localhost:8000      durdurmak: bash web/durdur_mac.sh
İleride (🌐 VPS):      aynı klasör; MOTOR_URL = Titan'ın Tailscale adresi; önünde Caddy (HTTPS).

Ayarlar (ortam değişkenleri):
  MOTOR_URL         motorun adresi (varsayılan http://127.0.0.1:8090)
  KAPI_STATIK       sayfa dosyalarının klasörü (varsayılan statik)
  KAPI_VERI_DIZINI  kodlar ve gizli anahtar (varsayılan ~/.fbe_kapi; proje klasörünün DIŞINDA)
"""
import asyncio
import html
import json
import logging
import random
import os
import re
import sys
import time
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

KLASOR = Path(__file__).resolve().parent
sys.path.insert(0, str(KLASOR))
import erisim  # noqa: E402
import kayit  # noqa: E402
import vurgu  # noqa: E402

STATIK = KLASOR / os.environ.get("KAPI_STATIK", "statik")      # yerel denemede: KAPI_STATIK=statik_yeni
MOTOR_URL = os.environ.get("MOTOR_URL", "http://127.0.0.1:8090").rstrip("/")
SORU_EN_AZ, SORU_EN_FAZLA = 3, 500

TUR_ADLARI = {"mevzuat_belge": "Mevzuat", "bilgi_belge": "Bilgi belgesi", "bilgi_sayfa": "Bilgi sayfası",
              "duyuru": "Duyuru"}

CEREZ = "fbe_oturum"
LOG = logging.getLogger("kapi")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

istemci = None
depo = None
kayitci = None
hiz = erisim.HizSiniri()
UZMAN_ROLLER = {"uzman", "yonetici"}

# Model seçimi: yalnızca uzman ve yönetici. İlk sıradaki varsayılandır; motora yalnızca dış modellerin adı gönderilir.
MODELLER = [
    {"id": "gemma-4", "ad": "Gemma 4", "aciklama": "Bizim ince ayarlı modelimiz. Laboratuvarda çalışır, sorunuz dışarı çıkmaz.",
     "dis": False},
]
MODEL_SOZLUGU = {m["id"]: m for m in MODELLER}


class TestSorulari:
    """<veri dizini>/test_sorulari.json (web/test_sorulari_al.py üretir); dosya değişince yeniden okunur."""

    def __init__(self):
        self.dosya = erisim.VERI / "test_sorulari.json"
        self._mtime, self.liste, self.sozluk = None, [], {}

    def yukle(self):
        try:
            m = self.dosya.stat().st_mtime
        except FileNotFoundError:
            self._mtime, self.liste, self.sozluk = None, [], {}
            return
        if m != self._mtime:
            self.liste = json.loads(self.dosya.read_text(encoding="utf-8")).get("sorular", [])
            self.sozluk = {x["id"]: x for x in self.liste}
            self._mtime = m

    def siradaki(self, kod_id, yapilan, atlanan):
        """Kişiye özel ama sabit bir karışık sıra: herkes farklı sırayla görür, aynı kişi her seferinde aynı."""
        self.yukle()
        sira = sorted(self.liste, key=lambda x: x["id"])
        random.Random(kod_id).shuffle(sira)
        for x in sira:
            if x["id"] not in yapilan and x["id"] not in atlanan:
                return x
        return None


test_sorulari = TestSorulari()


@asynccontextmanager
async def omur(_app):
    global istemci, depo, kayitci
    depo = erisim.KodDeposu()
    kayitci = kayit.Kayitci()
    LOG.info(f"Kapı hazır; kod dosyası: {erisim.KODLAR} ; motor: {MOTOR_URL}")
    # Bağlanma 5 sn; okuma 150 sn (motor iki olay arasında en fazla 120 sn bekler)
    istemci = httpx.AsyncClient(timeout=httpx.Timeout(10.0, connect=5.0, read=150.0))
    yield
    if ARKA_PLAN:                                        # kapanırken süren cevaplar: kısa süre bekle, kaydı mutlaka yaz
        _, kalan = await asyncio.wait(ARKA_PLAN, timeout=5)
        for g in kalan:
            g.cancel()
        if kalan:
            await asyncio.wait(kalan, timeout=3)
    await istemci.aclose()


app = FastAPI(lifespan=omur, docs_url=None, redoc_url=None, openapi_url=None)


def istemci_ip(request):
    # Gerçek ziyaretçi adresi: X-Forwarded-For'u yalnızca güvenilir aracılardan (127.0.0.1: Tailscale Funnel;
    # VPS) kabul eden ProxyHeadersMiddleware request.client'ı zaten düzeltir (web/kapi_calistir.py).
    return request.client.host if request.client else "?"


def https_mi(request):
    return request.url.scheme == "https" or request.headers.get("x-forwarded-proto") == "https"


def oturum(request):
    cerez = request.cookies.get(CEREZ)
    return depo.oturum_oku(cerez) if cerez else None


@app.middleware("http")
async def guvenlik_basliklari(request: Request, call_next):
    # Başka bir siteden gönderilen POST isteklerini reddet (CSRF'e karşı ek önlem)
    if request.method == "POST":
        koken = request.headers.get("origin")
        if koken and urlsplit(koken).netloc != request.headers.get("host"):
            return JSONResponse({"hata": "izin_yok"}, status_code=403)
    yanit = await call_next(request)
    yanit.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self'; connect-src 'self'; img-src 'self' data:; "
        "style-src 'self'; font-src 'self'; "
        "frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
    # Sayfa dosyaları her açılışta yeniden doğrulansın (güncelleme sonrası eski JS/CSS kalmasın; değişmediyse 304 döner)
    if request.url.path.endswith((".js", ".css", ".html")) and "cache-control" not in yanit.headers:
        yanit.headers["Cache-Control"] = "no-cache"
    yanit.headers["X-Content-Type-Options"] = "nosniff"
    yanit.headers["Referrer-Policy"] = "no-referrer"
    return yanit


# ---------------------------------------------------------------------------
# Süzgeç: öğrenciye gidecek alanlar
def _tarih(t):
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", str(t or ""))
    return f"{m.group(3)}.{m.group(2)}.{m.group(1)}" if m else None


def _bolum(k):
    """Mevzuat dışı belgelerde parçanın geldiği bölüm adı (bağlam başlığındaki son 'Bölüm: …')."""
    if k.get("madde_no"):
        return None
    parcalar = [p.strip() for p in str(k.get("baglam_basligi") or "").split("|")]
    bolum = next((p[len("Bölüm:"):].strip() for p in reversed(parcalar) if p.startswith("Bölüm:")), None)
    return bolum if bolum and bolum != k.get("baslik") else None


def kaynak_kamu(k, uzman=False):
    url = str(k.get("url") or "")
    d = {
        "n": k.get("n"), "doc_id": k.get("doc_id"), "baslik": k.get("baslik"),
        "url": url if url.startswith("https://") else None,
        "tur": TUR_ADLARI.get(k.get("kaynak_turu"), "Belge"),
        "tarih": _tarih(k.get("yayin_tarihi")),
        "madde_no": k.get("madde_no"), "madde_basligi": k.get("madde_basligi"), "bolum": _bolum(k),
        "pdf": url.lower().split("?")[0].endswith(".pdf"),
        "metin": k.get("metin"),      # herkese: atıf önizleme kartı (Enstitü'nün kamuya açık metni)
    }
    if uzman:   # uzman/yönetici: bağlam başlığı ve puanlar (değerlendirme için)
        d.update({a: k.get(a) for a in ("baglam_basligi", "rerank_puani", "uygunluk", "benzerlik", "komsu",
                                        "chunk_id")})
    return d


UZMAN_BITTI = ("dis_model", "dusunme_token", "en_fazla_token", "ilk_token", "ilk_metin", "girdi_token", "cikti_token", "en_iyi_rr", "en_iyi_uygunluk", "esik",
               "model", "talimat_surumu", "ayar_parmak_izi", "yeniden_yazma", "cekince", "komsu_eklenen",
               "ret_kalibi_temizlendi")


def bitti_kamu(b, kayit_id, uzman=False, kuyruk_bekleme=None, kaynaklar=None):
    d = {a: b.get(a) for a in ("cevap", "kapsam_disi", "bilgi_yok", "kisaltildi", "atiflar", "sure", "suzgec")}
    d["kayit_id"] = kayit_id
    d["vurgular"] = None
    if kaynaklar and not b.get("kapsam_disi"):
        try:   # atıf önizleme: cevaptaki her [n] için parçadaki dayanak cümlesi (vurgu.py); hata cevabı bozmasın
            d["vurgular"] = vurgu.vurgular(b.get("cevap") or "", kaynaklar)
        except Exception as e:                          # noqa: BLE001
            LOG.error(f"vurgu hesaplanamadı: {type(e).__name__}: {e}")
    if uzman:
        d.update({a: b.get(a) for a in UZMAN_BITTI})
        d["kuyruk_bekleme"] = kuyruk_bekleme
    return d


def sahne_kamu(v):
    """Sahne arkası (yalnızca uzman/yönetici): bağlantılar yalnızca https ise gösterilir."""
    v = dict(v)
    v["aramalar"] = [{**a, "adaylar": [{**x, "url": x["url"] if str(x.get("url") or "").startswith("https://") else None,
                                        "tur": TUR_ADLARI.get(x.get("kaynak_turu"), "Belge"),
                                        "tarih": _tarih(x.get("yayin_tarihi")), "bolum": _bolum(x)}
                                       for x in a.get("adaylar", [])]}
                     for a in v.get("aramalar", [])]
    return v


def sse(tur, veri):
    return f"event: {tur}\ndata: {json.dumps(veri, ensure_ascii=False)}\n\n"


async def motor_olaylari(soru, model=None):
    """Motorun SSE akışını okur; (tür, veri) çiftleri üretir. model: dış model adı (None → bizim model)."""
    govde = {"soru": soru, "model": model} if model else {"soru": soru}
    async with istemci.stream("POST", MOTOR_URL + "/api/sor", json=govde) as yanit:
        tur, veri = None, []
        async for satir in yanit.aiter_lines():
            if satir.startswith("event:"):
                tur = satir[6:].strip()
            elif satir.startswith("data:"):
                veri.append(satir[5:].lstrip())
            elif satir == "" and tur:
                yield tur, json.loads("\n".join(veri))
                tur, veri = None, []


# ---------------------------------------------------------------------------
@app.get("/api/saglik")
async def saglik():
    try:
        r = await istemci.get(MOTOR_URL + "/api/saglik", timeout=4.0)
        d = r.json()
        return JSONResponse({"hazir": bool(d.get("hazir")), "kuyruk": d.get("kuyruk")},
                            status_code=200 if d.get("hazir") else 503)
    except (httpx.HTTPError, ValueError):
        return JSONResponse({"hazir": False, "neden": "motor_ulasilamiyor"}, status_code=503)


# ---------------------------------------------------------------------------
# Giriş / çıkış
@app.get("/")
async def ana_sayfa(request: Request):
    if not oturum(request):
        return RedirectResponse("/giris", status_code=303)
    return FileResponse(STATIK / "index.html", headers={"Cache-Control": "no-store"})


@app.get("/giris")
async def giris_sayfasi(request: Request):
    if oturum(request):
        return RedirectResponse("/", status_code=303)
    return FileResponse(STATIK / "giris.html", headers={"Cache-Control": "no-store"})


def aydinlatma_metni():
    """aydinlatma.html + web/aydinlatma_bilgi.json. Bilgilerden biri boşsa None (sayfa yayımlanmaz, bağlantısı görünmez)."""
    try:
        bilgi = json.loads((KLASOR / "aydinlatma_bilgi.json").read_text(encoding="utf-8"))
        sayfa = (STATIK / "aydinlatma.html").read_text(encoding="utf-8")
    except (OSError, ValueError):
        return None
    for ad in set(re.findall(r"\{\{(\w+)\}\}", sayfa)):
        if not str(bilgi.get(ad) or "").strip():
            return None
        sayfa = sayfa.replace("{{" + ad + "}}", html.escape(str(bilgi[ad]).strip()))
    return sayfa


@app.get("/aydinlatma")
async def aydinlatma():                                  # girişsiz de okunabilir
    sayfa = aydinlatma_metni()
    if sayfa is None:
        return JSONResponse({"hata": "hazir_degil"}, status_code=404)
    return HTMLResponse(sayfa, headers={"Cache-Control": "no-store"})


@app.get("/aydinlatma.html")
async def aydinlatma_ham():                              # doldurulmamış şablon görünmesin
    return RedirectResponse("/aydinlatma", status_code=303)


@app.post("/api/giris")
async def giris(request: Request):
    ip = istemci_ip(request)
    bekle = hiz.dene("giris:" + ip, erisim.GIRIS_SINIRI)
    if bekle:
        return JSONResponse({"hata": f"Çok fazla deneme yapıldı. {max(1, bekle // 60)} dakika sonra tekrar deneyin."},
                            status_code=429)
    try:
        kod = str((await request.json()).get("kod", ""))
    except Exception:                                   # noqa: BLE001
        kod = ""
    kayit = depo.dogrula(kod) if 6 <= len(erisim.kod_normal(kod)) <= 32 else None
    if not kayit:
        LOG.info(f"giriş başarısız (ip {ip})")
        return JSONResponse({"hata": "Kod geçersiz ya da iptal edilmiş."}, status_code=401)
    LOG.info(f"giriş: {kayit['id']} ({kayit['rol']})")
    yanit = JSONResponse({"rol": kayit["rol"]})
    yanit.set_cookie(CEREZ, depo.oturum_yaz(kayit), max_age=erisim.OTURUM_SURESI, httponly=True,
                     samesite="lax", secure=https_mi(request), path="/")
    return yanit


@app.get("/cikis")
async def cikis():
    yanit = RedirectResponse("/giris", status_code=303)
    yanit.delete_cookie(CEREZ, path="/")
    return yanit


@app.get("/api/oturum")
async def oturum_bilgisi(request: Request):
    o = oturum(request)
    if not o:
        return JSONResponse({"hata": "oturum_yok"}, status_code=401)
    d = {"rol": o["rol"], "kid": o["kid"], "aydinlatma": aydinlatma_metni() is not None}
    if o["rol"] in UZMAN_ROLLER:
        d["modeller"] = MODELLER
    return JSONResponse(d)


ARKA_PLAN = set()          # süren soru görevleri (kapanışta beklenir ki kayıtları yazılsın)


async def _soruyu_isle(o, uzman, soru, test_id, secilen, dis, kuyruk, izle):
    """Soruyu motora iletir, olayları süzüp kuyruğa koyar, sonunda kaydı yazar. Kuyruğa en son None konur."""
    def gonder(tur, veri):
        kuyruk.put_nowait(sse(tur, veri))

    t0, son, kid = time.time(), None, kayit.Kayitci.yeni_id()
    ham = {"kaynaklar": None, "bitti": None, "hata": None, "isleme_basi": None, "sahne": None}
    try:
        async for tur, veri in motor_olaylari(soru, dis):
            if tur == "durum" and ham["isleme_basi"] is None:
                ham["isleme_basi"], izle["basladi"] = time.time(), True
            if tur == "kaynaklar":
                ham["kaynaklar"] = veri
                veri = [kaynak_kamu(k, uzman) for k in veri]
            elif tur == "bitti":
                if dis and veri.get("model") != dis:   # motor eski sürümse seçimi yok sayar: yanlış model adı göstermeyelim
                    ham["hata"] = son = "hata"
                    gonder("hata", {"tur": "dis_istek", "mesaj": "Sunucudaki motor model seçimini henüz desteklemiyor (eski sürüm)."})
                    break
                ham["bitti"] = veri
                bekleme = round(ham["isleme_basi"] - t0, 2) if ham["isleme_basi"] else None
                veri = bitti_kamu(veri, kid, uzman, bekleme, ham["kaynaklar"])
                if uzman:
                    veri["model_adi"] = secilen["ad"]
            elif tur == "sahne":            # sahne arkası: yalnızca uzman/yönetici görür; herkes için kaydedilir
                if (veri or {}).get("asama") == "tamam":
                    ham["sahne"] = veri
                if not uzman:
                    continue
                veri = sahne_kamu(veri) if not veri.get("hata") else veri
            elif tur == "hata":
                ham["hata"] = (veri or {}).get("tur", "bilinmiyor")
                if not uzman:                       # öğrenciye iç ayrıntı gitmez; arayüz türe göre yazar
                    veri = {"tur": ham["hata"]}
            son = tur
            gonder(tur, veri)
    except httpx.ConnectError:
        ham["hata"] = son = "bakimda"
        gonder("hata", {"tur": "bakimda", "mesaj": "Soru-cevap sunucusuna ulaşılamıyor."})
    except (httpx.HTTPError, ValueError):
        ham["hata"] = son = "baglanti"
        gonder("hata", {"tur": "baglanti", "mesaj": "Sunucuyla bağlantı kesildi."})
    finally:
        toplam = time.time() - t0
        bekleme = (ham["isleme_basi"] - t0) if ham["isleme_basi"] else None
        if ham["bitti"] is None and ham["hata"] is None:
            ham["hata"] = "yarida_kaldi"
        try:   # kayıt kuralı kayit.py'de (hangi rolün metni yazılır, maskeleme, yazılamazsa yedek dosya)
            durum = kayitci.soru_yaz(kid, o, soru, ham["kaynaklar"], ham["bitti"] or ({"model": dis} if dis else None), hata=ham["hata"],
                                     kuyruk_bekleme=None if bekleme is None else round(bekleme, 3),
                                     toplam_sure=round(toplam, 3), kaynak_turu="test" if test_id else "serbest",
                                     test_id=test_id, sahne=ham["sahne"], ayrildi=izle["ayrildi"])
        except Exception as e:                      # noqa: BLE001  — kayıt hatası cevabı bozmasın
            durum = "yazilamadi"
            LOG.error(f"KAYIT UYARISI: kayıt yazılamadı ({kid}): {type(e).__name__}: {e}")
        if durum != "tamam" and uzman:
            gonder("kayit", {"durum": durum})
        if son not in ("bitti", "hata", "bakimda", "baglanti"):
            gonder("hata", {"tur": "baglanti", "mesaj": "Cevap tamamlanmadan bağlantı kapandı."})
        # İşletme kaydı: soru METNİ yazılmaz
        LOG.info(f"soru: {o['kid']} · {secilen['id']} · {toplam:.1f} sn · son olay: {son} · kayıt {kid}"
                 + (" · kullanıcı ayrıldı" if izle["ayrildi"] else ""))
        kuyruk.put_nowait(None)


@app.post("/api/sor")
async def sor(request: Request):
    o = oturum(request)
    if not o:
        return JSONResponse({"hata": "oturum_yok"}, status_code=401)
    uzman = o["rol"] in UZMAN_ROLLER
    try:
        govde = await request.json()
        soru = " ".join(str(govde.get("soru", "")).split())
        test_id = str(govde.get("test_id") or "") or None
        model_id = str(govde.get("model") or "") or None
    except Exception:                                   # noqa: BLE001
        soru, test_id, model_id = "", None, None
    if model_id and not uzman:                          # model seçimi öğrenciye kapalı (arayüzde de görünmez)
        return JSONResponse({"hata": "model_yetkisi_yok"}, status_code=403)
    if model_id and model_id not in MODEL_SOZLUGU:
        return JSONResponse({"hata": "bilinmeyen_model"}, status_code=400)
    secilen = MODEL_SOZLUGU.get(model_id, MODELLER[0])
    dis = secilen["id"] if secilen["dis"] else None
    if test_id:   # test sorusu: metin sunucunun listesinden alınır, tarayıcıdan gelene güvenilmez
        test_sorulari.yukle()
        t = test_sorulari.sozluk.get(test_id) if uzman else None
        if not t:
            return JSONResponse({"hata": "test_sorusu_yok"}, status_code=400)
        soru = t["soru"]
    basliklar = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}

    async def akis():
        if not (SORU_EN_AZ <= len(soru) <= SORU_EN_FAZLA):
            yield sse("hata", {"tur": "gecersiz_soru", "mesaj": f"Soru {SORU_EN_AZ}–{SORU_EN_FAZLA} karakter olmalı."})
            return
        bekle = hiz.dene("soru:" + o["kid"], erisim.SORU_SINIRLARI.get(o["rol"], erisim.SORU_SINIRLARI["ogrenci"]))
        if bekle:
            yield sse("hata", {"tur": "sinir", "bekle": bekle,
                               "mesaj": f"Çok sık soru soruldu; {bekle} saniye sonra tekrar deneyin."})
            return
        # Asıl iş ayrı bir görevde yapılır: kullanıcı cevap bitmeden sayfayı kapatsa da cevap tamamlanıp KAYDEDİLİR.
        # (Sırada beklerken ayrılırsa cevap üretilmez; soru yine kaydedilir.)
        kuyruk, izle = asyncio.Queue(), {"ayrildi": False, "basladi": False}
        gorev = asyncio.create_task(_soruyu_isle(o, uzman, soru, test_id, secilen, dis, kuyruk, izle))
        ARKA_PLAN.add(gorev)
        gorev.add_done_callback(ARKA_PLAN.discard)
        bitti = False
        try:
            while True:
                olay = await kuyruk.get()
                if olay is None:
                    bitti = True
                    return
                yield olay
        finally:
            if not bitti:
                izle["ayrildi"] = True
                if not izle["basladi"]:
                    gorev.cancel()

    return StreamingResponse(akis(), media_type="text/event-stream", headers=basliklar)


@app.post("/api/geri_bildirim")
async def geri_bildirim(request: Request):
    o = oturum(request)
    if not o:
        return JSONResponse({"hata": "oturum_yok"}, status_code=401)
    if hiz.dene("gb:" + o["kid"], [(60, 20)]):
        return JSONResponse({"hata": "Çok sık gönderildi."}, status_code=429)
    try:
        g = await request.json()
        soru_id, puan, yorum = str(g.get("soru_id", "")), int(g.get("puan")), g.get("yorum")
    except Exception:                                   # noqa: BLE001
        return JSONResponse({"hata": "gecersiz"}, status_code=400)
    if puan not in (-1, 1) or not re.fullmatch(r"[0-9a-f]{16}", soru_id) \
            or not kayitci.soru_sahibi_mi(soru_id, o["kid"]):
        return JSONResponse({"hata": "gecersiz"}, status_code=400)
    kayitci.geri_bildirim_yaz(soru_id, o, puan, str(yorum) if yorum else None)
    return JSONResponse({"tamam": True, "yorum_kaydedilir": kayit.metin_yazilir(o["rol"])})


# ---------------------------------------------------------------------------
# Uzman (memur) paneli
def uzman_oturumu(request):
    o = oturum(request)
    return o if o and o["rol"] in UZMAN_ROLLER else None


@app.get("/api/ilerleme")
async def ilerleme(request: Request):
    o = uzman_oturumu(request)
    if not o:
        return JSONResponse({"hata": "yetki_yok"}, status_code=403)
    toplam, yapilan = kayitci.ilerleme(o["kid"])
    test_sorulari.yukle()
    return {"degerlendirme": toplam, "test_yapilan": len(yapilan & set(test_sorulari.sozluk)),
            "test_toplam": len(test_sorulari.liste)}


@app.get("/api/test_sorusu")
async def test_sorusu(request: Request, atla: str = ""):
    o = uzman_oturumu(request)
    if not o:
        return JSONResponse({"hata": "yetki_yok"}, status_code=403)
    _, yapilan = kayitci.ilerleme(o["kid"])
    atlanan = {x for x in atla.split(",") if x}
    t = test_sorulari.siradaki(o["kid"], yapilan, atlanan)
    toplam = len(test_sorulari.liste)
    if not toplam:
        return {"durum": "liste_yok"}
    if not t:
        return {"durum": "bitti", "test_toplam": toplam, "test_yapilan": len(yapilan & set(test_sorulari.sozluk))}
    return {"durum": "var", "test_id": t["id"], "soru": t["soru"], "tur": t["tur"], "test_toplam": toplam,
            "test_yapilan": len(yapilan & set(test_sorulari.sozluk))}


@app.post("/api/degerlendirme")
async def degerlendirme(request: Request):
    o = uzman_oturumu(request)
    if not o:
        return JSONResponse({"hata": "yetki_yok"}, status_code=403)
    if hiz.dene("deg:" + o["kid"], [(60, 30)]):
        return JSONResponse({"hata": "Çok sık gönderildi."}, status_code=429)
    try:
        v = await request.json()
        soru_id = str(v.get("soru_id", ""))
    except Exception:                                   # noqa: BLE001
        return JSONResponse({"hata": "gecersiz"}, status_code=400)
    if not re.fullmatch(r"[0-9a-f]{16}", soru_id):
        return JSONResponse({"hata": "gecersiz"}, status_code=400)
    try:
        toplam = kayitci.degerlendirme_yaz(soru_id, o, v)
    except kayit.DegerlendirmeHatasi as e:
        return JSONResponse({"hata": str(e)}, status_code=400)
    LOG.info(f"değerlendirme: {o['kid']} · {soru_id} · {v.get('kod')}")
    return {"tamam": True, "degerlendirme": toplam}


# Sayfa dosyaları (API yollarından SONRA bağlanır; "/" ve "/giris" yukarıda oturuma göre yönlendirilir)
app.mount("/", StaticFiles(directory=STATIK, html=False), name="statik")
