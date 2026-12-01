"""
03_ayiklama.py — AYIKLAMA ADIMI: ham sayfa ve belgelerden temiz metin + metadata

Girdi : veri/ham/manifest.jsonl ve indirilen ham dosyalar (02_tarama.py çıktısı)
Çıktı : veri/islenmis/documents.jsonl   -> her belge için bir satır (metin + metadata)
        veri/islenmis/metinler/<tür>/   -> her belgenin okunabilir .txt hali (elle kontrol için)
        veri/islenmis/ayiklama_raporu.md -> özet istatistikler ve kalite işaretleri

Siteye hiç istek atmaz; sadece diskteki ham dosyaları işler. İstenildiği kadar
tekrar çalıştırılabilir (her seferinde çıktıları baştan üretir).

Her belgede "rag_uygun" alanı var: bilgi havuzuna (RAG) girmesi uygun mu?
Uygun değilse "uygun_degil_nedeni" yazılır (kopya, boş içerik, sadece gezinme menüsü,
ekran görüntüsü ağırlıklı kılavuz, şablon dosyası, mevzuat kılıf sayfası vb.).
Uygun olmayan belgeler SİLİNMEZ, sadece işaretlenir; karar sonradan değiştirilebilir.

Çalıştırma:  python src/03_ayiklama.py
"""
import hashlib
import json
import re
import shutil
from collections import Counter, defaultdict
from datetime import datetime
from urllib.parse import unquote, urlparse

from belge_ayiklayici import docx_ayikla, pdf_ayikla
from html_ayiklayici import html_ayikla
from ortak import VERI, ayarlari_yukle, log_kur, url_normallestir, uzanti

HAM = VERI / "ham"
CIKTI = VERI / "islenmis"
MANIFEST = HAM / "manifest.jsonl"

# Kalite eşikleri
EN_AZ_KARAKTER = 80              # bundan kısa metinler "boş" sayılır
GEZINME_ORANI = 0.6              # metnin %60'ından fazlası bağlantı yazısıysa sayfa bir menüdür
GEZINME_EN_FAZLA_KARAKTER = 1500
GORSEL_KELIME_SINIRI = 15        # sayfa başına bundan az kelime: ekran görüntüsü ağırlıklı
# Anlamsız bağlantı metinleri: bunlar başlık olarak kullanılmaz
GENEL_BAGLANTI_METNI = re.compile(
    r"^(📄|🔗|\s)*(tıklayınız|tıklayın|buraya tıklayınız|görüntüle|pdf görüntüle|yönetmeliği görüntüle|"
    r"yönergeyi görüntüle|indir|dosyayı indir|link|bağlantı|aç|detay|detaylar|dosya)\.?$", re.IGNORECASE)
SABLON_DOSYASI = re.compile(r"(şablon|sablon|template)", re.IGNORECASE)
KISI_BILGISI_SAYFALARI = ("/enstitu/personel", "/enstitu/akademik-personel")
EN_UZUN_BAGLANTI_BASLIGI = 70    # bundan uzun bağlantı metni cümledir, başlık olarak kullanılmaz
YAKIN_KOPYA_BENZERLIGI = 0.85    # 5 kelimelik parçaların örtüşme oranı (Jaccard) bunun üstündeyse yakın kopya

# Basit dil tespiti için sık geçen kelimeler
INGILIZCE_KELIMELER = {"the", "and", "of", "to", "for", "in", "students", "will", "be", "is", "are", "with"}
TURKCE_KELIMELER = {"ve", "bir", "için", "ile", "bu", "olan", "olarak", "tarafından", "öğrenci",
                    "gerekmektedir", "da", "de"}


def ingilizce_mi(metin):
    """Metin büyük ölçüde İngilizce mi? (İki dilli formlar Türkçe sayılır.)"""
    kelimeler = re.findall(r"[a-zçğıöşü]+", metin.lower())
    en = sum(k in INGILIZCE_KELIMELER for k in kelimeler)
    tr = sum(k in TURKCE_KELIMELER for k in kelimeler)
    return en >= 10 and tr <= en * 0.15


def parcalar(metin, n=5):
    """Yakın kopya karşılaştırması için metnin 5 kelimelik parçaları (shingle) kümesi."""
    k = re.findall(r"\w+", metin.lower())
    return {" ".join(k[i:i + n]) for i in range(max(1, len(k) - n + 1))}


def simdi():
    return datetime.now().isoformat(timespec="seconds")


