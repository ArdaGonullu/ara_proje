"""
web/disa_aktar.py — web kayıtlarını ana sohbete ve ince ayara taşınacak dosyalara çevirir (3. madde).

Kullanım (🔴 TITAN, proje klasöründe, venv açık):
  python web/disa_aktar.py                    # yalnızca dışa aktarma (model sunucusu gerekmez)
  python web/disa_aktar.py --sizinti          # + sızıntı kontrolü (bge-m3, 8081; site açıkken zaten çalışıyor)
  python web/disa_aktar.py --sizinti --haric y01,y02     # ekip denemelerini dışarıda bırak

Veritabanı SALT OKUNUR açılır; site çalışırken güvenle koşar. Ölçüm değildir, siteyi durdurmaya gerek yok.

Çıktı: <KAPI_VERI_DIZINI>/disa_aktarim/<yyyymmdd-hhmm>/   (varsayılan ~/.fbe_kapi; GitHub'a ve proje klasörüne girmez)
  degerlendirmeler.jsonl / .csv  her uzman değerlendirmesi (test + serbest), cevap ve sürüm bilgisiyle
  geri_bildirim.csv              👍/👎 ve yorumlar (öğrencide metin yok)
  ft_adaylari.jsonl              ince ayar adayları — src/11_ft_baglam.py'nin GİRDİ biçiminde (+ "web", "sizinti")
  ft_eksik.jsonl                 değerlendirmesi yarım kalan serbest sorular (ör. K ama "doğrusu" boş)
  ft_elenenler.jsonl             sızıntı (≥ eşik) ya da tekrar nedeniyle elenenler
  ozet.md                        sayılar: kullanım, oranlar, geri bildirim, memur ilerlemesi, sürümler, adaylar

Kurallar:
  • İnce ayar adayları YALNIZCA serbest sorulardan çıkar; test soruları (geliştirme kümesi) asla aday olmaz.
  • Memurun "doğrusu" eğitime doğrudan girmez; "not" alanında cevap yazarına kılavuz olarak gider (F2 yönergesi).
  • Sızıntı: geliştirme + kilitli kümenin bütün soru ifadeleri (11_ft_baglam.yasak_sorular) ile bge-m3 kosinüsü.
    ≥ --esik (0,85) elenir; --sinir (0,80) ile eşik arası "sınırda" işaretlenir. Kilitli kümedeki eşleşmenin
    yalnızca kimliği ve puanı yazılır, metni yazılmaz.
"""
import argparse
import csv
import json
import os
import re
import sqlite3
import statistics
import sys
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime
from importlib import import_module
from pathlib import Path

KLASOR = Path(__file__).resolve().parent
PROJE = KLASOR.parent
sys.path.insert(0, str(KLASOR))
import erisim  # noqa: E402

KOD_ADI = {"D": "Doğru", "K": "Kısmen doğru", "Y": "Yanlış", "U": "Uydurma", "R": "Gereksiz ret"}


# ---------------------------------------------------------------------------
def oku(db_yolu, haric):
    b = sqlite3.connect(f"file:{db_yolu}?mode=ro", uri=True)
    b.row_factory = sqlite3.Row
    sorular = {r["id"]: dict(r) for r in b.execute("SELECT * FROM sorular ORDER BY zaman")}
    degs = [dict(r) for r in b.execute("SELECT * FROM degerlendirme ORDER BY zaman")]
    gb = [dict(r) for r in b.execute("SELECT * FROM geri_bildirim ORDER BY zaman")]
    b.close()
    sorular = {k: v for k, v in sorular.items() if v["kod_id"] not in haric}
    degs = [d for d in degs if d["kod_id"] not in haric and d["soru_id"] in sorular]
    gb = [g for g in gb if g["kod_id"] not in haric and g["soru_id"] in sorular]
    for s in sorular.values():
        s["kaynaklar"] = json.loads(s["kaynaklar"] or "[]")
        s["atiflar"] = json.loads(s["atiflar"] or "[]")
        s["ayarlar"] = json.loads(s["ayarlar"]) if s["ayarlar"] else None
        s["sahne"] = json.loads(s["sahne"]) if s.get("sahne") else None     # eski kayıtlarda sütun/değer yok
    for d in degs:
        d["kaynak_dogru"] = json.loads(d["kaynak_dogru"] or "{}")
    return sorular, degs, gb


