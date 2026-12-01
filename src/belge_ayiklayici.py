"""
belge_ayiklayici.py — PDF ve DOCX dosyalarından temiz metin çıkarır.

Bu dosyadaki fonksiyonlar 03_ayiklama.py tarafından kullanılır.

PDF için yapılanlar (sırasıyla):
  1. e-İmza zarfını aç: Bazı PDF'ler EBYS'den e-imzalı olarak (PKCS#7/CMS zarfı içinde)
     yayınlanmış; normal PDF okuyucular bunları açamaz. Zarfın içindeki asıl PDF çıkarılır.
  2. Sayfa sayfa metni çıkar (PyMuPDF).
  3. Her sayfada tekrar eden üst/alt bilgileri sil: "Evrak Tarih ve Sayısı ...",
     "Doküman No ... 3/24", sayfa numaraları vb. Bunlar modelin önüne çöp olarak giderdi.
  4. PDF'teki satır kırılmalarını birleştir: PDF'te her satır ayrı yazılır; cümleler
     yeniden birleştirilir ama "MADDE 5-", "(1)", "a)" gibi yapısal başlangıçlar korunur.
     (Bu yapı, sonraki adımda metni madde madde parçalamak için kullanılacak.)
  5. Kalite ölçümleri: sayfa başına kelime (çok düşükse belge ekran görüntüsü ağırlıklıdır).
  6. OCR yedeği (14.11.2026): Bazı PDF'lerde metin katmanı bozuk (yazı tipi kodlaması yüzünden
     harfler yerine '! " # $' gibi işaretler çıkar) ya da belge ekran görüntülerinden oluşur.
     Böyle bir PDF için veri/ham/ocr/ klasöründe OCR çıktısı varsa (src/ocr_onbellek.py üretir)
     metin oradan alınır. OCR çıktısı yoksa belge işaretlenir (ocr_gerekli) ve bozuksa RAG'a alınmaz.
"""
import hashlib
import io
import re
import subprocess
import tempfile
import zipfile
from collections import Counter
from pathlib import Path

# ---------------------------------------------------------------------------
# 1) e-İmza (PKCS#7 / CMS) zarfını açma
# ---------------------------------------------------------------------------
def eimza_zarfi_mi(veri):
    """PDF imzasıyla (%PDF) değil, ASN.1 yapısıyla (0x30) başlayıp içinde PDF taşıyan dosya."""
    return not veri.startswith(b"%PDF") and veri[:1] == b"\x30" and b"%PDF" in veri[:4096]


def eimza_zarfini_ac(veri):
    """Zarfın içindeki asıl PDF baytlarını döndürür. Açamazsa None."""
    # Yöntem 1: asn1crypto (saf Python, requirements.txt içinde)
    try:
        from asn1crypto import cms
        bilgi = cms.ContentInfo.load(veri)
        if bilgi["content_type"].native == "signed_data":
            icerik = bilgi["content"]["encap_content_info"]["content"].native
            if icerik and icerik.startswith(b"%PDF"):
                return icerik
    except ImportError:
        pass
    except Exception:
        pass
    # Yöntem 2: openssl komut satırı aracı (varsa)
    try:
        with tempfile.NamedTemporaryFile(suffix=".p7m") as g, tempfile.NamedTemporaryFile(suffix=".pdf") as c:
            g.write(veri)
            g.flush()
            sonuc = subprocess.run(["openssl", "cms", "-verify", "-noverify", "-inform", "DER",
                                    "-in", g.name, "-out", c.name], capture_output=True, timeout=60)
            if sonuc.returncode == 0:
                cikan = open(c.name, "rb").read()
                if cikan.startswith(b"%PDF"):
                    return cikan
    except Exception:
        pass
    return None


# ---------------------------------------------------------------------------
# 2) Sayfa metinleri
# ---------------------------------------------------------------------------
def _pymupdf(pdf_baytlari):
    try:
        import pymupdf
    except ImportError:
        try:
            import fitz as pymupdf        # eski sürümlerde modül adı "fitz"
        except ImportError:
            return None
    with pymupdf.open(stream=pdf_baytlari, filetype="pdf") as belge:
        return [sayfa.get_text("text", sort=True) for sayfa in belge]


