"""
ortak.py — Tüm scriptlerin kullandığı ortak yardımcılar.

Burada üç şey var:
  1. Ayar dosyasını (config.yaml) okumak.
  2. "Kibar" bir HTTP oturumu (KibarOturum):
       - her istek arasında belirli bir süre bekler (siteyi yormamak için),
       - robots.txt kurallarına uyar,
       - geçici hatalarda (bağlantı kopması, 503 vb.) birkaç kez yeniden dener.
  3. Küçük yardımcılar: URL normalleştirme, dosya adı üretme, log tutma.
"""
import hashlib
import logging
import re
import time
from pathlib import Path
from urllib import robotparser
from urllib.parse import quote, unquote, urljoin, urlparse, urlunparse

import requests
import yaml
from bs4 import BeautifulSoup

# Proje klasörünün yolları (bu dosya src/ içinde, proje kökü bir üstte)
PROJE_KOKU = Path(__file__).resolve().parent.parent
VERI = PROJE_KOKU / "veri"
LOGLAR = PROJE_KOKU / "loglar"


def _birlestir(temel, ek):
    """İç içe sözlükleri birleştirir: ek'teki değerler temel'dekilerin üzerine yazılır."""
    for anahtar, deger in ek.items():
        if isinstance(deger, dict) and isinstance(temel.get(anahtar), dict):
            _birlestir(temel[anahtar], deger)
        else:
            temel[anahtar] = deger
    return temel


def ayarlari_yukle():
    """config.yaml dosyasını okuyup Python sözlüğü (dict) olarak döndürür.

    Aynı klasörde config.yerel.yaml varsa, içindeki ayarlar config.yaml'ın üzerine yazılır.
    Böylece makineye özel ayarlar (ör. sunucudaki model adresleri) ortak ayar dosyasını
    değiştirmeden tutulabilir. config.yerel.yaml makineler arasında kopyalanmaz."""
    with open(PROJE_KOKU / "config.yaml", encoding="utf-8") as f:
        ayarlar = yaml.safe_load(f)
    yerel = PROJE_KOKU / "config.yerel.yaml"
    if yerel.exists():
        with open(yerel, encoding="utf-8") as f:
            _birlestir(ayarlar, yaml.safe_load(f) or {})
    return ayarlar


def log_kur(isim):
    """Hem ekrana hem loglar/<isim>.log dosyasına yazan bir logger oluşturur."""
    LOGLAR.mkdir(exist_ok=True)
    logger = logging.getLogger(isim)
    if logger.handlers:          # aynı logger iki kez kurulmasın
        return logger
    logger.setLevel(logging.INFO)
    bicim = logging.Formatter("%(asctime)s | %(levelname)-7s | %(message)s", "%H:%M:%S")
    dosya = logging.FileHandler(LOGLAR / f"{isim}.log", encoding="utf-8")
    dosya.setFormatter(bicim)
    ekran = logging.StreamHandler()
    ekran.setFormatter(bicim)
    logger.addHandler(dosya)
    logger.addHandler(ekran)
    return logger


def url_normallestir(url, taban=None):
    """Aynı sayfaya giden farklı yazımları tek bir biçime indirir.

    - Göreli linkleri ("/mevzuat") tam adrese çevirir.
    - http -> https yapar.
    - Sayfa içi atlama kısmını (#bolum) atar.
    - Sondaki "/" işaretini atar (kök hariç).
    - Yoldaki boşluk ve Türkçe karakterleri tek bir kodlamaya indirir
      ("Senato Esasları.pdf" ile "Senato%20Esaslar%C4%B1.pdf" aynı adres sayılır).
    Sorgu kısmı (?page=2 gibi) KORUNUR, çünkü sayfalama buna bağlı.
    """
    if taban:
        url = urljoin(taban, url)
    p = urlparse(url.strip())
    sema = "https" if p.scheme in ("http", "https") else p.scheme
    yol = p.path or "/"
    if len(yol) > 1 and yol.endswith("/"):
        yol = yol.rstrip("/")
    yol = quote(unquote(yol), safe="/-._~!$&'()*+,;=:@")
    return urlunparse((sema, p.netloc.lower(), yol, "", p.query, ""))


def uzanti(url):
    """URL'deki dosya uzantısını küçük harfle döndürür ('.pdf' gibi), yoksa ''."""
    son = unquote(urlparse(url).path).rsplit("/", 1)[-1].lower()
    return "." + son.rsplit(".", 1)[-1] if "." in son else ""


def yol_haric_mi(url, haric_onekler):
    """URL'nin yolu hariç tutulan öneklerden biriyle mi başlıyor?
    '/en' öneki '/en' ve '/en/...' yollarını yakalar ama '/enstitu' yolunu YAKALAMAZ."""
    yol = urlparse(url).path
    for onek in haric_onekler:
        if onek.endswith("/"):
            if yol.startswith(onek):
                return True
        elif yol == onek or yol.startswith(onek + "/"):
            return True
    return False


# Sitenin teması: asıl içerik bu id'li blokta duruyor (keşif adımında tespit edildi)
ICERIK_BLOGU_ID = "block-ytu-content"
# İçerik bloğunun içinde olup içerik olmayan kısımlar
ICERIK_DISI_SECICILER = [
    "style", "script", "noscript",      # sayfaya gömülü CSS/JS (sitede 4-5 KB'lık CSS blokları var)
    ".content-footer",                  # "Geri / Paylaş" butonları
    ".views-element-container",         # duyuru sayfalarındaki "diğer duyurular" listesi
]


