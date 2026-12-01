"""
10_hiz.py — ÜRETİM AKIŞIYLA HIZ ÖLÇÜMÜ (D36: llama.cpp / sunucu ayarı karşılaştırmaları)

  python src/10_hiz.py --etiket taban            -> geliştirme kümesinden 30 soru (tohum 2026)
  python src/10_hiz.py --etiket mtp_n4 --n 20

09_zaman.py'den farkı: arama, reranker (config: aday sayısı, eski cezası, genişletme), kapsam eşiği, dinamik parça
ve talimat birebir canlı sistemdeki gibi (06_sor.cevapla ile aynı mesajlar). Böylece sunucu/derleme ayarı
değiştiğinde "kullanıcının gördüğü süre" karşılaştırılır. Kod ya da config DEĞİŞMEZ; yalnızca sunucu değişir.

Her soru için:
  arama+reranker süresi (reranker ayrıca), girdi okuma (prompt_ms, yeni token, önbellekten token),
  cevap yazma (predicted_ms, token, taslak kabul), tahmini ilk kelime (emb + arama + okuma), toplam,
  girdi token dökümü (talimat / parça başlıkları / parça metinleri / soru) — llama-server /tokenize ile,
  cevap metni (sıcaklık config'teki gibi; ayarlar arasında cevap aynı mı diye bakmak için).

Çıktı: veri/degerlendirme/hiz_<etiket>.jsonl + logun sonunda "HIZ ÖZETİ <etiket>" satırı. Kilitli küme kullanılmaz.
"""
import argparse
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


