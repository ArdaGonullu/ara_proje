"""
web/kapi.py — KAPI: kullanıcının gördüğü taraf. Sayfa dosyalarını sunar ve /api isteklerini motora iletir.

Tarayıcı yalnızca kapıyla konuşur (aynı köken, CORS gerekmez). Kapı, motorun ayrıntılı olaylarını
öğrenciye gerekenlere indirir (süzgeç). Giriş, kayıt (SQLite) ve memur paneli sonraki aşamada buraya eklenir.

Geliştirme (🖥️ MAC):  bash web/baslat_mac.sh   → http://localhost:8000      durdurmak: bash web/durdur_mac.sh
İleride (🌐 VPS):      aynı klasör; MOTOR_URL = Titan'ın Tailscale adresi; önünde Caddy (HTTPS).

Ayarlar (ortam değişkenleri):
  MOTOR_URL   motorun adresi (varsayılan http://127.0.0.1:8090 — geliştirmede SSH tüneli)
"""
import json
import os
import re
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

KLASOR = Path(__file__).resolve().parent
STATIK = KLASOR / "statik"
MOTOR_URL = os.environ.get("MOTOR_URL", "http://127.0.0.1:8090").rstrip("/")
SORU_EN_AZ, SORU_EN_FAZLA = 3, 500

TUR_ADLARI = {"mevzuat_belge": "Mevzuat", "bilgi_belge": "Bilgi belgesi", "bilgi_sayfa": "Bilgi sayfası",
              "duyuru": "Duyuru"}

istemci = None


@asynccontextmanager
async def omur(_app):
    global istemci
    # Bağlanma 5 sn; okuma 150 sn (motor iki olay arasında en fazla 120 sn bekler)
    istemci = httpx.AsyncClient(timeout=httpx.Timeout(10.0, connect=5.0, read=150.0))
    yield
    await istemci.aclose()


app = FastAPI(lifespan=omur, docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def guvenlik_basliklari(request: Request, call_next):
    yanit = await call_next(request)
    yanit.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self'; connect-src 'self'; img-src 'self' data:; "
        "style-src 'self' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; "
        "frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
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


def kaynak_kamu(k):
    url = str(k.get("url") or "")
    return {
        "n": k.get("n"), "doc_id": k.get("doc_id"), "baslik": k.get("baslik"),
        "url": url if url.startswith("https://") else None,
        "tur": TUR_ADLARI.get(k.get("kaynak_turu"), "Belge"),
        "tarih": _tarih(k.get("yayin_tarihi")),
        "madde_no": k.get("madde_no"), "madde_basligi": k.get("madde_basligi"), "bolum": _bolum(k),
        "pdf": url.lower().split("?")[0].endswith(".pdf"),
    }


def bitti_kamu(b):
    return {a: b.get(a) for a in ("cevap", "kapsam_disi", "bilgi_yok", "kisaltildi", "atiflar", "sure")}


def sse(tur, veri):
    return f"event: {tur}\ndata: {json.dumps(veri, ensure_ascii=False)}\n\n"


async def motor_olaylari(soru):
    """Motorun SSE akışını okur; (tür, veri) çiftleri üretir."""
    async with istemci.stream("POST", MOTOR_URL + "/api/sor", json={"soru": soru}) as yanit:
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


@app.post("/api/sor")
async def sor(request: Request):
    try:
        soru = " ".join(str((await request.json()).get("soru", "")).split())
    except Exception:                                   # noqa: BLE001
        soru = ""
    basliklar = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}

    async def akis():
        if not (SORU_EN_AZ <= len(soru) <= SORU_EN_FAZLA):
            yield sse("hata", {"tur": "gecersiz_soru", "mesaj": f"Soru {SORU_EN_AZ}–{SORU_EN_FAZLA} karakter olmalı."})
            return
        son = None
        try:
            async for tur, veri in motor_olaylari(soru):
                if tur == "kaynaklar":
                    veri = [kaynak_kamu(k) for k in veri]
                elif tur == "bitti":
                    veri = bitti_kamu(veri)
                son = tur
                yield sse(tur, veri)
        except httpx.ConnectError:
            yield sse("hata", {"tur": "bakimda", "mesaj": "Soru-cevap sunucusuna ulaşılamıyor."})
            return
        except (httpx.HTTPError, ValueError):
            yield sse("hata", {"tur": "baglanti", "mesaj": "Sunucuyla bağlantı kesildi."})
            return
        if son not in ("bitti", "hata"):
            yield sse("hata", {"tur": "baglanti", "mesaj": "Cevap tamamlanmadan bağlantı kapandı."})

    return StreamingResponse(akis(), media_type="text/event-stream", headers=basliklar)


# Sayfa dosyaları (API yollarından SONRA bağlanır)
app.mount("/", StaticFiles(directory=STATIK, html=True), name="statik")
