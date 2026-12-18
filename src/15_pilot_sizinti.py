"""Pilot adaylarının sızıntı kontrolü (bge-m3 kosinüs) — yalnızca gömme sunucusu gerekir, yazım/arama yok.

Her pilot sorusu için: (1) geliştirme + kilitli + gerçek değerlendirme (R001–R100) sorularına en yakın kosinüs
(F2 eşiği: >= 0,80 ise ATILIR); (2) F2'nin 2.000 sorusuna en yakın kosinüs (yalnızca bilgi: >= 0,90 ise yinelenen konu).
Çıktı: jsonl (ft_id, yasak_en_yakin, f2_en_yakin) + özet log.
"""
import argparse
import json
from importlib import import_module

import numpy as np

from ortak import VERI, ayarlari_yukle, log_kur
from rag_ortak import ModelIstemcisi

yasak_sorular = import_module("11_ft_baglam").yasak_sorular


def gom(istemci, model, metinler):
    v = np.array([x for i in range(0, len(metinler), 64) for x in istemci.gom(metinler[i:i + 64], model)], dtype=np.float32)
    return v / np.linalg.norm(v, axis=1, keepdims=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--girdi", default="veri/ft/f2/pilot_aday58.jsonl")
    ap.add_argument("--ek-yasak", default="veri/ft/f2/gercek_degerlendirme.jsonl")
    ap.add_argument("--f2", default="veri/ft/f2/f2_sorular.jsonl")
    ap.add_argument("--cikti", default="veri/ft/f2/pilot_sizinti.jsonl")
    a = ap.parse_args()
    logger = log_kur("15_pilot_sizinti")
    ayarlar = ayarlari_yukle()
    istemci = ModelIstemcisi(ayarlar)
    model = ayarlar["rag"]["embedding_modeli"]
    oku = lambda p: [json.loads(s) for s in open(VERI.parent / p, encoding="utf-8") if s.strip()]
    pilot = oku(a.girdi)
    yasak = yasak_sorular() + [(str(x["id"]), str(x["soru"])) for x in oku(a.ek_yasak)]
    f2 = [(x["ft_id"], x["soru"]) for x in oku(a.f2)]
    pv = gom(istemci, model, [x["soru"] for x in pilot])
    yv = gom(istemci, model, [q for _, q in yasak])
    fv = gom(istemci, model, [q for _, q in f2])
    logger.info(f"{len(pilot)} pilot, {len(yasak)} yasak ifade, {len(f2)} F2 sorusu gömüldü")
    sayac = {"yasak>=0.80": 0, "yasak>=0.85": 0, "f2>=0.90": 0}
    with open(VERI.parent / a.cikti, "w", encoding="utf-8") as f:
        for x, v in zip(pilot, pv):
            by = yv @ v; j = int(by.argmax()); bf = fv @ v; k = int(bf.argmax())
            yk = {"id": yasak[j][0], "kosinus": round(float(by[j]), 3)}
            fk = {"id": f2[k][0], "kosinus": round(float(bf[k]), 3)}
            sayac["yasak>=0.80"] += yk["kosinus"] >= 0.80
            sayac["yasak>=0.85"] += yk["kosinus"] >= 0.85
            sayac["f2>=0.90"] += fk["kosinus"] >= 0.90
            f.write(json.dumps({"ft_id": x["ft_id"], "yasak_en_yakin": yk, "f2_en_yakin": fk}, ensure_ascii=False) + "\n")
    logger.info(f"ÖZET: {sayac} (yasak>=0.80 olanlar F2 kuralıyla atılır)")
    print("ÖZET:", sayac)


if __name__ == "__main__":
    main()