def manifest_oku():
    """Her URL için en son başarılı kaydı döndürür."""
    kayitlar = {}
    for satir in MANIFEST.read_text(encoding="utf-8").splitlines():
        if satir.strip():
            k = json.loads(satir)
            if k.get("durum") == "ok":
                kayitlar[k["url"]] = k
    return kayitlar


def dosya_adindan_baslik(url):
    """'.../Mezuniyet%20Başvuru%20Kılavuzu(2).pdf' -> 'Mezuniyet Başvuru Kılavuzu'"""
    ad = unquote(urlparse(url).path.rsplit("/", 1)[-1])
    ad = re.sub(r"\.[a-z0-9]{2,4}$", "", ad, flags=re.IGNORECASE)
    ad = re.sub(r"(\s*\(\d+\))+$", "", ad)          # sondaki (1)(2) kopya ekleri
    ad = re.sub(r"_\d+$", "", ad)                     # Drupal'ın _0, _1 ekleri
    ad = re.sub(r"[_]+", " ", ad).strip(" -")
    if " " not in ad and "-" in ad:                   # lisansustu-basvuru-kilavuzu -> lisansustu basvuru kilavuzu
        ad = ad.replace("-", " ")
    return ad[:1].upper() + ad[1:]


def metin_parmak_izi(metin):
    """Kopya tespiti için: boşluk ve büyük/küçük harf farkları önemsiz."""
    return hashlib.sha1(re.sub(r"\s+", " ", metin).strip().lower().encode("utf-8")).hexdigest()


def slug(metin, uzunluk=50):
    tr = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")
    s = re.sub(r"[^a-zA-Z0-9]+", "-", metin.translate(tr)).strip("-").lower()
    return s[:uzunluk].strip("-") or "belge"


