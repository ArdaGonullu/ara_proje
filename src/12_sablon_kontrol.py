"""
12_sablon_kontrol.py — Gerçek sohbet isteğinde modele giden metin hangisi? (F1 şablon kontrolü, 2. tur)
11_ft_baglam.py'nin /apply-template çıktısı "<|think|>" işareti içeriyor ve gerçek istekten 2 token uzun.
Bu betik üç adayı gerçek istekle karşılaştırır:
  A) /apply-template (varsayılan)
  B) /apply-template + chat_template_kwargs {"enable_thinking": false}
  C) A'dan "<|think|>\n" çıkarılmış hâli
Her biri için token sayısı (BOS dahil) ve gerçek /chat/completions isteğinin prompt token sayısı yazılır.
Ayrıca gerçek isteğin ürettiği ilk 40 token ham hâliyle (özel tokenlar dahil) gösterilir.
"""
import json
from ortak import ayarlari_yukle
from rag_ortak import ModelIstemcisi
from importlib import import_module

sor = import_module("06_sor")
ayarlar = ayarlari_yukle()
ist = ModelIstemcisi(ayarlar)
taban = ist.adres[:-3] if ist.adres.endswith("/v1") else ist.adres
model = ist.modeller()[0]
m = [{"role": "system", "content": sor.sistem_talimati(ayarlar["rag"].get("talimat_surumu", "v1"))},
     {"role": "user", "content": "KAYNAKLAR:\n\n[1] Belge: deneme\nTez savunması en geç 6 ay içinde yapılır.\n\nSORU: tez savunması ne zaman?"}]
tok = lambda s: len(ist._istek("/tokenize", {"content": s, "add_special": True}, adres=taban).json()["tokens"])
A = ist._istek("/apply-template", {"messages": m}, adres=taban).json()["prompt"]
B = ist._istek("/apply-template", {"messages": m, "chat_template_kwargs": {"enable_thinking": False}}, adres=taban).json()["prompt"]
C = A.replace("<|think|>\n", "", 1)
y = ist._istek("/chat/completions", {"model": model, "messages": m, "max_tokens": 60, "temperature": 0, "stream": False,
                                     "cache_prompt": False, **ist.ek_parametreler}).json()
tm = y.get("timings") or {}
gercek = (tm.get("prompt_n") or 0) + (tm.get("cache_n") or 0)
print(f"gerçek istek prompt tokenı: {gercek}  (prompt_n {tm.get('prompt_n')}, cache_n {tm.get('cache_n')})")
for ad, p in (("A varsayılan", A), ("B enable_thinking=false", B), ("C think işareti silinmiş", C)):
    print(f"{ad:28s}: {tok(p)} token | think işareti: {'<|think|>' in p} | sonu: {p[-40:]!r}")
print("B == C ?", B == C)
cevap = (y.get("choices") or [{}])[0].get("message", {})
print("gerçek cevabın ilk kısmı:", repr((cevap.get("content") or "")[:200]))
print("reasoning_content:", repr((cevap.get("reasoning_content") or "")[:200]))
# Aynı metni /completion'a ham olarak verip gerçek sohbet cevabıyla karşılaştır (B ve C için).
# Token sayısı + açgözlü (sıcaklık 0) çıktı birebir aynıysa, modelin gördüğü metin odur.
gc = (cevap.get("content") or "").strip()
for ad, p in (("B", B), ("C", C), ("A", A)):
    z = ist._istek("/completion", {"prompt": p, "n_predict": 60, "temperature": 0, "cache_prompt": False},
                   adres=taban).json()
    zc = (z.get("content") or "").strip()
    print(f"/completion {ad}: prompt tokenı {(z.get('timings') or {}).get('prompt_n')} | "
          f"sohbet cevabıyla aynı başlıyor: {bool(gc) and (zc.startswith(gc[:150]) or gc.startswith(zc[:150]))} | ilk kısım: {zc[:120]!r}")
print("ŞABLON KONTROLÜ BİTTİ")
