"""
yuk_testi.py — KAPASİTE (YÜK) TESTİ (Aşama 1e)

Aynı anda 1, 2, 4, 8 ... sanal kullanıcı, belirli bir süre boyunca sohbet sunucusuna arka arkaya
gerçek RAG soruları gönderir. Her kademede ölçülenler:
  - ilk kelime süresi (kullanıcının ilk kelimeyi görmesi), toplam cevap süresi (ortanca ve %95'lik)
  - dakikada tamamlanan cevap sayısı ve toplam cevap yazma hızı (sistem kapasitesi)
  - kullanıcı başına cevap yazma hızı
  - GPU sıcaklığı ve bellek kullanımı

Önlemler:
  - Her istek FARKLI bir soru (test setindeki ana + alternatif ifadeler karıştırılır): önbellek
    sonucu iyimser göstermesin.
  - Arama (embedding + indeks) test başlamadan yapılır; ölçülen yük sadece cevap modelidir.
  - Kart önce ısıtılır (sıcak kart = gerçek kullanım koşulu).

  python src/yuk_testi.py --etiket mtp-np8
  python src/yuk_testi.py --etiket mtp-np8 --kademeler 1,2,4,8 --sure 90 --sla-ilk 10 --sla-toplam 30
"""
import argparse
import csv
import importlib
import json
import random
import statistics
import threading
import time
from datetime import datetime

import requests

from ortak import VERI, ayarlari_yukle, log_kur
from rag_ortak import Indeks, ModelIstemcisi, indeks_ayarla

sor = importlib.import_module("06_sor")
deg = importlib.import_module("05_indeks")
isi = importlib.import_module("isi_testi")


def yuzdelik(xs, p):
    xs = sorted(xs)
    if not xs:
        return float("nan")
    k = (len(xs) - 1) * p / 100
    a, b = int(k), min(int(k) + 1, len(xs) - 1)
    return xs[a] + (xs[b] - xs[a]) * (k - a)


def istek_gonder(adres, govde):
    """Akışlı istek: ilk kelime ve toplam süreyi istemci tarafında ölçer."""
    t0 = time.monotonic()
    ilk, parca_sayisi, kullanim, zamanlama = None, 0, None, None
    with requests.post(adres + "/chat/completions", json=govde, stream=True, timeout=600) as yanit:
        yanit.raise_for_status()
        yanit.encoding = "utf-8"
        for satir in yanit.iter_lines(decode_unicode=True):
            if not satir or not satir.startswith("data:"):
                continue
            veri = satir[5:].strip()
            if veri == "[DONE]":
                break
            p = json.loads(veri)
            kullanim = p.get("usage") or kullanim
            zamanlama = p.get("timings") or zamanlama
            for secim in p.get("choices", []):
                if (secim.get("delta") or {}).get("content"):
                    parca_sayisi += 1
                    if ilk is None:
                        ilk = time.monotonic() - t0
    toplam = time.monotonic() - t0
    cikti = (kullanim or {}).get("completion_tokens") or parca_sayisi
    girdi = (kullanim or {}).get("prompt_tokens")
    yazma_suresi = max(toplam - (ilk or toplam), 1e-6)
    return {"ilk_kelime": ilk if ilk is not None else toplam, "toplam": toplam, "girdi": girdi,
            "cikti": cikti, "kisi_tg": cikti / yazma_suresi}


