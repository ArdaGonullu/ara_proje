"""
alan_notu.py — "X mezunuyum, bu programa alan içi mi sayılırım?" sorularında kararı listeden KOD verir (24.12.2026).

Neden: Küçük dil modeli uzun bölüm listelerini karıştırabiliyor ("Matematik Mühendisliği" alan içi listesindeyken, alan dışı
listesindeki "Matematik" yüzünden "alan dışısınız" dedi). Burada sorudaki mezuniyet bölümü bulunur, bağlamdaki her
"Başvuru Koşulları" parçasının alan içi / alan dışı listesinde aranır ve sonuç o parçanın başına tek satır not olarak yazılır.
Bilgi eklemez; yalnızca parçadaki listeyi okur. Bölüm ya da mezuniyet ifadesi bulunamazsa hiçbir şey yapmaz.
config: rag.alan_notu (true | false)
"""
import re

SATIR = {k: re.compile(rf"(?m)^- {k} sayılan[^:\n]*: (.+)$") for k in ("Alan içi", "Alan dışı")}
AYIR = re.compile(r", (?![^()]*\))")
DERECE = r"(?:\s+(?:bölümü|bölümünden|bölümünü|bölüm|lisans|lisansı|lisansından|programı|programından|mezunu|tezli|tezsiz|yüksek|yl|yükseklisans|fakültesi))*"
MEZUN = r"\s*(?:mezun(?!iyet)\w*|okudum|okuyorum|bitirdim|bitirmiş\w*|bitiriyorum|diplomam|diploması|çıkışlı\w*|son sınıf\w*)"
EK = r"(?:'?(?:n?[dt][ea]n|y?[ıiuü]|n[ıiuü]|s[ıi]))?"


