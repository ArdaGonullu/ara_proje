"""
html_ayiklayici.py — Site sayfalarından temiz metin ve metadata çıkarır.

Bu dosyadaki fonksiyonlar 03_ayiklama.py tarafından kullanılır.

Yapılanlar:
  - Sadece asıl içerik bloğu alınır (ortak.icerik_alani): menü, altbilgi, sayfaya gömülü
    CSS/JS, paylaş butonları ve "diğer duyurular" listesi atılır.
  - Metin, sayfanın yapısı korunarak düz metne çevrilir: başlıklar ve açılır bölüm
    başlıkları "## ", liste öğeleri "- ", tablo satırları "hücre | hücre" olur.
  - Metadata: başlık (h1), sayfa yolu (breadcrumb), duyurularda yayın tarihi,
    başlıkta varsa güncelleme tarihi, içerikteki bağlantılar.
"""
import re
from datetime import datetime

from bs4 import BeautifulSoup, NavigableString

from ortak import icerik_alani, url_normallestir

SITE_EKI = re.compile(r"\s*\|\s*YTÜ Fen Bilimleri Enstitüsü\s*$")
YAYIN_TARIHI = re.compile(r"Yayın Tarihi\s*:?\s*(\d{1,2})[./](\d{1,2})[./](\d{4})")
GUNCELLEME_TARIHI = re.compile(r"Güncelleme Tarihi\s*:?\s*(\d{1,2})[./](\d{1,2})[./](\d{4})", re.IGNORECASE)
BLOK_ETIKETLER = ["p", "div", "section", "article", "details", "table", "ul", "ol", "blockquote", "figure"]


def _tarih(eslesme):
    """(gün, ay, yıl) eşleşmesini ISO tarihe (2026-09-22) çevirir; geçersizse None."""
    if not eslesme:
        return None
    try:
        return datetime(int(eslesme.group(3)), int(eslesme.group(2)), int(eslesme.group(1))).date().isoformat()
    except ValueError:
        return None


def _sadele(metin):
    """Satır içi boşlukları sadeleştir, boş satırları en fazla bir taneye indir."""
    metin = metin.replace("\u00a0", " ").replace("\u200b", "")
    satirlar = [re.sub(r"[ \t]+", " ", s).strip() for s in metin.splitlines()]
    cikti, bos = [], False
    for s in satirlar:
        if not s:
            if not bos and cikti:
                cikti.append("")
            bos = True
            continue
        cikti.append(s)
        bos = False
    return "\n".join(cikti).strip()


def blok_metne(blok):
    """İçerik bloğunu yapısını koruyarak düz metne çevirir."""
    for br in blok.find_all("br"):
        br.replace_with(NavigableString("\n"))
    for tr in blok.find_all("tr"):
        hucreler = [c.get_text(" ", strip=True) for c in tr.find_all(["td", "th"], recursive=False)]
        tr.replace_with(NavigableString("\n" + " | ".join(h for h in hucreler) + "\n"))
    for h in blok.find_all(re.compile(r"^h[1-6]$")):
        h.insert_before(NavigableString("\n\n## "))
        h.insert_after(NavigableString("\n"))
    for s in blok.find_all("summary"):
        s.insert_before(NavigableString("\n\n## "))
        s.insert_after(NavigableString("\n"))
    for li in blok.find_all("li"):
        li.insert_before(NavigableString("\n- "))
    for el in blok.find_all(BLOK_ETIKETLER):
        el.insert_before(NavigableString("\n"))
        el.insert_after(NavigableString("\n"))
    # Ayraçsız get_text: "<strong>Esasları</strong>na" -> "Esaslarına" (araya boşluk girmez)
    metin = _sadele(blok.get_text())
    # "## " sonrası boş kalan başlık satırlarını temizle
    metin = re.sub(r"^##\s*$\n?", "", metin, flags=re.MULTILINE)
    # Liste imi kendi satırında kalmışsa (li içinde p olduğunda) sonraki satırla birleştir
    metin = re.sub(r"^-\s*\n+(?=\S)", "- ", metin, flags=re.MULTILINE)
    return _sadele(metin)


def html_ayikla(html, sayfa_url):
    """Döndürür: dict(baslik, sayfa_yolu, yayin_tarihi, guncelleme_tarihi, metin,
                       baglantilar, baglanti_metni_orani, hata)"""
    corba = BeautifulSoup(html, "lxml")
    h1 = corba.find("h1")
    baslik = h1.get_text(" ", strip=True) if h1 else ""
    if not baslik and corba.title:
        baslik = SITE_EKI.sub("", corba.title.get_text(strip=True))
    bc = corba.select_one("ul.breadcrumb")
    sayfa_yolu = [li.get_text(" ", strip=True) for li in bc.find_all("li")] if bc else []
    if sayfa_yolu and sayfa_yolu[0].lower() == "anasayfa":
        sayfa_yolu = sayfa_yolu[1:]

    yt = corba.select_one(".yazilma-tarihi")
    yayin_tarihi = _tarih(YAYIN_TARIHI.search(yt.get_text(" ", strip=True))) if yt else None
    guncelleme_tarihi = _tarih(GUNCELLEME_TARIHI.search(baslik))

    blok = icerik_alani(html)
    if blok is None:
        return {"baslik": baslik, "sayfa_yolu": sayfa_yolu, "yayin_tarihi": yayin_tarihi,
                "guncelleme_tarihi": guncelleme_tarihi, "metin": "", "baglantilar": [],
                "baglanti_metni_orani": 0.0, "hata": "icerik_blogu_yok"}
    for el in blok.select(".yazilma-tarihi"):     # tarih metadata'ya alındı, metinden çıkar
        el.decompose()
    for a in blok.find_all("a"):                  # duyurulardaki "Önceki / Sonraki" gezinme butonları
        if a.get_text(strip=True) in ("Önceki", "Sonraki"):
            a.decompose()

    baglantilar = []
    baglanti_karakter = 0
    for a in blok.find_all("a", href=True):
        href = a["href"].strip()
        if href and not href.startswith(("mailto:", "tel:", "javascript:", "#")):
            m = a.get_text(" ", strip=True)
            baglantilar.append({"metin": m, "url": url_normallestir(href, sayfa_url)})
            baglanti_karakter += len(m)
    metin = blok_metne(blok)
    toplam = len(re.sub(r"\s", "", metin)) or 1
    return {
        "baslik": baslik,
        "sayfa_yolu": sayfa_yolu,
        "yayin_tarihi": yayin_tarihi,
        "guncelleme_tarihi": guncelleme_tarihi,
        "metin": metin,
        "baglantilar": baglantilar,
        # Metnin ne kadarı bağlantı yazısı? Çok yüksekse sayfa sadece bir gezinme menüsüdür.
        "baglanti_metni_orani": round(min(1.0, baglanti_karakter / toplam), 2),
        "hata": None,
    }