def main():
    ap = argparse.ArgumentParser(description="Kapasite (yük) testi")
    ap.add_argument("--etiket", required=True, help="Sunucu ayarını anlatan kısa ad, ör. mtp-np8")
    ap.add_argument("--kademeler", default="1,2,4,8")
    ap.add_argument("--sure", type=int, default=90, help="Her kademenin süresi (sn)")
    ap.add_argument("--isitma", type=int, default=45, help="Isıtma süresi (sn), ölçülmez")
    ap.add_argument("--sla-ilk", type=float, default=10.0, help="İlk kelime için %%95'lik sınır (sn)")
    ap.add_argument("--sla-toplam", type=float, default=30.0, help="Toplam süre için %%95'lik sınır (sn)")
    arg = ap.parse_args()
    kademeler = [int(x) for x in arg.kademeler.split(",")]
    ayarlar = ayarlari_yukle()
    logger = log_kur("yuk_testi")
    r = ayarlar["rag"]
    adres = r["api_adresi"].rstrip("/")
    model = r["dil_modelleri"][0]

    # --- Soruları hazırla: ana + alternatif ifadeler, karıştırılmış; aramayı önceden yap
    # D35: üretim ayarlarıyla aynı istek — reranker (10 aday) + eski ceza + dinamik parça sayısı + config'teki talimat
    # ve sıcaklık. (Eski sürüm: sabit 5 parça, eski talimat, reranker yok.) Arama yükü ölçüme dahil değil.
    sorular, _, _ = deg.test_setini_oku(deg.TEST_SETI, "gelistirme")
    metinler = [str(s[k]) for s in sorular for k in ("Ana Soru", "Alternatif İfade 1", "Alternatif İfade 2") if s.get(k)]
    random.Random(5).shuffle(metinler)
    logger.info(f"{len(metinler)} farklı soru için arama yapılıyor (test öncesi)...")
    istemci, indeks = ModelIstemcisi(ayarlar), Indeks.yukle()
    indeks_ayarla(indeks, ayarlar, istemci, reranker_zorunlu=True)
    model = istemci.modeller()[0]
    talimat = sor.sistem_talimati(r.get("talimat_surumu", "v1"))
    vektorler = istemci.gom(metinler, r["embedding_modeli"])
    govdeler, parca_sayilari = [], []
    for metin, v in zip(metinler, vektorler):
        kaynaklar = indeks.ara(v, r["getirilecek_parca"], sorgu_metni=metin)
        kaynaklar = sor.dinamik_kes(kaynaklar, indeks.son_rerank_puanlari, r.get("dinamik_k"))
        parca_sayilari.append(len(kaynaklar))
        govdeler.append({"model": model, "temperature": float(r.get("sicaklik", 0.1)), "max_tokens": 600, "stream": True,
                         "stream_options": {"include_usage": True}, **(r.get("ek_parametreler") or {}),
                         "messages": [{"role": "system", "content": talimat},
                                      {"role": "user", "content": f"KAYNAKLAR:\n\n{sor.baglam_olustur(kaynaklar)}\n\nSORU: {metin}"}]})
    logger.info(f"Hazır: {len(govdeler)} istek, ortalama {statistics.mean(parca_sayilari):.2f} parça | model {model}")
    kuyruk = iter(govdeler)
    kilit = threading.Lock()

    def siradaki():
        with kilit:
            return next(kuyruk, None)

    # --- GPU gözlemcisi (isi_testi.py'deki okuyucu)
    gpu, dur, _sinir = [], threading.Event(), threading.Event()
    t_bas = time.monotonic()
    gozlem = threading.Thread(target=isi.gozlemci, args=(gpu, dur, 200, _sinir, t_bas, 2.0), daemon=True)
    gozlem.start()

    # --- Isıtma (ölçülmez)
    logger.info(f"Kart ısıtılıyor ({arg.isitma} sn)...")
    while time.monotonic() - t_bas < arg.isitma:
        g = siradaki()
        if g is None:
            break
        istek_gonder(adres, g)

    sonuclar, ozetler = [], []
    for L in kademeler:
        logger.info(f"=== Kademe: aynı anda {L} kullanıcı, {arg.sure} sn")
        kayit, k_bas = [], time.monotonic()
        bitis = k_bas + arg.sure

        def kullanici(no):
            while time.monotonic() < bitis:
                g = siradaki()
                if g is None:
                    return
                bas = time.monotonic() - k_bas
                try:
                    s = istek_gonder(adres, g)
                except Exception as e:
                    s = {"hata": str(e)[:200]}
                s.update({"kademe": L, "kullanici": no, "baslangic": round(bas, 2),
                          "bitis": round(time.monotonic() - k_bas, 2)})
                with kilit:
                    kayit.append(s)

        isler = [threading.Thread(target=kullanici, args=(i,)) for i in range(L)]
        for t in isler:
            t.start()
        for t in isler:
            t.join()
        duvar = max((s["bitis"] for s in kayit), default=arg.sure)
        tamam = [s for s in kayit if "hata" not in s]
        hatalar = len(kayit) - len(tamam)
        k_gpu = [x for x in gpu if k_bas - t_bas <= x["t"] <= k_bas - t_bas + duvar]
        oz = {"kademe": L, "istek": len(tamam), "hata": hatalar,
              "dakikada_cevap": len(tamam) / duvar * 60 if duvar else 0,
              "toplam_tg": sum(s["cikti"] for s in tamam) / duvar if duvar else 0,
              "kisi_tg": statistics.mean(s["kisi_tg"] for s in tamam) if tamam else 0,
              "ilk_p50": yuzdelik([s["ilk_kelime"] for s in tamam], 50),
              "ilk_p95": yuzdelik([s["ilk_kelime"] for s in tamam], 95),
              "toplam_p50": yuzdelik([s["toplam"] for s in tamam], 50),
              "toplam_p95": yuzdelik([s["toplam"] for s in tamam], 95),
              "ort_girdi": statistics.mean(s["girdi"] for s in tamam if s["girdi"]) if tamam else 0,
              "ort_cikti": statistics.mean(s["cikti"] for s in tamam) if tamam else 0,
              "en_sicak": max((x["sicaklik"] for x in k_gpu), default=None),
              "en_bellek": max((x["bellek_mb"] for x in k_gpu), default=None)}
        oz["sla"] = bool(tamam) and hatalar == 0 and oz["ilk_p95"] <= arg.sla_ilk and oz["toplam_p95"] <= arg.sla_toplam
        ozetler.append(oz)
        sonuclar.extend(kayit)
        logger.info(f"    {len(tamam)} cevap ({hatalar} hata) | dakikada {oz['dakikada_cevap']:.1f} cevap | "
                    f"toplam {oz['toplam_tg']:.0f} tok/s, kişi başı {oz['kisi_tg']:.1f} tok/s | "
                    f"ilk kelime p50 {oz['ilk_p50']:.1f} / p95 {oz['ilk_p95']:.1f} sn | "
                    f"toplam p50 {oz['toplam_p50']:.1f} / p95 {oz['toplam_p95']:.1f} sn | "
                    f"{oz['en_sicak']}°C | SLA {'uygun' if oz['sla'] else 'AŞILDI'}")
        time.sleep(3)
    dur.set()
    rapor_yaz(arg, ozetler, sonuclar, logger)