# ===========================================================================
def main():
    logger = log_kur("03_ayiklama")
    if not MANIFEST.exists():
        logger.error("Önce tarama yapın: python src/02_tarama.py --indir")
        return
    kayitlar = manifest_oku()
    logger.info(f"{len(kayitlar)} başarılı kayıt işlenecek")
    rag_disi = {url_normallestir(b["url"]): b["neden"]
                for b in (ayarlari_yukle()["kapsam"].get("rag_disi_belgeler") or [])}

    # Sayfa başlıklarını önce topla: belgelere başlık verirken kaynak sayfanın başlığı kullanılacak
    sayfa_basliklari = {}
    sayfa_tarihleri = {}      # duyuru eklerine duyurunun yayın tarihini vermek için
    belgeler = []
    for url, k in kayitlar.items():
        if not k["tur"].endswith("_belge"):
            html = (VERI / k["yerel_yol"]).read_text(encoding="utf-8", errors="replace")
            sonuc = html_ayikla(html, url)
            sayfa_basliklari[url] = sonuc["baslik"]
            sayfa_tarihleri[url] = sonuc.get("yayin_tarihi")
            belgeler.append((k, sonuc))
    # Aynı kaynak sayfadaki belge sayısı (mevzuat sayfasında birden çok PDF varsa başlığı ayırt etmek için)
    kaynak_basina_belge = Counter(k.get("kaynak_sayfa") for k in kayitlar.values() if k["tur"].endswith("_belge"))

    for url, k in kayitlar.items():
        if k["tur"].endswith("_belge"):
            veri = (VERI / k["yerel_yol"]).read_bytes()
            uz = uzanti(url)
            if uz == ".pdf":
                sonuc = pdf_ayikla(veri, ocr_klasoru=HAM / "ocr")
            elif uz == ".docx":
                sonuc = docx_ayikla(veri)
            else:
                sonuc = {"metin": "", "hata": f"desteklenmeyen_bicim_{uz}"}
            # Başlık seçimi
            bag = (k.get("baglanti_metni") or "").strip()
            kaynak_baslik = sayfa_basliklari.get(k.get("kaynak_sayfa"), "")
            dosya_baslik = dosya_adindan_baslik(url)
            if k["tur"] == "mevzuat_belge" and kaynak_baslik:
                # Mevzuat PDF'inin en iyi adı, onu yayınlayan mevzuat sayfasının başlığıdır
                baslik = kaynak_baslik if kaynak_basina_belge[k.get("kaynak_sayfa")] == 1 \
                    else f"{kaynak_baslik} — {dosya_baslik}"
            elif bag and not GENEL_BAGLANTI_METNI.match(bag) and 4 < len(bag) <= EN_UZUN_BAGLANTI_BASLIGI:
                baslik = bag
            else:
                baslik = dosya_baslik
            sonuc["baslik"] = baslik
            sonuc["kaynak_sayfa_basligi"] = kaynak_baslik
            if k.get("kaynak") == "duyuru_eki":
                # Duyuru ekinin tarihi, onu yayınlayan duyurunun tarihidir (zamana bağlı bilgi için önemli)
                sonuc["yayin_tarihi"] = sayfa_tarihleri.get(k.get("kaynak_sayfa"))
            belgeler.append((k, sonuc))

    # ---------------- Belge kayıtlarını oluştur ----------------
    dokumanlar = []
    for k, s in belgeler:
        tur = k["tur"]
        metin = s.get("metin") or ""
        dok = {
            "id": hashlib.sha1(k["url"].encode("utf-8")).hexdigest()[:12],
            "url": k["url"],
            "kanonik_url": k.get("kanonik_url"),
            "kaynak_turu": tur,
            "baslik": s.get("baslik", ""),
            "sayfa_yolu": s.get("sayfa_yolu", []),
            "yayin_tarihi": s.get("yayin_tarihi"),
            "guncelleme_tarihi": s.get("guncelleme_tarihi"),
            "kaynak_sayfa": k.get("kaynak_sayfa"),
            "kaynak_sayfa_basligi": s.get("kaynak_sayfa_basligi"),
            "yururluk": ("arsiv" if k.get("arsiv") else
                         "yururlukte" if tur in ("mevzuat_belge", "mevzuat_sayfa") else None),
            "dosya_bilgisi": ({"bicim": uzanti(k["url"]).lstrip("."), "sayfa_sayisi": s.get("sayfa_sayisi"),
                               "e_imzali": s.get("e_imzali", False),
                               "okuyucu": s.get("okuyucu"),
                               "sayfa_basina_kelime": s.get("sayfa_basina_kelime"),
                               "silinen_kenar_desenleri": s.get("silinen_kenar_desenleri", [])}
                              if tur.endswith("_belge") else None),
            "metin": metin,
            "karakter_sayisi": len(metin),
            "kelime_sayisi": len(metin.split()),
            "ham_sha256": k.get("sha256"),
            "metin_parmak_izi": metin_parmak_izi(metin) if metin else None,
            "ham_yol": k.get("yerel_yol"),
            "indirme_zamani": k.get("indirme_zamani"),
            "ayiklama_zamani": simdi(),
            "uyarilar": [],
            "rag_uygun": True,
            "uygun_degil_nedeni": None,
        }
        # ---- Kalite işaretleri (ilk geçerli neden yazılır) ----
        def uygun_degil(neden):
            if dok["rag_uygun"]:
                dok["rag_uygun"], dok["uygun_degil_nedeni"] = False, neden
        if s.get("hata"):
            dok["uyarilar"].append(s["hata"])
            uygun_degil("ayiklama_hatasi")
        if tur == "mevzuat_sayfa":
            # Mevzuat sayfaları PDF'e yönlendiren kılıflardır; asıl metin mevzuat_belge kaydındadır
            uygun_degil("arsiv_listesi" if k.get("arsiv") else "mevzuat_kilif_sayfasi")
        if len(metin.strip()) < EN_AZ_KARAKTER:
            uygun_degil("bos_veya_cok_kisa")
        if (tur in ("bilgi_sayfa", "duyuru") and s.get("baglanti_metni_orani", 0) > GEZINME_ORANI
                and len(metin) < GEZINME_EN_FAZLA_KARAKTER):
            uygun_degil("gezinme_sayfasi")
        if tur.endswith("_belge"):
            spk = s.get("sayfa_basina_kelime")
            if spk is not None and spk < GORSEL_KELIME_SINIRI:
                dok["uyarilar"].append("gorsel_agirlikli_ocr_gerekebilir")
                uygun_degil("gorsel_agirlikli")
            if SABLON_DOSYASI.search(unquote(k["url"])):
                uygun_degil("sablon_dosyasi")
            if s.get("e_imzali"):
                dok["uyarilar"].append("e_imzali_pdf_zarfi_acildi")
            if s.get("ocr_kullanildi"):
                dok["uyarilar"].append(f"ocr_ile_okundu_{s['ocr_nedeni']}")
            elif s.get("ocr_nedeni") == "bozuk_metin":
                # Metin katmanı bozuk ve OCR çıktısı yok: çöp metin bilgi havuzuna girmesin
                dok["uyarilar"].append("bozuk_metin_ocr_gerekli")
                uygun_degil("bozuk_metin")
        if len(metin) >= EN_AZ_KARAKTER and ingilizce_mi(metin):
            dok["uyarilar"].append("ingilizce_icerik")
            uygun_degil("ingilizce_icerik")
        if url_normallestir(k["url"]) in rag_disi:
            dok["uyarilar"].append("elle_cikarildi: " + rag_disi[url_normallestir(k["url"])])
            uygun_degil("elle_cikarildi")
        if any(urlparse(k["url"]).path.startswith(p) for p in KISI_BILGISI_SAYFALARI):
            dok["uyarilar"].append("kisi_iletisim_bilgisi_iceriyor")
        dokumanlar.append(dok)

    # ---------------- Kopya tespiti ----------------
    # Aynı metne sahip belgelerden ilki tutulur; mevzuat > bilgi > duyuru önceliği
    oncelik = {"mevzuat_belge": 0, "bilgi_belge": 1, "bilgi_sayfa": 2, "duyuru": 3, "mevzuat_sayfa": 4}
    gruplar = defaultdict(list)
    for d in dokumanlar:
        if d["metin_parmak_izi"] and d["rag_uygun"]:
            gruplar[d["metin_parmak_izi"]].append(d)
    for grup in gruplar.values():
        if len(grup) > 1:
            grup.sort(key=lambda d: (oncelik.get(d["kaynak_turu"], 9), d["url"]))
            for d in grup[1:]:
                d["rag_uygun"], d["uygun_degil_nedeni"] = False, "kopya"
                d["kopyasi_oldugu_id"] = grup[0]["id"]

    # ---------------- Yakın kopya tespiti ----------------
    # Aynı belgenin farklı sürümleri (ör. "Sıkça Yapılan Hatalar" ve "Sıkça Yapılan Hatalar(3)")
    # birebir aynı olmasa da büyük ölçüde örtüşür; uzun olan tutulur.
    # Sadece PDF/DOCX belgelere uygulanır: duyurular aynı şablonla yazıldığı için metinleri çok
    # benzer olsa da ("1. Tur / 2. Tur Yedek Kayıt") her biri farklı tarih ve bilgi taşır.
    adaylar = sorted([d for d in dokumanlar if d["rag_uygun"] and d["kelime_sayisi"] >= 50
                      and d["kaynak_turu"].endswith("_belge")],
                     key=lambda d: (-d["kelime_sayisi"], oncelik.get(d["kaynak_turu"], 9)))
    kumeler = {d["id"]: parcalar(d["metin"]) for d in adaylar}
    for i, a in enumerate(adaylar):
        if not a["rag_uygun"]:
            continue
        for b in adaylar[i + 1:]:
            if not b["rag_uygun"] or b["kelime_sayisi"] < a["kelime_sayisi"] * 0.8:
                continue
            ka, kb = kumeler[a["id"]], kumeler[b["id"]]
            if len(ka & kb) / (len(ka | kb) or 1) >= YAKIN_KOPYA_BENZERLIGI:
                b["rag_uygun"], b["uygun_degil_nedeni"] = False, "yakin_kopya"
                b["kopyasi_oldugu_id"] = a["id"]

    # ---------------- Çıktılar ----------------
    if (CIKTI / "metinler").exists():
        shutil.rmtree(CIKTI / "metinler")
    (CIKTI / "metinler").mkdir(parents=True, exist_ok=True)
    dokumanlar.sort(key=lambda d: (oncelik.get(d["kaynak_turu"], 9), d["yayin_tarihi"] or "", d["baslik"]))
    with open(CIKTI / "documents.jsonl", "w", encoding="utf-8") as f:
        for d in dokumanlar:
            f.write(json.dumps(d, ensure_ascii=False) + "\n")
    for d in dokumanlar:
        klasor = CIKTI / "metinler" / d["kaynak_turu"]
        klasor.mkdir(exist_ok=True)
        on_ek = "" if d["rag_uygun"] else "_UYGUN_DEGIL_"
        bas = [f"BAŞLIK : {d['baslik']}", f"URL    : {d['url']}",
               f"TÜR    : {d['kaynak_turu']}" + (f"   YAYIN: {d['yayin_tarihi']}" if d["yayin_tarihi"] else ""),
               f"RAG    : {'uygun' if d['rag_uygun'] else 'UYGUN DEĞİL — ' + d['uygun_degil_nedeni']}",
               f"UYARI  : {', '.join(d['uyarilar']) or '-'}", "=" * 80, ""]
        (klasor / f"{on_ek}{slug(d['baslik'])}_{d['id']}.txt").write_text(
            "\n".join(bas) + d["metin"] + "\n", encoding="utf-8")
    rapor_yaz(dokumanlar)
    uygun = sum(d["rag_uygun"] for d in dokumanlar)
    logger.info(f"Bitti: {len(dokumanlar)} belge, {uygun} tanesi RAG için uygun. "
                f"Rapor: veri/islenmis/ayiklama_raporu.md")