def _pypdf(pdf_baytlari):
    try:
        from pypdf import PdfReader
    except ImportError:
        return None
    okuyucu = PdfReader(io.BytesIO(pdf_baytlari))
    return [(s.extract_text() or "") for s in okuyucu.pages]


def _pdftotext(pdf_baytlari):
    try:
        with tempfile.NamedTemporaryFile(suffix=".pdf") as g:
            g.write(pdf_baytlari)
            g.flush()
            sonuc = subprocess.run(["pdftotext", "-enc", "UTF-8", g.name, "-"], capture_output=True, timeout=120)
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return None
    if sonuc.returncode != 0:
        return None
    sayfalar = sonuc.stdout.decode("utf-8", errors="replace").split("\f")
    return sayfalar[:-1] if sayfalar and not sayfalar[-1].strip() else sayfalar


def _kelime(sayfalar):
    return sum(len(s.split()) for s in sayfalar)


def pdf_sayfa_metinleri(pdf_baytlari):
    """PDF'in her sayfasının metnini döndürür: (sayfa_metinleri, kullanılan_okuyucu).

    Asıl okuyucu PyMuPDF'tir. Bazı PDF'lerde (yazı tipi kodlamasına bağlı olarak) bir okuyucu
    metni hiç göremeyebilir; bu yüzden sayfa başına 5 kelimeden az çıkarsa yedek okuyucular
    da denenir ve en çok metin bulan sonuç kullanılır."""
    adaylar = []
    for ad, okuyucu in (("pymupdf", _pymupdf), ("pdftotext", _pdftotext), ("pypdf", _pypdf)):
        try:
            sayfalar = okuyucu(pdf_baytlari)
        except Exception:
            sayfalar = None
        if sayfalar is None:
            continue
        adaylar.append((sayfalar, ad))
        if _kelime(sayfalar) >= 5 * max(1, len(sayfalar)):
            return sayfalar, ad              # yeterli metin bulundu, diğerlerine gerek yok
    if not adaylar:
        raise RuntimeError("hiçbir PDF okuyucusu kullanılamadı")
    return max(adaylar, key=lambda a: _kelime(a[0]))


# ---------------------------------------------------------------------------
# 2b) Bozuk metin tespiti ve OCR önbelleği
# ---------------------------------------------------------------------------
BOZUK_HARF_ORANI = 0.5       # boşluk dışı karakterlerin yarısından azı harfse metin katmanı bozuktur
                             # (31.10 verisinde sağlam belgelerin en düşüğü 0.67, bozukların en yükseği 0.15)
GORSEL_SAYFA_KELIME = 15     # 03_ayiklama.py'deki GORSEL_KELIME_SINIRI ile aynı


def harf_orani(metin):
    dolu = "".join(metin.split())
    return sum(c.isalpha() for c in dolu) / len(dolu) if dolu else 0.0


def ocr_nedeni(sayfalar):
    """OCR gerekiyorsa nedenini ('bozuk_metin' / 'gorsel_agirlikli'), gerekmiyorsa None döndürür."""
    metin = "\n".join(sayfalar)
    if metin.strip() and harf_orani(metin) < BOZUK_HARF_ORANI:
        return "bozuk_metin"
    if _kelime(sayfalar) / max(1, len(sayfalar)) < GORSEL_SAYFA_KELIME:
        return "gorsel_agirlikli"
    return None


def ocr_onbellek_yolu(ocr_klasoru, ham_baytlar):
    """OCR çıktısının adı, ham dosyanın SHA-256 özetinden üretilir: dosya değişirse OCR yeniden yapılır."""
    return Path(ocr_klasoru) / f"{hashlib.sha256(ham_baytlar).hexdigest()[:16]}.txt"


# ---------------------------------------------------------------------------
# 3) Tekrar eden üst/alt bilgileri silme
# ---------------------------------------------------------------------------
SAYFA_NO = re.compile(r"^(sayfa\s*)?[-–(]?\s*\d{1,3}\s*(/\s*\d{1,3})?\s*[-–)]?$", re.IGNORECASE)
KENAR_SATIR = 4   # her sayfanın ilk ve son kaç satırı "kenar" sayılır


def _normal(satir):
    """Karşılaştırma için: rakam gruplarını # yap, boşlukları sadeleştir
    ("2/24" ile "10/24" aynı desen olsun: ikisi de "#/#")."""
    return re.sub(r"\s+", " ", re.sub(r"\d+", "#", satir)).strip().lower()


