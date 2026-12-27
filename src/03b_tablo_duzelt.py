"""
03b_tablo_duzelt.py — TABLO DÜZELTME ADIMI (22.12.2026): 03 ile 04 arasında çalışır.

Neden: PDF'teki tablolar düz metne çevrilirken başlıklar kayboluyor ya da sütunlar karışıyordu
(ör. kontenjan satırı "6 2 8 3 2 5 13" → hangisi T.C., hangisi yabancı uyruklu belli değil).
Bu adım tabloları PDF'in aslından hücre hücre okur, her satırı kendi başına anlaşılan bir cümleye çevirir.
Bilgi eklemez; takvimlerde yıl, haftanın gününden DOĞRULANARAK yazılır. Sayılar toplam sütunlarıyla kontrol edilir.
Bir belge beklenen yapıda değilse ona dokunulmaz, UYARI yazılır.

Çalıştırma:  python src/03_ayiklama.py  →  python src/03b_tablo_duzelt.py  →  python src/04_parcalama.py
Çıktı: veri/islenmis/documents.jsonl (yerinde güncellenir; 03 baştan üretebilir)    Bitiş satırı: "TABLO DÜZELTME BİTTİ"
"""
import json
import os
import re
from datetime import date

import pymupdf

import program_sayfalari as ps
from ortak import VERI, log_kur

GIRDI = VERI / "islenmis" / "documents.jsonl"
AYLAR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
GUNLER = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
SHINING_ESKI = "[ESKİ KURALLAR: yalnızca 2025-2026 Bahar yarıyılından önce Shining Star kapsamında ders almış öğrenciler için] "
# Sitede yönetmelikle ÇELİŞEN eski ifadeler (belge adresi, eski ifade, yerine yazılacak). Düzeltme metinde açıkça belirtilir;
# site güncellenip eski ifade kalkarsa kural kendiliğinden etkisiz kalır ve UYARI yazılır.
CELISKI = [(r"/doktora$|ders-kayitlarinda-dikkat-edilecek-konular", "Yazılı sınav en fazla 120 dakikadır",
            "Yazılı sınav en fazla 180 dakikadır (19.11.2026 tarihli yönetmelik değişikliğiyle; bu belgede eski süre yazılıdır)")]
uyarilar = []


def tek(x):
    """Hücre metni: satır sonlarını ve fazla boşlukları toplar."""
    return re.sub(r"\s+", " ", x or "").strip()


def kontrol(kosul, mesaj):
    if not kosul:
        uyarilar.append(mesaj)
    return kosul


def tablolar(pdf):
    return [[t.extract() for t in s.find_tables().tables] for s in pdf]


def tam_tarih(gun, ay, haftagunu, yil_araligi, nerede):
    """'16 Kasım Pazartesi' + 2026-2027 → '16 Kasım 2026 Pazartesi' (yılı haftanın günü belirler)."""
    y1, y2 = (int(y) for y in yil_araligi.split("-"))
    a = AYLAR.index(ay) + 1
    uyan = [y for y in (y1, y2) if GUNLER[date(y, a, int(gun)).weekday()] == haftagunu]
    if not kontrol(len(uyan) == 1, f"{nerede}: {gun} {ay} {haftagunu} için yıl doğrulanamadı"):
        return f"{gun} {ay} {haftagunu}"
    return f"{gun} {ay} {uyan[0]} {haftagunu}"


# ---------------------------------------------------------------- kontenjan listeleri
def kucuk(x):
    return tek(x).replace("İ", "i").replace("I", "ı").lower().strip("() ")