def rapor_yaz(dok):
    uygun = [d for d in dok if d["rag_uygun"]]
    s = ["# Ayıklama Raporu", "", f"Oluşturulma: {simdi()}", "",
         "## Özet", "",
         f"- Toplam belge: **{len(dok)}**",
         f"- RAG için uygun: **{len(uygun)}**",
         f"- Uygun belgelerdeki toplam kelime: **{sum(d['kelime_sayisi'] for d in uygun):,}**".replace(",", "."),
         "", "## Türe göre", "", "| tür | toplam | uygun | uygun belgelerde kelime |", "|---|---|---|---|"]
    turler = Counter(d["kaynak_turu"] for d in dok)
    for t, n in turler.most_common():
        u = [d for d in uygun if d["kaynak_turu"] == t]
        s.append(f"| {t} | {n} | {len(u)} | {sum(d['kelime_sayisi'] for d in u):,} |".replace(",", "."))
    s += ["", "## Uygun olmama nedenleri", ""]
    nedenler = Counter(d["uygun_degil_nedeni"] for d in dok if not d["rag_uygun"])
    s += [f"- {n}: {a}" for n, a in nedenler.most_common()]
    for neden in nedenler:
        s += ["", f"### {neden}", ""]
        s += [f"- {d['baslik'][:90]} ({d['kaynak_turu']}, {d['kelime_sayisi']} kelime)"
              for d in dok if d["uygun_degil_nedeni"] == neden]
    s += ["", "## Uyarılar", ""]
    uy = Counter(u for d in dok for u in d["uyarilar"])
    for u, a in uy.most_common():
        s += [f"### {u} ({a})", ""] + [f"- {d['baslik'][:90]}" for d in dok if u in d["uyarilar"]] + [""]
    okuyucular = Counter((d["dosya_bilgisi"] or {}).get("okuyucu") for d in dok
                         if d["dosya_bilgisi"] and d["dosya_bilgisi"].get("bicim") == "pdf")
    s += ["## PDF okuyucuları", "", f"- {dict(okuyucular)}"]
    s += [f"- Yedek okuyucuyla okunan: {d['baslik'][:80]} ({d['dosya_bilgisi']['okuyucu']})" for d in dok
          if d["dosya_bilgisi"] and d["dosya_bilgisi"].get("bicim") == "pdf"
          and d["dosya_bilgisi"].get("okuyucu") not in (None, "pymupdf")]
    s += [""]
    s += ["## Mevzuat belgeleri (yürürlükte)", "", "| başlık | sayfa | kelime | e-imza | silinen kenar desenleri |",
          "|---|---|---|---|---|"]
    for d in dok:
        if d["kaynak_turu"] == "mevzuat_belge":
            fb = d["dosya_bilgisi"] or {}
            desen = "; ".join(fb.get("silinen_kenar_desenleri", [])[:3])[:120]
            s.append(f"| {d['baslik'][:70]} | {fb.get('sayfa_sayisi')} | {d['kelime_sayisi']} | "
                     f"{'evet' if fb.get('e_imzali') else '-'} | {desen} |")
    duy = [d for d in dok if d["kaynak_turu"] == "duyuru"]
    tarihli = [d for d in duy if d["yayin_tarihi"]]
    s += ["", "## Duyurular", "",
          f"- {len(duy)} duyurunun {len(tarihli)} tanesinde yayın tarihi bulundu"]
    if tarihli:
        s.append(f"- Tarih aralığı: {min(d['yayin_tarihi'] for d in tarihli)} — {max(d['yayin_tarihi'] for d in tarihli)}")
        s.append(f"- Yıllara göre: {dict(sorted(Counter(d['yayin_tarihi'][:4] for d in tarihli).items()))}")
    s += ["", "## En uzun 10 belge (uygun olanlar)", ""]
    s += [f"- {d['kelime_sayisi']:,} kelime — {d['baslik'][:90]}".replace(",", ".")
          for d in sorted(uygun, key=lambda d: -d["kelime_sayisi"])[:10]]
    s += ["", "Her belgenin okunabilir hali: veri/islenmis/metinler/<tür>/ "
              "(uygun olmayanların adı _UYGUN_DEGIL_ ile başlar)"]
    (CIKTI / "ayiklama_raporu.md").write_text("\n".join(s) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
