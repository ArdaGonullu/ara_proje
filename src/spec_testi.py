"""
spec_testi.py — SPECULATIVE DECODING KARŞILAŞTIRMASI (Aşama 1c)

Aynı RAG sorularını iki sohbet sunucusuna sorar ve cevap yazma hızını karşılaştırır:
  A: referans sunucu (config'teki rag.api_adresi, speculative yok)
  B: denenen speculative ayarlı sunucu (varsayılan http://127.0.0.1:8090/v1)

- Gerçek RAG akışı kullanılır (arama + kaynak parçalar + 06_sor.py'deki sistem talimatı).
- İstekler dönüşümlü gönderilir (A,B / B,A ...) ki ısınma iki tarafı eşit etkilesin.
- Sıcaklık 0 (açgözlü seçim): speculative decoding cevabı DEĞİŞTİRMEMELİ; iki cevap
  birebir karşılaştırılır.

  python src/spec_testi.py --etiket draft-mtp
  python src/spec_testi.py --etiket ngram-mod --n 12
"""
import argparse
import importlib
import json
import random
import statistics
import time
import urllib.request
from datetime import datetime

from ortak import VERI, ayarlari_yukle, log_kur
from rag_ortak import Indeks, ModelIstemcisi

sor = importlib.import_module("06_sor")
deg = importlib.import_module("05_indeks")


def iste(adres, govde):
    istek = urllib.request.Request(adres.rstrip("/") + "/chat/completions", data=json.dumps(govde).encode(),
                                   headers={"Content-Type": "application/json"})
    t0 = time.monotonic()
    r = json.load(urllib.request.urlopen(istek, timeout=600))
    t = r.get("timings") or {}
    return {"sure": time.monotonic() - t0, "metin": r["choices"][0]["message"].get("content") or "",
            "cikti": (r.get("usage") or {}).get("completion_tokens", 0),
            "tg": t.get("predicted_per_second", 0.0), "pp": t.get("prompt_per_second", 0.0),
            "taslak": t.get("draft_n"), "kabul": t.get("draft_n_accepted")}


def main():
    ap = argparse.ArgumentParser(description="Speculative decoding karşılaştırması")
    ap.add_argument("--adres-b", default="http://127.0.0.1:8090/v1")
    ap.add_argument("--etiket", default="B", help="B sunucusunun ayarı (rapor için), ör. draft-mtp")
    ap.add_argument("--n", type=int, default=10, help="Soru sayısı")
    ap.add_argument("--tohum", type=int, default=11, help="Rastgele soru seçimi için tohum")
    ap.add_argument("--haric", default="", help="Dışarıda bırakılacak soru ID'leri, virgülle (ör. S029,S056)")
    arg = ap.parse_args()
    ayarlar = ayarlari_yukle()
    logger = log_kur("spec_testi")
    r = ayarlar["rag"]
    istemci, indeks = ModelIstemcisi(ayarlar), Indeks.yukle()
    model = r["dil_modelleri"][0]
    sorular, _ = deg.test_setini_oku()
    haric = {x.strip() for x in arg.haric.split(",") if x.strip()}
    havuz = [s for s in sorular if s["ID"] not in haric]
    secilen = random.Random(arg.tohum).sample(havuz, min(arg.n, len(havuz)))
    logger.info(f"{len(secilen)} soru seçildi (havuz {len(havuz)}, hariç {len(haric)}, tohum {arg.tohum}): "
                + ",".join(s["ID"] for s in secilen))

    sonuclar = []
    for i, s in enumerate(secilen):
        soru = str(s["Ana Soru"])
        v = istemci.gom([soru], r["embedding_modeli"])[0]
        kaynaklar = indeks.ara(v, r["getirilecek_parca"])
        govde = {"model": model, "temperature": 0, "max_tokens": 400, **(r.get("ek_parametreler") or {}),
                 "messages": [{"role": "system", "content": sor.SISTEM_TALIMATI},
                              {"role": "user", "content": f"KAYNAKLAR:\n\n{sor.baglam_olustur(kaynaklar)}\n\nSORU: {soru}"}]}
        sira = [("A", r["api_adresi"]), ("B", arg.adres_b)]
        if i % 2:
            sira.reverse()
        cevap = {ad: iste(adres, govde) for ad, adres in sira}
        a, b = cevap["A"], cevap["B"]
        ayni = a["metin"].strip() == b["metin"].strip()
        kabul = (b["kabul"] / b["taslak"]) if b["taslak"] else None
        sonuclar.append({"id": s["ID"], "a": a, "b": b, "ayni": ayni, "kabul": kabul})
        logger.info(f"[{i + 1}/{len(secilen)}] {s['ID']}  A {a['tg']:.1f} tok/s ({a['cikti']} tok)  |  "
                    f"B {b['tg']:.1f} tok/s ({b['cikti']} tok)  hızlanma ×{b['tg'] / a['tg']:.2f}  "
                    f"taslak kabul {('%' + format(kabul * 100, '.0f')) if kabul is not None else '-'}  "
                    f"{'aynı cevap' if ayni else 'FARKLI CEVAP'}")

    ort = lambda xs: statistics.mean(xs) if xs else 0
    tg_a, tg_b = ort([x["a"]["tg"] for x in sonuclar]), ort([x["b"]["tg"] for x in sonuclar])
    sure_a, sure_b = ort([x["a"]["sure"] for x in sonuclar]), ort([x["b"]["sure"] for x in sonuclar])
    kabuller = [x["kabul"] for x in sonuclar if x["kabul"] is not None]
    oranlar = [x["b"]["tg"] / x["a"]["tg"] for x in sonuclar if x["a"]["tg"]]
    ayni = sum(x["ayni"] for x in sonuclar)
    s = [f"# Speculative Decoding Karşılaştırması — {arg.etiket} ({datetime.now():%d.%m.%Y %H:%M})", "",
         f"- Soru sayısı: {len(sonuclar)} (gerçek RAG akışı, sıcaklık 0, dönüşümlü sıra)",
         f"- Cevap yazma hızı: A (speculative yok) **{tg_a:.1f}** tok/s → B ({arg.etiket}) **{tg_b:.1f}** tok/s "
         f"= **×{tg_b / tg_a:.2f}**" if tg_a else "- hız ölçülemedi",
         f"- Soru başına hızlanma: ortanca ×{statistics.median(oranlar):.2f}, en düşük ×{min(oranlar):.2f}, "
         f"en yüksek ×{max(oranlar):.2f}" if oranlar else "- hızlanma dağılımı yok",
         f"- Ortalama toplam cevap süresi: A {sure_a:.1f} sn → B {sure_b:.1f} sn",
         f"- Taslak kabul oranı: {'%' + format(ort(kabuller) * 100, '.0f') if kabuller else 'raporlanmadı'}",
         f"- Birebir aynı cevap: **{ayni}/{len(sonuclar)}**"
         + ("" if ayni == len(sonuclar) else "  (farklılar aşağıda; küçük farklar sayısal yuvarlamadan olabilir)"), ""]
    for x in sonuclar:
        if not x["ayni"]:
            s += [f"### {x['id']}", "", "A: " + x["a"]["metin"][:400].replace("\n", " "), "",
                  "B: " + x["b"]["metin"][:400].replace("\n", " "), ""]
    yol = VERI / "degerlendirme" / f"spec_{arg.etiket}_{datetime.now():%Y%m%d_%H%M}.md"
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text("\n".join(s) + "\n", encoding="utf-8")
    print("\n".join(s[:9]))
    logger.info(f"Rapor: {yol.relative_to(VERI.parent)}")


if __name__ == "__main__":
    main()