def kontenjan(dok, pdf):
    kaynak = " ".join(tek(s.get_text()) for s in pdf) + " " + dok["url"].replace("guz", "GÜZ").replace("bahar", "BAHAR")
    m = re.search(r"(20\d\d)\s*-\s*(20\d\d)[\s-]+(GÜZ|BAHAR)", kaynak)
    donem = f"{m.group(1)}-{m.group(2)} {'Güz' if m.group(3) == 'GÜZ' else 'Bahar'}" if m else ""
    kontrol(bool(m), f"{dok['baslik']}: dönem bulunamadı")
    grup, abd, sutun = {}, None, None
    for sayfa in tablolar(pdf):
        for t in sayfa:
            if not t or len(t[0]) not in (11, 13):
                continue
            veri = t
            if "program" in [kucuk(x) for x in t[0]]:                # başlık satırları: 1) T.C./Yabancı  2) alan içi/dışı…
                ust, sutun = "", []
                for a, b in zip(t[0], t[1]):
                    ust = kucuk(a) or ust
                    sutun.append(("tc" if "t.c" in ust else "yab" if "yabancı" in ust else "genel" if "toplam" in ust else "", kucuk(b)))
                veri = t[2:]
                kontrol({k for k, _ in sutun} == {"", "tc", "yab", "genel"} and sutun[-1][0] == "genel", f"{dok['baslik']}: başlık beklenen gibi değil {sutun}")
            for r in veri:
                h = [tek(x) for x in r]
                abd = h[1] or abd
                if not all(x.isdigit() for x in h[4:]):
                    if any(h[2:]): kontrol(False, f"{dok['baslik']}: sayı okunamadı → {h}")
                    continue
                n = {k: int(x) for k, x in zip(sutun[4:], h[4:])}
                al = lambda g: [v for (a, b), v in n.items() if a == g and b != "toplam"]
                genel = next(v for (a, _), v in n.items() if a == "genel")
                kontrol(sum(al("tc")) == n[("tc", "toplam")] and sum(al("yab")) == n[("yab", "toplam")] and n[("tc", "toplam")] + n[("yab", "toplam")] == genel,
                        f"{dok['baslik']}: toplam tutmuyor (kaynakta böyle) → {h[1:]}")
                grup.setdefault(abd, []).append((h[2] or abd, h[3], n, genel))
    turler = {x[1] for v in grup.values() for x in v}
    tur = "Doktora" if any("Doktora" in t for t in turler) else "Tezsiz Yüksek Lisans" if any("Tezsiz" in t for t in turler) else "Tezli Yüksek Lisans"
    dok["baslik"] = f"{donem} {tur} Kontenjan Listesi".strip()
    P = []
    for ad, satirlar in grup.items():
        S = [f"{ad} Anabilim Dalı {donem} yarıyılı {tur.lower()} kontenjanları:"]
        for prog, ot, n, genel in satirlar:
            ay = lambda g: ", ".join(f"{b} {v}" for (a, b), v in n.items() if a == g and b != "toplam" and (v or "yatay" not in b))
            S.append(f"- {prog} {ot.replace('YL', 'Yüksek Lisans')}: " + ("bu listede kontenjan 0 (sıfır)." if genel == 0 else
                     f"toplam {genel} kontenjan. T.C. uyruklu adaylar için {n[('tc', 'toplam')]} ({ay('tc')}); yabancı uyruklu adaylar için {n[('yab', 'toplam')]} ({ay('yab')})."))
        P.append({"bolum": f"{ad} Anabilim Dalı", "metin": "\n".join(S)})
    return P, f"{donem} | {sum(len(v) for v in grup.values())} program"


# ---------------------------------------------------------------- GRE–ALES
def gre(dok, pdf):
    t = next(t for s in tablolar(pdf) for t in s if len(t[0]) == 3)
    yeni, eski = [], []
    for r in t[1:]:
        e, y, a = (tek(x) for x in r)
        if a.isdigit():
            if e.isdigit(): eski.append((e, a))
            if y.isdigit(): yeni.append((y, a))
    for ad, L in (("eski", eski), ("yeni", yeni)):
        kontrol(L == sorted(L, key=lambda x: -int(x[0])) and len({x[0] for x in L}) == len(L), f"GRE {ad} sistem sırası bozuk")
    dok["baslik"] = "GRE – ALES Puan Dönüşüm Tablosu"
    yaz = lambda ad, L: f"GRE {ad} → ALES karşılığı:\n" + "\n".join(f"- GRE {g} puan = ALES {a} puan" for g, a in L)
    return [{"bolum": f"GRE yeni sistem ({yeni[-1][0]}–{yeni[0][0]} puan)", "metin": yaz("yeni sistem puanı", yeni)},
            {"bolum": f"GRE eski sistem ({eski[-1][0]}–{eski[0][0]} puan)", "metin": yaz("eski sistem puanı", eski)}], f"{len(yeni)} yeni + {len(eski)} eski sistem satırı"