def icerik_alani(html):
    """Sayfanın asıl içerik bloğunu (menü, şablon, CSS, paylaş butonları hariç)
    BeautifulSoup nesnesi olarak döndürür. Blok bulunamazsa None döner."""
    corba = BeautifulSoup(html, "lxml")
    blok = corba.find(id=ICERIK_BLOGU_ID)
    if blok is None:
        return None
    for secici in ICERIK_DISI_SECICILER:
        for el in blok.select(secici):
            el.decompose()
    return blok


def site_ici_mi(url, ayarlar):
    """URL, izin verilen alan adlarından birine mi ait?"""
    return urlparse(url).netloc.lower() in ayarlar["site"]["izinli_alan_adlari"]


def dosya_adi_uret(url, uzanti=""):
    """URL'den okunabilir VE benzersiz bir dosya adı üretir.

    Örn: .../mevzuat/arsiv  ->  mevzuat_arsiv_3f2a9c1b.html
    Sondaki kısa hash, farklı URL'lerin aynı ada düşmesini engeller.
    """
    p = urlparse(url)
    yol = unquote(p.path).strip("/") or "anasayfa"
    if p.query:
        yol += "_" + p.query
    okunur = re.sub(r"[^\w\-.]+", "_", yol, flags=re.UNICODE)[:80].strip("_")
    kisa_hash = hashlib.sha1(url.encode("utf-8")).hexdigest()[:8]
    return f"{okunur}_{kisa_hash}{uzanti}"


def icerik_hash(veri_baytlari):
    """İçeriğin parmak izi (SHA-256). Değişiklik ve kopya tespitinde kullanılır."""
    return hashlib.sha256(veri_baytlari).hexdigest()


class KibarOturum:
    """Siteye saygılı istek atan HTTP oturumu."""

    def __init__(self, ayarlar, logger):
        k = ayarlar["kibar_tarama"]
        self.gecikme = float(k["istekler_arasi_bekleme_sn"])
        self.zaman_asimi = float(k["zaman_asimi_sn"])
        self.en_fazla_deneme = int(k["en_fazla_deneme"])
        self.user_agent = k["user_agent"]
        self.logger = logger
        self.oturum = requests.Session()
        self.oturum.headers.update({
            "User-Agent": self.user_agent,
            "Accept-Language": "tr-TR,tr;q=0.9",
        })
        self._son_istek_zamani = 0.0
        self.robots = None
        self.istek_sayisi = 0

    # ---------------- robots.txt ----------------
    def robots_yukle(self, taban_url):
        """robots.txt'yi indirir ve kurallarını yükler. Ham yanıtı da döndürür."""
        robots_url = urljoin(taban_url, "/robots.txt")
        yanit = self._istek("GET", robots_url)
        self.robots = robotparser.RobotFileParser()
        if yanit is not None and yanit.status_code == 200:
            self.robots.parse(yanit.text.splitlines())
            istenen = self.robots.crawl_delay(self.user_agent)
            if istenen and float(istenen) > self.gecikme:
                self.logger.info(f"robots.txt {istenen} sn bekleme istiyor; bekleme süresi güncellendi.")
                self.gecikme = float(istenen)
        else:
            # robots.txt yoksa genel kabul: kısıtlama yok
            self.robots.parse([])
            self.logger.info("robots.txt bulunamadı; kısıtlama yok kabul edildi.")
        return yanit

    def izinli_mi(self, url):
        if self.robots is None:
            return True
        return self.robots.can_fetch(self.user_agent, url)

    # ---------------- istekler ----------------
    def _bekle(self):
        gecen = time.monotonic() - self._son_istek_zamani
        if gecen < self.gecikme:
            time.sleep(self.gecikme - gecen)

    def _istek(self, metod, url, **ek):
        """Bekleme + yeniden deneme mantığı. Tamamen başarısız olursa None döner."""
        for deneme in range(1, self.en_fazla_deneme + 1):
            self._bekle()
            self._son_istek_zamani = time.monotonic()
            self.istek_sayisi += 1
            try:
                yanit = self.oturum.request(metod, url, timeout=self.zaman_asimi,
                                            allow_redirects=True, **ek)
            except requests.RequestException as hata:
                self.logger.warning(f"Bağlantı hatası ({deneme}/{self.en_fazla_deneme}) {url}: {hata}")
                time.sleep(2 ** deneme)
                continue
            if yanit.status_code in (429, 500, 502, 503, 504):
                try:
                    bekleme = int(yanit.headers.get("Retry-After", 2 ** deneme))
                except ValueError:
                    bekleme = 2 ** deneme
                self.logger.warning(f"Sunucu {yanit.status_code} döndü ({deneme}/{self.en_fazla_deneme}), "
                                    f"{bekleme} sn sonra tekrar: {url}")
                time.sleep(min(bekleme, 60))
                continue
            return yanit
        self.logger.error(f"Vazgeçildi: {url}")
        return None

    def get(self, url, **ek):
        if not self.izinli_mi(url):
            self.logger.warning(f"robots.txt izin vermiyor, atlandı: {url}")
            return None
        return self._istek("GET", url, **ek)

    def head(self, url):
        """Dosyayı indirmeden sadece başlık bilgilerini (boyut, tür, tarih) alır."""
        if not self.izinli_mi(url):
            self.logger.warning(f"robots.txt izin vermiyor, atlandı: {url}")
            return None
        yanit = self._istek("HEAD", url)
        if yanit is not None and yanit.status_code == 405:
            # Bazı sunucular HEAD desteklemez: GET başlatıp gövdeyi okumadan kapatırız
            yanit = self._istek("GET", url, stream=True)
            if yanit is not None:
                yanit.close()
        return yanit