def rapor_yaz(arg, ozetler, sonuclar, logger):
    zaman = datetime.now().strftime("%Y%m%d_%H%M")
    klasor = VERI / "degerlendirme"
    klasor.mkdir(parents=True, exist_ok=True)
    alanlar = ["kademe", "kullanici", "baslangic", "bitis", "ilk_kelime", "toplam", "girdi", "cikti", "kisi_tg", "hata"]
    with open(klasor / f"yuk_{arg.etiket}_{zaman}.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=alanlar, extrasaction="ignore")
        w.writeheader()
        w.writerows(sonuclar)
    s = [f"# Kapasite Testi — {arg.etiket} ({datetime.now():%d.%m.%Y %H:%M})", "",
         f"- Kademe süresi: {arg.sure} sn | Hizmet ölçütü (SLA): ilk kelime p95 ≤ {arg.sla_ilk:.0f} sn ve "
         f"toplam süre p95 ≤ {arg.sla_toplam:.0f} sn, hata yok", "",
         "| aynı anda | cevap | dakikada cevap | toplam tok/s | kişi başı tok/s | ilk kelime p50 / p95 (sn) "
         "| toplam p50 / p95 (sn) | en sıcak | bellek (MB) | SLA |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for o in ozetler:
        s.append(f"| {o['kademe']} | {o['istek']}{' (' + str(o['hata']) + ' hata)' if o['hata'] else ''} | "
                 f"{o['dakikada_cevap']:.1f} | {o['toplam_tg']:.0f} | {o['kisi_tg']:.1f} | "
                 f"{o['ilk_p50']:.1f} / {o['ilk_p95']:.1f} | {o['toplam_p50']:.1f} / {o['toplam_p95']:.1f} | "
                 f"{o['en_sicak']}°C | {o['en_bellek']} | {'✓' if o['sla'] else '✗'} |")
    uygun = [o for o in ozetler if o["sla"]]
    s.append("")
    if uygun:
        en = max(uygun, key=lambda o: o["kademe"])
        s += [f"**SLA'yı sağlayan en yüksek kademe: aynı anda {en['kademe']} kullanıcı — dakikada "
              f"{en['dakikada_cevap']:.1f} cevap.**", "",
              "Çevrimiçi kullanıcı tahmini. Sorular rastgele zamanlarda geldiği için sistem %100 dolulukta "
              "çalıştırılamaz (doluluk arttıkça kuyruk ve bekleme hızla büyür); hedef doluluk %60 alınmıştır:",
              f"- Rahat kapasite: dakikada ~{en['dakikada_cevap'] * 0.6:.1f} cevap",
              f"- Her kullanıcı 2 dakikada bir soru sorarsa: ~{en['dakikada_cevap'] * 0.6 * 2:.0f} kişi | 3 dakikada bir: "
              f"~{en['dakikada_cevap'] * 0.6 * 3:.0f} kişi | 5 dakikada bir: ~{en['dakikada_cevap'] * 0.6 * 5:.0f} kişi",
              f"(Üst sınır, %100 dolulukta: dakikada {en['dakikada_cevap']:.1f} cevap; bu düzeyde bekleme süreleri kontrolsüz artar.)"]
    else:
        s.append("**Hiçbir kademe SLA'yı sağlayamadı.**")
    s += ["", f"Ortalama girdi ~{statistics.mean(o['ort_girdi'] for o in ozetler):.0f} token, "
              f"ortalama cevap ~{statistics.mean(o['ort_cikti'] for o in ozetler):.0f} token."]
    yol = klasor / f"yuk_{arg.etiket}_{zaman}.md"
    yol.write_text("\n".join(s) + "\n", encoding="utf-8")
    print("\n".join(s))
    logger.info(f"Rapor: {yol.relative_to(VERI.parent)}")


if __name__ == "__main__":
    main()
