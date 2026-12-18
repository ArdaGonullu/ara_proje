"""
web/kapi_calistir.py — kapıyı (web/kapi.py) başlatır: 127.0.0.1 + isteğe bağlı olarak Titan'ın Tailscale adresi.

Neden ayrı bir başlatıcı:
  • uvicorn --host tek adres dinler; burada iki soket açılır (127.0.0.1 ve Tailscale adresi). Tailscale adresi
    internete açık değildir; yalnızca lab'ın Tailscale ağındaki cihazlar ulaşabilir.
  • Bağlantı yalnızca izin verilen adreslerden/ağlardan kabul edilir (127.0.0.1 + KAPI_IZINLI, ör. lab'ın
    Tailscale ağı 100.64.0.0/10 ya da yalnızca VPS'in adresi). Kontrol, gelen bağlantının GERÇEK adresine bakar
    (X-Forwarded-For'a değil); başka adresten gelen istek 403 alır.
  • X-Forwarded-For / -Proto yalnızca GÜVENİLİR aracılardan kabul edilir (127.0.0.1 = Tailscale Funnel +
    KAPI_GUVENILIR = VPS'in adresi): gerçek ziyaretçi IP'si hız sınırı ve kayıt için; https → "Secure" çerez.

Ayarlar (sunucu/web/kapi_baslat.sh, ~/.fbe_kapi/yayin.env dosyası varsa onu okur):
  KAPI_PORT            varsayılan 8000
  KAPI_TAILNET_ADRESI  Titan'ın Tailscale IPv4'ü (ör. 100.67.25.37); boşsa yalnızca 127.0.0.1 dinlenir
  KAPI_IZINLI          virgülle ek izinli adresler ya da ağlar (ör. 100.64.0.0/10 = tüm Tailscale ağı)
  KAPI_GUVENILIR       virgülle güvenilir aracı adresleri (VPS'in Tailscale IPv4'ü; bilinmiyorsa boş)
"""
import ipaddress
import os
import socket
import sys
from pathlib import Path

import uvicorn
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kapi  # noqa: E402

PORT = int(os.environ.get("KAPI_PORT", "8000"))
TAILNET = os.environ.get("KAPI_TAILNET_ADRESI", "").strip()
def _liste(ad):
    return [a.strip() for a in os.environ.get(ad, "").split(",") if a.strip()]


IZINLI = [ipaddress.ip_network(a, strict=False) for a in ["127.0.0.1", "::1"] + _liste("KAPI_IZINLI")]
GUVENILIR = sorted({"127.0.0.1"} | set(_liste("KAPI_GUVENILIR")))


class IzinliIstemci:
    """Yalnızca izinli adreslerden gelen bağlantıları geçirir (gerçek TCP adresi; başlıklara bakmaz)."""

    def __init__(self, app, izinli):
        self.app, self.izinli = app, izinli

    def izinli_mi(self, adres):
        try:
            ip = ipaddress.ip_address(adres)
        except ValueError:
            return False
        return any(ip in ag for ag in self.izinli if ag.version == ip.version)

    async def __call__(self, scope, receive, send):
        if scope["type"] in ("http", "websocket"):
            adres = (scope.get("client") or ("?",))[0]
            if not self.izinli_mi(adres):
                if scope["type"] == "http":
                    await send({"type": "http.response.start", "status": 403,
                                "headers": [(b"content-type", b"text/plain; charset=utf-8")]})
                    await send({"type": "http.response.body", "body": "Erişim yok.".encode()})
                return
        await self.app(scope, receive, send)


def soket(adres):
    s = socket.socket(socket.AF_INET6 if ":" in adres else socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        s.bind((adres, PORT))
    except OSError as e:
        sys.exit(f"HATA: {adres}:{PORT} dinlenemedi ({e}). Tailscale adresi doğru mu? → ip -4 addr show tailscale0")
    s.listen(2048)
    s.set_inheritable(True)
    return s


def main():
    # Sıra önemli: izin kontrolü EN DIŞTA (gerçek bağlantı adresini görsün), başlık çözümü onun içinde
    uygulama = IzinliIstemci(ProxyHeadersMiddleware(kapi.app, trusted_hosts=GUVENILIR), IZINLI)
    adresler = ["127.0.0.1"] + ([TAILNET] if TAILNET else [])
    soketler = [soket(a) for a in adresler]
    print(f"Kapı dinliyor: {', '.join(f'{a}:{PORT}' for a in adresler)} · izinli: {', '.join(map(str, IZINLI))}"
          f" · güvenilir aracı: {', '.join(GUVENILIR)}", flush=True)
    sunucu = uvicorn.Server(uvicorn.Config(uygulama, proxy_headers=False, log_level="info", lifespan="on"))
    sunucu.run(sockets=soketler)


if __name__ == "__main__":
    main()