def degerlendirme_satiri(d, s):
    kd = d["kaynak_dogru"]
    say = Counter(v["yanit"] for v in kd.values())
    return {
        "kayit_id": s["id"], "soru_zamani": s["zaman"], "degerlendirme_zamani": d["zaman"],
        "kod_id": d["kod_id"], "rol": s["rol"], "kaynak_turu": s["kaynak_turu"], "test_id": s["test_id"],
        "kod": d["kod"], "kucuk_eksik": bool(d["kucuk_eksik"]),
        "kaynak_evet": say["evet"], "kaynak_hayir": say["hayir"], "kaynak_emin_degil": say["emin_degil"],
        "kaynak_yanitlari": kd,
        "dogru_parca_id": d["dogru_parca_id"], "dogru_kaynak_yok": bool(d["dogru_kaynak_yok"]),
        "dogrusu": d["dogrusu"], "notlar": d["notlar"],
        "soru": s["soru"], "cevap": s["cevap"],
        "kapsam_disi": bool(s["kapsam_disi"]), "bilgi_yok": bool(s["bilgi_yok"]), "kisaltildi": bool(s["kisaltildi"]),
        "en_iyi_rr": s["en_iyi_rr"], "esik": s["esik"], "toplam_sure": s["toplam_sure"],
        "model": s["model"], "talimat_surumu": s["talimat_surumu"], "ayar_parmak_izi": s["ayar_parmak_izi"],
        "kaynaklar": s["kaynaklar"], "sahne": s["sahne"],
    }


CSV_ALANLARI = ["kayit_id", "soru_zamani", "degerlendirme_zamani", "kod_id", "rol", "kaynak_turu", "test_id", "kod",
                "kucuk_eksik", "kaynak_evet", "kaynak_hayir", "kaynak_emin_degil", "dogru_parca_id",
                "dogru_kaynak_yok", "dogrusu", "notlar", "soru", "cevap", "kapsam_disi", "bilgi_yok", "kisaltildi",
                "en_iyi_rr", "esik", "toplam_sure", "model", "talimat_surumu", "ayar_parmak_izi"]


def csv_yaz(yol, satirlar, alanlar):
    # Türkçe Excel: BOM'lu UTF-8 (ş, ğ bozulmasın) ve ';' ayraç (virgül ondalık sayılır)
    with open(yol, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=alanlar, delimiter=";", extrasaction="ignore")
        w.writeheader()
        for s in satirlar:
            w.writerow({k: ("evet" if v is True else "hayır" if v is False else v) for k, v in s.items()})


# ---------------------------------------------------------------------------
def normal_soru(m):
    m = unicodedata.normalize("NFC", (m or "").replace("I", "ı").replace("İ", "i").lower())
    return " ".join(re.sub(r"[^\w\s]", " ", m).split())


