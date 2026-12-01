"""
kume_ayir.py — Test setini Geliştirme / Kilitli kümelerine ayırır (23.11.2026'da bir kez çalıştırıldı).

  python src/kume_ayir.py GIRDI.xlsx CIKTI.xlsx

Kurallar:
  * Not sütununda "aynı küme", "benzer" veya "neredeyse aynı" ifadesiyle birbirine bağlanan sorular
    bir grup sayılır ve grup bölünmez (yoksa kilitli küme, geliştirmeden sızan bilgiyle kolay görünür).
  * Hocanın sorularını (Küme = Kilitli) içeren gruplar tamamen kilitlidir.
  * Kalan kilitli sorular, kategori ve zorluk dağılımı tüm sete en yakın olacak şekilde seçilir (~%30).
  * Rastgelelik sabit tohumla yapılır; aynı girdiyle aynı sonuç çıkar.
"""
import random
import re
import sys
from collections import Counter, defaultdict

import openpyxl

GUCLU = re.compile(r"aynı küme|benzer|neredeyse aynı", re.I)
def bilesenler(yol):
    wb = openpyxl.load_workbook(yol)
    ws = wb["Sorular"]
    H = [c.value for c in ws[1]]
    S = {}
    for r in range(2, ws.max_row + 1):
        sid = ws.cell(r, 1).value
        if sid: S[sid] = {h: ws.cell(r, i + 1).value for i, h in enumerate(H)} | {"_r": r}
    par = {s: s for s in S}
    def bul(x):
        while par[x] != x: par[x] = par[par[x]]; x = par[x]
        return x
    baglar = []
    for sid, d in S.items():
        for parca in re.split(r"\s\|\s|(?<=[.;])\s+(?=[A-ZÇĞİÖŞÜvS'])", d["Not"] or ""):
            if GUCLU.search(parca):
                for ref in re.findall(r"S\d{3}", parca):
                    if ref in S and ref != sid:
                        par[bul(ref)] = bul(sid); baglar.append((sid, ref))
    g = defaultdict(list)
    for s in S: g[bul(s)].append(s)
    return wb, ws, S, list(g.values())

GIRDI, CIKTI = sys.argv[1], sys.argv[2]
HEDEF_ORAN, TOHUM = 0.30, 2026
wb, ws, S, G = bilesenler(GIRDI)
n = len(S); hedef = round(n * HEDEF_ORAN)
kat_hedef = {k: v * HEDEF_ORAN for k, v in Counter(d["Kategori"] for d in S.values()).items()}
zor_hedef = {k: v * HEDEF_ORAN for k, v in Counter(d["Zorluk"] for d in S.values()).items()}
kilitli = set()
for g in G:
    if any(S[s]["Küme"] == "Kilitli" for s in g): kilitli |= set(g)
print("hoca grupları nedeniyle kilitli:", len(kilitli), "hedef:", hedef)
def sapma(kume):
    k = Counter(S[s]["Kategori"] for s in kume); z = Counter(S[s]["Zorluk"] for s in kume)
    return sum((k[c] - t) ** 2 for c, t in kat_hedef.items()) + 2 * sum((z[c] - t) ** 2 for c, t in zor_hedef.items())
kalan = [g for g in G if not set(g) & kilitli]
random.Random(TOHUM).shuffle(kalan)
while len(kilitli) < hedef:
    aday = [g for g in kalan if len(kilitli) + len(g) <= hedef + 1]
    if not aday: break
    en_iyi = min(aday, key=lambda g: sapma(kilitli | set(g)))   # eşitlikte karışık sıradaki ilk
    if sapma(kilitli | set(en_iyi)) > sapma(kilitli) and len(kilitli) >= hedef - 2: break
    kilitli |= set(en_iyi); kalan.remove(en_iyi)
for sid, d in S.items():
    yeni = "Kilitli" if sid in kilitli else "Geliştirme"
    if d["Küme"] == "Kilitli": assert yeni == "Kilitli"
    ws.cell(d["_r"], 16).value = yeni
# Kapsam dışı: hoca soruları kilitli, kalanlardan ~%30 rastgele (tohumlu)
wk = wb["Kapsam Dışı"]
kd = [r for r in range(2, wk.max_row + 1) if wk.cell(r, 1).value]
kd_hedef = round(len(kd) * HEDEF_ORAN)
kd_kilit = {r for r in kd if wk.cell(r, 6).value == "Kilitli"}
diger = [r for r in kd if r not in kd_kilit]
random.Random(TOHUM).shuffle(diger)
kd_kilit |= set(diger[:max(0, kd_hedef - len(kd_kilit))])
for r in kd: wk.cell(r, 6).value = "Kilitli" if r in kd_kilit else "Geliştirme"
wb.save(CIKTI)
# rapor
K = [d for s, d in S.items() if s in kilitli]; D = [d for s, d in S.items() if s not in kilitli]
print(f"Kilitli {len(K)} / Geliştirme {len(D)} | kapsam dışı kilitli {len(kd_kilit)}/{len(kd)}:",
      sorted(wk.cell(r, 1).value for r in kd_kilit))
for alan in ("Zorluk", "Sorunun Kaynağı", "Kategori"):
    ck, cd = Counter(d[alan] for d in K), Counter(d[alan] for d in D)
    print(alan, {k: f"{cd[k]}/{ck[k]}" for k in sorted(set(ck) | set(cd), key=lambda x: -(ck[x] + cd[x]))})
print("kilitli:", " ".join(sorted(kilitli)))
