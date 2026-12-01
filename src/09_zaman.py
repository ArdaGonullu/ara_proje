"""
09_zaman.py — BİR CEVABIN SÜRESİ NEREYE GİDİYOR? (D32)

  python src/09_zaman.py              -> geliştirme kümesinden 30 soru (tohum 2026), her biri için aşama aşama süre

Her soru için ölçülenler:
  embedding   : sorunun vektöre çevrilmesi (8081)
  arama       : hibrit arama, ilk 20 aday (CPU, numpy + BM25)
  reranker_N  : ilk N adayın yeniden sıralanması, N = 10 / 15 / 20 (8082; önbellek KULLANILMAZ, gerçek süre)
  sohbet      : gemma'nın cevabı (8080; akışsız istek) → sunucunun kendi zamanlaması:
                prompt_n / prompt_ms  = girdiyi okuma (prefill), cache_n = önbellekten gelen girdi tokenı
                predicted_n / predicted_ms = cevabı yazma
Sohbet adımı canlı sistemle aynı: ilk 20 aday reranker'la sıralanır, ilk 5 parça + talimat (config) gönderilir.
cache_n, sistem talimatının sorular arasında önbellekten okunup okunmadığını gösterir.

Çıktı: veri/degerlendirme/zaman_olcumu.jsonl + logda özet. Kilitli küme kullanılmaz.
"""
import json
import random
import statistics
import sys
import time
from importlib import import_module

from ortak import VERI, ayarlari_yukle, log_kur
from rag_ortak import BaglantiHatasi, Indeks, ModelIstemcisi, indeks_ayarla

deg = import_module("05_indeks")
sor = import_module("06_sor")
CIKTI = VERI / "degerlendirme" / "zaman_olcumu.jsonl"
N_SORU = 30


def main():
    ayarlar = ayarlari_yukle()
    logger = log_kur("09_zaman")
    istemci = ModelIstemcisi(ayarlar)
    r = ayarlar["rag"]
    try:
        model = istemci.modeller()[0]
    except (BaglantiHatasi, IndexError) as e:
        logger.error(f"Sohbet sunucusu yok: {e}")
        sys.exit(1)
    indeks = Indeks.yukle()
    if indeks is None or not indeks.guncel_mi():
        logger.error("İndeks yok ya da parçalardan eski.")
        sys.exit(1)
    indeks_ayarla(indeks, ayarlar, istemci, reranker_zorunlu=True)
    sorular, _, _ = deg.test_setini_oku(deg.TEST_SETI, "gelistirme")
    secilen = random.Random(2026).sample(sorular, N_SORU)
    talimat = sor.sistem_talimati(r.get("talimat_surumu", "v1"))
    logger.info(f"{len(secilen)} soru | model {model} | talimat {r.get('talimat_surumu')}")

    # Isınma: ilk istek GPU'yu/önbellekleri ısıtır, ölçüme katılmaz
    v0 = istemci.gom(["ısınma"], r["embedding_modeli"])[0]
    istemci.yeniden_sirala("ısınma", ["ısınma metni"])

    kayitlar = []
    with open(CIKTI, "w", encoding="utf-8") as f:
        for no, s in enumerate(secilen, 1):
            soru = str(s["Ana Soru"])
            k = {"id": s["ID"], "soru": soru}
            t = time.perf_counter()
            v = istemci.gom([soru], r["embedding_modeli"])[0]
            k["embedding"] = time.perf_counter() - t
            t = time.perf_counter()
            adaylar = indeks._ara(v, 20, sorgu_metni=soru)
            k["arama"] = time.perf_counter() - t
            metinler = [p["gomme_metni"] for _, p in adaylar]
            for n in (10, 15, 20):
                t = time.perf_counter()
                puan = istemci.yeniden_sirala(soru, metinler[:n])
                k[f"reranker_{n}"] = time.perf_counter() - t
            sira = sorted(range(len(adaylar)), key=lambda i: -puan[i])[:r["getirilecek_parca"]]
            sonuclar = [adaylar[i] for i in sira]
            k["reranker_ilk"] = round(puan[sira[0]], 3)
            mesajlar = [{"role": "system", "content": talimat},
                        {"role": "user", "content": f"KAYNAKLAR:\n\n{sor.baglam_olustur(sonuclar)}\n\nSORU: {soru}"}]
            govde = {"model": model, "messages": mesajlar, "temperature": 0.1, "max_tokens": 600, "stream": False,
                     **istemci.ek_parametreler}
            t = time.perf_counter()
            yanit = istemci._istek("/chat/completions", govde).json()
            k["sohbet"] = time.perf_counter() - t
            tm = yanit.get("timings") or {}
            k["zamanlama"] = {x: tm.get(x) for x in ("cache_n", "prompt_n", "prompt_ms", "predicted_n",
                                                      "predicted_ms", "draft_n", "draft_n_accepted")}
            k["kullanim"] = yanit.get("usage")
            k["toplam_canli"] = k["embedding"] + k["arama"] + k["reranker_20"] + k["sohbet"]
            kayitlar.append(k)
            f.write(json.dumps(k, ensure_ascii=False) + "\n")
            f.flush()
            logger.info(f"[{no}/{len(secilen)}] {s['ID']} | emb {k['embedding']:.2f} | arama {k['arama']:.2f} | "
                        f"rr10/15/20 {k['reranker_10']:.2f}/{k['reranker_15']:.2f}/{k['reranker_20']:.2f} | "
                        f"okuma {(tm.get('prompt_ms') or 0) / 1000:.2f} (önbellek {tm.get('cache_n')} / "
                        f"yeni {tm.get('prompt_n')} tok) | yazma {(tm.get('predicted_ms') or 0) / 1000:.2f} "
                        f"({tm.get('predicted_n')} tok)")

    o = lambda x: statistics.mean(x)
    z = lambda key: o([(k["zamanlama"].get(key) or 0) for k in kayitlar])
    logger.info("=" * 70)
    logger.info(f"ORTALAMA ({len(kayitlar)} soru): embedding {o([k['embedding'] for k in kayitlar]):.2f} sn | "
                f"arama {o([k['arama'] for k in kayitlar]):.2f} sn | reranker 10/15/20: "
                f"{o([k['reranker_10'] for k in kayitlar]):.2f} / {o([k['reranker_15'] for k in kayitlar]):.2f} / "
                f"{o([k['reranker_20'] for k in kayitlar]):.2f} sn")
    logger.info(f"   girdiyi okuma {z('prompt_ms') / 1000:.2f} sn (yeni {z('prompt_n'):.0f} tok, önbellekten "
                f"{z('cache_n'):.0f} tok) | yazma {z('predicted_ms') / 1000:.2f} sn ({z('predicted_n'):.0f} tok) | "
                f"canlı toplam {o([k['toplam_canli'] for k in kayitlar]):.2f} sn")
    logger.info(f"ZAMAN ÖLÇÜMÜ BİTTİ → {CIKTI.relative_to(VERI.parent)}")
    logger.info("=" * 70)


if __name__ == "__main__":
    main()
