"""
13_yazisma_ayikla.py — Enstitü yazışma dökümünden (Export_GelenMesajListesi*.xls, HTML tablo) maskeli soru kümesi.

  python3 src/13_yazisma_ayikla.py "<xls yolu>" veri/gercek/ilk_mesajlar.jsonl

- Her yazışmanın (GrupNo) İLK gelen mesajı alınır (sonrakiler çoğunlukla önceki mesaja bağlı).
- Ardından gelen ilk memur cevabı yalnızca İPUCU olarak eklenir (eğitim cevabı değildir).
- Maskeleme (veri hiçbir yere yüklenmeden önce, yerelde; HTML karakter kodları önce çözülür):
    gönderenin AdSoyad sütunundaki adları metnin içinde → [AD]; "Sayın X Y" kalıbı → [AD];
    e-posta → [EPOSTA]; cep telefonu → [TEL]; 7–11 haneli sayılar (öğrenci no/TC) → [NO]; "X Hocam/Bey/Hanım" hitapları → [AD].
- AdSoyad sütunu çıktıya YAZILMAZ; GrupNo yalnızca tek yönlü özetle (sha1) tutulur.
"""
import hashlib, html, json, re, sys, collections
from lxml import etree

GIRDI, CIKTI = sys.argv[1], sys.argv[2]
TR = str.maketrans("İIÇĞÖŞÜ", "iıçğöşü")
def kucuk(s): return s.translate(TR).lower()
EPOSTA = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
TEL = re.compile(r"(?<!\d)(\+?90[\s-]?)?0?\s?5\d{2}[\s-]?\d{3}[\s-]?\d{2}[\s-]?\d{2}(?!\d)")
NO = re.compile(r"(?<![\dA-Za-z])(\d{7,11}|\d{2,3}[A-Z]\d{3,5})(?![\dA-Za-z])")
HITAP = re.compile(r"\b[A-ZÇĞİÖŞÜ][a-zçğıöşü]+(\s+[A-ZÇĞİÖŞÜ][a-zçğıöşü]+)?(?=\s*(Hocam|Hoca|Bey|Hanım|Hn\.|Bşk)\b)")
SAYIN = re.compile(r"(Sayın|Sn\.?)\s+([A-ZÇĞİÖŞÜ][\wçğıöşü]+(\s+[A-ZÇĞİÖŞÜ][\wçğıöşü]+){0,3})")
HARF = "a-zçğıöşüâîû"

def maskele(metin, adlar):
    m = html.unescape(metin).replace("\xa0", " ")
    m = EPOSTA.sub("[EPOSTA]", m)
    m = TEL.sub("[TEL]", m)
    m = NO.sub("[NO]", m)
    m = SAYIN.sub(lambda x: x.group(1) + " [AD]", m)
    m = HITAP.sub("[AD]", m)
    for ad in adlar:
        m = re.sub(rf"(?<![{HARF}{HARF.upper()}])(?i:{re.escape(ad)})(?![{HARF}])", "[AD]", m) if ad else m
    # kalan büyük/küçük harf farkları için Türkçe küçük harfe çevirerek ikinci geçiş
    km = kucuk(m)
    for ad in adlar:
        ka = kucuk(ad)
        for mt in reversed(list(re.finditer(rf"(?<![{HARF}]){re.escape(ka)}(?![{HARF}])", km))):
            if mt.end() < len(m) and m[mt.end()].islower(): continue
            m = m[:mt.start()] + "[AD]" + m[mt.end():]; km = km[:mt.start()] + "[ad]" + km[mt.end():]
    m = re.sub(r"(\[AD\]\s*){2,}", "[AD] ", m)
    return re.sub(r"[ \t]+", " ", m).strip()

def tarih(t):
    g = t.split()[0].split(".")
    try: return f"{int(g[2]):04d}-{int(g[1]):02d}-{int(g[0]):02d}", t.split()[1] if len(t.split()) > 1 else ""
    except Exception: return "", ""

gruplar = collections.defaultdict(list); hdr = None; sira = 0
for _, el in etree.iterparse(GIRDI, events=("end",), tag="tr", html=True, encoding="utf-8"):
    c = [("".join(x.itertext())).strip() for x in el if x.tag in ("td", "th")]; el.clear()
    if hdr is None: hdr = c; continue
    if len(c) != len(hdr): continue
    d = dict(zip(hdr, c)); g, s = tarih(d["Tarih"]); sira += 1
    gruplar[d["GrupNo"]].append((g, s, sira, d))

yaz = 0; say = collections.Counter()
with open(CIKTI, "w", encoding="utf-8") as f:
    for grup, satirlar in gruplar.items():
        satirlar.sort(key=lambda x: (x[0], x[1], x[2]))
        gelenler = [x for x in satirlar if x[3]["GelenGiden"].startswith("Gelen")]
        if not gelenler: say["gelensiz_grup"] += 1; continue
        ilk = gelenler[0]; d = ilk[3]
        adlar = sorted({w for x in satirlar if x[3]["GelenGiden"].startswith("Gelen")
                        for w in x[3]["AdSoyad"].split() if len(w) >= 2} |
                       {x[3]["AdSoyad"].strip() for x in satirlar if x[3]["GelenGiden"].startswith("Gelen")} - {""},
                       key=len, reverse=True)
        sonra = [x for x in satirlar if x[3]["GelenGiden"].startswith("Giden") and (x[0], x[1], x[2]) > (ilk[0], ilk[1], ilk[2])]
        kayit = {"id": "G" + hashlib.sha1(grup.encode()).hexdigest()[:10], "tarih": ilk[0], "kategori": d["KategoriAdi"],
                 "konu": maskele(d["Konu"], adlar), "mesaj": maskele(d["Mesaj"], adlar),
                 "memur_cevap": maskele(sonra[0][3]["Mesaj"], adlar) if sonra else None,
                 "gelen_sayisi": len(gelenler), "giden_sayisi": sum(1 for x in satirlar if x[3]["GelenGiden"].startswith("Giden"))}
        f.write(json.dumps(kayit, ensure_ascii=False) + "\n"); yaz += 1
        say["memur_cevapli"] += bool(sonra)
print(f"grup {len(gruplar)} | yazılan {yaz} | {dict(say)} → {CIKTI}")
print("YAZIŞMA AYIKLAMA BİTTİ")