def tekrar_eden_satirlari_bul(sayfalar):
    """Sayfaların en az yarısında, sayfa kenarlarında (ilk/son satırlar) tekrar eden desenleri bulur."""
    if len(sayfalar) < 3:
        return set()
    sayac = Counter()
    for sayfa in sayfalar:
        satirlar = [s.strip() for s in sayfa.splitlines() if s.strip()]
        kenar = satirlar[:KENAR_SATIR] + satirlar[-KENAR_SATIR:]
        sayac.update({_normal(s) for s in kenar})
    esik = max(3, int(len(sayfalar) * 0.5))
    # Koruma: madde, bölüm ve fıkra başlangıçları asla üst/alt bilgi sayılmaz
    korunan = re.compile(r"^((geçici\s+)?madde\s+#|\(#\)|.*bölüm$)")
    return {desen for desen, adet in sayac.items()
            if adet >= esik and len(desen) > 0 and not korunan.match(desen)}


def kenar_temizle(sayfalar):
    """Tekrar eden üst/alt bilgileri ve sayfa numaralarını siler.
    Döndürür: (temiz_sayfalar, silinen_desen_ornekleri)"""
    desenler = tekrar_eden_satirlari_bul(sayfalar)
    ornekler = {}
    temiz = []
    for sayfa in sayfalar:
        satirlar = [s.rstrip() for s in sayfa.splitlines()]
        dolu = [i for i, s in enumerate(satirlar) if s.strip()]
        kenar_indeksler = set(dolu[:KENAR_SATIR] + dolu[-KENAR_SATIR:])
        kalan = []
        for i, s in enumerate(satirlar):
            sade = s.strip()
            if sade:
                n = _normal(sade)
                # Tekrar eden desen sayfanın neresinde olursa olsun silinir (okuyucular üst bilgiyi
                # bazen sayfa sonuna yerleştirir); tek başına sayfa numarası sadece kenarlarda silinir.
                if n in desenler or (i in kenar_indeksler and SAYFA_NO.match(sade)):
                    ornekler.setdefault(n, sade)
                    continue
            kalan.append(s)
        temiz.append("\n".join(kalan))
    return temiz, sorted(ornekler.values())


# ---------------------------------------------------------------------------
# 4) Satır birleştirme (paragrafları yeniden kurma)
# ---------------------------------------------------------------------------
# Yeni satırda başlaması gereken yapısal öğeler
YAPISAL = re.compile(
    r"^("
    r"(GEÇİCİ\s+)?MADDE\s+\d+"                      # MADDE 5- / GEÇİCİ MADDE 1-
    r"|[A-ZÇĞİÖŞÜ]+(\s+[A-ZÇĞİÖŞÜ]+)?\s+BÖLÜM"        # BİRİNCİ BÖLÜM, ON İKİNCİ BÖLÜM
    r"|\(\d{1,2}\)"                                   # (1) fıkra
    r"|[a-zçğıöşü]\)\s"                               # a) bent
    r"|\d{1,2}[.)]\s"                                 # 1. veya 1) madde imi
    r"|[-•▪●○■]\s"                                    # liste imi
    r"|Adım\s+\d+"                                    # kılavuzlardaki "Adım 3:"
    r")"
)
CUMLE_SONU = re.compile(r"[.:;!?]$")