def ft_adayi(d, s):
    """Serbest sorunun değerlendirmesinden 11_ft_baglam girdisi üretir. (aday, eksikler) döndürür."""
    kd = d["kaynak_dogru"]
    atifli = {k["n"]: k for k in s["kaynaklar"] if k.get("atif")}
    eksik = []
    altin_kaynagi = None
    if d["kod"] == "D":
        evet = [kd[str(n)]["chunk_id"] for n in sorted(atifli) if kd.get(str(n), {}).get("yanit") == "evet"]
        if evet:
            altin, altin_kaynagi = evet, "memur_evet"
        else:   # kaynaklar tek tek işaretlenmemiş: atıf yapılan ve "hayır" denmeyen parçalar
            altin = [k["chunk_id"] for n, k in sorted(atifli.items()) if kd.get(str(n), {}).get("yanit") != "hayir"]
            altin_kaynagi = "atif" if altin else None
        if not altin and not s["kapsam_disi"]:
            eksik.append("altin")
    else:
        if not d["dogrusu"]:
            eksik.append("dogrusu")
        if d["dogru_parca_id"]:
            altin, altin_kaynagi = [d["dogru_parca_id"]], "memur_secti"
        else:
            altin = []
            if not d["dogru_kaynak_yok"]:
                eksik.append("dogru_parca")
    tur = "kapsam_disi" if (s["kapsam_disi"] and d["kod"] == "D") else "normal"
    notlar = []
    if d["dogrusu"]:
        notlar.append(f"Memurun doğrusu: {d['dogrusu']}")
    if d["notlar"]:
        notlar.append(f"Memurun notu: {d['notlar']}")
    notlar.append(f"Sistemin cevabı: {d['kod']} ({KOD_ADI[d['kod']]})"
                  + (", küçük eksik" if d["kucuk_eksik"] else ""))
    if d["dogru_kaynak_yok"]:
        notlar.append("Memur: doğru bilgi gösterilen parçalarda yok (doğru parça ayrıca bulunmalı).")
    aday = {
        "ft_id": "W" + s["id"][:10], "soru": " ".join((s["soru"] or "").split()), "tur": tur,
        "stil": "memur" if s["rol"] == "uzman" else "ekip",
        "altin": altin, "tarih": s["zaman"][:10], "not": " | ".join(notlar),
        "web": {"kayit": s["id"], "kod_id": d["kod_id"], "rol": s["rol"], "kod": d["kod"],
                "kucuk_eksik": bool(d["kucuk_eksik"]), "altin_kaynagi": altin_kaynagi,
                "altin_bulunacak": bool(d["dogru_kaynak_yok"]) and not altin,
                "model_cevabi": s["cevap"], "kapsam_disi": bool(s["kapsam_disi"]), "bilgi_yok": bool(s["bilgi_yok"]),
                "en_iyi_rr": s["en_iyi_rr"], "model": s["model"], "talimat_surumu": s["talimat_surumu"],
                "ayar_parmak_izi": s["ayar_parmak_izi"]},
        "sizinti": None,
    }
    return aday, eksik


# ---------------------------------------------------------------------------
def sizinti_hesapla(adaylar, esik, sinir):
    """11_ft_baglam'ın yasak listesi ve projenin embedding istemcisiyle (hiçbir hat dosyası değiştirilmeden)."""
    sys.path.insert(0, str(PROJE / "src"))
    from ortak import ayarlari_yukle
    from rag_ortak import ModelIstemcisi
    ftb = import_module("11_ft_baglam")
    deg = import_module("05_indeks")

    ayarlar = ayarlari_yukle()
    istemci = ModelIstemcisi(ayarlar)
    model = ayarlar["rag"]["embedding_modeli"]
    yasak = ftb.yasak_sorular()
    gel_sor, gel_kd, _ = deg.test_setini_oku(deg.TEST_SETI, "gelistirme")
    acik = {str(x.get("ID")).strip() for x in gel_sor + gel_kd}   # metni gösterilebilecekler (geliştirme)
    print(f"Sızıntı: {len(yasak)} yasak soru ifadesi ve {len(adaylar)} aday gömülüyor ({model})…", flush=True)
    try:
        Y = istemci.gom([q for _, q in yasak], model)
        A = istemci.gom([a["soru"] for a in adaylar], model) if adaylar else None
    except Exception as e:  # noqa: BLE001
        sys.exit(f"HATA: embedding sunucusuna ulaşılamadı ({e}).\n"
                 f"  Site açıksa 8081 zaten çalışıyor olmalı; değilse: bash ~/fbe-rag/llama/baslat.sh")
    yasak_norm = {normal_soru(q): i for i, (_, q) in enumerate(yasak)}
    for i, a in enumerate(adaylar):
        benz = Y @ A[i]
        j = int(benz.argmax())
        kos = float(benz[j])
        birebir = normal_soru(a["soru"]) in yasak_norm
        if birebir:
            j, kos = yasak_norm[normal_soru(a["soru"])], 1.0
        kid = yasak[j][0].strip()
        kume = "gelistirme" if kid in acik else "kilitli_ya_da_cikarilmis"
        a["sizinti"] = {"en_yakin": kid, "kume": kume, "kosinus": round(kos, 3),
                        "en_yakin_soru": yasak[j][1] if kume == "gelistirme" else None,
                        "elendi": kos >= esik, "sinirda": sinir <= kos < esik}
    return len(yasak)


