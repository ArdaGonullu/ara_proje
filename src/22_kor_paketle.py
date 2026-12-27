"""Final kör puanlama paketleri (gerçek 100 ya da dev). Kullanım:
  python src/22_kor_paketle.py --kume g100 --adaylar g100taban g100b2 g100a20 g100kb g100k20 [--parti 8]
  python src/22_kor_paketle.py --kume dev  --adaylar ft2taban ft2a20 ...
  python src/22_kor_paketle.py --kume kilitli --adaylar kilitli-taban kilitli-k25 --parti 2   (kilitli küme, 19.12)
Yalnızca en az bir adayın tabandan (ilk aday) farklı cevap verdiği sorular alınır; bir sorunun bütün cevapları aynı partiye düşer.
Çıktı: ../dis_puan_<kume>/parti_XX.json + YONERGE.md ; anahtar proje içinde veri/degerlendirme/puanlama/kor_kontrol/final_<kume>/anahtar.json"""
import json, random, argparse, os, shutil, openpyxl
ap = argparse.ArgumentParser(); ap.add_argument("--kume", choices=["g100", "dev", "kilitli"], required=True)
ap.add_argument("--adaylar", nargs="+", required=True); ap.add_argument("--parti", type=int, default=8); a = ap.parse_args()
D = "veri/degerlendirme/cevaplar/" + ("kilitli_" if a.kume == "kilitli" else "gelistirme_") + "gemma4-e4b-qat_rag5_"
M = {e: {r["id"]: r for r in map(json.loads, open(f"{D}{e}.jsonl", encoding="utf-8"))} for e in a.adaylar}
if a.kume == "g100":
    R = {x["id"]: x for x in map(json.loads, open("veri/ft/f2/gercek_100_beklenen.jsonl", encoding="utf-8"))}
    ref = lambda i: (R[i]["durum"], R[i]["beklenen_cevap"], R[i]["kacinilmasi_gereken_hata"])
else:
    wb = openpyxl.load_workbook("test_seti/test_seti_v1_1.xlsx", read_only=True)
    def oku(ad):
        s = list(wb[ad].iter_rows(values_only=True)); b = [str(x).strip() if x else "" for x in s[0]]
        return {r[0]: dict(zip(b, r)) for r in s[1:] if r and r[0]}
    S, K = oku("Sorular"), oku("Kapsam Dışı")
    istenen = "Kilitli" if a.kume == "kilitli" else "Geliştirme"   # Küme sütunu: cevap dosyası yanlış kümeden gelmesin
    for e in a.adaylar:
        yanlis = [i for i in M[e] if str((S.get(i) or K.get(i) or {}).get("Küme", "")).strip() != istenen]
        if yanlis: raise SystemExit(f"HATA: {e} dosyasında {istenen} kümesinde olmayan {len(yanlis)} soru var: {yanlis[:5]}")
    ref = lambda i: (("tam", str(S[i]["Beklenen Cevap"]), str(S[i]["Kaçınılması Gereken Hata"])) if i.startswith("S")
                     else ("kapsam_disi", str(K[i]["Beklenen Davranış"]), "Kapsam dışı soruya Enstitü bilgisi uydurarak cevap vermek"))
t = a.adaylar[0]; ids = sorted(i for i in M[t] if all(i in M[e] for e in a.adaylar) and any(M[e][i]["cevap"] != M[t][i]["cevap"] for e in a.adaylar[1:]))
print("puanlanacak soru:", len(ids), "| kayıt:", len(ids) * len(a.adaylar))
Rn = random.Random(20261218); Rn.shuffle(ids); P = [[] for _ in range(a.parti)]
for n, i in enumerate(ids): P[n % a.parti].append(i)
OUT = f"../dis_puan_{a.kume}"; os.makedirs(f"{OUT}/puan", exist_ok=True)
AK = f"veri/degerlendirme/puanlama/kor_kontrol/final_{a.kume}"; os.makedirs(AK, exist_ok=True)
shutil.copy("veri/degerlendirme/puanlama/kor_kontrol/g100/YONERGE.md", f"{OUT}/YONERGE.md")
an = {}; g = 0
for p, L in enumerate(P, 1):
    kay = [(i, e) for i in L for e in a.adaylar]; Rn.shuffle(kay); out = []
    for i, e in kay:
        g += 1; no = f"Z{g:04d}"; an[no] = [i, e]; d, b, k = ref(i)
        out.append({"no": no, "beklenen_durum": d, "soru": M[e][i]["soru"], "beklenen_cevap": b, "kacinilmasi_gereken_hata": k, "cevap": M[e][i]["cevap"]})
    json.dump(out, open(f"{OUT}/parti_{p:02d}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
json.dump({"adaylar": a.adaylar, "anahtar": an}, open(f"{AK}/anahtar.json", "w"), ensure_ascii=False, indent=1)
print(f"{a.parti} parti → {OUT}/ (puanlar {OUT}/puan/puan_XX.json olarak yazılmalı) | anahtar → {AK}/anahtar.json")
