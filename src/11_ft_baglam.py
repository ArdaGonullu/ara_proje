"""
11_ft_baglam.py — FINE-TUNING ÖRNEKLERİ İÇİN BAĞLAM ÜRETİMİ (F1 pilot / F2)

  python src/11_ft_baglam.py --girdi veri/ft/pilot_sorular.jsonl --cikti veri/ft/pilot_baglam.jsonl

Her soru için ÜRETİMDEKİ arama hattını birebir çalıştırır (bge-m3 + BM25 + sözlük + reranker + eşik + dinamik parça)
ve modelin çalışırken göreceği girdinin aynısını kaydeder. Cevap üretilmez (cevaplar ayrı yazılır).

Girdi (jsonl, satır başına bir soru):
  {"ft_id": "P0001", "soru": "...", "tur": "normal|altin_yok|kapsam_disi|zaman|belirsiz",
   "altin": ["<chunk_id>", ...],            # doğru cevabın dayandığı parça(lar) (kapsam_disi için boş olabilir)
   "tarih": "2026-11-28"}                   # isteğe bağlı: sistem talimatındaki "bugünün tarihi" (yoksa bugün)
tur = "altin_yok": altın parçalar bağlamdan bilerek çıkarılır (model "kaynaklarda yok" demeyi öğrensin).

Çıktı (jsonl): girdi alanları +
  sistem, kullanici              → /chat/completions'a giden mesajlar (üretimle aynı)
  prompt                         → llama-server /apply-template çıktısı (modelin gördüğü ham metin; eğitimde bu kullanılır)
  parcalar                       → bağlamdaki parçalar [{chunk_id, baslik, metin, rr}] (sıra = bağlamdaki sıra)
  altin_baglamda / altin_sira    → altın parça bağlamda mı, kaçıncı sırada
  esik_alti                      → en iyi reranker puanı kapsam eşiğinin altında mı (üretimde model hiç çağrılmaz → eğitime girmez)
  yasak_en_yakin                 → geliştirme/kilitli kümedeki en benzer soru ve bge-m3 kosinüsü (sızıntı kontrolü)
Ayrıca ilk çalıştırmada veri/ft/sablon_kontrol.json: şablonun asistan cevabını nasıl kapattığını ve /apply-template'in
gerçek sohbet isteğiyle aynı token sayısını verip vermediğini gösteren kontrol (Claude inceler).
Kilitli/geliştirme kümesine dokunmaz.
"""
import argparse
import json
import sys
from datetime import datetime
from importlib import import_module

from ortak import VERI, ayarlari_yukle, log_kur
from rag_ortak import BaglantiHatasi, Indeks, ModelIstemcisi, indeks_ayarla

sor = import_module("06_sor")
deg = import_module("05_indeks")


def yasak_sorular():
    """Geliştirme + kilitli kümenin bütün soruları (ana + alternatif ifadeler) — YALNIZCA sızıntı kontrolü için."""
    import openpyxl
    wb = openpyxl.load_workbook(deg.TEST_SETI, read_only=True)
    out = []
    for ws in wb.worksheets:
        rows = list(ws.iter_rows(values_only=True))
        if not rows or "ID" not in rows[0]:
            continue
        h = list(rows[0])
        for r in rows[1:]:
            if not r or not r[h.index("ID")]:
                continue
            for sut in ("Ana Soru", "Alternatif İfade 1", "Alternatif İfade 2", "Soru"):
                if sut in h and r[h.index(sut)]:
                    out.append((str(r[h.index("ID")]), str(r[h.index(sut)])))
    return out


def sablon(istemci, taban, mesajlar):
    return istemci._istek("/apply-template", {"messages": mesajlar}, adres=taban).json()["prompt"]


