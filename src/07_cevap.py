"""
07_cevap.py — CEVAP KALİTESİ ÖLÇÜMÜ İÇİN TOPLU CEVAPLAMA

  python src/07_cevap.py --duzen rag5                 -> o an çalışan modelle geliştirme kümesini cevaplar
  python src/07_cevap.py --duzen rag5,rag3,ragsiz     -> üç düzen art arda
  python src/07_cevap.py --duzen rag5 --sinir 5       -> hızlı deneme: ilk 5 soru + ilk 2 kapsam dışı

Düzenler:
  rag5   : arama (hibrit + reranker) → en ilgili 5 parça + soru → model
  rag3   : aynı, 3 parça (daha kısa girdi → daha hızlı)
  ragsiz : arama yok; model soruyu yalnızca kendi bilgisiyle cevaplar (temel çizgi)

Model: 8080'de o an hangi model çalışıyorsa o kullanılır (sunucudan sorulur). Model değiştirmek için:
  ~/fbe-rag/llama/durdur.sh sohbet && SOHBET_MODEL=cosmos-t1 ~/fbe-rag/llama/baslat.sh

Çıktı: veri/degerlendirme/cevaplar/<küme>_<model>_<düzen>.jsonl — her satır bir soru (cevap, kaynaklar,
süre, token sayıları, aramanın doğru kaynağı bulup bulmadığı). Yarıda kalırsa aynı komut kaldığı yerden
devam eder. Puanlama ayrı yapılır (cevaplar Beklenen Cevap ile karşılaştırılır).
"""
import argparse
import copy
import json
import re
import sys
import time
from datetime import datetime
from importlib import import_module
from pathlib import Path

from ortak import VERI, ayarlari_yukle, log_kur
from rag_ortak import BaglantiHatasi, Indeks, ModelIstemcisi, dusunmeyi_temizle, indeks_ayarla

sor = import_module("06_sor")
deg = import_module("05_indeks")

CIKTI = VERI / "degerlendirme" / "cevaplar"
DUZENLER = {"rag5": 5, "rag3": 3, "ragsiz": 0}
RAGSIZ_TALIMAT = """Sen Yıldız Teknik Üniversitesi (YTÜ) Fen Bilimleri Enstitüsü öğrencilerinin idari sorularını yanıtlayan bir bilgi asistanısın. Soruyu kendi bilginle cevapla.

KURALLAR:
1. Emin olmadığın bir bilgiyi uydurma; bilmiyorsan "Bu konuda kesin bilgim yok, lütfen Enstitü ile iletişime geçin." yaz.
2. Soru Fen Bilimleri Enstitüsü ile ilgili değilse cevap verme ve bunu kısaca belirt.
3. Kısa ve öz yaz: en fazla 6 madde ya da 150 kelime. Selamlaşma veya giriş cümlesi kurma.
4. Soruda yanlış bir bilgi varsa önce bunu düzelt.
5. Her zaman Türkçe cevap ver."""


def guvenli_ad(s):
    s = str(s).lower().translate(str.maketrans("çğıöşüİ", "cgiosui"))
    return re.sub(r"[^0-9a-z.]+", "-", s).strip("-")


def ragsiz_cevapla(soru, istemci, model):
    t0 = time.time()
    parcalar, kullanim, ilk = [], None, None
    for p in istemci.sohbet(model, [{"role": "system", "content": RAGSIZ_TALIMAT},
                                    {"role": "user", "content": soru}]):
        if isinstance(p, dict):
            kullanim = p.get("kullanim")
            continue
        if ilk is None:
            ilk = time.time() - t0
        parcalar.append(p)
    return {"cevap": "".join(parcalar).strip(), "kaynaklar": [], "sure": time.time() - t0, "ilk_token": ilk,
            "kapsam_disi": False, "en_iyi_skor": None, "kullanim": kullanim}


