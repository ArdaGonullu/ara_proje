"""Model karşılaştırma testi (22.12) — test setinin bütün soruları için ÜRETİMDEKİ girdiyi (talimat + kaynaklar + soru) dosyaya yazar.
Aynı girdi sonra API'deki başka modellere verilir (26_api_cevap.py): değişen tek şey model olur.
Yalnızca embedding (8081) ve reranker (8082) kullanır; sohbet modeline istek ATMAZ, web açık kalabilir. ~5 dk.
Kullanım (🔴 TITAN, proje kökünde, venv açık):  python src/25_api_baglam.py
  --ek dosya.jsonl : test setinde olmayan ek sorular (satır: {"id": "H01", "soru": "..."})
  --sorular dosya.jsonl : test seti yerine YALNIZCA bu sorular (satır: id ya da ft_id + soru); her kayda ilk 10 parçanın kimliği de
                          yazılır ("genis": beklenen cevabı güncellemek için; modele gitmez)
Çıktı: veri/degerlendirme/api_baglam.jsonl     Bitiş satırı: "API BAĞLAM BİTTİ" """
import argparse, json, sys
from datetime import datetime
from importlib import import_module
from pathlib import Path
from ortak import VERI, ayarlari_yukle, log_kur
from rag_ortak import Indeks, ModelIstemcisi, indeks_ayarla
from alan_notu import alan_notlari
sor = import_module("06_sor"); deg = import_module("05_indeks")

ap = argparse.ArgumentParser()
ap.add_argument("--tarih", default="2026-12-19", help="talimattaki 'bugün' (k25'in ölçüldüğü gün; değişmesin ki girdi aynı olsun)")
ap.add_argument("--ek", help="ek sorular (jsonl: id, soru)")
ap.add_argument("--sorular", help="yalnızca bu sorular (jsonl)")
ap.add_argument("--cikti", default="degerlendirme/api_baglam.jsonl")
a = ap.parse_args()
logger = log_kur("25_api_baglam"); ayarlar = ayarlari_yukle(); r = ayarlar["rag"]
istemci = ModelIstemcisi(ayarlar); indeks = Indeks.yukle()
if indeks is None or not indeks.guncel_mi():
    logger.error("İndeks yok ya da parçalardan eski."); sys.exit(1)
indeks_ayarla(indeks, ayarlar, istemci, reranker_zorunlu=True)
esik = float(r["kapsam_esigi"]["reranker_esigi"])
sistem = sor.sistem_talimati(r.get("talimat_surumu", "v1"), datetime.strptime(a.tarih, "%Y-%m-%d"))
G = []
if a.sorular: G = [(x.get("id") or x["ft_id"], "gelistirme", x["soru"], "gercek") for x in map(json.loads, open(a.sorular, encoding="utf-8"))]
for kume in () if a.sorular else ("gelistirme", "kilitli"):
    S, K, _ = deg.test_setini_oku(Path(deg.TEST_SETI), kume)
    G += [(s["ID"], kume, str(s["Ana Soru"]), s.get("Sorunun Kaynağı")) for s in S] + [(s["ID"], kume, str(s["Soru"]), s.get("Sorunun Kaynağı")) for s in K]
if a.ek: G += [(x["id"], "ek", x["soru"], "ek") for x in map(json.loads, open(a.ek, encoding="utf-8"))]
logger.info(f"{len(G)} soru | tarih {a.tarih} | dinamik_k {r.get('dinamik_k')} | eşik {esik}")
with open(VERI / a.cikti, "w", encoding="utf-8") as f:
    for no, (sid, kume, soru, yazar) in enumerate(G, 1):
        v = istemci.gom([soru], r["embedding_modeli"])[0]
        sonuc = indeks.ara(v, r["getirilecek_parca"], sorgu_metni=soru)
        rr = getattr(indeks, "son_rerank_puanlari", None)
        alti = rr[0] < esik
        sonuc = sor.dinamik_kes(sonuc, rr, r.get("dinamik_k"))
        ek = {"notlar": alan_notlari(soru, sonuc, indeks)} if r.get("alan_notu") else {}      # üretimdeki cevapla() ile aynı (24.12)
        kul = f"KAYNAKLAR:\n\n{sor.baglam_olustur(sonuc, bool(r.get('tarih_notu')), bool(r.get('tarih_etiketi')), **ek)}\n\nSORU: {soru}"
        genis = {}
        if a.sorular:
            g10 = indeks.ara(v, 10, sorgu_metni=soru); g_rr = getattr(indeks, "son_rerank_puanlari", None) or []
            genis = {"parcalar": [p["chunk_id"] for _, p in sonuc], "genis": [[p["chunk_id"], round(g_rr[n], 3) if n < len(g_rr) else None] for n, (_, p) in enumerate(g10)]}
        f.write(json.dumps({**genis, "id": sid, "kume": kume, "yazar": yazar, "soru": soru, "sistem": sistem, "kullanici": kul,
                            "parca_sayisi": 0 if alti else len(sonuc), "en_iyi_rr": round(rr[0], 3), "esik_alti": alti,
                            "sabit_cevap": sor.KAPSAM_DISI_CEVABI if alti else None}, ensure_ascii=False) + "\n")
        if no % 25 == 0 or no == len(G): logger.info(f"[{no}/{len(G)}]")
logger.info(f"API BAĞLAM BİTTİ → veri/{a.cikti}")
