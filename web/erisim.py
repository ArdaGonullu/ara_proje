"""
web/erisim.py — erişim kodları, oturum çerezi ve hız sınırı (kapı için).

Kodlar
  • Her kod bir kişiye (ya da amaca: "Jüri", "Demo") verilir; rolü vardır: ogrenci | uzman | yonetici.
  • Kodun kendisi saklanmaz; gizli anahtarla HMAC özeti saklanır. Kod yalnızca üretildiği an bir kez gösterilir.
  • Dosyalar proje klasörünün DIŞINDA durur (git'e/eşitlemeye girmez):
        <veri dizini>/kodlar.json        kod kayıtları
        <veri dizini>/gizli_anahtar      HMAC ve çerez imzası için rastgele anahtar (ilk çalıştırmada üretilir)
    Veri dizini: KAPI_VERI_DIZINI ortam değişkeni; yoksa ~/.fbe_kapi
  • Kodlar web/kod_yonet.py ile eklenir, listelenir, iptal edilir. İptal edilen kodun oturumu bir sonraki
    istekte düşer (dosya değişince yeniden okunur).

Oturum
  • Giriş başarılı olunca imzalı bir çerez verilir (HttpOnly, SameSite=Lax; HTTPS'te Secure). İçinde yalnızca
    kod kimliği, rol ve bitiş zamanı vardır; kişisel bilgi yoktur.

Hız sınırı (bellekte; kapı yeniden başlayınca sıfırlanır)
  • Soru: kod başına dakikada 5, günde 150 (yönetici ve uzman için daha yüksek).
  • Giriş denemesi: IP başına 15 dakikada 10.
"""
import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from collections import defaultdict, deque
from pathlib import Path

VERI = Path(os.environ.get("KAPI_VERI_DIZINI") or Path.home() / ".fbe_kapi").expanduser()
KODLAR = VERI / "kodlar.json"
ANAHTAR = VERI / "gizli_anahtar"
ROLLER = ("ogrenci", "uzman", "yonetici")
OTURUM_SURESI = 30 * 24 * 3600
ALFABE = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"        # karışan harfler (0/O, 1/I/L) yok


def _anahtar():
    VERI.mkdir(parents=True, exist_ok=True)
    os.chmod(VERI, 0o700)
    if not ANAHTAR.exists():
        ANAHTAR.write_text(secrets.token_hex(32))
        os.chmod(ANAHTAR, 0o600)
    return bytes.fromhex(ANAHTAR.read_text().strip())


def kod_normal(kod):
    return "".join(c for c in str(kod).upper() if c.isalnum())


def kod_ozeti(kod, anahtar=None):
    return hmac.new(anahtar or _anahtar(), kod_normal(kod).encode(), hashlib.sha256).hexdigest()


def yeni_kod():
    govde = "".join(secrets.choice(ALFABE) for _ in range(8))
    return f"FBE-{govde[:4]}-{govde[4:]}"


# ---------------------------------------------------------------------------
class KodDeposu:
    """kodlar.json'u okur; dosya değişince kendiliğinden yeniden yükler."""

    def __init__(self):
        self.anahtar = _anahtar()
        self._mtime = None
        self._kayitlar = []

    def _yukle(self):
        try:
            m = KODLAR.stat().st_mtime
        except FileNotFoundError:
            self._kayitlar, self._mtime = [], None
            return
        if m != self._mtime:
            self._kayitlar = json.loads(KODLAR.read_text(encoding="utf-8")).get("kodlar", [])
            self._mtime = m

    def dogrula(self, kod):
        self._yukle()
        ozet = kod_ozeti(kod, self.anahtar)
        for k in self._kayitlar:
            if k.get("aktif", True) and hmac.compare_digest(k["ozet"], ozet):
                return k
        return None

    def aktif_mi(self, kid):
        self._yukle()
        return any(k["id"] == kid and k.get("aktif", True) for k in self._kayitlar)

    # Oturum çerezi: base64(json) + "." + imza
    def oturum_yaz(self, kayit):
        veri = {"kid": kayit["id"], "rol": kayit["rol"], "bit": int(time.time()) + OTURUM_SURESI}
        govde = base64.urlsafe_b64encode(json.dumps(veri, separators=(",", ":")).encode()).decode().rstrip("=")
        imza = hmac.new(self.anahtar, govde.encode(), hashlib.sha256).hexdigest()[:32]
        return f"{govde}.{imza}"

    def oturum_oku(self, cerez):
        try:
            govde, imza = str(cerez).rsplit(".", 1)
            beklenen = hmac.new(self.anahtar, govde.encode(), hashlib.sha256).hexdigest()[:32]
            if not hmac.compare_digest(imza, beklenen):
                return None
            veri = json.loads(base64.urlsafe_b64decode(govde + "=" * (-len(govde) % 4)))
        except Exception:                                   # noqa: BLE001
            return None
        if veri.get("bit", 0) < time.time() or not self.aktif_mi(veri.get("kid")):
            return None
        return veri


# ---------------------------------------------------------------------------
class HizSiniri:
    """Kayan pencere: anahtar başına [(pencere_sn, en_fazla), ...] sınırları."""

    def __init__(self):
        self._olaylar = defaultdict(deque)

    def dene(self, anahtar, sinirlar):
        """İzin varsa kaydeder ve 0 döndürür; yoksa kaç saniye sonra tekrar denenebileceğini döndürür."""
        simdi = time.time()
        q = self._olaylar[anahtar]
        en_uzun = max(p for p, _ in sinirlar)
        while q and q[0] < simdi - en_uzun:
            q.popleft()
        for pencere, en_fazla in sinirlar:
            icinde = [t for t in q if t >= simdi - pencere]
            if len(icinde) >= en_fazla:
                return max(1, int(icinde[0] + pencere - simdi) + 1)
        q.append(simdi)
        return 0


SORU_SINIRLARI = {
    "ogrenci": [(60, 5), (86400, 150)],
    "uzman": [(60, 10), (86400, 600)],
    "yonetici": [(60, 20), (86400, 2000)],
}
GIRIS_SINIRI = [(900, 10)]
