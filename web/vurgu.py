"""
web/vurgu.py — atıf önizleme kartı için "cevaptaki cümle, kaynak parçanın hangi cümlesine dayanıyor?" (v1).

Yöntem (bilerek basit, açıklanabilir): cevaptaki her [n] atıfı için atıfın bağlı olduğu cümle ("iddia") alınır;
YALNIZCA atıf yapılan parça n'nin cümleleri içinde, projenin arama tarafındaki kelime ayıklayıcıyla
(rag_ortak.tokenler: Türkçe küçük harf, durak sözcükler atılır, kelimeler ilk 5 harfe indirilir) kelime
örtüşmesine bakılır. Sayılar (süre, puan, yarıyıl) iki kat ağırlık taşır. Atıfın kapsadığı her cevap cümlesi
(bir önceki atıftan bu atıfa kadar) için parçadaki en iyi cümle bulunur; güçlü olanlar işaretlenir (en fazla 3). Örtüşme zayıfsa hiçbir şey işaretlenmez ve kart bunu söyler:
"kaynakta birebir karşılığı işaretlenemedi" (uydurma demek değildir; v1 yalnızca kelimeye bakar).

Çıktı, cevaptaki atıfların GÖRÜNME SIRASIYLA bir listedir ([1, 4] grubu iki öğe sayılır); arayüz aynı sırayla
numaralandırır (uygulama.js mdHtml). Her öğe: {n, araliklar: [[bas, son], ...] (parça metninde karakter
aralıkları), skor, guclu}.
"""
import re
import sys
from pathlib import Path

ATIF = re.compile(r"\[(\d{1,2}(?:\s*,\s*\d{1,2})*)\]")

try:   # tek doğruluk kaynağı: aramanın kullandığı ayıklayıcı
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
    from rag_ortak import tokenler            # noqa: E402
except Exception:                              # noqa: BLE001 — src yoksa (ör. yalnızca kapı kopyalandıysa) aynı kural
    _DURAK = set("ve ile bir bu şu o da de mi mı mu mü ne için gibi daha en çok ama veya ya ki ise olan olarak "
                 "her hangi nasıl neden kadar sonra önce var yok mı mıdır midir değil ben sen biz siz "
                 "miyim mıyım muyum müyüm misin mısın musun müsün miyiz mıyız nedir demek acaba".split())

    def tokenler(metin, kok=5):
        t = str(metin).replace("İ", "i").replace("I", "ı").lower()
        return [w[:kok] if kok and len(w) > kok else w
                for w in re.findall(r"[0-9a-zçğıöşüâîû]+", t) if w not in _DURAK]

GUCLU_SKOR = 0.40        # cevap cümlesinin (ağırlıklı) kelimelerinin en az %40'ı parça cümlesinde geçmeli
EN_AZ_ORTAK = 2          # ve en az iki ortak kelime


def _agirlik(t):
    return 2.0 if t.isdigit() else 1.0


def cumle_araliklari(metin):
    """Parça metnini cümlelere böler: satır sonları ve cümle sonu + büyük harf / rakam / parantez."""
    araliklar = []
    for m in re.finditer(r"[^\n]+", metin):
        bas, satir = m.start(), m.group(0)
        onceki = 0
        for k in re.finditer(r"(?<=[.!?…;])\s+(?=[A-ZÇĞİÖŞÜ0-9(❖•])", satir):
            araliklar.append((bas + onceki, bas + k.start()))
            onceki = k.end()
        araliklar.append((bas + onceki, bas + len(satir)))
    # baştaki/sondaki boşlukları kırp, boşları at
    sonuc = []
    for b, s in araliklar:
        while b < s and metin[b].isspace():
            b += 1
        while s > b and metin[s - 1].isspace():
            s -= 1
        if s - b >= 3:
            sonuc.append((b, s))
    return sonuc


def iddia_cumleleri(cevap, konum, onceki_atif_sonu=0):
    """Konumdaki atıf grubunun dayanak gösterdiği cümleler: aynı satırda/paragrafta, bir önceki atıftan
    (yoksa satır başından) bu atıfa kadar olan cümleler. Atıfsız ara cümleler de böylece aynı kaynağa bağlanır."""
    bas = max(cevap.rfind("\n", 0, konum) + 1, onceki_atif_sonu)
    parca = cevap[bas:konum]
    parca = ATIF.sub(" ", parca).replace("**", " ")
    parca = re.sub(r"^\s*(?:[*\-•]|\d{1,2}[.)])\s+", "", parca)
    cumleler = [c.strip(" .;:,") for c in re.split(r"(?<=[.!?…])\s+", parca)]
    return [c for c in cumleler if len(tokenler(c)) >= 2]


def eslestir(cumle, parca_metni):
    """Tek bir cevap cümlesi için parçadaki en iyi cümle: (skor, ortak kelime sayısı, baş, son) ya da None."""
    q = set(tokenler(cumle))
    if not q or not parca_metni:
        return None
    toplam = sum(_agirlik(t) for t in q)
    en_iyi = None
    for b, s in cumle_araliklari(parca_metni):
        ortak = q & set(tokenler(parca_metni[b:s]))
        aday = (sum(_agirlik(t) for t in ortak) / toplam, len(ortak), b, s)
        if en_iyi is None or aday[0] > en_iyi[0]:
            en_iyi = aday
    return en_iyi


EN_FAZLA_ISARET = 3


def atif_eslesmesi(cumleler, parca_metni):
    """Atıfın cümlelerinin her biri için parçadaki karşılığı; güçlü olanların aralıkları birleştirilir
    (en fazla EN_FAZLA_ISARET; atıfa en yakın cümleler öncelikli)."""
    sonuclar = [eslestir(c, parca_metni) for c in cumleler]
    guclu = [x for x in sonuclar if x and x[0] >= GUCLU_SKOR and x[1] >= EN_AZ_ORTAK]
    araliklar = []
    for x in reversed(guclu):
        if [x[2], x[3]] not in araliklar and len(araliklar) < EN_FAZLA_ISARET:
            araliklar.append([x[2], x[3]])
    skor = max((x[0] for x in sonuclar if x), default=0.0)
    return {"araliklar": sorted(araliklar), "skor": round(skor, 3), "guclu": bool(araliklar)}


def vurgular(cevap, kaynaklar):
    """Cevaptaki her atıf (görünme sırasıyla) için eşleşme; kaynakta olmayan numara için None."""
    metinler = {k.get("n"): k.get("metin") or "" for k in (kaynaklar or [])}
    liste, onceki = [], 0
    for m in ATIF.finditer(cevap or ""):
        cumleler = iddia_cumleleri(cevap, m.start(), onceki)
        onceki = m.end()
        for n in (int(x) for x in re.split(r"\s*,\s*", m.group(1))):
            if n not in metinler:
                liste.append(None)
                continue
            liste.append({"n": n, **atif_eslesmesi(cumleler, metinler[n])})
    return liste
