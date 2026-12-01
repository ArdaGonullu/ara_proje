"""
isi_testi.py — KONTROLLÜ ISI VE SÜREKLİ YÜK TESTİ (Aşama 1a)

Gerçek RAG kullanımına benzer yük üretir: gerçek parçalardan oluşan ~4.000 token'lık
sorular art arda sohbet sunucusuna gönderilir. Bu sırada:
  - her 2 saniyede GPU sıcaklığı, fan, güç, saat hızı ve yavaşlama nedenleri kaydedilir,
  - her isteğin girdi okuma (pp) ve cevap yazma (tg) hızı kaydedilir,
  - sıcaklık güvenlik sınırına ulaşırsa test kendiliğinden durur,
  - test bitince soğuma süreci de izlenir.

  python src/isi_testi.py                    # 5 dk yük, 88°C sınır, 60 sn soğuma
  python src/isi_testi.py --sure 120 --sinir 85

Çıktılar: veri/degerlendirme/isi_testi_<zaman>.csv (GPU örnekleri),
          veri/degerlendirme/isi_testi_<zaman>_istekler.csv, ..._ozet.md
"""
import argparse
import csv
import json
import random
import statistics
import subprocess
import threading
import time
import urllib.request
from datetime import datetime

from ortak import VERI, ayarlari_yukle, log_kur

# nvidia-smi "clocks_event_reasons.active" bit maskesi
NEDENLER = {0x1: "boşta", 0x2: "uygulama ayarı", 0x4: "güç sınırı (yazılım)", 0x8: "donanım yavaşlatması",
            0x10: "senkron", 0x20: "ısı (yazılım)", 0x40: "ısı (donanım)", 0x80: "güç freni (donanım)"}
SORGU = ("temperature.gpu,fan.speed,power.draw,clocks.sm,clocks.mem,utilization.gpu,"
         "memory.used,clocks_event_reasons.active")


