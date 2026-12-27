"""
04_parcalama.py — PARÇALAMA (CHUNKING) ADIMI

Girdi : veri/islenmis/documents.jsonl (sadece rag_uygun = true olan belgeler)
Çıktı : veri/islenmis/chunks.jsonl        -> her parça için bir satır
        veri/islenmis/parcalama_raporu.md -> istatistikler ve kontrol listesi

Neden parçalıyoruz?
  Arama (retrieval) bütün bir belgeyi değil, soruya en ilgili KÜÇÜK parçayı bulmalı.
  Parça çok büyükse içinde alakasız bilgi de olur; çok küçükse bağlam kaybolur.

Nasıl parçalıyoruz?
  - Mevzuat belgeleri MADDE MADDE bölünür. Her parça bir maddedir (başlığı ve tüm
    fıkralarıyla). Çok uzun maddeler fıkra sınırlarından bölünür. Böylece sistem
    "Madde 42'ye göre..." diye kaynak gösterebilir.
  - Duyurular, bilgi sayfaları ve kılavuzlar paragraf/başlık sınırlarından ~250 kelimelik
    parçalara bölünür; komşu parçalar arasında küçük bir örtüşme bırakılır.
  - Hem Güz hem Bahar dönemini içeren takvim belgeleri (Sınav Takvimi, Ders Kayıt Takvimi)
    DÖNEM DÖNEM bölünür; her parçanın başlığına dönemi ve ayları yazılır. Böylece "bahar
    finalleri ne zaman" sorusu Güz tarihleriyle karışık tek bir parçaya değil, Bahar parçasına gider.
  - Her parçanın başına bir BAĞLAM BAŞLIĞI eklenir (belge adı, tür, tarih, madde başlığı).
    Örn: "Belge: YTÜ ... Usul ve Esaslar (2026) | Madde 42 - İzin ve Hakların Saklı Tutulması"
    Bu, "izin" kelimesi geçmeyen bir fıkranın bile doğru bağlamda bulunmasını sağlar.

Çalıştırma:  python src/04_parcalama.py
"""
import json
import re
import statistics
from collections import Counter

from ortak import VERI, ayarlari_yukle, log_kur

GIRDI = VERI / "islenmis" / "documents.jsonl"
CIKTI = VERI / "islenmis" / "chunks.jsonl"
RAPOR = VERI / "islenmis" / "parcalama_raporu.md"

HEDEF_KELIME = 250      # genel parçalar için hedef uzunluk
EN_FAZLA_KELIME = 400   # bunu aşan genel parça bölünür
# Mevzuatta bunu aşan madde fıkra/bent sınırlarından bölünür (config: parcalama.mevzuat_en_fazla_kelime)
MEVZUAT_EN_FAZLA_KELIME = (ayarlari_yukle().get("parcalama") or {}).get("mevzuat_en_fazla_kelime", 400)
ORTUSME_KELIME = 60     # genel parçalarda, önceki parçanın son satırı bu kadar kısaysa yeni parçaya da eklenir

# Büyük harf zorunlu: satır başındaki "Madde 41-(2)..." gibi atıflar madde başlangıcı sayılmasın
MADDE = re.compile(r"^(GEÇİCİ\s+)?MADDE\s+(\d+)\s*[-–—]?\s*")
BOLUM = re.compile(r"^[A-ZÇĞİÖŞÜ]+(\s+[A-ZÇĞİÖŞÜ]+)?\s+BÖLÜM$")
FIKRA = re.compile(r"^\(\d{1,2}\)")
BENT = re.compile(r"^[a-zçğıöşü]\)\s")
NOT_SATIRI = re.compile(r"^\(Bu (madde|fıkra|bent)", re.IGNORECASE)
TUR_ADI = {"mevzuat_belge": "Mevzuat", "duyuru": "Duyuru", "bilgi_sayfa": "Bilgi sayfası",
           "bilgi_belge": "Kılavuz/Belge"}


def kelime(metin):
    return len(metin.split())


def baslik_satiri_mi(satir):
    """Madde başlığı gibi görünen kısa satır: 'Amaç', 'İzin ve Hakların Saklı Tutulması'."""
    return (0 < len(satir) <= 70 and not re.search(r"[.,;:]$", satir) and not FIKRA.match(satir)
            and not MADDE.match(satir) and not re.match(r"^[a-zçğıöşü]\)", satir))


