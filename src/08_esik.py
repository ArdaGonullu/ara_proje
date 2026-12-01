"""
08_esik.py — KAPSAM DIŞI EŞİĞİ ÖLÇÜMÜ (D29)

  python src/08_esik.py            -> geliştirme kümesi (ana soru + alternatif ifadeler) + kapsam dışı sorular
                                      + sunucu/esik_ek_kapsam_disi.txt için skorları ölçer

Şu anki eşik, en benzer parçanın embedding (kosinüs) benzerliğine bakıyor (config: rag.benzerlik_esigi). Bu
ölçüm, aynı kararı reranker puanıyla vermenin daha iyi ayırıp ayırmadığını görmek için her sorgu için şunları
kaydeder: en yüksek kosinüs benzerliği, reranker'ın ilk 5 puanı, doğru kaynağın reranker sıralamasındaki yeri.
Sohbet modeli kullanılmaz; yalnızca 8081 (bge-m3) ve 8082 (reranker) gerekir.

Çıktı: veri/degerlendirme/esik_olcumu.jsonl (her satır bir sorgu). Analiz Mac'te/Claude tarafında yapılır.
Kilitli küme kullanılmaz.
"""
import json
import sys
import time
from importlib import import_module
from pathlib import Path

from ortak import PROJE_KOKU, VERI, ayarlari_yukle, log_kur
from rag_ortak import BaglantiHatasi, Indeks, ModelIstemcisi, indeks_ayarla

deg = import_module("05_indeks")
EK_DOSYA = PROJE_KOKU / "sunucu" / "esik_ek_kapsam_disi.txt"
CIKTI = VERI / "degerlendirme" / "esik_olcumu.jsonl"


def main():
    ayarlar = ayarlari_yukle()
    logger = log_kur("08_esik")
    istemci = ModelIstemcisi(ayarlar)
    indeks = Indeks.yukle()
    if indeks is None or not indeks.guncel_mi():
        logger.error("İndeks yok ya da parçalardan eski. Önce: python src/05_indeks.py --kontrol")
        sys.exit(1)
    indeks_ayarla(indeks, ayarlar, istemci, reranker_zorunlu=True)
    onbellek = deg.RerankOnbellek(istemci, logger)
    r = ayarlar["rag"]
    aday = indeks.reranker_aday or 20

    sorular, kapsam_disi, kaynaklar = deg.test_setini_oku(deg.TEST_SETI, "gelistirme")
    es = deg.Eslestirici(indeks, kaynaklar, ayarlar)
    gorevler = []
    for s in sorular:
        for alan, ad in (("Ana Soru", "ana"), ("Alternatif İfade 1", "alt1"), ("Alternatif İfade 2", "alt2")):
            if s.get(alan):
                gorevler.append(("kapsam_ici", s["ID"], ad, str(s[alan]), s))
    for s in kapsam_disi:
        gorevler.append(("kapsam_disi", s["ID"], "ana", str(s["Soru"]), s))
    for i, satir in enumerate(EK_DOSYA.read_text(encoding="utf-8").splitlines(), 1):
        if satir.strip() and not satir.startswith("#"):
            tur, _, soru = satir.partition("|")
            gorevler.append((f"ek_{tur.strip()}", f"E{i:02d}", "ana", soru.strip(), None))
    logger.info(f"{len(gorevler)} sorgu ölçülecek (reranker ilk {aday} aday)")

    t0 = time.time()
    with open(CIKTI, "w", encoding="utf-8") as f:
        for no, (tur, sid, ad, soru, s) in enumerate(gorevler, 1):
            try:
                v = istemci.gom([soru], r["embedding_modeli"])[0]
                sonuc = indeks.ara(v, aday, sorgu_metni=soru, reranker_aday=aday, puan_ver=onbellek)
            except BaglantiHatasi as e:
                onbellek.kaydet()
                logger.error(f"{sid}: {e} — durduruldu")
                sys.exit(1)
            rr = indeks.son_rerank_puanlari or []
            kayit = {"id": sid, "tur": tur, "ifade": ad, "soru": soru,
                     "kosinus": round(indeks.en_iyi_benzerlik(v), 4),
                     "rr": [round(x, 4) for x in rr[:5]],
                     "kosinus_ilk5": [round(c, 4) for c, _ in sonuc[:5]]}
            if s is not None and tur == "kapsam_ici":
                gr = deg.kaynak_gruplari(s.get("Kaynak Belge"))
                sir = deg.siralar_bul(sonuc, gr, deg.beklenen_maddeler(s.get("Madde / Fıkra")), es)
                kayit["dogru_sira"] = sir          # her kaynak grubu için reranker sıralamasındaki yer (yoksa None)
                kayit["dogru_rr"] = [round(rr[x - 1], 4) if x else None for x in sir]
            f.write(json.dumps(kayit, ensure_ascii=False) + "\n")
            if no % 50 == 0:
                onbellek.kaydet()
                logger.info(f"[{no}/{len(gorevler)}] {time.time() - t0:.0f} sn")
    onbellek.kaydet()
    logger.info("=" * 70)
    logger.info(f"EŞİK ÖLÇÜMÜ BİTTİ — {len(gorevler)} sorgu, {time.time() - t0:.0f} sn → "
                f"{CIKTI.relative_to(VERI.parent)}")
    logger.info("=" * 70)


if __name__ == "__main__":
    main()