def gpu_oku():
    cikti = subprocess.run(["nvidia-smi", f"--query-gpu={SORGU}", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, timeout=10).stdout.strip().splitlines()[0]
    d = [x.strip() for x in cikti.split(",")]
    return {"sicaklik": int(float(d[0])), "fan": float(d[1]), "guc": float(d[2]), "saat_sm": int(float(d[3])),
            "saat_bellek": int(float(d[4])), "kullanim": int(float(d[5])), "bellek_mb": int(float(d[6])),
            "neden_maskesi": int(d[7], 16)}


def gorulen_nedenler(kayitlar):
    """Yük sırasında 'boşta' dışında görülen tüm yavaşlama nedenleri."""
    maske = 0
    for k in kayitlar:
        maske |= k["neden_maskesi"] & ~0x1
    return nedenler(maske) if maske else "yok"


def nedenler(maske):
    return ", ".join(ad for bit, ad in NEDENLER.items() if maske & bit) or "-"


def gozlemci(kayitlar, dur, sinir, sinir_asildi, baslangic, aralik=2.0):
    while not dur.is_set():
        try:
            o = gpu_oku()
            o["t"] = round(time.monotonic() - baslangic, 1)
            kayitlar.append(o)
            if o["sicaklik"] >= sinir:
                sinir_asildi.set()
        except Exception as e:
            print(f"(nvidia-smi okunamadı: {e})")
        dur.wait(aralik)


def istek_gonder(adres, model, parcalar, ek, rnd):
    secilen = rnd.sample(parcalar, 5)
    baglam = "\n\n".join(f"[{i}] {p['gomme_metni']}" for i, p in enumerate(secilen, 1))
    govde = {"model": model, "max_tokens": 200, "temperature": 0.1, **ek,
             "messages": [{"role": "system", "content": "Sadece verilen kaynaklara dayanarak kısa ve Türkçe cevap ver."},
                          {"role": "user", "content": f"KAYNAKLAR:\n\n{baglam}\n\nSORU: Bu kaynaklardaki en önemli kural nedir?"}]}
    istek = urllib.request.Request(adres + "/chat/completions", data=json.dumps(govde).encode(),
                                   headers={"Content-Type": "application/json"})
    t0 = time.monotonic()
    r = json.load(urllib.request.urlopen(istek, timeout=300))
    sure = time.monotonic() - t0
    t = r.get("timings") or {}
    u = r.get("usage") or {}
    return {"sure": round(sure, 2), "girdi_token": u.get("prompt_tokens"), "cikti_token": u.get("completion_tokens"),
            "pp_hiz": round(t.get("prompt_per_second", 0), 1), "tg_hiz": round(t.get("predicted_per_second", 0), 1)}


def main():
    ap = argparse.ArgumentParser(description="Kontrollü ısı ve sürekli yük testi")
    ap.add_argument("--sure", type=int, default=300, help="Yük süresi (sn), varsayılan 300")
    ap.add_argument("--sinir", type=int, default=88, help="Güvenlik sınırı (°C), varsayılan 88")
    ap.add_argument("--soguma", type=int, default=60, help="Yük bittikten sonra izleme süresi (sn)")
    arg = ap.parse_args()
    ayarlar = ayarlari_yukle()
    logger = log_kur("isi_testi")
    r = ayarlar["rag"]
    adres, model = r["api_adresi"].rstrip("/"), r["dil_modelleri"][0]
    parcalar = [json.loads(s) for s in (VERI / "islenmis" / "chunks.jsonl").read_text(encoding="utf-8").splitlines() if s.strip()]
    rnd = random.Random(7)

    baslangic = time.monotonic()
    kayitlar, istekler = [], []
    dur, sinir_asildi = threading.Event(), threading.Event()
    ilk = gpu_oku()
    logger.info(f"Başlangıç: {ilk['sicaklik']}°C, fan %{ilk['fan']:.0f}, {ilk['guc']:.0f} W — "
                f"{arg.sure} sn yük, sınır {arg.sinir}°C, model {model}")
    th = threading.Thread(target=gozlemci, args=(kayitlar, dur, arg.sinir, sinir_asildi, baslangic), daemon=True)
    th.start()

    durma_nedeni = "süre doldu"
    while time.monotonic() - baslangic < arg.sure:
        if sinir_asildi.is_set():
            durma_nedeni = f"GÜVENLİK SINIRI ({arg.sinir}°C) aşıldı"
            break
        try:
            s = istek_gonder(adres, model, parcalar, r.get("ek_parametreler") or {}, rnd)
        except Exception as e:
            logger.error(f"İstek başarısız: {e}")
            durma_nedeni = "istek hatası"
            break
        s["t"] = round(time.monotonic() - baslangic, 1)
        s["sicaklik"] = kayitlar[-1]["sicaklik"] if kayitlar else None
        istekler.append(s)
        logger.info(f"t={s['t']:>5.0f}s  {s['sicaklik']}°C  girdi {s['girdi_token']} tok @ {s['pp_hiz']} tok/s, "
                    f"cevap @ {s['tg_hiz']} tok/s  ({s['sure']} sn)")
    yuk_bitis = time.monotonic() - baslangic
    logger.info(f"Yük durdu: {durma_nedeni}. Soğuma izleniyor ({arg.soguma} sn)...")
    time.sleep(arg.soguma)
    dur.set()
    th.join(timeout=5)
    ozet_yaz(kayitlar, istekler, yuk_bitis, durma_nedeni, arg, model, logger)


def ozet_yaz(kayitlar, istekler, yuk_bitis, durma_nedeni, arg, model, logger):
    zaman = datetime.now().strftime("%Y%m%d_%H%M")
    klasor = VERI / "degerlendirme"
    klasor.mkdir(parents=True, exist_ok=True)
    for ad, satirlar in ((f"isi_testi_{zaman}.csv", kayitlar), (f"isi_testi_{zaman}_istekler.csv", istekler)):
        if satirlar:
            with open(klasor / ad, "w", newline="", encoding="utf-8-sig") as f:
                w = csv.DictWriter(f, fieldnames=list(satirlar[0].keys()))
                w.writeheader()
                w.writerows(satirlar)
    yuk = [k for k in kayitlar if k["t"] <= yuk_bitis]
    soguma = [k for k in kayitlar if k["t"] > yuk_bitis]
    def ilk_zaman(esik):
        x = next((k["t"] for k in yuk if k["sicaklik"] >= esik), None)
        return f"{x:.0f} sn" if x is not None else "ulaşılmadı"
    s = [f"# Isı Testi — {datetime.now():%d.%m.%Y %H:%M}", "",
         f"- Model: {model} | Yük süresi: {yuk_bitis:.0f} sn (hedef {arg.sure} sn) | Güvenlik sınırı: {arg.sinir}°C",
         f"- Durma nedeni: **{durma_nedeni}**", ""]
    if yuk:
        sic = [k["sicaklik"] for k in yuk]
        s += ["## GPU (yük sırasında)", "",
              f"- Sıcaklık: başlangıç {sic[0]}°C → en yüksek **{max(sic)}°C** → yük sonu {sic[-1]}°C",
              f"- 80°C'ye ulaşma: {ilk_zaman(80)} | 83°C (kart hedefi): {ilk_zaman(83)}",
              f"- Fan: ortalama %{statistics.mean(k['fan'] for k in yuk):.0f}, en yüksek %{max(k['fan'] for k in yuk):.0f}",
              f"- Güç: ortalama {statistics.mean(k['guc'] for k in yuk):.0f} W, en yüksek {max(k['guc'] for k in yuk):.0f} W",
              f"- SM saat hızı (kullanım > %50 iken): "
              + (lambda h: f"ortalama {statistics.mean(h):.0f} MHz, en düşük {min(h)} MHz" if h else "-")(
                  [k["saat_sm"] for k in yuk if k["kullanim"] > 50]),
              f"- Görülen yavaşlama nedenleri: {gorulen_nedenler(yuk)}",
              ""]
    if soguma:
        s += [f"## Soğuma", "", f"- {arg.soguma} sn sonra: {soguma[-1]['sicaklik']}°C, fan %{soguma[-1]['fan']:.0f}", ""]
    if len(istekler) >= 2:
        n = max(1, len(istekler) // 3)
        bas, son = istekler[:n], istekler[-n:]
        ort = lambda xs, k: statistics.mean(x[k] for x in xs)
        dusus = (1 - ort(son, "pp_hiz") / ort(bas, "pp_hiz")) * 100 if ort(bas, "pp_hiz") else 0
        s += ["## Hız (ısınmanın etkisi)", "",
              f"- İstek sayısı: {len(istekler)} | ortalama girdi {ort(istekler, 'girdi_token'):.0f} token",
              f"- İlk üçte bir: girdi okuma {ort(bas, 'pp_hiz'):.0f} tok/s, cevap {ort(bas, 'tg_hiz'):.1f} tok/s",
              f"- Son üçte bir: girdi okuma {ort(son, 'pp_hiz'):.0f} tok/s, cevap {ort(son, 'tg_hiz'):.1f} tok/s",
              f"- Isınmayla girdi okuma hızındaki değişim: **%{-dusus:+.1f}**", ""]
    (klasor / f"isi_testi_{zaman}_ozet.md").write_text("\n".join(s) + "\n", encoding="utf-8")
    print("\n".join(s))
    logger.info(f"Kayıtlar: veri/degerlendirme/isi_testi_{zaman}*.csv / _ozet.md")


if __name__ == "__main__":
    main()