# ---------------------------------------------------------------------------
def yuzde(a, b):
    return f"{100 * a / b:.0f}%" if b else "—"


def ortanca(x):
    x = [v for v in x if v is not None]
    return f"{statistics.median(x):.1f}" if x else "—"


def p90(x):
    x = sorted(v for v in x if v is not None)
    return f"{x[min(len(x) - 1, int(0.9 * len(x)))]:.1f}" if x else "—"


def ozet_yaz(yol, a, sorular, degs, gb, satirlar, adaylar, eksikler, elenenler, test_toplam, yasak_sayisi):
    L = ["# Web kayıtları — dışa aktarım özeti", "",
         f"Oluşturma: {datetime.now():%d.%m.%Y %H:%M} · Hariç tutulan kodlar: {', '.join(a.haric) or 'yok'}", ""]
    S = list(sorular.values())
    if S:
        L.append(f"Dönem: {S[0]['zaman'][:16].replace('T', ' ')} → {S[-1]['zaman'][:16].replace('T', ' ')}")
    L += ["", "## Kullanım", "", "| Rol | Soru | Test sorusu | Hata | Kapsam dışı | Bilgi yok | Kısaltıldı | "
          "Süre ortanca / p90 (sn) | Kuyruk ortanca / p90 (sn) |", "|---|---|---|---|---|---|---|---|---|"]
    for rol in ("ogrenci", "uzman", "yonetici"):
        x = [s for s in S if s["rol"] == rol]
        if not x:
            continue
        tamam = [s for s in x if not s["hata"]]
        L.append(f"| {rol} | {len(x)} | {sum(s['kaynak_turu'] == 'test' for s in x)} | {sum(bool(s['hata']) for s in x)} | "
                 f"{yuzde(sum(bool(s['kapsam_disi']) for s in tamam), len(tamam))} | "
                 f"{yuzde(sum(bool(s['bilgi_yok']) for s in tamam), len(tamam))} | "
                 f"{sum(bool(s['kisaltildi']) for s in tamam)} | "
                 f"{ortanca([s['toplam_sure'] for s in tamam])} / {p90([s['toplam_sure'] for s in tamam])} | "
                 f"{ortanca([s['kuyruk_bekleme'] for s in tamam])} / {p90([s['kuyruk_bekleme'] for s in tamam])} |")
    zamanlar = [s["sahne"]["zaman"] for s in S if s.get("sahne") and s["sahne"].get("zaman")]
    if zamanlar:
        asamalar = ("embedding", "arama", "reranker", "yeniden_yazma", "okuma", "yazma", "diger", "toplam")
        L += ["", f"Süre dökümü (sahne arkası, {len(zamanlar)} cevap; ortanca / p90 sn):",
              " · ".join(f"{a} {ortanca([z.get(a) for z in zamanlar])} / {p90([z.get(a) for z in zamanlar])}"
                         for a in asamalar if any(z.get(a) is not None for z in zamanlar))
              + f" · yazma hızı ortanca {ortanca([z.get('yazma_hizi') for z in zamanlar])} token/sn"]
    gun = defaultdict(Counter)
    for s in S:
        gun[s["zaman"][:10]][s["rol"]] += 1
    if gun:
        L += ["", "Günlük soru sayısı: " + " · ".join(
            f"{g[8:10]}.{g[5:7]}: {sum(c.values())} ({', '.join(f'{k} {v}' for k, v in sorted(c.items()))})"
            for g, c in sorted(gun.items()))]
    surumler = Counter((s["model"], s["talimat_surumu"], s["ayar_parmak_izi"]) for s in S if not s["hata"])
    L += ["", "## Sürümler", "", "Cevapları üreten (model, talimat, ayar parmak izi):"]
    L += [f"- {m} · {t} · {p}: {n} cevap" for (m, t, p), n in surumler.most_common()]
    if len(surumler) > 1:
        L.append("- ⚠️ Birden fazla sürüm var: karşılaştırmaları sürüm içinde yapın (ince ayar sonrası beklenir).")

    L += ["", "## Geri bildirim (👍/👎)", ""]
    for rol in ("ogrenci", "uzman", "yonetici"):
        x = [g for g in gb if sorular[g["soru_id"]]["rol"] == rol]
        if x:
            L.append(f"- {rol}: 👍 {sum(g['puan'] > 0 for g in x)} · 👎 {sum(g['puan'] < 0 for g in x)} · "
                     f"yorum {sum(bool(g['yorum']) for g in x)}")
    if not gb:
        L.append("- henüz yok")

    L += ["", "## Uzman değerlendirmeleri", "", "| Kod | Test | Serbest | D | K | Y | U | R | D içinde küçük eksik |",
          "|---|---|---|---|---|---|---|---|---|"]
    kisi = defaultdict(list)
    for r in satirlar:
        kisi[r["kod_id"]].append(r)
    for k, x in sorted(kisi.items()):
        c = Counter(r["kod"] for r in x)
        L.append(f"| {k} ({x[0]['rol']}) | {sum(r['kaynak_turu'] == 'test' for r in x)} / {test_toplam or '?'} | "
                 f"{sum(r['kaynak_turu'] == 'serbest' for r in x)} | " + " | ".join(str(c[z]) for z in "DKYUR")
                 + f" | {sum(r['kucuk_eksik'] for r in x)} |")
    if not satirlar:
        L.append("| — | 0 | 0 | | | | | | |")
    test_kapsami = {r["test_id"] for r in satirlar if r["kaynak_turu"] == "test"}
    L.append(f"\nEn az bir kez değerlendirilen test sorusu: {len(test_kapsami)} / {test_toplam or '?'}")

    L += ["", "## İnce ayar adayları", "",
          f"- Aday: **{len(adaylar)}** (memur {sum(x['stil'] == 'memur' for x in adaylar)}, "
          f"ekip {sum(x['stil'] == 'ekip' for x in adaylar)}) · kod dağılımı: "
          + ", ".join(f"{k} {v}" for k, v in sorted(Counter(x['web']['kod'] for x in adaylar).items())),
          f"- Doğru parçası ayrıca bulunacak: {sum(x['web']['altin_bulunacak'] for x in adaylar)}",
          f"- Eksik değerlendirme (ft_eksik.jsonl): {len(eksikler)}",
          f"- Elenen: tekrar {sum(e['neden'] == 'tekrar' for e in elenenler)}, "
          f"sızıntı {sum(e['neden'] == 'sizinti' for e in elenenler)}"]
    if yasak_sayisi is None:
        L.append("- ⚠️ **Sızıntı kontrolü yapılmadı.** Ana sohbete göndermeden önce `--sizinti` ile çalıştırın.")
    else:
        L.append(f"- Sızıntı kontrolü: {yasak_sayisi} yasak ifadeye karşı, eşik {a.esik}, sınır {a.sinir}")
        sinirda = [x for x in adaylar if x["sizinti"]["sinirda"]]
        elenen = [e for e in elenenler if e["neden"] == "sizinti"]
        for baslik, liste in (("Sızıntı nedeniyle elenenler", elenen), ("Sınırda (gözle bakın)", sinirda)):
            if liste:
                L += ["", f"**{baslik}:**", ""]
                for x in liste:
                    z = x["sizinti"]
                    if z["en_yakin_soru"]:
                        L.append(f"- {x['ft_id']} · kosinüs {z['kosinus']} · en yakın {z['en_yakin']} "
                                 f"“{z['en_yakin_soru']}”\n  - aday: “{x['soru']}”")
                    else:   # kilitli küme: ne onun metni ne de ona benzeyen aday metni rapora yazılır
                        L.append(f"- {x['ft_id']} · kosinüs {z['kosinus']} · en yakın {z['en_yakin']} "
                                 f"(kilitli küme: metinler gösterilmez)")
    with open(yol, "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")


# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sizinti", action="store_true", help="bge-m3 ile sızıntı kontrolü (8081 açık olmalı)")
    ap.add_argument("--esik", type=float, default=0.85, help="bu kosinüs ve üstü elenir (varsayılan 0.85)")
    ap.add_argument("--sinir", type=float, default=0.80, help="bu ile eşik arası 'sınırda' (varsayılan 0.80)")
    ap.add_argument("--haric", default="", help="virgülle kod kimlikleri, ör. y01,y02 (her şeyden çıkarılır)")
    ap.add_argument("--cikti", default=None, help="çıktı klasörü (varsayılan <veri>/disa_aktarim/<zaman>)")
    a = ap.parse_args()
    a.haric = [h.strip() for h in a.haric.split(",") if h.strip()]

    db = erisim.VERI / "kayitlar.sqlite3"
    if not db.exists():
        sys.exit(f"HATA: kayıt dosyası yok: {db}")
    sorular, degs, gb = oku(db, set(a.haric))

    satirlar = [degerlendirme_satiri(d, sorular[d["soru_id"]]) for d in degs]

    # İnce ayar adayları: yalnızca serbest sorular, metni olan (uzman/yönetici) kayıtlar
    adaylar, eksikler, elenenler, gorulen = [], [], [], {}
    for d in sorted(degs, key=lambda d: (d["zaman"], d["id"]), reverse=True):     # en yeni değerlendirme kalır
        s = sorular[d["soru_id"]]
        if s["kaynak_turu"] != "serbest" or not s["soru"]:
            continue
        aday, eksik = ft_adayi(d, s)
        if eksik:
            eksikler.append({**aday, "eksik": eksik})
            continue
        anahtar = normal_soru(aday["soru"])
        if anahtar in gorulen:
            elenenler.append({**aday, "neden": "tekrar", "ayni": gorulen[anahtar]})
            continue
        gorulen[anahtar] = aday["ft_id"]
        adaylar.append(aday)
    adaylar.reverse()

    yasak_sayisi = None
    if a.sizinti:
        yasak_sayisi = sizinti_hesapla(adaylar, a.esik, a.sinir)
        elenenler += [{**x, "neden": "sizinti"} for x in adaylar if x["sizinti"]["elendi"]]
        adaylar = [x for x in adaylar if not x["sizinti"]["elendi"]]

    try:
        test_toplam = len(json.load(open(erisim.VERI / "test_sorulari.json", encoding="utf-8"))["sorular"])
    except (OSError, ValueError, TypeError, KeyError):
        test_toplam = None

    cikti = Path(a.cikti) if a.cikti else erisim.VERI / "disa_aktarim" / datetime.now().strftime("%Y%m%d-%H%M")
    cikti.mkdir(parents=True, exist_ok=True)
    os.chmod(cikti.parent if not a.cikti else cikti, 0o700)
    os.chmod(cikti, 0o700)

    def jsonl(ad, liste):
        with open(cikti / ad, "w", encoding="utf-8") as f:
            for x in liste:
                f.write(json.dumps(x, ensure_ascii=False) + "\n")

    jsonl("degerlendirmeler.jsonl", satirlar)
    csv_yaz(cikti / "degerlendirmeler.csv", satirlar, CSV_ALANLARI)
    gb_satir = [{"soru_id": g["soru_id"], "zaman": g["zaman"], "kod_id": g["kod_id"],
                 "rol": sorular[g["soru_id"]]["rol"], "puan": g["puan"], "yorum": g["yorum"],
                 "soru": sorular[g["soru_id"]]["soru"], "cevap": sorular[g["soru_id"]]["cevap"]} for g in gb]
    csv_yaz(cikti / "geri_bildirim.csv", gb_satir, ["soru_id", "zaman", "kod_id", "rol", "puan", "yorum", "soru", "cevap"])
    jsonl("ft_adaylari.jsonl", adaylar)
    jsonl("ft_eksik.jsonl", eksikler)
    jsonl("ft_elenenler.jsonl", elenenler)
    ozet_yaz(cikti / "ozet.md", a, sorular, degs, gb, satirlar, adaylar, eksikler, elenenler, test_toplam, yasak_sayisi)
    for p in cikti.iterdir():
        os.chmod(p, 0o600)

    n_test = sum(r["kaynak_turu"] == "test" for r in satirlar)
    print(f"Klasör: {cikti}")
    print(f"BİTTİ: {len(sorular)} soru, {len(satirlar)} değerlendirme ({n_test} test, {len(satirlar) - n_test} serbest), "
          f"{len(adaylar)} ince ayar adayı, {len(eksikler)} eksik, {len(elenenler)} elenen"
          + ("" if a.sizinti else " — SIZINTI KONTROLÜ YAPILMADI"))


if __name__ == "__main__":
    main()
