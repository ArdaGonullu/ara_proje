"""
web/uyum.py — memur (insan) puanları ile Claude'un kör puanları arasındaki uyum (Cohen kappa).

Kullanım (🖥️ MAC, proje klasöründe; yalnızca Python standart kütüphanesi):
  python3 web/uyum.py                         # en son dışa aktarım klasörü + son nokta (D41a) kör puanları
  python3 web/uyum.py --kor-paket             # + birebir eşleşmeyen canlı cevaplardan kör puanlama paketi
  python3 web/uyum.py --kor-puan <klasör>     # + o paketin kör puanlarını da kullan

Girdiler:
  veri/web_disa_aktarim/<zaman>/degerlendirmeler.jsonl   (web/disa_aktar.py, Titan'dan web/disa_aktarim_al.sh ile)
  veri/degerlendirme/puanlama/kor_kontrol/son_nokta_kor_puanlama.zip   (D41a: geliştirme kümesinin 157 cevabı)

Kural: bir memur puanı ile bir Claude puanı ancak AYNI CEVAP METNİNİ puanladılarsa çift sayılır
(boşluk farkı yok sayılır). Farklı iki cevabın puanını karşılaştırmak puanlayıcı uyumunu ölçmez.
Canlı cevap D41a'dakinden farklıysa (ör. talimattaki "bugünün tarihi" değiştiği için) iki yol var:
  --kor-paket  → farklı cevapları D41a'nın biçiminde (parti*.json + anahtar.json) kör pakete koyar; ana sohbetteki
                 kör puanlayıcılar aynı ölçütle puanlar (puan*.json, {no: {kod, kucuk_eksik, hata_turu, gerekce}}).
  --kor-puan   → o puanları okur; bu çiftler "canlı kör" diye ayrıca sayılır.

Çıktı: <dışa aktarım klasörü>/uyum_raporu.md ; en sonda "SONUÇ: …" satırı.
"""
import argparse
import difflib
import glob
import hashlib
import json
import os
import random
import re
import sys
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

PROJE = Path(__file__).resolve().parent.parent
VARSAYILAN_KOK = PROJE / "veri" / "web_disa_aktarim"
VARSAYILAN_ZIP = PROJE / "veri" / "degerlendirme" / "puanlama" / "kor_kontrol" / "son_nokta_kor_puanlama.zip"
KODLAR = "DKYUR"
AZ = 30   # bundan az çiftte kappa oynak


def normal(m):
    return re.sub(r"\s+", " ", m or "").strip()


def ozet_hash(m):
    return hashlib.sha1(normal(m).encode("utf-8")).hexdigest()[:12]


def uc(kod):          # D27'deki 3 sınıf
    return kod if kod in "DK" else "B"


def kati(kod, kucuk):  # katı okuma: küçük eksikli D = K
    return "K" if (kod == "D" and kucuk) else uc(kod)


def puan(kod, kucuk, kati_mi=False):
    if kod == "D":
        return 0.5 if (kati_mi and kucuk) else 1.0
    return 0.5 if kod == "K" else 0.0


def kappa(ciftler):
    """ciftler: [(a, b)] → (n, gözlenen uyum, kappa | None)"""
    n = len(ciftler)
    if not n:
        return 0, None, None
    po = sum(a == b for a, b in ciftler) / n
    ca, cb = Counter(a for a, _ in ciftler), Counter(b for _, b in ciftler)
    pe = sum(ca[k] * cb[k] for k in set(ca) | set(cb)) / (n * n)
    return n, po, (None if pe >= 1 else (po - pe) / (1 - pe))


def f(x, yuzde=False):
    if x is None:
        return "—"
    return f"%{100 * x:.0f}" if yuzde else f"{x:.2f}"


# ---------------------------------------------------------------------------
def d41a_oku(zip_yolu):
    """test_id → {kod, kucuk_eksik, hata_turu, gerekce, cevap, soru, tur, beklenen_cevap, kacinilmasi_gereken_hata}"""
    z = zipfile.ZipFile(zip_yolu)
    adlar = z.namelist()
    oku = lambda ad: json.loads(z.read(ad).decode("utf-8"))  # noqa: E731
    anahtar = oku(next(a for a in adlar if a.endswith("kor_son_anahtar.json")))
    puanlar, partiler = {}, {}
    for a in adlar:
        taban = a.rsplit("/", 1)[-1]
        if re.fullmatch(r"puan\d+\.json", taban):
            puanlar.update(oku(a))
        elif re.fullmatch(r"parti\d+\.json", taban):
            partiler.update({x["no"]: x for x in oku(a)})
    ref = {}
    for no, tid in anahtar.items():
        if no in puanlar and no in partiler:
            ref[tid] = {**partiler[no], **puanlar[no], "no": no}
    return ref


