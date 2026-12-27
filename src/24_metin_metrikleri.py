"""Referans cevaplara göre metin benzerliği metrikleri: BLEU-4, chrF, ROUGE-L (+ isteğe bağlı BERTScore).
Not: Bu metrikler kelime/anlam ÖRTÜŞMESİNİ ölçer, doğruluğu değil. Ana metrik kör puanlamadır (D/K/Y/U/R).
Kullanım (proje kökünde):  python3 src/24_metin_metrikleri.py            → BLEU, chrF, ROUGE-L (saniyeler)
                           python3 src/24_metin_metrikleri.py --bert     → + BERTScore (ilk sefer ~700 MB model indirir)
Kümeler: gerçek 100 (referans: veri/ft/f2/gercek_100_beklenen.jsonl) ve dev (referans: test_seti Beklenen Cevap, yalnız S soruları)."""
import json, os, re, sys, statistics as st
import sacrebleu
D = "veri/degerlendirme/cevaplar/gelistirme_gemma4-e4b-qat_rag5_"
KUMELER = {"gerçek 100": ["g100taban", "g100b2", "g100a20", "g100kb", "g100k20", "g100k25"],
           "dev (kapsam içi)": ["ft2taban", "ft2b2", "ft2a20", "ft2kb", "ft2k25"]}
ETIKET = {"taban": "taban", "b2": "1000 ayrı LoRA", "a20": "1000 gömülü ×2", "kb": "2000 ayrı LoRA", "k20": "2000 gömülü ×2", "k25": "2000 gömülü ×2,5 (canlı)"}
def temiz(s):
    s = re.sub(r"\[\d+(?:\s*,\s*\d+)*\]", " ", s or "")          # [1], [1, 3]
    s = re.sub(r"[*#`_]+", " ", s)                                # markdown
    return re.sub(r"\s+", " ", s).strip()
def tok(s): return re.findall(r"\w+", s.replace("İ", "i").replace("I", "ı").lower())
def rouge_l(a, b):
    x, y = tok(a), tok(b)
    if not x or not y: return 0.0
    prev = [0] * (len(y) + 1)
    for xi in x:
        cur = [0]
        for j, yj in enumerate(y): cur.append(prev[j] + 1 if xi == yj else max(prev[j + 1], cur[j]))
        prev = cur
    l = prev[-1]; p, r = l / len(x), l / len(y)
    return 0.0 if l == 0 else 2 * p * r / (p + r)
def referanslar(kume):
    if kume.startswith("gerçek"):
        return {x["id"]: x["beklenen_cevap"] for x in map(json.loads, open("veri/ft/f2/gercek_100_beklenen.jsonl", encoding="utf-8"))}
    import openpyxl
    wb = openpyxl.load_workbook("test_seti/test_seti_v1_1.xlsx", read_only=True); s = list(wb["Sorular"].iter_rows(values_only=True))
    b = [str(x).strip() if x else "" for x in s[0]]; R = [dict(zip(b, r)) for r in s[1:] if r and r[0]]
    return {r["ID"]: str(r["Beklenen Cevap"]) for r in R if r.get("Küme") == "Geliştirme" and r.get("Beklenen Cevap")}
BERT = "--bert" in sys.argv
if BERT:
    from bert_score import BERTScorer
    scorer = BERTScorer(lang="tr", rescale_with_baseline=False)      # bert-base-multilingual-cased
for kume, adaylar in KUMELER.items():
    R = referanslar(kume)
    print(f"\n=== {kume} | referanslı soru {len(R)} ===")
    print(f"{'model':28s} {'n':>4s} {'BLEU-4':>7s} {'chrF':>6s} {'ROUGE-L':>8s}" + (f" {'BERTScore':>10s}" if BERT else "") + f" {'kelime':>7s}")
    for e in adaylar:
        f = f"{D}{e}.jsonl"
        if not os.path.exists(f): print(f"{e:28s} dosya yok, atlandı"); continue
        C = {r["id"]: r["cevap"] for r in map(json.loads, open(f, encoding="utf-8"))}
        ids = sorted(i for i in R if i in C)
        hyp = [temiz(C[i]) for i in ids]; ref = [temiz(R[i]) for i in ids]
        bleu = sacrebleu.corpus_bleu(hyp, [ref], force=True).score; chrf = sacrebleu.corpus_chrf(hyp, [ref]).score
        rl = 100 * st.mean(rouge_l(h, r) for h, r in zip(hyp, ref))
        bs = f" {100 * float(scorer.score(hyp, ref)[2].mean()):10.1f}" if BERT else ""
        ad = ETIKET.get(re.sub(r"^(g100|ft2)", "", e), e)
        print(f"{ad:28s} {len(ids):4d} {bleu:7.1f} {chrf:6.1f} {rl:8.1f}{bs} {st.mean(len(h.split()) for h in hyp):7.0f}")
print("\nreferans ort. kelime: gerçek 100 ≈", round(st.mean(len(temiz(v).split()) for v in referanslar('gerçek 100').values())))
print("METİN METRİKLERİ BİTTİ")