# ---------------------------------------------------------------- "Ay | gün | haftagünü | işlem" tablolu başvuru takvimleri
def basvuru_takvimi(dok, pdf):
    ust = tek(pdf[0].get_text()) + " " + dok["metin"]
    yil = re.search(r"20\d\d-20\d\d", ust).group(0)
    donem = "Bahar" if re.search(r"Bahar Yarıyılı", ust) and not re.search(r"Güz Yarıyılı", ust) else "Güz"
    t = next(t for s in tablolar(pdf) for t in s if len(t[0]) == 4 and len(t) >= 8)
    baslik = " ".join(tek(r[0]) for r in t if tek(r[0]) and not tek(r[1]))
    kim = "Doktora ve Tezli Yüksek Lisans" if "Tezli" in baslik else "Tezsiz Yüksek Lisans" if "Tezsiz" in baslik else "Lisansüstü"
    ay, S, aylar, yillar = None, [], [], set()
    for r in t:
        h = [tek(x) for x in r]
        if h[0] in AYLAR: ay = h[0]
        if h[1].isdigit() and h[2] in GUNLER:
            tt = tam_tarih(h[1], ay, h[2], yil, dok["baslik"]); S.append(f"- {tt}: {h[3]}")
            if ay not in aylar: aylar.append(ay)
            yillar |= set(re.findall(r"20\d\d", tt))
    kontrol(len(S) >= 8, f"{dok['baslik']}: takvim satırları eksik ({len(S)})")
    dok["baslik"] = f"{yil} {donem} {kim} Başvuru ve Kayıt Takvimi ({'–'.join([aylar[0], aylar[-1]])} {'/'.join(sorted(yillar))})"
    P = [{"bolum": None, "metin": f"{yil} {donem} yarıyılı {kim.lower()} başvuru ve kayıt takvimi:\n" + "\n".join(S)}]
    alt = tek(" ".join(b[4] for s in pdf for b in sorted(s.get_text("blocks", clip=None), key=lambda b: (b[1], b[0]))))
    notlar = re.findall(r"Üniversitemiz Senatosunun onaylamış olduğu .*?devam edecektir\.", alt)
    if notlar:
        P.append({"bolum": "Kontenjan dışı başvurular", "metin": f"{yil} {donem} yarıyılı kontenjan dışı başvurular:\n" + "\n".join("- " + n for n in dict.fromkeys(notlar))})
    return P, f"{len(S)} tarih, {len(set(notlar))} not"


# ---------------------------------------------------------------- sınav / ders kayıt takvimi (OCR metninden)
def donem_takvimi(dok, pdf):
    ad = "Sınav Takvimi" if "sinav" in dok["url"] else "Ders Kayıt Takvimi"
    m = dok["metin"]; P = []; toplam = 0
    bas = [(x.start(), x.group(1), x.group(2)) for x in re.finditer(r"(20\d\d-20\d\d) (Güz|Bahar) Dönemi", m)]
    evrak = re.search(r"\d\d\.\d\d\.20\d\d-\d+", m)
    for i, (b, yil, donem) in enumerate(bas):
        g = m[b:bas[i + 1][0] if i + 1 < len(bas) else len(m)]
        g = g.split("YILDIZ TEKNİK")[0]
        isaret = list(re.finditer(rf"(\d{{1,2}}) ({'|'.join(AYLAR)}) ({'|'.join(sorted(GUNLER, key=len, reverse=True))}): ", g))
        olay, ek = [], ""
        for j, x in enumerate(isaret):
            is_ = tek(g[x.end():isaret[j + 1].start() if j + 1 < len(isaret) else len(g)])
            if "Özel öğrenciler" in is_:
                is_, ek = is_.split("Özel öğrenciler", 1); is_ = is_.strip(); ek = "Özel öğrenciler" + ek
            is_ = re.sub(r"Ders Ekle Biti\w*$", "Ders Ekleme Bitiş", is_)
            olay.append((is_, tam_tarih(x.group(1), x.group(2), x.group(3), yil, ad)))
        toplam += len(olay); S, kalan = [], list(olay)
        while kalan:                       # "X Başlangıç" + "X Bitiş" → tek satırda aralık
            is_, t = kalan.pop(0)
            if is_.endswith(" Başlangıç"):
                k = is_[:-len(" Başlangıç")]; es = next((o for o in kalan if o[0] == k + " Bitiş"), None)
                if kontrol(es is not None, f"{ad} {donem}: '{k}' bitişi yok"):
                    kalan.remove(es)
                    S.append(f"- {k}: {t} günü başlar, {es[1]} günü biter."); continue
            S.append(f"- {is_}: {t}")
        kontrol(not any(s.split(":")[0].endswith("Bitiş") for s in S), f"{ad} {donem}: eşleşmeyen bitiş var")
        P.append({"madde_basligi": f"{yil} {donem} Dönemi ({donem.lower()} yarıyılı)", "bolum": None,
                  "metin": f"YTÜ lisansüstü programlar {yil} {donem} Dönemi {ad}" + (f" (evrak {evrak.group(0)})" if evrak and ad.startswith("Sınav") else "")
                           + ":\n" + "\n".join(S) + (f"\n{ek}" if ek else "")})
    kontrol(len(P) == 2, f"{ad}: iki dönem beklenirken {len(P)}")
    return P, f"{toplam} tarih"


