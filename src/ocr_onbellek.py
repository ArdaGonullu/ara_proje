"""
ocr_onbellek.py — metin katmanı bozuk ya da ekran görüntülerinden oluşan PDF'ler için OCR çıktısı üretir

Neden gerekli? Bazı PDF'lerde (ör. Sınav Takvimi) yazı tipi kodlaması yüzünden metin katmanı
'! " # $' gibi işaretlerden oluşur; bazı kılavuzlar ise ekran görüntüsüdür. Normal okuyucular
(PyMuPDF, pdftotext, pypdf) bunlardan anlamlı metin çıkaramaz. Bu betik sayfaları resme çevirip
Tesseract ile Türkçe OCR yapar ve sonucu veri/ham/ocr/<özet>.txt dosyasına yazar (sayfalar \f ile
ayrılır). 03_ayiklama.py bu dosyayı bulursa metni oradan alır.

Gereksinim: pdftoppm (poppler) ve tesseract + Türkçe dil verisi (tur).
  Mac:   brew install poppler tesseract tesseract-lang
  Linux: apt-get install poppler-utils tesseract-ocr tesseract-ocr-tur
OCR çıktıları veri/ham/ocr/ altında saklandığı için bu betiğin her bilgisayarda çalışması gerekmez;
bir kez üretilen çıktılar klasörle birlikte taşınır.

Çalıştırma:
  python src/ocr_onbellek.py --listele     # OCR gereken belgeleri göster, bir şey yapma
  python src/ocr_onbellek.py               # eksik OCR çıktılarını üret
  python src/ocr_onbellek.py --zorla       # hepsini yeniden üret
"""
import argparse
import itertools
import json
import math
import re
import subprocess
import tempfile
from pathlib import Path

from belge_ayiklayici import eimza_zarfi_mi, eimza_zarfini_ac, ocr_nedeni, ocr_onbellek_yolu, pdf_sayfa_metinleri
from ortak import VERI, uzanti

HAM = VERI / "ham"
OCR_KLASORU = HAM / "ocr"
COZUNURLUK = 300          # dpi; tablolardaki küçük yazılar için 300 gerekli
TESSERACT_SAYFA_KIPI = 4  # 4 = değişken boyutlu tek sütun; tablolu takvimlerde satırları en iyi bu okudu
                          # (14.11.2026 denemesi: 6 ve 11 tabloları dağıttı, 3 bazı gün sayılarını kaçırdı)

AYLAR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos",
         "Eylül", "Ekim", "Kasım", "Aralık"]
GUNLER = "Pazartesi|Salı|Çarşamba|Perşembe|Cuma|Cumartesi|Pazar"
TAKVIM_SATIRI = re.compile(rf"^\W*(?:\w\s+)?(?:(?P<ay>{'|'.join(AYLAR)})\s+)?(?P<gun>\d{{1,2}})\s+(?P<gunadi>{GUNLER})\s+(?P<olay>.+)$")
YALNIZ_AY = re.compile(rf"^\W*(?P<ay>{'|'.join(AYLAR)})\W*$")


def aylari_ata(gunler, etiketler):
    """Takvim tablosunda ay adı, grubun satırlarını kapsayan birleştirilmiş tek hücrededir ve OCR
    onu grubun ORTASINDAKİ satıra yapıştırır (çift satırlı grupta üstteki orta satıra), ya da
    tek başına ayrı bir satır olarak okur. Bu fonksiyon her satıra ayını bulur.
      gunler    : satırların gün sayıları, sırayla
      etiketler : [(konum, ay)] — konum, ay adının yapıştığı satırın sırası; ayrı satır olarak
                  okunduysa iki satırın arası (ör. 2.5)
    Kurallar: (1) gün sayısı azalıyorsa yeni aya geçilmiştir (zorunlu sınır);
    (2) bunun dışında gruplar arası sınır, her ay adının kendi grubunun ortasına en yakın
    olduğu bölünme seçilerek bulunur (olası tüm bölünmeler denenir; tablolar küçük)."""
    n = len(gunler)
    if not etiketler:
        return [None] * n
    etiketler = sorted(etiketler)
    azalan = {i for i in range(1, n) if gunler[i] < gunler[i - 1]}
    secenekler = []
    for j in range(len(etiketler) - 1):
        a, b = etiketler[j][0], etiketler[j + 1][0]
        lo, hi = math.floor(a) + 1, (int(b) if b == int(b) else math.ceil(b))
        aday = [s for s in range(lo, hi + 1) if 0 < s <= n]
        zorunlu = [s for s in aday if s in azalan]
        secenekler.append(zorunlu or aday or [min(max(hi, 1), n)])
    en_iyi, en_iyi_hata = None, None
    for sinirlar in itertools.product(*secenekler):
        if list(sinirlar) != sorted(sinirlar):
            continue
        baslar, sonlar = [0] + list(sinirlar), list(sinirlar) + [n]
        hata = 0.0
        for (konum, _), g0, g1 in zip(etiketler, baslar, [s - 1 for s in sonlar]):
            if g1 < g0:
                hata = None
                break
            if any(i in azalan for i in range(g0 + 1, g1 + 1)):
                hata += 100                      # aynı ay içinde gün azalamaz
            orta = (g0 + g1) / 2
            hata += abs(konum - (math.floor(orta) if konum == int(konum) else orta))
        if hata is not None and (en_iyi_hata is None or hata < en_iyi_hata):
            en_iyi, en_iyi_hata = sinirlar, hata
    if en_iyi is None:
        en_iyi = tuple(s[0] for s in secenekler)
    aylar = []
    for (_, ay), g0, g_son in zip(etiketler, [0] + list(en_iyi), list(en_iyi) + [n]):
        aylar += [ay] * (g_son - g0)
    # Son etiketten sonra (veya grup içinde) kalan gün azalmaları: bir sonraki aya geçir
    for i in sorted(azalan):
        if aylar[i] == aylar[i - 1]:
            eski, yeni = aylar[i - 1], AYLAR[(AYLAR.index(aylar[i - 1]) + 1) % 12]
            t = i
            while t < n and aylar[t] == eski:
                aylar[t] = yeni
                t += 1
    return aylar


