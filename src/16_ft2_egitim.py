"""F2: hazir cevaplar + uretimdeki baglam -> egitim dosyasi (prompt / completion).
Girdi : veri/ft/f2/asama1_toplu/hazir_1000_son.jsonl, veri/ft/f2/f2_baglam.jsonl, veri/ft/pilot_baglam.jsonl
Cikti : veri/ft/f2/f2_egitim.jsonl  (ft_id, prompt, completion, tur, durum, yazar, bolum)
Bicim pilot_egitim.jsonl ile ayni; notebook prompt kaybini -100 yapar, yalnizca completion ogrenilir."""
import json, random, collections, sys, argparse, os

ap = argparse.ArgumentParser()
ap.add_argument("--hazir", nargs="+", default=["veri/ft/f2/asama1_toplu/hazir_1000_son.jsonl"])
ap.add_argument("--cikti", default="veri/ft/f2/f2_egitim.jsonl")
ap.add_argument("--v1", default="", help="önceki eğitim dosyası: bu dosyadaki örneklerin eğitim/doğrulama bölmesi aynen korunur")
A = ap.parse_args(); CIKTI = A.cikti
DOG_SAYI, TOHUM, ESIK = 50, 3407, 0.80
THINK = "<|turn>system\n<|think|>\n"

def oku(f): return [json.loads(x) for x in open(f, encoding="utf-8")]
def dur(m): sys.exit(f"!!! HATA: {m}")

baglam = {b["ft_id"]: b for b in oku("veri/ft/f2/f2_baglam.jsonl")}
baglam.update({b["ft_id"]: b for b in oku("veri/ft/pilot_baglam.jsonl")})
H = [h for f in A.hazir for h in oku(f)]
V1 = {v["ft_id"]: v["bolum"] for v in oku(A.v1)} if A.v1 and os.path.exists(A.v1) else {}
if len({h["ft_id"] for h in H}) != len(H): dur("tekrarlanan ft_id")

V = []
for h in H:
    b = baglam.get(h["ft_id"]) or dur(f"{h['ft_id']} baglami yok")
    p = b["prompt"]
    if not p.startswith(THINK): dur(f"{h['ft_id']} prompt think isaretiyle baslamiyor")
    p = "<|turn>system\n" + p[len(THINK):]
    beklenen = "<|turn>system\n" + b["sistem"] + "<turn|>\n<|turn>user\n" + b["kullanici"] + "<turn|>\n<|turn>model\n"
    if p != beklenen: dur(f"{h['ft_id']} prompt yapisi beklenenden farkli")
    if "<|think|>" in p: dur(f"{h['ft_id']} think isareti kaldi")
    c = h["cevap"].strip()
    if not c or "<turn|>" in c or "<|turn>" in c: dur(f"{h['ft_id']} cevap bos ya da ozel isaret iceriyor")
    kos = (b.get("yasak_en_yakin") or {}).get("kosinus", 0)
    if kos >= ESIK: dur(f"{h['ft_id']} sizinti kosinusu {kos}")
    V.append({"ft_id": h["ft_id"], "prompt": p, "completion": c + "<turn|>",
              "tur": b.get("ftur") or b.get("tur"), "durum": h["durum"],
              "yazar": "pilot" if h["ft_id"].startswith("P") else h.get("cevap_kaynagi", "?"), "bolum": "egitim"})

# dogrulama: durum oranlarini koruyan 50 ornek
R = random.Random(TOHUM); grup = collections.defaultdict(list)
for v in V:
    if v["ft_id"] in V1: v["bolum"] = V1[v["ft_id"]]
    else: grup[v["durum"]].append(v)
YENI = sum(len(L) for L in grup.values())
for d, L in grup.items():
    R.shuffle(L)
    for v in L[:round((DOG_SAYI if not V1 else 0.05 * YENI) * len(L) / max(YENI, 1))]: v["bolum"] = "dogrulama"
R.shuffle(V)
with open(CIKTI, "w", encoding="utf-8") as f:
    for v in V: f.write(json.dumps(v, ensure_ascii=False) + "\n")

say = collections.Counter(v["bolum"] for v in V)
print(f"toplam {len(V)} | egitim {say['egitim']} | dogrulama {say['dogrulama']}")
for bol in ("egitim", "dogrulama"):
    print(f"  {bol:9s} durum:", dict(collections.Counter(v['durum'] for v in V if v['bolum'] == bol)))
uz = sorted(len(v["prompt"]) + len(v["completion"]) for v in V)
print(f"karakter: ort {sum(uz)//len(uz)}, en uzun {uz[-1]} (~{uz[-1]//3} token tahmini; notebook sinir 8192)")
cw = sorted(len(v["completion"].split()) for v in V)
print(f"cevap kelime: ort {sum(cw)/len(cw):.0f}, en uzun {cw[-1]}")
print("tur:", dict(collections.Counter(v["tur"] for v in V)), "| yazar:", dict(collections.Counter(v["yazar"] for v in V)))
print("cikti:", CIKTI)
print("F2 EGITIM DOSYASI BITTI")