def norm(x):
    t = str(x).replace("İ", "i").replace("I", "ı").lower()
    t = re.sub(r"\(.*?\)", " ", t)
    t = re.sub(r"\bmühendisiyim\b", "mühendisliği mezunuyum", t)
    t = re.sub(r"\bbiyomühendis\w*", "biyomühendislik", t)
    t = re.sub(r"\bmüh(?:\.|[a-zçğıöşü]*)", "mühendisliği ", t)
    t = re.sub(r"\böğretmenli\w*", "öğretmenliği", t)
    t = re.sub(r"[-/–]| ve ", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def listeler(metin):
    """Parça metni → (alan içi adları, alan dışı adları) ya da None"""
    m = {k: d.search(metin) for k, d in SATIR.items()}
    return tuple(AYIR.split(m[k].group(1)) for k in SATIR) if all(m.values()) else None


def kisa(baslik):
    """"Geomatik Tezli Yüksek Lisans Programı" → "Geomatik"""
    return re.sub(r"\s*(Tezli|Tezsiz) Yüksek Lisans.*|\s*Doktora Programı.*", "", baslik)


def sozluk(indeks):
    if not hasattr(indeks, "_alan_sozlugu"):
        d = {}
        for p in indeks.parcalar:
            l = listeler(p["metin"]) if p.get("bolum") and "Başvuru Koşulları (ALES" in p["bolum"] else None
            for x in (l[0] + l[1] if l else []):
                if not re.match(r"(Tüm|Diğer|Alan İçinde)\b", x): d.setdefault(norm(x), x)
        for n, x in list(d.items()):                      # "makine mezunuyum" → Makine Mühendisliği ("kimya", "matematik" ayrı bölüm olduğu için onlara dokunulmaz)
            if n.endswith(" mühendisliği") and n[:-13] not in d and n[:-13] != "sistem": d[n[:-13]] = x
        for p in indeks.parcalar:                         # program adları yalnızca YER TUTAR (değer None): "yapı işletmesi mezunuyum" → "İşletme" sanılmasın
            if p.get("bolum") and "Başvuru Koşulları (ALES" in p["bolum"]: d.setdefault(norm(kisa(p["baslik"])), None)
        indeks._alan_sozlugu = dict(sorted(d.items(), key=lambda a: -len(a[0])))        # uzun ad önce: "matematik mühendisliği" > "matematik"
    return indeks._alan_sozlugu


def mezuniyet(soru, soz, programlar=()):
    """Sorudaki mezuniyet bölümü (sözlükteki yazımıyla) ya da None. programlar: bağlamdaki programların adları."""
    t, dolu, bulunan = norm(soru), [], []
    for n, ad in soz.items():
        for m in re.finditer(rf"(?<![a-zçğıöşü]){re.escape(n)}{EK}(?![a-zçğıöşü])", t):
            if not any(a < m.end() and m.start() < b for a, b in dolu): dolu.append(m.span()); bulunan.append((m.start(), m.end(), n, ad))
    bulunan = sorted(x for x in bulunan if x[3])
    for a, b, n, ad in bulunan:
        if re.match(rf"{DERECE}{MEZUN}", t[b:]) and not re.match(r"\s*değil", t[b:]): return ad
        if re.search(r"(?:lisansım|bölümüm|lisans mezuniyetim|mezuniyetim|lisans diplomam)\s*$", t[:a]) and not re.match(r"\s*değil", t[b:]): return ad
    if re.search(r"alan (?:iç|dış)", t):              # "elektrik mühendisliği, X yüksek lisansında alan içi mi": program adı dışındaki tek bölüm
        pr = {norm(x) for x in programlar}; kalan = {n: ad for _, _, n, ad in bulunan if n not in pr and norm(ad) not in pr}
        if len(kalan) == 1 and len(bulunan) > 1: return next(iter(kalan.values()))
    return None


def karar(bolum, ici, disi):
    """→ ("ALAN İÇİ" | "ALAN DIŞI", açıklama) ya da None"""
    n = norm(bolum); I, D = {norm(x) for x in ici}, {norm(x) for x in disi}
    if n in I: return "ALAN İÇİ", "adı alan içi listesinde yazıyor"
    if n in D: return "ALAN DIŞI", "adı alan dışı listesinde yazıyor"
    if re.search(r"mühendisli(k|ği)$", n):
        if any(x.startswith("Tüm Mühendislik") for x in ici): return "ALAN İÇİ", "alan içi listesinde 'Tüm Mühendislik Programları' yazıyor"
        g = next((x for x in disi if re.match(r"(Diğer Mühendislik|Alan İçinde Bulunmayan Tüm Mühendislik)", x)), None)
        if g: return "ALAN DIŞI", f"alan içi listesinde adı yok, alan dışı listesinde '{g}' yazıyor"
    g = next((x for x in disi if re.match(r"Diğer tüm", x, re.I)), None)
    return ("ALAN DIŞI", f"alan içi listesinde adı yok, alan dışı listesinde '{g}' yazıyor") if g else ("LİSTEDE YOK", "ne alan içi ne alan dışı listesinde adı geçiyor; Enstitüye sorulmalı")


def alan_notlari(soru, sonuclar, indeks):
    """{chunk_id: not} — yalnızca mezuniyet bölümü anlaşılan sorularda ve başvuru koşulu parçalarında."""
    L = [(p, l) for _, p in sonuclar if p.get("bolum") and "Başvuru Koşulları (ALES" in p["bolum"] for l in [listeler(p["metin"])] if l]
    if not L: return {}
    b = mezuniyet(soru, sozluk(indeks), [kisa(p["baslik"]) for p, _ in L])
    if not b: return {}
    s = {}
    for p, (ici, disi) in L:
        k, neden = karar(b, ici, disi)
        s[p["chunk_id"]] = f"SORUYLA İLGİLİ SONUÇ: {b} mezunları, {p['baslik']} için {k}" + (" adaydır" if k != "LİSTEDE YOK" else "") + f" ({neden})."
    return s