def token_say(istemci, taban, metin):
    if not metin:
        return 0
    y = istemci._istek("/tokenize", {"content": metin, "add_special": False}, adres=taban).json()
    return len(y.get("tokens") or [])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--etiket", required=True)
    ap.add_argument("--n", type=int, default=30)
    ap.add_argument("--tohum", type=int, default=2026)
    ap.add_argument("--en-fazla-token", type=int, default=600)
    a = ap.parse_args()

    ayarlar = ayarlari_yukle()
    logger = log_kur("10_hiz")
    istemci = ModelIstemcisi(ayarlar)
    r = ayarlar["rag"]
    taban = istemci.adres[:-3] if istemci.adres.endswith("/v1") else istemci.adres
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

    # reranker süresini ayrıca ölçmek için sarmalayıcı (sonucu değiştirmez)
    rr_sure = []
    asil = indeks.reranker

    def zamanli(sorgu, belgeler):
        t = time.perf_counter()
        p = asil(sorgu, belgeler)
        rr_sure.append(time.perf_counter() - t)
        return p
    indeks.reranker = zamanli

    sorular, _, _ = deg.test_setini_oku(deg.TEST_SETI, "gelistirme")
    secilen = random.Random(a.tohum).sample(sorular, min(a.n, len(sorular)))   # n > küme boyu → hepsi
    talimat = sor.sistem_talimati(r.get("talimat_surumu", "v1"))
    sicaklik = float(r.get("sicaklik", 0.1))
    ke = r.get("kapsam_esigi") or {}
    cikti = VERI / "degerlendirme" / f"hiz_{a.etiket}.jsonl"
    logger.info(f"{len(secilen)} soru | model {model} | talimat {r.get('talimat_surumu')} | sıcaklık {sicaklik} | "
                f"reranker aday {indeks.reranker_aday} | dinamik_k {r.get('dinamik_k')} | etiket {a.etiket}")

    # Isınma (ölçüme katılmaz): GPU'yu ve sistem talimatı önbelleğini ısıtır
    v0 = istemci.gom(["ısınma"], r["embedding_modeli"])[0]
    asil("ısınma", ["ısınma metni"])
    istemci._istek("/chat/completions", {"model": model, "temperature": 0, "max_tokens": 8, "stream": False,
                                         "messages": [{"role": "system", "content": talimat},
                                                      {"role": "user", "content": "Merhaba"}],
                                         **istemci.ek_parametreler})

    kayitlar = []
    with open(cikti, "w", encoding="utf-8") as f:
        for no, s in enumerate(secilen, 1):
            soru = str(s["Ana Soru"])
            k = {"id": s["ID"], "soru": soru, "etiket": a.etiket}
            t0 = time.perf_counter()
            v = istemci.gom([soru], r["embedding_modeli"])[0]
            k["embedding"] = time.perf_counter() - t0
            rr_sure.clear()
            t = time.perf_counter()
            sonuclar = indeks.ara(v, r["getirilecek_parca"], sorgu_metni=soru)
            k["arama_toplam"] = time.perf_counter() - t
            k["reranker"] = sum(rr_sure)
            rr = getattr(indeks, "son_rerank_puanlari", None)
            k["en_iyi_rr"] = round(rr[0], 3) if rr else None
            if ke.get("yontem") == "reranker" and rr and rr[0] < float(ke["reranker_esigi"]):
                k["kapsam_disi"] = True
                f.write(json.dumps(k, ensure_ascii=False) + "\n")
                logger.info(f"[{no}/{len(secilen)}] {s['ID']} kapsam dışı (rr {rr[0]:.2f}) — model çağrılmadı")
                continue
            sonuclar = sor.dinamik_kes(sonuclar, rr, r.get("dinamik_k"))
            k["parca_sayisi"] = len(sonuclar)
            baglam = sor.baglam_olustur(sonuclar, bool(r.get("tarih_notu")), bool(r.get("tarih_etiketi")))
            kullanici = f"KAYNAKLAR:\n\n{baglam}\n\nSORU: {soru}"
            mesajlar = [{"role": "system", "content": talimat}, {"role": "user", "content": kullanici}]
            govde = {"model": model, "messages": mesajlar, "temperature": sicaklik, "max_tokens": a.en_fazla_token,
                     "stream": False, **istemci.ek_parametreler}
            t = time.perf_counter()
            yanit = istemci._istek("/chat/completions", govde).json()
            k["sohbet"] = time.perf_counter() - t
            k["toplam"] = time.perf_counter() - t0
            tm = yanit.get("timings") or {}
            k["zamanlama"] = {x: tm.get(x) for x in ("cache_n", "prompt_n", "prompt_ms", "predicted_n",
                                                      "predicted_ms", "draft_n", "draft_n_accepted")}
            k["ilk_kelime_tahmini"] = k["embedding"] + k["arama_toplam"] + (tm.get("prompt_ms") or 0) / 1000
            k["cevap"] = ((yanit.get("choices") or [{}])[0].get("message") or {}).get("content", "")
            k["bitis"] = (yanit.get("choices") or [{}])[0].get("finish_reason")
            # girdi token dökümü (ölçülen süreye dahil değil)
            basliklar = "".join(f"[{i}] {p['baglam_basligi']}\n" for i, (_, p) in enumerate(sonuclar, 1))
            k["token"] = {"talimat": token_say(istemci, taban, talimat),
                          "basliklar": token_say(istemci, taban, basliklar),
                          "metinler": sum(token_say(istemci, taban, p["metin"]) for _, p in sonuclar),
                          "soru": token_say(istemci, taban, soru),
                          "kullanici_toplam": token_say(istemci, taban, kullanici)}
            kayitlar.append(k)
            f.write(json.dumps(k, ensure_ascii=False) + "\n")
            f.flush()
            pm, pn = (tm.get("prompt_ms") or 0), (tm.get("prompt_n") or 0)
            dm, dn = (tm.get("predicted_ms") or 0), (tm.get("predicted_n") or 0)
            logger.info(f"[{no}/{len(secilen)}] {s['ID']} | rr {k['reranker']:.2f} | okuma {pm / 1000:.2f} sn "
                        f"({pn} yeni tok, {pn / max(pm, 1) * 1000:.0f} tok/sn) | yazma {dm / 1000:.2f} sn "
                        f"({dn} tok, {dn / max(dm, 1) * 1000:.1f} tok/sn) | ilk kelime ~{k['ilk_kelime_tahmini']:.2f} "
                        f"| toplam {k['toplam']:.2f}")

    if not kayitlar:
        logger.error("Ölçülen soru yok.")
        sys.exit(1)
    o = statistics.mean
    z = lambda key: sum((k["zamanlama"].get(key) or 0) for k in kayitlar)
    pp = z("prompt_n") / max(z("prompt_ms"), 1) * 1000
    tg = z("predicted_n") / max(z("predicted_ms"), 1) * 1000
    kabul = z("draft_n_accepted") / z("draft_n") if z("draft_n") else None
    tk = lambda key: o([k["token"][key] for k in kayitlar])
    logger.info("=" * 70)
    logger.info(f"Girdi token dökümü (ort.): talimat {tk('talimat'):.0f} | başlıklar {tk('basliklar'):.0f} | "
                f"parça metinleri {tk('metinler'):.0f} | soru {tk('soru'):.0f} | kullanıcı mesajı {tk('kullanici_toplam'):.0f} "
                f"| parça sayısı {o([k['parca_sayisi'] for k in kayitlar]):.2f}")
    logger.info(
        f"HIZ ÖZETİ {a.etiket}: {len(kayitlar)} soru | reranker {o([k['reranker'] for k in kayitlar]):.2f} sn | "
        f"okuma {z('prompt_ms') / len(kayitlar) / 1000:.2f} sn ({pp:.0f} tok/sn, ort. {z('prompt_n') / len(kayitlar):.0f} "
        f"yeni tok) | yazma {z('predicted_ms') / len(kayitlar) / 1000:.2f} sn ({tg:.1f} tok/sn, ort. "
        f"{z('predicted_n') / len(kayitlar):.0f} tok, kabul {('%.0f%%' % (kabul * 100)) if kabul else '-'}) | "
        f"ilk kelime ~{o([k['ilk_kelime_tahmini'] for k in kayitlar]):.2f} sn | toplam {o([k['toplam'] for k in kayitlar]):.2f} sn")
    logger.info(f"→ {cikti.relative_to(VERI.parent)}")
    logger.info("=" * 70)


if __name__ == "__main__":
    main()