def baglam_basligi(dok, bolum=None, ek=None):
    parcalar = [f"Belge: {dok['baslik']}", f"Tür: {TUR_ADI.get(dok['kaynak_turu'], dok['kaynak_turu'])}"]
    if dok.get("yayin_tarihi"):
        parcalar.append(f"Yayın tarihi: {dok['yayin_tarihi']}")
    if bolum:
        parcalar.append(f"Bölüm: {bolum}")
    if ek:
        parcalar.append(ek)
    return " | ".join(parcalar)


# ---------------------------------------------------------------------------
# Mevzuat: madde bazlı parçalama
# ---------------------------------------------------------------------------
def mevzuat_parcala(dok):
    satirlar = [s.strip() for s in dok["metin"].splitlines() if s.strip()]
    madde_indeksleri = [i for i, s in enumerate(satirlar) if MADDE.match(s)]
    if len(madde_indeksleri) < 3:
        return None     # madde yapısı yok: genel yönteme düşülür

    # Başlık, bölüm ve bölüm adı satırlarını işaretle (bunlar madde metnine dahil edilmez)
    yapisal = set()
    bolumler = {}       # satır indeksi -> "BİRİNCİ BÖLÜM — Başlangıç Hükümleri"
    for i, s in enumerate(satirlar):
        if BOLUM.match(s):
            ad = satirlar[i + 1] if i + 1 < len(satirlar) and baslik_satiri_mi(satirlar[i + 1]) else ""
            bolumler[i] = f"{s} — {ad}" if ad else s
            yapisal.add(i)
            if ad:
                yapisal.add(i + 1)
    madde_basliklari = {}
    for i in madde_indeksleri:
        j = i - 1
        while j >= 0 and NOT_SATIRI.match(satirlar[j]):   # "(Bu madde ... değiştirilmiştir.)" notunu atla
            j -= 1
        if j >= 0 and j not in yapisal and baslik_satiri_mi(satirlar[j]):
            madde_basliklari[i] = satirlar[j]
            yapisal.add(j)

    parcalar = []
    # Giriş kısmı (ilk maddeden önceki başlık/künye satırları)
    giris = [s for k, s in enumerate(satirlar[:madde_indeksleri[0]]) if k not in yapisal or k in bolumler]
    if kelime(" ".join(giris)) >= 5:
        parcalar.append({"madde_no": None, "madde_basligi": "Belge künyesi", "bolum": None,
                         "metin": "\n".join(giris)})
    for n, i in enumerate(madde_indeksleri):
        son = madde_indeksleri[n + 1] if n + 1 < len(madde_indeksleri) else len(satirlar)
        govde = [satirlar[k] for k in range(i, son) if k not in yapisal]
        m = MADDE.match(satirlar[i])
        no = ("Geçici " if m.group(1) else "") + m.group(2)
        onceki_bolumler = [k for k in bolumler if k < i]
        bolum = bolumler[max(onceki_bolumler)] if onceki_bolumler else None
        baslik = madde_basliklari.get(i, "")
        # Uzun maddeyi fıkra (1), (2)... ya da bent a), b)... sınırlarından böl
        gruplar, grup = [], []
        for s in govde:
            uzunluk = kelime(" ".join(grup + [s]))
            # Önce fıkra/bent sınırından bölünür; fıkra çok uzunsa (ör. içinde tablo varsa) satır sınırından da bölünür
            if grup and ((FIKRA.match(s) or BENT.match(s)) and uzunluk > MEVZUAT_EN_FAZLA_KELIME
                         or uzunluk > 1.5 * MEVZUAT_EN_FAZLA_KELIME):
                gruplar.append(grup)
                grup = []
            grup.append(s)
        gruplar.append(grup)
        for g_no, g in enumerate(gruplar):
            parcalar.append({"madde_no": no, "madde_basligi": baslik, "bolum": bolum,
                             "devam": g_no > 0, "metin": "\n".join(g)})
    return parcalar


# ---------------------------------------------------------------------------
# Takvim: dönem bazlı parçalama (23.11.2026, deney D19)
# ---------------------------------------------------------------------------
DONEM = re.compile(r"(20\d\d-20\d\d)\s+(Güz|Bahar)\s+Dönemi")
AYLAR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım",
         "Aralık"]
