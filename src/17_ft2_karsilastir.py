"""F2 — 07_cevap çıktılarını (geliştirme kümesi, rag5) otomatik ölçütlerle karşılaştırır. Puanlama YAPMAZ.
Kullanım: python src/17_ft2_karsilastir.py ft2taban ft2b2 [ft2a2]   (ilk etiket taban kabul edilir; dosyası olmayan atlanır)"""
import glob, json, re, sys, difflib, statistics as st

RET = re.compile(r"kaynaklarında bilgi bulunamadı|bilgi bulunamadı", re.I)
def yukle(et):
    L = sorted(glob.glob(f"veri/degerlendirme/cevaplar/gelistirme_*_rag5_{et}.jsonl"))
    if not L: return None, None
    return L[-1], {r["id"]: r for r in map(json.loads, open(L[-1], encoding="utf-8"))}
K = {}
for et in sys.argv[1:]:
    f, R = yukle(et)
    if R: K[et] = R; print(f"{et}: {f} ({len(R)} cevap)")
    else: print(f"{et}: dosya yok, atlandı")
if len(K) < 1: sys.exit("hiç dosya yok")
ad = list(K); taban = K[ad[0]]
ort = sorted(set.intersection(*[set(R) for R in K.values()]))
print(f"ortak soru: {len(ort)}\n")
print(f"{'aday':9s} {'ret%':>5s} {'eşikret':>7s} {'[n]%':>5s} {'kelime':>6s} {'süre sn':>7s} {'çıktı tok':>9s} {'tabandan farklı':>15s} {'benzerlik':>9s} {'bozuk':>5s}")
for et in ad:
    R = K[et]; c = [R[i]["cevap"] or "" for i in ort]
    ret = sum(bool(RET.search(x)) for x in c); esk = sum(bool(R[i].get("esik_ile_reddedildi")) for i in ort)
    atif = sum(bool(re.search(r"\[\d", x)) for x in c); kel = st.mean(len(x.split()) for x in c)
    sure = st.mean(R[i].get("sure") or 0 for i in ort); tok = st.mean(R[i].get("cikti_token") or 0 for i in ort)
    fark = sum(R[i]["cevap"] != taban[i]["cevap"] for i in ort)
    benz = st.mean(difflib.SequenceMatcher(None, R[i]["cevap"], taban[i]["cevap"]).ratio() for i in ort)
    bozuk = sum(len(x.strip()) < 10 or "<|" in x or "<turn" in x for x in c)
    print(f"{et:9s} {100*ret/len(ort):5.1f} {esk:7d} {100*atif/len(ort):5.1f} {kel:6.0f} {sure:7.2f} {tok:9.0f} {fark:9d}/{len(ort):<5d} {benz:9.2f} {bozuk:5d}")
for et in ad[1:]:
    R = K[et]
    yeni_ret = [i for i in ort if RET.search(R[i]["cevap"] or "") and not RET.search(taban[i]["cevap"] or "")]
    kalkan = [i for i in ort if not RET.search(R[i]["cevap"] or "") and RET.search(taban[i]["cevap"] or "")]
    print(f"\n{et}: tabanda cevap verip burada ret {len(yeni_ret)} {yeni_ret[:10]} | tabanda ret olup burada cevap {len(kalkan)} {kalkan[:10]}")
print("\nKARŞILAŞTIRMA BİTTİ (otomatik ölçüt; kalite kararı kör puanlamayla verilecek)")