# ---------------------------------------------------------------- mezuniyet takvimi
def mezuniyet(dok, pdf):
    t = next(t for s in tablolar(pdf) for t in s if len(t[0]) == 2)
    donem = tek(t[0][0]); S, son = [], ""
    for r in t[1:]:
        a, b = tek(r[0]), tek(r[1]) if r[1] is not None else None
        if not a or a.startswith("Yapılacak"): continue
        son = b or son
        S.append(f"{len(S) + 1}. {a}: " + re.sub(r"(20\d\d) (?=Başvurunun)", r"\1. ", son))
    alt = tek(dok["metin"]); notlar = [n for n in (re.search(r"2026-2027 \w+ Dönemi Başvuru takvimi bir sonraki.*?gerekmektedir\.", alt),
                                                 re.search(r"Öğretim üyelerinin akademik izinlerini.*?gerekmektedir\.", alt)) if n]
    kontrol(len(S) >= 8, f"mezuniyet takvimi: {len(S)} adım")
    dok["baslik"] = f"{donem} Mezuniyet Takvimi"
    return [{"bolum": None, "metin": f"{donem} lisansüstü mezuniyet takvimi, adım adım (işlem: yapılması gereken tarih):\n" + "\n".join(S)
             + ("\nNotlar:\n" + "\n".join("- " + n.group(0) for n in notlar) if notlar else "")}], f"{len(S)} adım, {len(notlar)} not"


# ---------------------------------------------------------------- mezuniyet için yayın şartları
def yayin(dok, pdf):
    duz = lambda x: tek(x).replace("danışmanıylaberaber", "danışmanıyla beraber").replace("tezdenüretilmiş", "tezden üretilmiş")
    derece, G = None, {}
    for sayfa in tablolar(pdf):
        for t in sayfa:
            for r in t:
                a, b = duz(r[0]), duz(r[1]) if len(r) > 1 else ""
                if not b:
                    if "DOKTORA" in a: derece = "Doktora / bütünleşik doktora"
                    elif "TEZLİ" in a: derece = "Tezli yüksek lisans"
                    continue
                a = re.sub(r"\s*için$", "", a)
                b = re.sub(r"\s*[➢\uf0a2]\s*\*?\s*", "\n  - ", b)
                G.setdefault(derece, []).append((a, b))
    kontrol(set(G) == {"Doktora / bütünleşik doktora", "Tezli yüksek lisans"} and all(len(v) == 5 for v in G.values()),
            f"yayın şartları: beklenmeyen yapı {[(k, len(v)) for k, v in G.items()]}")
    nt = re.search(r"\*?\s*(İlgili tüm yayınların bilimsel hakem sürecinden geçmesi gerekmektedir\.)", tek(dok["metin"]))
    P = []
    for d, L in G.items():
        guncel = [x for x in L if "Sonrasında" in x[0]]; eski = [x for x in L if "Sonrasında" not in x[0]]
        kontrol(len(guncel) == 1, f"yayın şartları {d}: güncel satır {len(guncel)}")
        son = f"\n{nt.group(1)}" if nt else ""
        for a, b in guncel:
            P.append({"bolum": f"{d}, güncel şart ({a})", "metin": f"{d} mezuniyeti için yayın şartı. {a}:\n{b}{son}"})
        P.append({"bolum": f"{d}, daha eski kayıt dönemleri", "metin": f"{d} mezuniyeti için yayın şartı, kayıt dönemine göre (2021/2022 Bahar'dan ÖNCE kayıt olanlar):\n"
                  + "\n".join(f"* {a}: {b}" for a, b in eski) + son})
    return P, f"{sum(len(v) for v in G.values())} kayıt dönemi"