def son_klasor(kok):
    adaylar = sorted(p for p in kok.glob("*") if (p / "degerlendirmeler.jsonl").exists())
    if not adaylar:
        sys.exit(f"HATA: {kok} altında dışa aktarım yok. Önce 🖥️ MAC'te: bash web/disa_aktarim_al.sh")
    return adaylar[-1]


def kor_puan_oku(klasor):
    """Ana sohbetin puanladığı paket: anahtar.json {no: [test_id, hash]} + puan*.json → {(test_id, hash): puan}"""
    klasor = Path(klasor)
    anahtar = json.load(open(klasor / "anahtar.json", encoding="utf-8"))
    puanlar = {}
    for p in sorted(glob.glob(str(klasor / "puan*.json"))):
        puanlar.update(json.load(open(p, encoding="utf-8")))
    return {tuple(anahtar[no]): v for no, v in puanlar.items() if no in anahtar}


def kor_paket_yaz(klasor, gerekenler, ref):
    """gerekenler: {(test_id, hash): cevap} → D41a biçiminde kör paket (memur puanları içermez)."""
    klasor.mkdir(parents=True, exist_ok=True)
    os.chmod(klasor, 0o700)
    ogeler = sorted(gerekenler.items())
    random.Random(20261205).shuffle(ogeler)
    anahtar, kayitlar = {}, []
    for i, ((tid, h), cevap) in enumerate(ogeler, 1):
        no = f"W{i:03d}"
        r = ref[tid]
        anahtar[no] = [tid, h]
        kayitlar.append({"no": no, "tur": r.get("tur"), "soru": r.get("soru"),
                         "beklenen_cevap": r.get("beklenen_cevap"),
                         "kacinilmasi_gereken_hata": r.get("kacinilmasi_gereken_hata"), "cevap": cevap})
    for j in range(0, len(kayitlar), 32):
        json.dump(kayitlar[j:j + 32], open(klasor / f"parti{j // 32 + 1}.json", "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
    json.dump(anahtar, open(klasor / "anahtar.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    (klasor / "OKU.md").write_text(
        "# Kör puanlama paketi — canlı web cevapları\n\n"
        f"{len(kayitlar)} cevap, {(len(kayitlar) + 31) // 32} parti. D41a (son nokta) ile AYNI ölçüt ve biçim:\n"
        "her parti için bağımsız bir kör puanlayıcı; `anahtar.json` puanlayıcılara VERİLMEZ.\n\n"
        "Çıktı: `puanN.json` = `{\"W001\": {\"kod\": \"D|K|Y|U|R\", \"kucuk_eksik\": bool, "
        "\"hata_turu\": str|null, \"gerekce\": str}}`\n\n"
        "Puanlar bu klasöre konunca: `python3 web/uyum.py --kor-puan <bu klasör>`\n", encoding="utf-8")
    for p in klasor.iterdir():
        os.chmod(p, 0o600)
    return len(kayitlar)


# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--klasor", help="dışa aktarım klasörü (varsayılan: veri/web_disa_aktarim altındaki en yenisi)")
    ap.add_argument("--kor-zip", default=str(VARSAYILAN_ZIP))
    ap.add_argument("--kor-paket", action="store_true", help="eşleşmeyen canlı cevaplardan kör puanlama paketi yaz")
    ap.add_argument("--kor-puan", help="kör paketin puanlandığı klasör (anahtar.json + puan*.json)")
    ap.add_argument("--haric", default="", help="virgülle kod kimlikleri (ör. y01)")
    a = ap.parse_args()
    haric = {h.strip() for h in a.haric.split(",") if h.strip()}

    klasor = Path(a.klasor) if a.klasor else son_klasor(VARSAYILAN_KOK)
    satirlar = [json.loads(s) for s in open(klasor / "degerlendirmeler.jsonl", encoding="utf-8")]
    testler = [s for s in satirlar if s["kaynak_turu"] == "test" and s["test_id"] and s["kod_id"] not in haric]
    ref = d41a_oku(a.kor_zip)
    canli = kor_puan_oku(a.kor_puan) if a.kor_puan else {}

    # --- her memur puanını bir Claude puanıyla eşleştir
    ciftler, farkli, yakin_sayisi, eslesmeyen = [], {}, 0, 0
    for s in testler:
        r = ref.get(s["test_id"])
        h = ozet_hash(s["cevap"])
        if r and normal(r["cevap"]) == normal(s["cevap"]):
            ciftler.append((s, r, "D41a"))
        elif (s["test_id"], h) in canli:
            ciftler.append((s, {**(r or {}), **canli[(s["test_id"], h)]}, "canlı kör"))
        else:
            eslesmeyen += 1
            if r:
                if difflib.SequenceMatcher(None, normal(r["cevap"]), normal(s["cevap"])).ratio() >= 0.95:
                    yakin_sayisi += 1
                farkli[(s["test_id"], h)] = s["cevap"]

    L = ["# İnsan–Claude puanlayıcı uyumu (web memur paneli)", "",
         f"Dışa aktarım: `{klasor.name}` · Claude puanları: D41a son nokta kör puanlaması"
         + (f" + canlı kör paket (`{Path(a.kor_puan).name}`)" if a.kor_puan else ""), "",
         f"- Memur test değerlendirmesi: **{len(testler)}** ({len({s['test_id'] for s in testler})} farklı soru, "
         f"{len({s['kod_id'] for s in testler})} puanlayıcı)",
         f"- Aynı cevabı puanlayan çift: **{len(ciftler)}** "
         f"(D41a ile birebir {sum(c[2] == 'D41a' for c in ciftler)}, canlı kör {sum(c[2] == 'canlı kör' for c in ciftler)})",
         f"- Eşleşmeyen: {eslesmeyen} (cevap D41a'dakinden farklı; {yakin_sayisi} tanesi %95+ benzer ama yine de sayılmaz)"]
    if farkli and not a.kor_paket:
        L.append("  → Bunları da saymak için: `python3 web/uyum.py --kor-paket`, puanlanınca `--kor-puan <klasör>`")
    if len(ciftler) < AZ:
        L.append(f"- ⚠️ {len(ciftler)} çift az: kappa çok oynak, sayıları eğilim olarak okuyun (en az ~{AZ}, iyisi 50+).")

    # --- kappa tabloları
    def tablo_satiri(ad, cc):
        n, po5, k5 = kappa([(s["kod"], r["kod"]) for s, r, _ in cc])
        _, po3, k3 = kappa([(uc(s["kod"]), uc(r["kod"])) for s, r, _ in cc])
        _, pok, kk = kappa([(kati(s["kod"], s["kucuk_eksik"]), kati(r["kod"], r.get("kucuk_eksik"))) for s, r, _ in cc])
        pm = sum(puan(s["kod"], s["kucuk_eksik"]) for s, _, _ in cc) / n if n else None
        pc = sum(puan(r["kod"], r.get("kucuk_eksik")) for _, r, _ in cc) / n if n else None
        return (f"| {ad} | {n} | {f(po5, True)} / {f(k5)} | {f(po3, True)} / {f(k3)} | {f(pok, True)} / {f(kk)} | "
                f"{'—' if pm is None else f'{100 * pm:.1f}'} / {'—' if pc is None else f'{100 * pc:.1f}'} |"), k3, n

    L += ["", "## Uyum", "",
          "Hücreler: yüzde uyum / Cohen kappa. **5 sınıf** D/K/Y/U/R · **3 sınıf** D / K / başarısız (Y, U, R; D27 ile "
          "aynı) · **katı** küçük eksikli D = K. Son sütun: aynı cevaplar üzerinde normal puan (insan / Claude) → "
          "insan daha sertse ilk sayı küçük.", "",
          "| Puanlayıcı | Çift | 5 sınıf | 3 sınıf | Katı | Puan insan / Claude |", "|---|---|---|---|---|---|"]
    tum, k3_tum, _ = tablo_satiri("**Tüm insanlar**", ciftler)
    L.append(tum)
    kisi = defaultdict(list)
    for c in ciftler:
        kisi[c[0]["kod_id"]].append(c)
    for k in sorted(kisi):
        L.append(tablo_satiri(f"{k} ({kisi[k][0][0]['rol']})", kisi[k])[0])
    L += ["", "Karşılaştırma için: Claude–Claude kör uyumu D27 κ=0,65 (48 cevap), D28 κ=0,77 (314 cevap; 3 sınıf). "
          "Literatürde insan–insan ~0,96 (Thakur vd.)."]

    # --- karışıklık matrisi
    if ciftler:
        m = Counter((s["kod"], r["kod"]) for s, r, _ in ciftler)
        L += ["", "## Karışıklık tablosu (satır: insan, sütun: Claude)", "",
              "| insan \\ Claude | " + " | ".join(KODLAR) + " |", "|---" * 6 + "|"]
        L += [f"| **{x}** | " + " | ".join(str(m[(x, y)] or "·") for y in KODLAR) + " |" for x in KODLAR]

    # --- anlaşmazlıklar
    ayri = [(s, r, kaynak) for s, r, kaynak in ciftler
            if (s["kod"], bool(s["kucuk_eksik"])) != (r["kod"], bool(r.get("kucuk_eksik")) if r["kod"] == "D" else False)]
    ayri.sort(key=lambda c: (uc(c[0]["kod"]) == uc(c[1]["kod"]), c[0]["test_id"]))
    L += ["", f"## Anlaşmazlıklar ({len(ayri)})", "",
          "Önce sınıfı farklı olanlar (D↔K↔başarısız), sonra yalnızca D/K içi ya da küçük eksik farkı. "
          "Ana sohbete asıl gidecek kısım burası."]
    for s, r, kaynak in ayri:
        ke = lambda kod, kucuk: kod + (" (küçük eksik)" if kod == "D" and kucuk else "")  # noqa: E731
        L += ["", f"### {s['test_id']} — insan {ke(s['kod'], s['kucuk_eksik'])} · Claude {ke(r['kod'], r.get('kucuk_eksik'))}"
              f" · {s['kod_id']} · {kaynak}", "",
              f"**Soru:** {r.get('soru') or s['soru']}", "",
              f"**Beklenen:** {r.get('beklenen_cevap') or '—'}", "",
              "**Cevap:**", "", "> " + (s["cevap"] or "").replace("\n", "\n> "), "",
              f"**Claude gerekçesi:** {r.get('gerekce') or '—'}" + (f" · hata türü: {r['hata_turu']}" if r.get("hata_turu") else "")]
        if s.get("notlar"):
            L.append(f"\n**Memurun notu:** {s['notlar']}")
        if s.get("dogrusu"):
            L.append(f"\n**Memurun doğrusu:** {s['dogrusu']}")

    # --- insan–insan
    grup = defaultdict(dict)
    for s in testler:
        grup[(s["test_id"], ozet_hash(s["cevap"]))][s["kod_id"]] = s
    ii = []
    for kisiler in grup.values():
        ks = sorted(kisiler)
        ii += [(kisiler[x], kisiler[y]) for i, x in enumerate(ks) for y in ks[i + 1:]]
    n, po, kp = kappa([(uc(x["kod"]), uc(y["kod"])) for x, y in ii])
    _, po5, kp5 = kappa([(x["kod"], y["kod"]) for x, y in ii])
    L += ["", "## İnsan–insan (aynı cevabı puanlayan iki memur)", "",
          f"Çift: {n}" + (f" · 5 sınıf {f(po5, True)} / κ {f(kp5)} · 3 sınıf {f(po, True)} / κ {f(kp)}" if n else
                          " — henüz ortak puanlanan cevap yok (her memur soruları farklı sırayla görüyor; zamanla birikir)")]
    for x, y in ii:
        if x["kod"] != y["kod"]:
            L.append(f"- {x['test_id']}: {x['kod_id']} {x['kod']} · {y['kod_id']} {y['kod']}")

    # --- kör paket
    paket_notu = ""
    if a.kor_paket:
        if farkli:
            pk, i = klasor / "kor_paket", 1
            while pk.exists():          # önceki paket (belki puanlanmış) asla üzerine yazılmaz
                i += 1
                pk = klasor / f"kor_paket_{i}"
            sayi = kor_paket_yaz(pk, {k: v for k, v in farkli.items() if k[0] in ref}, ref)
            paket_notu = f" · kör paket: {sayi} cevap → {pk}"
            L += ["", "## Kör paket", "", f"{sayi} farklı canlı cevap `{pk.name}/` klasörüne yazıldı (OKU.md)."]
        else:
            paket_notu = " · kör paket gerekmedi (hepsi eşleşti)"

    rapor = klasor / "uyum_raporu.md"
    rapor.write_text("\n".join(L) + "\n", encoding="utf-8")
    os.chmod(rapor, 0o600)
    print(f"Rapor: {rapor}")
    print(f"SONUÇ: {len(testler)} memur puanı, {len(ciftler)} çift, 3 sınıf κ={f(k3_tum)}, "
          f"{len(ayri)} anlaşmazlık, {eslesmeyen} eşleşmeyen{paket_notu}"
          + (" (çift az, kappa oynak)" if len(ciftler) < AZ else ""))


if __name__ == "__main__":
    main()