def takvim_aylarini_doldur(sayfa):
    """OCR çıktısındaki takvim tablolarının her satırını "16 Kasım Pazartesi: Vize Sınavı Başlangıç"
    biçimine getirir (ay ataması: aylari_ata). "... Dönemi" başlığı yeni bir tablo başlatır.
    Takvim satırı 4'ten az olan sayfalara dokunulmaz."""
    satirlar = sayfa.splitlines()
    if sum(1 for s in satirlar if TAKVIM_SATIRI.match(s.strip())) < 4:
        return sayfa
    cikti, tablo, gunler, etiketler = [], [], [], []

    def tabloyu_bitir():
        for (yer, gun, gunadi, olay), ay in zip(tablo, aylari_ata(gunler, etiketler)):
            olay = olay.strip(" |—-")
            cikti[yer] = f"{gun} {ay} {gunadi}: {olay}" if ay else f"{gun} {gunadi}: {olay}"
        tablo.clear(); gunler.clear(); etiketler.clear()

    for s in satirlar:
        s = s.strip()
        m, y = TAKVIM_SATIRI.match(s), YALNIZ_AY.match(s)
        if m:
            if m["ay"]:
                etiketler.append((len(gunler), m["ay"]))
            tablo.append((len(cikti), int(m["gun"]), m["gunadi"], m["olay"]))
            gunler.append(int(m["gun"]))
            cikti.append(s)
        elif y:
            etiketler.append((len(gunler) - 0.5, y["ay"]))   # ay sütunu ayrı satır olarak okunmuş
        else:
            if "Dönemi" in s:
                tabloyu_bitir()
            cikti.append(s)
    tabloyu_bitir()
    return "\n".join(cikti)


def ocr_yap(pdf_baytlari):
    with tempfile.TemporaryDirectory() as d:
        pdf = Path(d) / "belge.pdf"
        pdf.write_bytes(pdf_baytlari)
        subprocess.run(["pdftoppm", "-r", str(COZUNURLUK), "-png", str(pdf), str(Path(d) / "s")],
                       check=True, capture_output=True, timeout=600)
        sayfalar = []
        for resim in sorted(Path(d).glob("s-*.png"), key=lambda p: int(p.stem.split("-")[-1])):
            cikti = subprocess.run(["tesseract", str(resim), "-", "-l", "tur",
                                    "--psm", str(TESSERACT_SAYFA_KIPI)],
                                   check=True, capture_output=True, timeout=600)
            metin = cikti.stdout.decode("utf-8", errors="replace").strip()
            sayfalar.append(takvim_aylarini_doldur(metin))
        return sayfalar


def main():
    ap = argparse.ArgumentParser(description="Bozuk/görsel PDF'ler için OCR önbelleği")
    ap.add_argument("--listele", action="store_true", help="Sadece OCR gereken belgeleri listele")
    ap.add_argument("--zorla", action="store_true", help="Var olan OCR çıktılarını da yeniden üret")
    arg = ap.parse_args()
    OCR_KLASORU.mkdir(parents=True, exist_ok=True)
    gerekenler = []
    for url, k in manifest_oku().items():
        if not k["tur"].endswith("_belge") or uzanti(url) != ".pdf":
            continue
        ham = (VERI / k["yerel_yol"]).read_bytes()
        pdf = eimza_zarfini_ac(ham) if eimza_zarfi_mi(ham) else ham
        if pdf is None:
            continue
        sayfalar, _ = pdf_sayfa_metinleri(pdf)
        neden = ocr_nedeni(sayfalar)
        if neden:
            gerekenler.append((url, k, ham, pdf, neden))
    print(f"OCR gereken belge: {len(gerekenler)}")
    for url, k, ham, pdf, neden in gerekenler:
        yol = ocr_onbellek_yolu(OCR_KLASORU, ham)
        durum = "var" if yol.exists() else "yok"
        print(f"  [{neden:16s}] OCR çıktısı {durum:3s}  {yol.name}  {url}")
        if arg.listele or (yol.exists() and not arg.zorla):
            continue
        sayfalar = ocr_yap(pdf)
        yol.write_text("\f".join(sayfalar), encoding="utf-8")
        print(f"      -> {len(sayfalar)} sayfa, {sum(len(s.split()) for s in sayfalar)} kelime yazıldı")


if __name__ == "__main__":
    main()