# ---------------------------------------------------------------- Shining Star: başvurulabilecek lisans bölümleri
def shining_bolumler(dok, pdf):
    L, abd = [], None
    for sayfa in tablolar(pdf):
        for t in sayfa:
            for r in t:
                a, p, l = (tek(x) if x is not None else None for x in r[:3])
                if a == "Anabilim Dalı": continue
                if a: abd = a
                if p:
                    L.append([abd, p, [] if l is not None else list(L[-1][2])])
                if l: L[-1][2].append(l)
    kontrol(all(x[2] for x in L), "Shining bölüm listesi: bölümü boş program var")
    dok["baslik"] = "Shining Star Programı ile Başvurulabilecek Lisans Bölümleri (31.08.2023 Enstitü Yönetim Kurulu kararı eki)"
    bas = "Bu liste yalnızca Shining Star Programı içindir; genel başvurulardaki alan içi / alan dışı bölüm listesi değildir."
    P, S = [], []
    for a, p, l in L:
        s = f"- {p}: {', '.join(dict.fromkeys(l))}"
        if S and len(" ".join(S + [s]).split()) > 180: P.append(S); S = []
        S.append(s)
    P.append(S)
    return [{"bolum": None, "metin": bas + "\nProgram: Shining Star ile başvurabilecek lisans bölümleri\n" + "\n".join(x)} for x in P], f"{len(L)} program"


# ---------------------------------------------------------------- yönetmelik: Madde 41 (yayın şartı) ve Madde 25 (not tablosu)
def yonetmelik(dok, pdf):
    """Yalnızca iki tablonun metnini değiştirir; maddeler, fıkralar ve diğer her şey aynen kalır."""
    m, T = dok["metin"], [[[tek(c) if c is not None else None for c in r] for r in t] for s in tablolar(pdf) for t in s]
    yl, dr = [], []
    for t in T:
        if t and len(t[0]) == 2 and "Temel Alan" in (t[0][0] or ""):
            for r in t:
                hedef = dr if "sözlü sunumu yapılmış" in (r[1] or "") or "SCOPUS" in (r[1] or "") or (r[1] and "b) Ulusal/uluslararası hakemli dergilerde makale yayımlamış olmak" in r[1]) else yl if r[1] else (dr if dr else yl)
                if r[1] is None: hedef[-1][0].append(r[0])       # birleşik hücre: aynı şart bu alan için de geçerli
                else: hedef.append(([r[0]], r[1]))
    kontrol(sum(len(a) for a, _ in yl) == 4 and sum(len(a) for a, _ in dr) == 4, f"Madde 41: alan sayısı {[len(a) for a, _ in yl]} / {[len(a) for a, _ in dr]}")
    yaz = lambda bas, L: "\n".join(f"- {bas}, {'; '.join(a)} için: {s}" for a, s in L)
    a1 = m.index("MADDE 41-"); a2 = m.index("gerekmektedir.", a1) + len("gerekmektedir."); a3 = m.index("(2) Doktora/sanatta yeterlik", a2)
    a4 = m.index("a) Ulusal/uluslararası", a3); a5 = m.index("ON BİRİNCİ BÖLÜM", a4)
    yeni = (m[:a2] + "\n" + yaz("Yüksek lisans yayın şartı (en az biri yeterlidir)", yl) + "\n" + m[a3:a4].rstrip() + "\n"
            + yaz("Doktora/sanatta yeterlik yayın şartı (a ve b birlikte sağlanmalıdır)", dr) + "\n" + m[a5:])
    nt = [r for t in T if t and len(t[0]) == 5 for r in t if r[2] and r[2] != "Harf Başarı Notu"]
    kontrol([r[2] for r in nt] == ["AA", "BA", "BB", "CB", "CC", "DC", "DD", "FD", "FF", "F0", "G", "K", "M", "E", "TD", "TDZ", "TZZ"], f"Madde 25 not tablosu: {[r[2] for r in nt]}")
    S, durum = [], ["", ""]
    for r in nt:
        if r[4] != "-":
            for k in (0, 1):
                if r[k] is not None: durum[k] = r[k] or "Başarısız"    # boş hücre, sonraki sayfada "Başarısız" diye süren birleşik hücredir
            S.append(f"- {r[2]}: yüzlük {r[3]}, dörtlük {r[4]} (yüksek lisansta {durum[0].lower()}, doktorada {durum[1].lower()})")
        else: S.append(f"- {r[2]}: {r[0]} – {r[3]}")
    b1 = yeni.index("Harf", yeni.index("karşılık gelen başarı katsayıları")); b2 = yeni.index("*Akademik takvimde ilan edilen", b1)
    dok["metin"] = yeni[:b1] + "\n".join(S) + "\n" + yeni[b2:]
    dok["baslik"] = re.sub(r" — \d.*$", "", dok["baslik"])     # sondaki dosya adı ("— 2026 19 11 …") okunaklı değil
    return None, f"Madde 41: {len(yl)}+{len(dr)} satır, Madde 25: {len(S)} not"


