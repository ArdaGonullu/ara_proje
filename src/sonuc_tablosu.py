"""Rapordaki karşılaştırma sayılarını veri/sonuclar/ altındaki soru bazlı puanlardan yeniden hesaplar.

Kullanım (depo kökünde):  python src/sonuc_tablosu.py

Puan: doğru (D) = 1, kısmen doğru (K) = 0,5, yanlış (Y), uydurma (U) ve gereksiz ret (R) = 0.
Katı puanda, küçük bir ayrıntısı eksik olan doğru cevaplar da 0,5 sayılır.
p değeri: aynı soruda iyileşen ve kötüleşen cevap sayıları üzerinden iki yönlü işaret testi.
Karşılaştırılan sistemlerin tümünün aynı cevabı verdiği sorular puanlanmamıştır.
"""
import collections
import csv
import math
from pathlib import Path

KLASOR = Path(__file__).resolve().parent.parent / "veri" / "sonuclar"
KARSILASTIRMALAR = [
    ("ince_ayar_gelistirme", "yalnizca_rag", "rag_ince_ayar", "İnce ayar, geliştirme kümesi"),
    ("ince_ayar_kilitli", "yalnizca_rag", "rag_ince_ayar", "İnce ayar, kilitli küme"),
    ("ince_ayar_gercek_sorular", "yalnizca_rag", "rag_ince_ayar", "İnce ayar, gerçek öğrenci soruları"),
    ("belge_yenileme", "eski_havuz", "yenilenen_havuz", "Belge havuzunun yenilenmesi"),
]


def puan(satir, kati):
    if satir["kod"] == "D":
        return 0.5 if kati and satir["kucuk_eksik"] == "1" else 1.0
    return 0.5 if satir["kod"] == "K" else 0.0


def isaret_testi(iyi, kotu):
    n = iyi + kotu
    return min(1.0, 2 * sum(math.comb(n, j) for j in range(min(iyi, kotu) + 1)) / 2 ** n) if n else 1.0


for dosya, once, sonra, baslik in KARSILASTIRMALAR:
    sorular = collections.defaultdict(dict)
    with open(KLASOR / f"{dosya}.csv", encoding="utf-8") as f:
        for satir in csv.DictReader(f):
            sorular[satir["soru_id"]][satir["sistem"]] = satir
    print(f"\n{baslik} ({len(sorular)} soru)")
    for ad, kati in (("normal", False), ("katı  ", True)):
        a = [puan(s[once], kati) for s in sorular.values()]
        b = [puan(s[sonra], kati) for s in sorular.values()]
        iyi, kotu = sum(y > x for x, y in zip(a, b)), sum(y < x for x, y in zip(a, b))
        print(f"  {ad}  %{100 * sum(a) / len(a):.1f} → %{100 * sum(b) / len(b):.1f}   "
              f"iyileşen {iyi}, kötüleşen {kotu}, p = {isaret_testi(iyi, kotu):.3f}")
    for ad in (once, sonra):
        h = collections.Counter(s[ad]["hata_turu"] for s in sorular.values() if s[ad]["hata_turu"])
        print(f"  {ad}: " + ", ".join(f"{k} {n}" for k, n in h.most_common()))