def token_say(istemci, taban, metin):
    return len(istemci._istek("/tokenize", {"content": metin, "add_special": True}, adres=taban).json()["tokens"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--girdi", required=True)
    ap.add_argument("--cikti", required=True)
    ap.add_argument("--aday", type=int, default=10, help="altin_yok için kaç aday içinden süzülecek")
    ap.add_argument("--genis", type=int, default=0, help="beklenen cevap yazımı için: dinamik kesme YOK, ilk K parça (ör. 10)")
    ap.add_argument("--ek-yasak", default=None, help="ek sızıntı listesi (jsonl: id, soru) — ör. gerçek soru değerlendirme kümesi")
    a = ap.parse_args()

    ayarlar = ayarlari_yukle()
    logger = log_kur("11_ft_baglam")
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
    ke = r.get("kapsam_esigi") or {}
    esik = float(ke["reranker_esigi"]) if ke.get("yontem") == "reranker" else None
    surum = r.get("talimat_surumu", "v1")
    kimlikler = {p["chunk_id"] for p in indeks.parcalar}

    sorular = [json.loads(s) for s in open(VERI.parent / a.girdi, encoding="utf-8") if s.strip()]
    logger.info(f"{len(sorular)} soru | model {model} | talimat {surum} | eşik {esik} | dinamik_k {r.get('dinamik_k')}")
    eksik = [(s["ft_id"], c) for s in sorular for c in s.get("altin", []) if c not in kimlikler]
    if eksik:
        logger.warning(f"İndekste olmayan altın parça kimlikleri: {eksik[:10]} (toplam {len(eksik)})")

    # --- Şablon kontrolü (bir kez): asistan cevabı nasıl kapanıyor, /apply-template gerçek istekle aynı mı?
    sistem_ornek = sor.sistem_talimati(surum)
    m1 = [{"role": "system", "content": sistem_ornek}, {"role": "user", "content": "KAYNAKLAR:\n\n[1] deneme\n\nSORU: deneme?"}]
    p1 = sablon(istemci, taban, m1)
    p2 = sablon(istemci, taban, m1 + [{"role": "assistant", "content": "§§CEVAP§§"},
                                       {"role": "user", "content": "§§İKİNCİ§§"}])
    y = istemci._istek("/chat/completions", {"model": model, "messages": m1, "max_tokens": 1, "temperature": 0,
                                             "stream": False, **istemci.ek_parametreler}).json()
    tm = y.get("timings") or {}
    kontrol = {"prompt_yalniz": p1, "prompt_cevapli": p2,
               "apply_template_token": token_say(istemci, taban, p1),
               "gercek_istek_token": (tm.get("prompt_n") or 0) + (tm.get("cache_n") or 0),
               "not": "prompt_cevapli içinde §§CEVAP§§'den sonra §§İKİNCİ§§'ye kadar olan kısım = cevabı kapatan dizgi"}
    (VERI / "ft").mkdir(parents=True, exist_ok=True)
    json.dump(kontrol, open(VERI / "ft" / "sablon_kontrol.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    logger.info(f"Şablon kontrolü: apply-template {kontrol['apply_template_token']} token, gerçek istek "
                f"{kontrol['gercek_istek_token']} token (aynı olmalı) → veri/ft/sablon_kontrol.json")

    # --- Sızıntı kontrolü: geliştirme + kilitli kümenin bütün soru ifadeleri (bge-m3)
    import numpy as np
    yasak = yasak_sorular()
    if a.ek_yasak:
        ek = [json.loads(s) for s in open(VERI.parent / a.ek_yasak, encoding="utf-8") if s.strip()]
        yasak += [(str(x["id"]), str(x["soru"])) for x in ek]
    yv = np.array([x for i in range(0, len(yasak), 64)
                   for x in istemci.gom([q for _, q in yasak[i:i + 64]], r["embedding_modeli"])], dtype=np.float32)
    yv /= np.linalg.norm(yv, axis=1, keepdims=True)
    logger.info(f"Sızıntı kontrolü için {len(yasak)} yasak soru ifadesi gömüldü")

    sayac = {"yazildi": 0, "esik_alti": 0, "altin_disarida": 0, "yasak_0.85+": 0}
    with open(VERI.parent / a.cikti, "w", encoding="utf-8") as f:
        for no, s in enumerate(sorular, 1):
            soru = s["soru"]
            altin = set(s.get("altin", []))
            v = istemci.gom([soru], r["embedding_modeli"])[0]
            vn = np.asarray(v, dtype=np.float32); vn /= np.linalg.norm(vn)
            benz = yv @ vn; j = int(benz.argmax())
            yasak_en_yakin = {"id": yasak[j][0], "soru": yasak[j][1], "kosinus": round(float(benz[j]), 3)}
            k = a.genis or (a.aday if s.get("tur") == "altin_yok" else r["getirilecek_parca"])
            sonuclar = indeks.ara(v, k, sorgu_metni=soru)
            rr = list(getattr(indeks, "son_rerank_puanlari", None) or [])
            if s.get("tur") == "altin_yok":
                tut = [i for i, (_, p) in enumerate(sonuclar) if p["chunk_id"] not in altin]
                sonuclar = [sonuclar[i] for i in tut][:r["getirilecek_parca"]]
                rr = [rr[i] for i in tut][:r["getirilecek_parca"]] if rr else rr
            en_iyi_rr = rr[0] if rr else None
            esik_alti = bool(esik is not None and en_iyi_rr is not None and en_iyi_rr < esik)
            if a.genis: sonuclar, rr = sonuclar[:a.genis], rr[:a.genis]
            else: sonuclar = sor.dinamik_kes(sonuclar, rr, r.get("dinamik_k"))
            baglam = sor.baglam_olustur(sonuclar, bool(r.get("tarih_notu")), bool(r.get("tarih_etiketi")))
            tarih = datetime.strptime(s["tarih"], "%Y-%m-%d") if s.get("tarih") else None
            sistem = sor.sistem_talimati(surum, tarih)
            kullanici = f"KAYNAKLAR:\n\n{baglam}\n\nSORU: {soru}"
            mesajlar = [{"role": "system", "content": sistem}, {"role": "user", "content": kullanici}]
            idler = [p["chunk_id"] for _, p in sonuclar]
            sira = next((i + 1 for i, c in enumerate(idler) if c in altin), None)
            kayit = {**s, "sistem": sistem, "kullanici": kullanici, "prompt": sablon(istemci, taban, mesajlar),
                     "parcalar": [{"chunk_id": p["chunk_id"], "baslik": p["baglam_basligi"], "metin": p["metin"],
                                   "rr": round(rr[i], 3) if i < len(rr) else None} for i, (_, p) in enumerate(sonuclar)],
                     "en_iyi_rr": round(en_iyi_rr, 3) if en_iyi_rr is not None else None,
                     "esik_alti": esik_alti, "altin_baglamda": sira is not None, "altin_sira": sira,
                     "yasak_en_yakin": yasak_en_yakin}
            f.write(json.dumps(kayit, ensure_ascii=False) + "\n")
            sayac["yazildi"] += 1
            sayac["esik_alti"] += esik_alti
            sayac["yasak_0.85+"] += yasak_en_yakin["kosinus"] >= 0.85
            sayac["altin_disarida"] += bool(s.get("tur") not in ("altin_yok", "kapsam_disi") and altin and sira is None)
            if no % 25 == 0 or no == len(sorular):
                logger.info(f"[{no}/{len(sorular)}] {sayac}")
    logger.info(f"FT BAĞLAM BİTTİ → {a.cikti} | {sayac}")


if __name__ == "__main__":
    main()