KURALLAR = [(r"uygulama-usul-ve-esaslari\.pdf", yonetmelik), (r"kontenjan", kontenjan), (r"gre-ales", gre), (r"basvuru-ve-kayit-takvimi|(guz|bahar)-basvuru-takvimi", basvuru_takvimi),
            (r"(ders-kayit|sinav)-takvimi", donem_takvimi), (r"mezuniyet-takvimi", mezuniyet), (r"yapabilecek.programlar", shining_bolumler), (r"yay.{1,2}n.{1,4}artlar", yayin),
            (r"kayit-yaptiracak|yabanci-uyruklu-ogrenciler", lambda d, p: ps.sks(d, p, kontrol)), (r"^esdegerlikdokuman", lambda d, p: ps.osym(d, p, kontrol))]


def program_sayfalari(D, log):
    """24.12.2026: 140 program sayfası ve 3 liste sayfası (açılır pencereler) → cümleler."""
    ham = lambda d: (VERI / d["ham_yol"]).read_text(encoding="utf-8", errors="replace")
    sayfa = {d["url"]: d for d in D if d["kaynak_turu"] == "bilgi_sayfa"}; liste, abd = {}, {}
    for yol, tur in ps.LISTELER.items():
        d = next((x for u, x in sayfa.items() if u.endswith("/lisansustu-programlar/" + yol)), None)
        if kontrol(d is not None, f"liste sayfası yok: {yol}"): liste[tur] = (d, ps.anabilim_dallari(ham(d), d["url"]))
    prog = {}
    for u, d in sayfa.items():
        h = ham(d)
        if ps.program_mi(h): prog[u] = ps.program_oku(h)
    ad_url = {sayfa[u]["baslik"]: u for u in prog}
    for tur, (d, L) in liste.items():                          # listedeki yanlış bağlantı: ad ile sayfa başlığı uyuşmuyorsa ada göre düzelt
        for i, (a, t, u) in enumerate(L):
            if u in prog and ("Doktora" in t) != ("Doktora" in sayfa[u]["baslik"]) and t in ad_url:
                log.info(f"yanlış bağlantı düzeltildi: {t} → {ad_url[t]}"); L[i] = (a, t, ad_url[t])
        for a, t, u in L:
            if u: abd[u] = ps.abd_adi(a)
            kontrol(u is None or u in prog, f"program sayfası indirilmemiş: {t} {u}")
    n = 0
    for u, p in prog.items():
        d = sayfa[u]; ad = ps.tek(d["baslik"]); kontrol(u in abd, f"{ad}: hangi anabilim dalında olduğu bulunamadı")
        d["hazir_parcalar"] = ps.program_parcalari(ad, abd.get(u, ""), p, kontrol)
        d["metin"] = "\n\n".join(x["metin"] for x in d["hazir_parcalar"]); d["rag_uygun"], d["uygun_degil_nedeni"] = True, None; n += 1
    for tur, (d, L) in liste.items():
        d["hazir_parcalar"] = ps.liste_parcalari(tur, L, prog); d["metin"] = "\n\n".join(x["metin"] for x in d["hazir_parcalar"]); d["baslik"] = f"Lisansüstü Programlar: {tur} programları listesi"
        log.info(f"liste                {tur}: {len(L)} program, {sum(u is not None for _, _, u in L)} sayfa → {len(d['hazir_parcalar'])} parça"); n += 1
    for d in D:
        if d["url"].endswith(".xlsx") and "mufredat" in d["url"]: d["uygun_degil_nedeni"] = "program_sayfalarina_islendi"
    log.info(f"program sayfaları     {len(prog)} sayfa → {sum(len(sayfa[u]['hazir_parcalar']) for u in prog)} parça")
    return n


