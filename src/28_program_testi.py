"""
28_program_testi.py — 24.12.2026 belge eklemesinin ARAMA ölçümü (dil modeli kullanılmaz, canlıya dokunmaz).

İki soru: (1) 140 program sayfası eklenince eski soruların doğru kaynağı hâlâ bulunuyor mu? (geliştirme kümesi, 420 sorgu)
          (2) Yeni konular (ALES, dil, alan içi, ders, ücret, TOEFL) bulunuyor mu? (test_seti/program_sorulari.jsonl)
Yeni veri, "ilk 10 adayda en fazla kaç program parçası olsun" ayarının (rag.en_fazla_program_parcasi) birkaç değeriyle denenir.

Kullanım:  python src/28_program_testi.py --eski ~/fbe-rag/proje/veri/indeks --sinirlar 0:0,4:3      Son satır: "PROGRAM TESTİ BİTTİ"
"""
import argparse
import csv
import importlib
import json
import re
from pathlib import Path

import numpy as np

from ortak import PROJE_KOKU, VERI, ayarlari_yukle, log_kur
from rag_ortak import Indeks, ModelIstemcisi, indeks_ayarla

ix = importlib.import_module("05_indeks")
sor = importlib.import_module("06_sor")
CIKTI = VERI / "degerlendirme"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--eski", required=True); ap.add_argument("--sinirlar", default="4:3")
    arg = ap.parse_args()
    ayarlar, log = ayarlari_yukle(), log_kur("28_program_testi")
    ist = ModelIstemcisi(ayarlar); r = ayarlar["rag"]; em = r["embedding_modeli"]; esik = float(r["kapsam_esigi"]["reranker_esigi"])
    e = Path(arg.eski).expanduser()
    oku = lambda p: [json.loads(s) for s in p.read_text(encoding="utf-8").splitlines() if s.strip()]
    eski = Indeks(np.load(e / "vektorler.npy"), oku(e / "parcalar.jsonl"), json.loads((e / "indeks_bilgisi.json").read_text(encoding="utf-8")))
    yeni = ix.indeks_getir(ist, ayarlar, log)
    for i in (eski, yeni): indeks_ayarla(i, ayarlar, ist, reranker_zorunlu=True)
    log.info(f"eski {len(eski.parcalar)} parça, yeni {len(yeni.parcalar)} parça ({sum(yeni._program)} program parçası)")
    sorular, kd, kaynak = ix.test_setini_oku(ix.TEST_SETI, "gelistirme")
    Q = [(s, str(s[k])) for s in sorular for k in ("Ana Soru", "Alternatif İfade 1", "Alternatif İfade 2") if s.get(k)]
    P = oku(PROJE_KOKU / "test_seti" / "program_sorulari.jsonl")
    vq, vk, vp = ist.gom([m for _, m in Q], em), ist.gom([str(s["Soru"]) for s in kd], em), ist.gom([p["soru"] for p in P], em)
    onb = ix.RerankOnbellek(ist, log); T, sira = [], {}
    varyant = [("ESKİ (canlıdaki)", eski, (0, 0))] + [(f"YENİ, sınır {s}", yeni, tuple(map(int, s.split(":")))) for s in arg.sinirlar.split(",")]
    try:
        for ad, ind, sinir in varyant:
            ind.program_siniri, ind.ucret_siniri = sinir; es = ix.Eslestirici(ind, kaynak, ayarlar); R, giden = [], 0
            for (s, m), v in zip(Q, vq):
                g, md = ix.kaynak_gruplari(s.get("Kaynak Belge")), ix.beklenen_maddeler(s.get("Madde / Fıkra"))
                son = ind.ara(v, 5, sorgu_metni=m, puan_ver=onb); x = ix.siralar_bul(son, g, md, es)
                k = sor.dinamik_kes(son, ind.son_rerank_puanlari, r.get("dinamik_k")); giden += all(a and a <= len(k) for a in x)
                R.append((max(x) if all(x) else None, [p["baslik"][:45] + (f" Md{p['madde_no']}" if p.get("madde_no") else "") for _, p in son[:3]]))
            ret = 0
            for s, v in zip(kd, vk):
                ind.ara(v, 5, sorgu_metni=str(s["Soru"]), puan_ver=onb); ret += ind.son_rerank_puanlari[0] < esik
            pr = []
            for p, v in zip(P, vp):
                son = ind.ara(v, 5, sorgu_metni=p["soru"], puan_ver=onb); k = sor.dinamik_kes(son, ind.son_rerank_puanlari, r.get("dinamik_k"))
                w = next((i for i, (_, c) in enumerate(son, 1) if all(re.search(t, c["metin"]) for t in p["kanit"])), None)
                pr.append((w, bool(w and w <= len(k)), ind.son_rerank_puanlari[0] >= esik, [c["baslik"][:50] for _, c in son[:3]]))
            h = lambda n: 100 * sum(bool(a and a <= n) for a, _ in R) / len(R)
            T.append((ad, h(1), h(3), h(5), sum(1 / a for a, _ in R if a) / len(R), 100 * giden / len(R), f"{ret}/{len(kd)}",
                      sum(a == 1 for a, *_ in pr), sum(bool(a) for a, *_ in pr), sum(b for _, b, *_ in pr)))
            sira[ad] = (R, pr); onb.kaydet(); log.info(f"{ad} ölçüldü")
    finally:
        onb.kaydet()
    s = ["", f"{'':20s} | ESKİ SORULAR ({len(Q)} sorgu): Hit@1  Hit@3  Hit@5   MRR  modele giden | kapsam dışı ret | YENİ KONULAR ({len(P)} soru): 1. sırada  ilk 5'te  modele giden"]
    s += [f"{a:20s} | {'':28s} {b:5.1f}  {c:5.1f}  {d:5.1f}  {f:.3f}  {g:5.1f}        | {k:15s} | {'':26s} {l:6d}  {m:8d}  {n:8d}" for a, b, c, d, f, g, k, l, m, n in T]
    ilk = varyant[0][0]
    with open(CIKTI / "program_testi_detay.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f); w.writerow(["varyant", "tür", "id", "soru", "eski sıra", "yeni sıra", "beklenen", "yeni ilk 3"])
        for ad, _, _ in varyant[1:]:
            for (q, m), a, b in zip(Q, sira[ilk][0], sira[ad][0]):
                if a[0] != b[0]: w.writerow([ad, "eski soru", q["ID"], m, a[0], b[0], q.get("Kaynak Belge"), " | ".join(b[1])])
            for p, a, b in zip(P, sira[ilk][1], sira[ad][1]): w.writerow([ad, "yeni konu", p["id"], p["soru"], a[0], b[0] if b[2] else f"{b[0]} (RET)", "", " | ".join(b[3])])
            k = sum(bool(a[0]) and not b[0] for a, b in zip(sira[ilk][0], sira[ad][0])); z = sum(bool(b[0]) and not a[0] for a, b in zip(sira[ilk][0], sira[ad][0]))
            s.append(f"{ad}: eski sorularda ilk 5'e yeni giren {z}, ilk 5'ten düşen {k}")
            s += [f"     düştü {q['ID']} ({a[0]}. sıradan) {m[:80]} → {' | '.join(b[1])}" for (q, m), a, b in zip(Q, sira[ilk][0], sira[ad][0]) if a[0] and not b[0]]
            s += [f"     yeni konu bulunamadı {p['id']} {p['soru'][:80]} → {' | '.join(b[3])}" for p, b in zip(P, sira[ad][1]) if not b[0]]
    (CIKTI / "program_testi.txt").write_text("\n".join(s) + "\n", encoding="utf-8")
    print("\n".join(s))
    e, y = T[0], T[-1]                         # canlıya geçiş kapısı: arama geriledi mi
    if y[5] < e[5] - 0.5 or y[8] < len(P) - 2:
        print(f"HATA: arama geriledi (modele giden {e[5]:.1f} → {y[5]:.1f}, yeni konular {y[8]}/{len(P)}); canlıya alınmamalı"); raise SystemExit(3)
    print("PROGRAM TESTİ BİTTİ")


if __name__ == "__main__":
    main()