def main():
    ap = argparse.ArgumentParser(description="Cevap kalitesi ölçümü için toplu cevaplama")
    ap.add_argument("--duzen", default="rag5", help="Virgülle: rag5, rag3, ragsiz")
    ap.add_argument("--kume", choices=["gelistirme", "kilitli", "tumu"], default="gelistirme")
    ap.add_argument("--final", action="store_true", help="Kilitli kümeye izin ver (yalnızca final ölçümü)")
    ap.add_argument("--model", help="Beklenen model adı (verilirse sunucudaki modelle eşleşmeli)")
    ap.add_argument("--sinir", type=int, help="Hızlı deneme: ilk N soru (+ en fazla 2 kapsam dışı)")
    ap.add_argument("--idler", help="Yalnızca bu dosyadaki soru ID'leri (satır başına bir ID; # sonrası yorum)")
    ap.add_argument("--en-fazla-token", type=int, help="Cevap başına en fazla token (düşünme dahil; varsayılan 600)")
    ap.add_argument("--dusunme", action="store_true",
                    help="Düşünmeyi kapatan mesaj eklerini (ör. /no_think) gönderme; sunucu DUSUNME_BUTCE=-1 ile açılmalı")
    ap.add_argument("--etiket", help="Çıktı dosya adına eklenecek etiket (ör. dusunme)")
    ap.add_argument("--talimat", choices=["v1", "v1k", "v1kt", "v1kt_kisa", "v1kt_sade", "v2", "v3"], help="Sistem talimatı sürümü (verilmezse config: rag.talimat_surumu)")
    ap.add_argument("--reranker-aday", type=int, help="Reranker aday sayısı (verilmezse config: rag.reranker.aday_sayisi)")
    ap.add_argument("--dinamik-k", help='Dinamik parça sayısı, ör. "goreli:3" (verilmezse config: rag.dinamik_k)')
    ap.add_argument("--tarih-notu", action="store_true", help="Tarihli parçalara 'kaç ay önce yayımlandı' notu ekle")
    ap.add_argument("--ornekli", action="store_true", help="Talimata 2 örnek cevap ekle (few-shot)")
    ap.add_argument("--sicaklik", type=float, help="Örnekleme sıcaklığı (verilmezse config: rag.sicaklik, 0.1)")
    ap.add_argument("--ayar", action="append", default=[], metavar="ANAHTAR=DEĞER",
                    help='rag ayarını geçersiz kıl, ör. --ayar komsu_parca=true --ayar reranker.eski_ceza=3 (tekrarlanabilir)')
    ap.add_argument("--esik", choices=["kosinus", "reranker"],
                    help="Kapsam dışı eşiği yöntemi (verilmezse config: rag.kapsam_esigi.yontem)")
    ap.add_argument("--test-seti", default=str(deg.TEST_SETI))
    arg = ap.parse_args()
    if arg.kume != "gelistirme" and not arg.final:
        print("Kilitli küme yalnızca final ölçümünde kullanılır; gerçekten finalse --final ekleyin.")
        sys.exit(2)
    duzenler = [d.strip() for d in arg.duzen.split(",")]
    for d in duzenler:
        if d not in DUZENLER:
            print(f"Bilinmeyen düzen: {d} (seçenekler: {', '.join(DUZENLER)})")
            sys.exit(2)

    ayarlar = ayarlari_yukle()
    if arg.talimat:
        ayarlar["rag"]["talimat_surumu"] = arg.talimat
    if arg.esik:
        ayarlar["rag"].setdefault("kapsam_esigi", {})["yontem"] = arg.esik
    if arg.reranker_aday is not None:
        ayarlar["rag"].setdefault("reranker", {})["aday_sayisi"] = arg.reranker_aday
    if arg.dinamik_k:
        ayarlar["rag"]["dinamik_k"] = arg.dinamik_k
    if arg.tarih_notu:
        ayarlar["rag"]["tarih_notu"] = True
    if arg.ornekli:
        ayarlar["rag"]["ornekli_talimat"] = True
    if arg.sicaklik is not None:
        ayarlar["rag"]["sicaklik"] = arg.sicaklik
    import yaml
    for a in arg.ayar:
        anahtar, _, deger = a.partition("=")
        hedef = ayarlar["rag"]
        parcalar_ = anahtar.strip().split(".")
        for k_ in parcalar_[:-1]:
            hedef = hedef.setdefault(k_, {})
        hedef[parcalar_[-1]] = yaml.safe_load(deger)
    rg = ayarlar["rag"]
    ayar_ozeti = {"ek": arg.ayar or None, "reranker_aday": (rg.get("reranker") or {}).get("aday_sayisi"), "dinamik_k": rg.get("dinamik_k"),
                  "tarih_notu": bool(rg.get("tarih_notu")), "ornekli": bool(rg.get("ornekli_talimat")),
                  "sicaklik": rg.get("sicaklik", 0.1)}
    talimat = ayarlar["rag"].get("talimat_surumu", "v1")
    esik_yontemi = (ayarlar["rag"].get("kapsam_esigi") or {}).get("yontem", "kosinus")
    logger = log_kur("07_cevap")
    istemci = ModelIstemcisi(ayarlar)
    if arg.en_fazla_token:
        istemci.varsayilan_token = arg.en_fazla_token
    if arg.dusunme:
        istemci.mesaj_sonu_ekleri = {}
    try:
        sunulan = istemci.modeller()
    except BaglantiHatasi as e:
        logger.error(str(e))
        sys.exit(1)
    if not sunulan:
        logger.error("Sohbet sunucusu model listesi boş döndü.")
        sys.exit(1)
    model = sunulan[0]
    if arg.model and arg.model != model:
        logger.error(f"Sunucuda '{model}' çalışıyor ama --model '{arg.model}' istendi. Önce modeli değiştirin.")
        sys.exit(1)

    indeks = Indeks.yukle()
    if indeks is None or not indeks.guncel_mi():
        logger.error("İndeks yok ya da parçalardan eski. Önce: python src/05_indeks.py --kontrol")
        sys.exit(1)
    indeks_ayarla(indeks, ayarlar, istemci, reranker_zorunlu=True)
    sorular, kapsam_disi, kaynaklar = deg.test_setini_oku(Path(arg.test_seti), arg.kume)
    if arg.sinir:
        sorular, kapsam_disi = sorular[:arg.sinir], kapsam_disi[:2]
    if arg.idler:
        istenen = {x.split("#")[0].strip() for x in Path(arg.idler).read_text(encoding="utf-8").splitlines()} - {""}
        sorular = [s for s in sorular if s["ID"] in istenen]
        kapsam_disi = [s for s in kapsam_disi if s["ID"] in istenen]
        eksik = istenen - {s["ID"] for s in sorular + kapsam_disi}
        if eksik:
            logger.warning(f"--idler: bu kümede bulunamayan ID'ler atlandı: {', '.join(sorted(eksik))}")
    es = deg.Eslestirici(indeks, kaynaklar, ayarlar)
    gorevler = [("kapsam_ici", s, str(s["Ana Soru"])) for s in sorular] + \
               [("kapsam_disi", s, str(s["Soru"])) for s in kapsam_disi]
    CIKTI.mkdir(parents=True, exist_ok=True)
    logger.info(f"Model: {model} | düzen: {', '.join(duzenler)} | küme: {arg.kume} | "
                f"{len(sorular)} kapsam içi + {len(kapsam_disi)} kapsam dışı soru | en fazla "
                f"{istemci.varsayilan_token} token{' | düşünme açık' if arg.dusunme else ''} | talimat {talimat} | "
                f"eşik: {esik_yontemi} | {ayar_ozeti}")

    for duzen in duzenler:
        k = DUZENLER[duzen]
        ek = (f"_{guvenli_ad(arg.etiket)}" if arg.etiket else "") + ("_deneme" if arg.sinir else "")
        dosya = CIKTI / f"{arg.kume}_{guvenli_ad(model)}_{duzen}{ek}.jsonl"
        yapilan = set()
        if dosya.exists():
            # Elektrik kesintisi vb. ile yarım yazılmış son satır olabilir: sağlam satırlar tutulur, bozuk olan atılır
            saglam = []
            for x in dosya.read_text(encoding="utf-8").splitlines():
                if not x.strip():
                    continue
                try:
                    yapilan.add(json.loads(x)["id"])
                    saglam.append(x)
                except (json.JSONDecodeError, KeyError):
                    logger.warning(f"{dosya.name}: yarım kalmış bir satır atıldı (o soru yeniden cevaplanacak)")
            dosya.write_text("".join(s + "\n" for s in saglam), encoding="utf-8")
            if yapilan:
                logger.info(f"{dosya.name}: {len(yapilan)} soru zaten cevaplanmış, kalanlardan devam ediliyor")
        ay = copy.deepcopy(ayarlar)
        sureler = []
        with open(dosya, "a", encoding="utf-8") as f:
            for no, (tur, s, soru) in enumerate(gorevler, 1):
                sid = s["ID"]
                if sid in yapilan:
                    continue
                try:
                    if k:
                        c = sor.cevapla(soru, istemci, indeks, ay, model, yazdir=False, parca_sayisi=k)
                    else:
                        c = ragsiz_cevapla(soru, istemci, model)
                except BaglantiHatasi as e:
                    logger.error(f"{sid}: {e} — durduruldu; aynı komutla kaldığı yerden devam edilebilir")
                    sys.exit(1)
                cevap, dusunme = dusunmeyi_temizle(c["cevap"])
                bulundu = None
                if tur == "kapsam_ici" and k and not c["kapsam_disi"]:
                    gr = deg.kaynak_gruplari(s.get("Kaynak Belge"))
                    sir = deg.siralar_bul(c["kaynaklar"], gr, deg.beklenen_maddeler(s.get("Madde / Fıkra")), es)
                    bulundu = "tam" if sir and all(sir) else ("kismi" if any(sir) else "yok")
                kul = c.get("kullanim") or {}
                kayit = {"id": sid, "tur": tur, "soru": soru, "model": model, "duzen": duzen, "cevap": cevap,
                         "dusunme_temizlendi": dusunme, "ret_kalibi_temizlendi": c.get("ret_kalibi_temizlendi", False), "esik_ile_reddedildi": c["kapsam_disi"],
                         "en_iyi_benzerlik": round(c["en_iyi_skor"], 3) if c["en_iyi_skor"] is not None else None,
                         "en_iyi_rr": round(c["en_iyi_rr"], 3) if c.get("en_iyi_rr") is not None else None,
                         "talimat": talimat if k else None, "esik_yontemi": esik_yontemi if k else None,
                         "ayar": ayar_ozeti if k else None, "parca_sayisi": len(c["kaynaklar"]),
                         "yeniden_yazma": c.get("yeniden_yazma"), "cekince": c.get("cekince"),
                         "komsu_eklenen": c.get("komsu_eklenen"),
                         "kaynaklar": [es.kod_etiketi(p) for _, p in c["kaynaklar"]],
                         "kaynak_bulundu": bulundu, "sure": round(c["sure"], 2),
                         "ilk_token": round(c["ilk_token"], 2) if c.get("ilk_token") else None,
                         "girdi_token": kul.get("prompt_tokens"), "cikti_token": kul.get("completion_tokens"),
                         "tarih": datetime.now().isoformat(timespec="seconds")}
                f.write(json.dumps(kayit, ensure_ascii=False) + "\n")
                f.flush()
                sureler.append(c["sure"])
                logger.info(f"[{no}/{len(gorevler)}] {duzen} | {c['sure']:.1f} sn | {sid} | {soru[:50]}"
                            + (" | eşikle reddedildi" if c["kapsam_disi"] else "")
                            + (" | düşünme temizlendi" if dusunme else ""))
        if sureler:
            logger.info(f"{duzen}: {len(sureler)} yeni cevap, ortalama {sum(sureler) / len(sureler):.1f} sn, "
                        f"en uzun {max(sureler):.1f} sn → {dosya.relative_to(VERI.parent)}")
    logger.info("=" * 70)
    logger.info(f"BİTTİ — {model}: {', '.join(duzenler)} düzenleri cevaplandı. Dosyalar: veri/degerlendirme/cevaplar/")
    logger.info("=" * 70)


if __name__ == "__main__":
    main()