def satirlari_birlestir(metin):
    """PDF'in sabit satır kırılmalarını birleştirip paragrafları yeniden oluşturur."""
    satirlar = [re.sub(r"[ \t\u00a0]+", " ", s).strip() for s in metin.splitlines()]
    satirlar = [s for s in satirlar if s]
    if not satirlar:
        return ""
    # Tipik "dolu satır" uzunluğu: uzun satırların ortancası
    uzunluklar = sorted(len(s) for s in satirlar if len(s) > 30)
    tipik = uzunluklar[len(uzunluklar) // 2] if uzunluklar else 80
    cikti = [satirlar[0]]
    for i, s in enumerate(satirlar[1:], start=1):
        onceki = cikti[-1]
        sonraki = satirlar[i + 1] if i + 1 < len(satirlar) else ""
        # Kısa bir satırın hemen ardından MADDE geliyorsa o satır madde başlığıdır ("Amaç", "Kapsam")
        madde_basligi = len(s) <= 60 and re.match(r"^(GEÇİCİ\s+)?MADDE\s+\d+", sonraki) is not None
        # Önceki satır sayfa genişliğini dolduruyorsa ve cümle bitmemişse, bu satır onun devamıdır
        devam_mi = (len(onceki) >= tipik * 0.6 and not CUMLE_SONU.search(onceki) and not YAPISAL.match(s)
                    and not madde_basligi)
        if devam_mi:
            if re.search(r"[a-zçğıöşü]-$", onceki) and s[:1].islower():
                cikti[-1] = onceki[:-1] + s            # satır sonu tirelemesi
            else:
                cikti[-1] = onceki + " " + s
        else:
            cikti.append(s)
    return "\n".join(cikti)


# ---------------------------------------------------------------------------
# PDF: hepsi bir arada
# ---------------------------------------------------------------------------
def pdf_ayikla(veri, ocr_klasoru=None):
    """Döndürür: dict(metin, sayfa_sayisi, e_imzali, silinen_kenar_desenleri,
                       sayfa_basina_kelime, metinsiz_sayfa_orani, hata, ocr_nedeni, ocr_kullanildi)"""
    sonuc = {"e_imzali": False, "hata": None, "ocr_nedeni": None, "ocr_kullanildi": False}
    ham_baytlar = veri
    if eimza_zarfi_mi(veri):
        ic = eimza_zarfini_ac(veri)
        if ic is None:
            sonuc.update(hata="eimza_zarfi_acilamadi", metin="", sayfa_sayisi=0)
            return sonuc
        veri = ic
        sonuc["e_imzali"] = True
    try:
        sayfalar, okuyucu = pdf_sayfa_metinleri(veri)
        sonuc["okuyucu"] = okuyucu
    except Exception as e:
        sonuc.update(hata=f"pdf_okunamadi: {e}", metin="", sayfa_sayisi=0)
        return sonuc
    neden = ocr_nedeni(sayfalar)
    sonuc["ocr_nedeni"] = neden
    if neden and ocr_klasoru:
        yol = ocr_onbellek_yolu(ocr_klasoru, ham_baytlar)
        if yol.exists():
            sayfalar = yol.read_text(encoding="utf-8").split("\f")
            sonuc.update(okuyucu="tesseract_ocr", ocr_kullanildi=True)
    temiz, silinen = kenar_temizle(sayfalar)
    metin = "\n\n".join(satirlari_birlestir(s) for s in temiz if s.strip())
    kelimeler = [len(s.split()) for s in temiz]
    n = len(sayfalar) or 1
    sonuc.update(
        metin=metin,
        sayfa_sayisi=len(sayfalar),
        silinen_kenar_desenleri=silinen[:10],
        sayfa_basina_kelime=round(sum(kelimeler) / n, 1),
        metinsiz_sayfa_orani=round(sum(1 for k in kelimeler if k < 10) / n, 2),
    )
    return sonuc


# ---------------------------------------------------------------------------
# DOCX (ek kütüphane gerektirmez: .docx bir zip içindeki XML'dir)
# ---------------------------------------------------------------------------
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def _paragraf_metni(p):
    parcalar = []
    for el in p.iter():
        if el.tag == W + "t" and el.text:
            parcalar.append(el.text)
        elif el.tag == W + "tab":
            parcalar.append("\t")
        elif el.tag in (W + "br", W + "cr"):
            parcalar.append("\n")
    return "".join(parcalar).strip()


def docx_ayikla(veri):
    from lxml import etree
    try:
        with zipfile.ZipFile(io.BytesIO(veri)) as z:
            kok = etree.fromstring(z.read("word/document.xml"))
    except Exception as e:
        return {"metin": "", "hata": f"docx_okunamadi: {e}"}
    govde = kok.find(W + "body")
    satirlar = []
    for el in (govde if govde is not None else []):
        if el.tag == W + "p":
            t = _paragraf_metni(el)
            if t:
                satirlar.append(t)
        elif el.tag == W + "tbl":
            for tr in el.iter(W + "tr"):
                hucreler = [" ".join(_paragraf_metni(p) for p in tc.iter(W + "p")).strip()
                            for tc in tr.iter(W + "tc")]
                if any(hucreler):
                    satirlar.append(" | ".join(hucreler))
    return {"metin": "\n".join(satirlar), "hata": None}