def main():
    log = log_kur("03b_tablo_duzelt")
    from urllib.parse import unquote
    D = [json.loads(s) for s in GIRDI.read_text(encoding="utf-8").splitlines() if s.strip()]
    if any(d.get("hazir_parcalar") for d in D):
        log.info("Bu dosya zaten düzeltilmiş (yeniden üretmek için önce 03_ayiklama.py)."); log.info("TABLO DÜZELTME BİTTİ"); return
    n, celiski = program_sayfalari(D, log), {}
    for d in D:
        u = unquote(d["url"]).lower()
        if d["rag_uygun"] and str(d.get("ham_yol")).lower().endswith(".pdf"):
            f = next((f for k, f in KURALLAR if re.search(k, u.rsplit("/", 1)[-1])), None)
            if f:
                eski = d["baslik"]
                try:
                    P, ozet = f(d, pymupdf.open(VERI / d["ham_yol"]))
                except Exception as e:                         # yapı değişmişse eski metin aynen kalır
                    d["baslik"] = eski; uyarilar.append(f"{eski}: dönüştürülemedi, eski hâli kaldı ({type(e).__name__}: {e})"); continue
                if P is not None: d["hazir_parcalar"] = P; d["metin"] = "\n\n".join(p["metin"] for p in P)
                d["karakter_sayisi"] = len(d["metin"]); d["kelime_sayisi"] = len(d["metin"].split()); n += 1
                log.info(f"{f.__name__.replace('<lambda>', 'sks_osym'):18s} {eski[:42]:42s} → {len(P or []):2d} parça | {ozet}")
        if "donemi-oncesinde-shining-star" in u:               # eski kural sayfası: her bölüm başına işaret
            d["metin"] = SHINING_ESKI + re.sub(r"(?m)^## ", "## " + SHINING_ESKI, d["metin"]); n += 1; log.info("eski kural işareti   " + d["baslik"][:60])
        elif "sıkça" in u and "hatalar" in u and d["rag_uygun"]:   # tez şablonundaki Latince dolgu yazısı
            k = d["kelime_sayisi"]; d["metin"] = ps.dolgu_sil(d["metin"]); d["kelime_sayisi"] = len(d["metin"].split()); d["karakter_sayisi"] = len(d["metin"]); n += 1
            log.info(f"dolgu yazısı silindi {d['baslik'][:40]}: {k} → {d['kelime_sayisi']} kelime"); kontrol(d["kelime_sayisi"] < k, "dolgu yazısı bulunamadı")
        elif re.search(r"/node/27027$", u):
            d["metin"] = SHINING_ESKI + d["metin"]; n += 1; log.info("eski kural işareti   " + d["baslik"][:60])
        for desen, eski_i, yeni_i in CELISKI:
            if d["rag_uygun"] and re.search(desen, u) and eski_i in d["metin"]:
                d["metin"] = d["metin"].replace(eski_i, yeni_i); celiski[eski_i] = celiski.get(eski_i, 0) + 1; n += 1
                log.info(f"çelişki düzeltildi   {d['baslik'][:60]}")
    for _, eski_i, _ in CELISKI:
        kontrol(celiski.get(eski_i), f"çelişki kuralı artık eşleşmiyor (site güncellenmiş olabilir): {eski_i}")
    gecici = GIRDI.with_suffix(".tmp")
    gecici.write_text("".join(json.dumps(d, ensure_ascii=False) + "\n" for d in D), encoding="utf-8"); os.replace(gecici, GIRDI)
    for x in uyarilar: log.warning("UYARI " + x)
    log.info(f"{n} belge düzeltildi, {len(uyarilar)} uyarı"); log.info("TABLO DÜZELTME BİTTİ")


if __name__ == "__main__":
    main()
