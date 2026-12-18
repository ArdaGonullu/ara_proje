"""Final kör puanlama analizi. Kullanım: python src/23_kor_analiz.py --kume g100"""
import json, glob, collections, math, argparse
ap = argparse.ArgumentParser(); ap.add_argument("--kume", required=True); a = ap.parse_args()
A = json.load(open(f"veri/degerlendirme/puanlama/kor_kontrol/final_{a.kume}/anahtar.json")); ad = A["adaylar"]; pu = {}
for f in glob.glob(f"../dis_puan_{a.kume}/puan/puan_*.json"): pu.update(json.load(open(f, encoding="utf-8")))
eksik = [g for g in A["anahtar"] if g not in pu]
if eksik: print(f"UYARI: {len(eksik)} kayıt puansız (ör. {eksik[:5]}) — bu sorular analiz dışı")
G = collections.defaultdict(dict)
for g, (i, e) in A["anahtar"].items():
    if g in pu: G[i][e] = pu[g]
ids = sorted(i for i in G if len(G[i]) == len(ad))
s = lambda v, k: (0.5 if (k and v.get("kucuk_eksik")) else 1) if v["kod"] == "D" else (0.5 if v["kod"] == "K" else 0)
print(f"soru {len(ids)}")
if not ids: raise SystemExit("puan dosyası yok — önce puanlama yapılmalı")
for e in ad:
    c = collections.Counter(G[i][e]["kod"] for i in ids)
    print(f"{e:10s} normal {100*sum(s(G[i][e],0) for i in ids)/len(ids):5.1f} | katı {100*sum(s(G[i][e],1) for i in ids)/len(ids):5.1f} | " + " ".join(f"{k}{c[k]}" for k in "DKYUR"))
t = ad[0]
for e in ad[1:]:
    for k, kn in ((0, "normal"), (1, "katı")):
        iyi = sum(s(G[i][e], k) > s(G[i][t], k) for i in ids); kot = sum(s(G[i][e], k) < s(G[i][t], k) for i in ids)
        n = iyi + kot; m = min(iyi, kot); p = min(1, 2 * sum(math.comb(n, j) for j in range(m + 1)) / 2**n) if n else 1
        print(f"{e} vs {t} ({kn}): iyi {iyi} | kötü {kot} | p={p:.3f}")
for e in ad: print(e, "hata:", collections.Counter(G[i][e].get("hata_turu") for i in ids if G[i][e]["kod"] != "D").most_common(5))
print("KÖR ANALİZ BİTTİ")