AY = re.compile(r"\b(" + "|".join(AYLAR) + r")\b")


def gecen_aylar(metin):
    """Metinde geçen ay adları, ilk görülme sırasıyla (ör. 'Nisan, Mayıs')."""
    sirali = []
    for m in AY.finditer(metin):
        if m.group(1) not in sirali:
            sirali.append(m.group(1))
    return ", ".join(sirali)


def donem_parcala(dok):
    """Hem Güz hem Bahar dönemi bölümü olan kısa takvim belgelerini döneme göre böler; değilse None."""
    metin = dok["metin"]
    bulunan = list(DONEM.finditer(metin))
    if {m.group(2) for m in bulunan} != {"Güz", "Bahar"} or kelime(metin) > 1500:
        return None
    # Her dönemin ilk geçtiği yer bir bölüm başlangıcıdır; hemen öncesindeki kurum başlığı da o bölüme dahil
    baslangiclar, gorulen = [], set()
    for m in bulunan:
        anahtar = (m.group(1), m.group(2))
        if anahtar in gorulen:
            continue
        gorulen.add(anahtar)
        bas = m.start()
        onceki = metin.rfind("YILDIZ TEKNİK ÜNİVERSİTESİ", max(0, bas - 250), bas)
        baslangiclar.append((onceki if onceki >= 0 and baslangiclar else (0 if not baslangiclar else bas), anahtar))
    parcalar = []
    for i, (bas, (yil, donem)) in enumerate(baslangiclar):
        son = baslangiclar[i + 1][0] if i + 1 < len(baslangiclar) else len(metin)
        govde = metin[bas:son].strip()
        if kelime(govde) >= 5:
            aylar = gecen_aylar(govde)
            parcalar.append({"madde_no": None,
                             "madde_basligi": f"{yil} {donem} Dönemi ({donem.lower()} yarıyılı"
                                              + (f"; tarihler: {aylar})" if aylar else ")"),
                             "bolum": None, "metin": govde})
    return parcalar if len(parcalar) >= 2 else None


# ---------------------------------------------------------------------------
# Genel: başlık/paragraf bazlı parçalama
# ---------------------------------------------------------------------------
def genel_parcala(dok):
    satirlar = [s.strip() for s in dok["metin"].splitlines() if s.strip()]
    parcalar, mevcut, bolum = [], [], None

    def kapat():
        if mevcut and kelime(" ".join(mevcut)) >= 5:
            parcalar.append({"madde_no": None, "madde_basligi": None, "bolum": bolum, "metin": "\n".join(mevcut)})

    for s in satirlar:
        if s.startswith("## "):
            # Yeni başlık: mevcut parça yeterince doluysa kapat
            if kelime(" ".join(mevcut)) >= 80:
                kapat()
                mevcut = []
            bolum = s[3:].strip()
            mevcut.append(s)
            continue
        # Tek satır çok uzunsa cümlelerden böl
        alt = [s]
        if kelime(s) > EN_FAZLA_KELIME:
            cumleler = re.split(r"(?<=[.!?])\s+", s)
            alt, buf = [], []
            for c in cumleler:
                if buf and kelime(" ".join(buf + [c])) > HEDEF_KELIME:
                    alt.append(" ".join(buf))
                    buf = []
                buf.append(c)
            if buf:
                alt.append(" ".join(buf))
        for a in alt:
            if mevcut and kelime(" ".join(mevcut + [a])) > HEDEF_KELIME:
                kapat()
                son = mevcut[-1]
                mevcut = [son] if kelime(son) <= ORTUSME_KELIME and not son.startswith("## ") else []
            mevcut.append(a)
    kapat()
    return parcalar


# ---------------------------------------------------------------------------
def main():
    logger = log_kur("04_parcalama")
    dokumanlar = [json.loads(s) for s in GIRDI.read_text(encoding="utf-8").splitlines() if s.strip()]
    uygun = [d for d in dokumanlar if d["rag_uygun"]]
    logger.info(f"{len(uygun)} uygun belge parçalanacak")

    tum, madde_kontrol = [], {}
    for dok in uygun:
        parcalar = mevzuat_parcala(dok) if dok["kaynak_turu"] == "mevzuat_belge" else None
        yontem = "madde"
        if dok.get("hazir_parcalar"):   # 03b_tablo_duzelt.py tabloyu zaten parçalara ayırdı
            parcalar = [{"madde_no": None, "madde_basligi": None, "bolum": None, **p} for p in dok["hazir_parcalar"]]
            yontem = "tablo"
        if parcalar is None and dok["kaynak_turu"] == "bilgi_belge":
            parcalar, yontem = donem_parcala(dok), "donem"
        if parcalar is None:
            parcalar, yontem = genel_parcala(dok), "genel"
        if dok["kaynak_turu"] == "mevzuat_belge":
            madde_kontrol[dok["baslik"]] = (yontem, [p["madde_no"] for p in parcalar if p["madde_no"] and not p.get("devam")])
        for sira, p in enumerate(parcalar):
            ek = None
            if p.get("madde_no"):
                ek = f"Madde {p['madde_no']}" + (f" - {p['madde_basligi']}" if p.get("madde_basligi") else "") \
                     + (" (devamı)" if p.get("devam") else "")
            elif p.get("madde_basligi"):
                ek = p["madde_basligi"]
            baslik = baglam_basligi(dok, p.get("bolum"), ek)
            tum.append({
                "chunk_id": f"{dok['id']}-{sira:03d}",
                "doc_id": dok["id"],
                "url": dok["url"],
                "baslik": dok["baslik"],
                "kaynak_turu": dok["kaynak_turu"],
                "yayin_tarihi": dok.get("yayin_tarihi"),
                "madde_no": p.get("madde_no"),
                "madde_basligi": p.get("madde_basligi"),
                "bolum": p.get("bolum"),
                "parcalama_yontemi": yontem,
                "baglam_basligi": baslik,
                "metin": p["metin"],
                # Embedding'e ve dil modeline verilecek metin: bağlam başlığı + parça
                "gomme_metni": baslik + "\n\n" + p["metin"],
                "kelime_sayisi": kelime(p["metin"]),
            })
    with open(CIKTI, "w", encoding="utf-8") as f:
        for c in tum:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")
    rapor_yaz(tum, madde_kontrol)
    logger.info(f"Bitti: {len(tum)} parça. Rapor: veri/islenmis/parcalama_raporu.md")


def rapor_yaz(tum, madde_kontrol):
    k = [c["kelime_sayisi"] for c in tum]
    s = ["# Parçalama Raporu", "", f"- Toplam parça: **{len(tum)}**",
         f"- Parça uzunluğu (kelime): en az {min(k)}, ortanca {statistics.median(k):.0f}, "
         f"ortalama {statistics.mean(k):.0f}, en çok {max(k)}", "",
         "## Türe göre", "", "| tür | parça | ortanca kelime |", "|---|---|---|"]
    for t, n in Counter(c["kaynak_turu"] for c in tum).most_common():
        kk = [c["kelime_sayisi"] for c in tum if c["kaynak_turu"] == t]
        s.append(f"| {t} | {n} | {statistics.median(kk):.0f} |")
    s += ["", "## Mevzuat belgelerinde bulunan maddeler (kontrol için)", ""]
    for b, (yontem, maddeler) in madde_kontrol.items():
        s.append(f"- **{b}** — yöntem: {yontem}, {len(maddeler)} madde: {', '.join(maddeler) if maddeler else '-'}")
        tekrar = [m for m, n in Counter(maddeler).items() if n > 1]
        sayisal = sorted(int(m) for m in set(maddeler) if m.isdigit())
        eksik = sorted(set(range(1, max(sayisal) + 1)) - set(sayisal)) if sayisal else []
        if tekrar or eksik:
            s.append(f"  - ⚠ KAYNAK BELGEDE numaralandırma sorunu — tekrar eden: {tekrar or '-'}, "
                     f"atlanan: {eksik or '-'} (parçalama hatası değil; orijinal PDF'i kontrol edin)")
    s += ["", "## Örnek parçalar", ""]
    ornekler = [c for c in tum if c["madde_no"] == "42"][:1] + [c for c in tum if c["kaynak_turu"] == "duyuru"][:1]
    for c in ornekler:
        s += ["```", c["gomme_metni"][:900], "```", ""]
    s += ["## En uzun 5 parça", ""]
    s += [f"- {c['kelime_sayisi']} kelime — {c['baglam_basligi'][:140]}"
          for c in sorted(tum, key=lambda c: -c["kelime_sayisi"])[:5]]
    RAPOR.write_text("\n".join(s) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
