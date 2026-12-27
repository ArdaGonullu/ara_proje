"""
02_tarama.py — TARAMA ADIMI: pilot kapsamdaki sayfa ve belgeleri ham olarak indirir

İki aşamada çalışır:

  1) PLAN (kuru çalışma) — hiçbir içerik indirmez:
         python src/02_tarama.py --plan
     Site haritası, ana menü, mevzuat sayfaları ve duyuru listelerinden
     indirilecek adresleri toplar; veri/ham/plan.json ve plan_ozeti.md yazar.
     (Sadece liste sayfalarını okur: ~20-30 istek.)

  2) İNDİRME — plandaki adresleri indirir:
         python src/02_tarama.py --indir
         python src/02_tarama.py --indir --limit 10     # önce 10 tanesiyle deneme
         python src/02_tarama.py --indir --yenile       # öncekileri de yeniden indir
     Ham dosyalar veri/ham/sayfalar ve veri/ham/belgeler altına, her indirmenin
     kaydı veri/ham/manifest.jsonl dosyasına yazılır. Yarıda kesilirse tekrar
     çalıştırıldığında kaldığı yerden devam eder (indirilmiş olanları atlar).

Kayıt türleri:
  mevzuat_sayfa, mevzuat_belge, bilgi_sayfa, bilgi_belge, duyuru
Kişisel veri koruması: .xlsx/.xls/.csv uzantılı dosyalar indirilmez (tek istisna: config.yaml'daki
secili_belgeler listesine elle yazılan ders müfredatı).
"""
import argparse
import csv
import json
import re
import time
from collections import Counter, OrderedDict
from datetime import datetime
from urllib.parse import unquote, urlencode, urlparse

from bs4 import BeautifulSoup

from ortak import (ICERIK_BLOGU_ID, VERI, KibarOturum, ayarlari_yukle, dosya_adi_uret,
                   icerik_alani, icerik_hash, log_kur, site_ici_mi, url_normallestir,
                   uzanti, yol_haric_mi)

HAM = VERI / "ham"
ARDISIK_HATA_SINIRI = 5   # art arda bu kadar bağlantı hatası olursa site erişilemiyor kabul edilir
PLAN_DOSYASI = HAM / "plan.json"
MANIFEST = HAM / "manifest.jsonl"
TARIH_METNI = re.compile(r"^\d{1,2}\s*[A-Za-zÇĞİÖŞÜçğıöşü]{3}$")   # "06Eki" gibi
NODE_YOLU = re.compile(r"^/node/\d+$")
TR_SADELESTIR = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")


def sadelestir(metin):
    """Karşılaştırma için: Türkçe karakterleri sadeleştir, küçük harfe çevir, ayraçları boşluk yap."""
    metin = unquote(metin or "").translate(TR_SADELESTIR).lower()
    return re.sub(r"[_\s]+", " ", metin)


# ===========================================================================
# Ortak küçük yardımcılar
# ===========================================================================
def simdi():
    return datetime.now().isoformat(timespec="seconds")


def boyut_yaz(bayt):
    bayt = float(bayt or 0)
    for birim in ("B", "KB", "MB", "GB"):
        if bayt < 1024:
            return f"{bayt:.0f} {birim}" if birim == "B" else f"{bayt:.1f} {birim}"
        bayt /= 1024
    return f"{bayt:.1f} TB"


def blok_linkleri(html, sayfa_url, sadece_icerik=True):
    """Sayfanın içerik bloğundaki bağlantıları [(metin, tam_url)] olarak döndürür.
    sadece_icerik=False ise blok, 'diğer duyurular' gibi listeler ayıklanmadan kullanılır
    (duyuru liste sayfaları için gerekli)."""
    if sadece_icerik:
        blok = icerik_alani(html)
    else:
        blok = BeautifulSoup(html, "lxml").find(id=ICERIK_BLOGU_ID)
    if blok is None:
        return []
    sonuc = []
    for a in blok.find_all("a", href=True):
        href = a["href"].strip()
        if not href or href.startswith(("mailto:", "tel:", "javascript:", "#")):
            continue
        sonuc.append((a.get_text(" ", strip=True), url_normallestir(href, sayfa_url)))
    return sonuc


class Kapsam:
    """config.yaml'daki kapsam kurallarını tek yerde toplar."""

    def __init__(self, ayarlar):
        self.ayarlar = ayarlar
        k = ayarlar["kapsam"]
        self.k = k
        self.taban = ayarlar["site"]["taban_url"]
        self.indirilecek = set(k["indirilecek_dosya_uzantilari"])
        self.asla = set(k["asla_indirme_uzantilari"])
        self.haric = k["haric_yol_onekleri"]
        self.riskli_kelimeler = [sadelestir(x) for x in k.get("kisisel_veri_anahtar_kelimeleri", [])]
        self.elle_onaylanan = {url_normallestir(u) for u in (k.get("elle_onaylanan_dosyalar") or [])}
        self.secili_ekler = {url_normallestir(u) for u in (k["duyurular"].get("secili_ekler") or [])}

    def sayfa_mi(self, url):
        """Taranabilir bir site içi HTML sayfası mı?"""
        return (site_ici_mi(url, self.ayarlar) and not uzanti(url)
                and not yol_haric_mi(url, self.haric))

    def bilgi_sayfasi_mi(self, url):
        yol = urlparse(url).path
        return self.sayfa_mi(url) and any(
            yol == o or yol.startswith(o + "/") for o in self.k["bilgi_sayfalari"]["yol_onekleri"])

    def dosya_karari(self, url, metin="", kelime_kontrolu=True):
        """Bir dosya bağlantısı için karar: 'indir', 'kisisel_veri_riski', 'dis_site', 'desteklenmeyen'.
        kelime_kontrolu=False: anahtar kelime filtresi uygulanmaz (mevzuat bölümündeki yönetmelik
        ve esas metinleri için; ör. "Orijinallik Raporu Esasları EYK Kararı" bir mevzuat metnidir).
        Excel/CSV yasağı her durumda geçerlidir."""
        uz = uzanti(url)
        if uz in self.asla:
            return "kisisel_veri_riski"
        if not kelime_kontrolu or url in self.elle_onaylanan:
            return self._uzanti_karari(url, uz)
        dosya_adi = sadelestir(urlparse(url).path.rsplit("/", 1)[-1])
        bag_metni = sadelestir(metin)
        for kelime in self.riskli_kelimeler:
            # Başta her zaman kelime sınırı aranır. Tek kelimelerde ("asil") sonda da aranır ki
            # "asilama" gibi alakasız kelimeler yakalanmasın; çok kelimeli ifadelerde ek alabilir
            # ("degerlendirme sonuc" -> "degerlendirme sonuclari").
            son = r"($|[^a-z])" if " " not in kelime else ""
            desen = r"(^|[^a-z])" + re.escape(kelime).replace(r"\ ", r"[\s\-]") + son
            if re.search(desen, dosya_adi.replace("-", " ") + " | " + bag_metni):
                return "kisisel_veri_riski"
        return self._uzanti_karari(url, uz)

    def _uzanti_karari(self, url, uz):
        if not site_ici_mi(url, self.ayarlar):
            return "dis_site"
        if uz in self.indirilecek:
            return "indir"
        return "desteklenmeyen"


# ===========================================================================
# 1) PLAN
# ===========================================================================
def plan_olustur(ayarlar, logger):
    kap = Kapsam(ayarlar)
    oturum = KibarOturum(ayarlar, logger)
    oturum.robots_yukle(kap.taban)
    gorevler = OrderedDict()   # url -> görev (aynı adres iki kez eklenmesin)
    arsiv_listesi, dis_baglantilar = [], []

    def ekle(url, tur, kaynak, **ek):
        if url not in gorevler:
            gorevler[url] = {"url": url, "tur": tur, "kaynak": kaynak, **ek}

    # ---------- Mevzuat ----------
    if kap.k["mevzuat"]["aktif"]:
        logger.info("Plan 1/3: mevzuat sayfaları")
        liste_url = url_normallestir(kap.k["mevzuat"]["liste_sayfasi"], kap.taban)
        arsiv_url = url_normallestir(kap.k["mevzuat"]["arsiv_sayfasi"], kap.taban)
        yanit = oturum.get(liste_url)
        mevzuat_sayfalari = set()
        if yanit is not None and yanit.status_code == 200:
            # Menüde ve liste sayfasında /mevzuat/... ile başlayan tüm sayfalar
            for a in BeautifulSoup(yanit.text, "lxml").find_all("a", href=True):
                u = url_normallestir(a["href"], yanit.url)
                if site_ici_mi(u, ayarlar) and urlparse(u).path.startswith("/mevzuat/") and not uzanti(u):
                    mevzuat_sayfalari.add(u)
        else:
            logger.error("Mevzuat liste sayfası okunamadı.")
        for sayfa in sorted(mevzuat_sayfalari):
            arsiv_mi = sayfa == arsiv_url
            ekle(sayfa, "mevzuat_sayfa", "mevzuat_listesi", arsiv=arsiv_mi)
            y = oturum.get(sayfa)
            if y is None or y.status_code != 200:
                continue
            for metin, u in blok_linkleri(y.text, y.url):
                if not uzanti(u) and site_ici_mi(u, ayarlar):
                    continue                     # sayfa içi gezinme linki
                karar = kap.dosya_karari(u, metin, kelime_kontrolu=False) if uzanti(u) else "dis_site"
                if arsiv_mi:
                    arsiv_listesi.append({"baslik": metin, "url": u, "site_ici": site_ici_mi(u, ayarlar)})
                elif karar == "indir" and kap.k["mevzuat"]["dosyalari_indir"]:
                    ekle(u, "mevzuat_belge", "mevzuat_sayfasi", kaynak_sayfa=sayfa, baglanti_metni=metin)
                elif karar == "dis_site":
                    dis_baglantilar.append({"kaynak_sayfa": sayfa, "metin": metin, "url": u})
                elif karar == "kisisel_veri_riski":
                    logger.warning(f"Kişisel veri riski, plana alınmadı: {metin} → {u}")

    # ---------- Bilgi sayfaları ----------
    if kap.k["bilgi_sayfalari"]["aktif"]:
        logger.info("Plan 2/3: bilgi sayfaları (ana menü + site haritası)")
        y = oturum.get(url_normallestir("/", kap.taban))
        if y is not None and y.status_code == 200:
            nav = BeautifulSoup(y.text, "lxml").select_one("nav.ymh__nav")
            for a in (nav.find_all("a", href=True) if nav else []):
                u = url_normallestir(a["href"], y.url)
                if not kap.sayfa_mi(u) or urlparse(u).path.startswith("/mevzuat"):
                    continue
                # Menüdeki /node/... bağlantıları da (Mezuniyet Takvimi gibi) bilgi sayfasıdır
                if kap.bilgi_sayfasi_mi(u) or NODE_YOLU.match(urlparse(u).path):
                    ekle(u, "bilgi_sayfa", "ana_menu", menu_metni=a.get_text(" ", strip=True))
        sh = oturum.get(url_normallestir(kap.k["site_haritasi"], kap.taban))
        if sh is not None and sh.status_code == 200:
            dogru = kap.k["site_haritasi_dogru_alan_adi"]
            for loc in re.findall(r"<loc>(.*?)</loc>", sh.text):
                p = urlparse(loc.strip())
                u = url_normallestir(f"https://{dogru}{p.path}" + (f"?{p.query}" if p.query else ""))
                if kap.bilgi_sayfasi_mi(u):
                    ekle(u, "bilgi_sayfa", "site_haritasi")
        else:
            logger.warning("Site haritası okunamadı; yalnızca menü kullanılacak.")
        # Program sayfaları: menüde ve site haritasında yok, yalnızca liste sayfalarının içinden bağlantılı
        for yol in kap.k["bilgi_sayfalari"].get("program_listeleri") or []:
            liste = url_normallestir(yol, kap.taban)
            y = oturum.get(liste)
            if y is None or y.status_code != 200:
                logger.error(f"Program listesi okunamadı: {liste}")
                continue
            bulunan = {}
            for metin, u in blok_linkleri(y.text, y.url):
                if site_ici_mi(u, ayarlar) and NODE_YOLU.match(urlparse(u).path):
                    bulunan.setdefault(u, metin)
            for u, metin in bulunan.items():
                ekle(u, "bilgi_sayfa", "program_listesi", liste_sayfasi=liste, liste_metni=metin)
            logger.info(f"   {urlparse(liste).path}: {len(bulunan)} program sayfası")
        for yol in kap.k["bilgi_sayfalari"].get("ek_sayfalar") or []:
            ekle(url_normallestir(yol, kap.taban), "bilgi_sayfa", "program_listesi", liste_metni="(elle eklendi)")

    # ---------- Elle seçilen belgeler (SKS ücretleri, ÖSYM / YÖK belgeleri, müfredat) ----------
    for b in kap.k.get("secili_belgeler") or []:
        ekle(url_normallestir(b["url"]), "bilgi_belge", "secili_belge", kaynak_sayfa=b.get("kaynak_sayfa"),
             baglanti_metni=b["baslik"])

    # ---------- Duyurular ----------
    if kap.k["duyurular"]["aktif"]:
        d = kap.k["duyurular"]
        for yil in d["yillar"]:
            logger.info(f"Plan 3/3: {yil} duyuruları listeleniyor")
            sayfa_no, son_sayfa, yil_toplam = 0, None, 0
            while True:
                parametreler = {d["yil_parametresi"]: yil, d["kategori_parametresi"]: d["kategori"]}
                if sayfa_no:
                    parametreler["page"] = sayfa_no
                liste = url_normallestir(d["liste_sayfasi"], kap.taban) + "?" + urlencode(parametreler)
                y = oturum.get(liste)
                if y is None or y.status_code != 200:
                    logger.error(f"Duyuru listesi okunamadı: {liste}")
                    break
                linkler = blok_linkleri(y.text, y.url, sadece_icerik=False)
                yeni = 0
                for metin, u in linkler:
                    if TARIH_METNI.match(metin) and NODE_YOLU.match(urlparse(u).path):
                        if u not in gorevler:
                            yeni += 1
                        ekle(u, "duyuru", f"duyuru_listesi_{yil}", liste_tarihi=metin, yil=yil)
                yil_toplam += yeni
                if son_sayfa is None:   # filtreli listenin son sayfa numarası
                    nolar = [int(m) for _, u in linkler for m in re.findall(r"[?&]page=(\d+)", u)]
                    son_sayfa = max(nolar) if nolar else 0
                if yeni == 0 or sayfa_no >= son_sayfa:
                    break
                sayfa_no += 1
            logger.info(f"   {yil}: {yil_toplam} duyuru ({sayfa_no + 1} liste sayfası)")

    # ---------- Kaydet ----------
    HAM.mkdir(parents=True, exist_ok=True)
    plan = {"olusturma": simdi(), "plan_istek_sayisi": oturum.istek_sayisi,
            "gorevler": list(gorevler.values()), "arsiv_listesi": arsiv_listesi,
            "dis_baglantilar": dis_baglantilar}
    PLAN_DOSYASI.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    plan_ozeti_yaz(plan, oturum.gecikme)
    logger.info(f"Plan hazır: {len(gorevler)} görev. Özet: veri/ham/plan_ozeti.md")


def plan_ozeti_yaz(plan, gecikme):
    say = Counter(g["tur"] for g in plan["gorevler"])
    kaynak = Counter((g["tur"], g["kaynak"]) for g in plan["gorevler"])
    toplam = len(plan["gorevler"])
    s = ["# Tarama Planı (kuru çalışma)", "", f"Oluşturulma: {plan['olusturma']}  ",
         f"Plan için atılan istek: {plan['plan_istek_sayisi']}", "",
         "## İndirilecekler", "", "| tür | adet |", "|---|---|"]
    s += [f"| {t} | {n} |" for t, n in say.most_common()]
    s += [f"| **toplam** | **{toplam}** |", "",
          f"Tahmini süre: ~{toplam * gecikme / 60:.0f} dakika (istek başına {gecikme} sn bekleme). "
          "Bilgi sayfalarına bağlı belgeler indirme sırasında bulunur; süre biraz uzayabilir.", "",
          "## Kaynaklara göre", ""]
    s += [f"- {t} ← {k}: {n}" for (t, k), n in sorted(kaynak.items())]
    s += ["", f"## Arşiv (indirilmeyecek, sadece liste): {len(plan['arsiv_listesi'])} belge", ""]
    s += [f"- {a['baslik']}" for a in plan["arsiv_listesi"]]
    s += ["", f"## Dış bağlantılar (indirilmeyecek): {len(plan['dis_baglantilar'])}", ""]
    s += [f"- {d['metin']} → {d['url']}" for d in plan["dis_baglantilar"]]
    s += ["", "## Mevzuat belgeleri", ""]
    s += [f"- {g.get('baglanti_metni', '')} → {g['url']}" for g in plan["gorevler"] if g["tur"] == "mevzuat_belge"]
    s += ["", "## Bilgi sayfaları", ""]
    s += [f"- {g['url']}" for g in plan["gorevler"] if g["tur"] == "bilgi_sayfa"]
    (HAM / "plan_ozeti.md").write_text("\n".join(s) + "\n", encoding="utf-8")


# ===========================================================================
# 2) İNDİRME
# ===========================================================================
def manifest_oku():
    kayitlar = {}
    if MANIFEST.exists():
        for satir in MANIFEST.read_text(encoding="utf-8").splitlines():
            if satir.strip():
                k = json.loads(satir)
                kayitlar[k["url"]] = k        # aynı URL birden çok kez varsa sonuncusu geçerli
    return kayitlar


def manifest_yaz(kayit):
    with open(MANIFEST, "a", encoding="utf-8") as f:
        f.write(json.dumps(kayit, ensure_ascii=False) + "\n")


def indir(ayarlar, logger, limit=None, yenile=False):
    if not PLAN_DOSYASI.exists():
        logger.error("Önce plan oluşturun:  python src/02_tarama.py --plan")
        return
    plan = json.loads(PLAN_DOSYASI.read_text(encoding="utf-8"))
    kap = Kapsam(ayarlar)
    oturum = KibarOturum(ayarlar, logger)
    oturum.robots_yukle(kap.taban)
    en_buyuk = kap.k["en_buyuk_dosya_mb"] * 1024 * 1024
    onceki = manifest_oku()

    kuyruk = list(plan["gorevler"])
    gorulen = {g["url"] for g in kuyruk}
    ekler, dis, atlanan_kisisel = [], [], []
    sayac = Counter()
    islenen = 0
    ardisik_hata = 0
    baslangic = time.monotonic()

    i = 0
    while i < len(kuyruk):
        g = kuyruk[i]
        i += 1
        if limit is not None and islenen >= limit:
            break
        url, tur = g["url"], g["tur"]
        eski = onceki.get(url)
        if eski and eski.get("durum") == "ok" and not yenile and (VERI / eski["yerel_yol"]).exists():
            sayac["atlandi_zaten_var"] += 1
            # Atlanan sayfaların da ekleri/belgeleri listelere girsin (listeler eksik yazılmasın)
            if tur in ("bilgi_sayfa", "duyuru"):
                html = (VERI / eski["yerel_yol"]).read_text(encoding="utf-8", errors="replace")
                if tur == "duyuru":
                    duyuru_eklerini_topla(html, url, kap, ekler, kuyruk, gorulen)
                elif kap.k["bilgi_sayfalari"]["dosyalari_indir"]:
                    belge_gorevleri_ekle(html, url, kap, kuyruk, gorulen, dis, atlanan_kisisel)
            continue

        islenen += 1
        belge_mi = tur.endswith("_belge")
        yanit = oturum.get(url, stream=belge_mi)
        kayit = {"url": url, "tur": tur, "kaynak": g.get("kaynak"), "indirme_zamani": simdi(),
                 **{k: v for k, v in g.items() if k not in ("url", "tur", "kaynak")}}
        if yanit is None:
            kayit["durum"] = "baglanti_hatasi"
        elif yanit.status_code != 200:
            kayit["durum"] = f"http_{yanit.status_code}"
        else:
            tip = yanit.headers.get("Content-Type", "")
            kayit.update({"son_url": yanit.url, "content_type": tip,
                          "http_last_modified": yanit.headers.get("Last-Modified"),
                          "etag": yanit.headers.get("ETag")})
            if belge_mi:
                boyut = yanit.headers.get("Content-Length")
                if boyut and boyut.isdigit() and int(boyut) > en_buyuk:
                    kayit["durum"] = "cok_buyuk"
                    yanit.close()
                elif "text/html" in tip:
                    kayit["durum"] = "belge_yerine_html"    # kırık link: dosya yerine hata sayfası
                    yanit.close()
                else:
                    icerik = yanit.content
                    kayit.update(belge_kaydet(icerik, url))
            else:
                icerik = yanit.content
                kayit.update(sayfa_kaydet(icerik, url, tur))
                html = yanit.text
                kanonik = BeautifulSoup(html, "lxml").find("link", rel="canonical")
                if kanonik and kanonik.get("href"):
                    kayit["kanonik_url"] = url_normallestir(kanonik["href"])
                if tur == "duyuru":
                    duyuru_eklerini_topla(html, url, kap, ekler, kuyruk, gorulen)
                elif tur == "bilgi_sayfa" and kap.k["bilgi_sayfalari"]["dosyalari_indir"]:
                    belge_gorevleri_ekle(html, url, kap, kuyruk, gorulen, dis, atlanan_kisisel)
        if kayit["durum"] != "ok":
            if eski and eski.get("durum") == "ok":
                kayit["onceki_basarili_surum"] = eski.get("yerel_yol")
            logger.warning(f"[{i}/{len(kuyruk)}] {tur:13s} {kayit['durum']}: {url}")
        else:
            degisim = ""
            if eski and eski.get("sha256"):
                degisim = " (değişmedi)" if eski["sha256"] == kayit["sha256"] else " (DEĞİŞTİ)"
                kayit["degisti"] = eski["sha256"] != kayit["sha256"]
            logger.info(f"[{i}/{len(kuyruk)}] {tur:13s} ok {boyut_yaz(kayit['boyut']):>9s}{degisim}  {url}")
        sayac[kayit["durum"]] += 1
        manifest_yaz(kayit)
        ardisik_hata = ardisik_hata + 1 if kayit["durum"] == "baglanti_hatasi" else 0
        if ardisik_hata >= ARDISIK_HATA_SINIRI:
            logger.error(f"Art arda {ARDISIK_HATA_SINIRI} bağlantı hatası: site şu an erişilemiyor olabilir "
                         "(veya internet bağlantısı yok). Tarama durduruldu. Daha sonra aynı komutla "
                         "(--indir) tekrar çalıştırın; indirilmiş olanlar atlanır, kaldığı yerden devam eder.")
            break

    sure = time.monotonic() - baslangic
    yan_listeleri_yaz(ekler, dis, atlanan_kisisel)
    tarama_raporu_yaz(sayac, sure, oturum.istek_sayisi, limit)
    logger.info(f"Bitti: {dict(sayac)} — {sure / 60:.1f} dk. Rapor: veri/ham/tarama_raporu.md")


def duyuru_eklerini_topla(html, duyuru_url, kap, ekler, kuyruk=None, gorulen=None):
    """Duyurudaki ek dosyaları listeler. Genel kural: ekler indirilmez. İstisna: config.yaml'daki
    duyurular -> secili_ekler listesinde olanlar (kişisel veri filtresinden geçerlerse) indirme
    kuyruğuna bilgi_belge olarak eklenir; kaynak sayfaları duyurunun kendisidir."""
    for metin, u in blok_linkleri(html, duyuru_url):
        if uzanti(u):
            karar = kap.dosya_karari(u, metin)
            if karar == "kisisel_veri_riski":
                durum = "kisisel_veri_riski"
            elif u in kap.secili_ekler and karar == "indir" and kuyruk is not None:
                durum = "secildi_indiriliyor"
                if u not in gorulen:
                    gorulen.add(u)
                    kuyruk.append({"url": u, "tur": "bilgi_belge", "kaynak": "duyuru_eki",
                                   "kaynak_sayfa": duyuru_url, "baglanti_metni": metin})
            else:
                durum = "listelendi_indirilmedi"
            ekler.append({"duyuru_url": duyuru_url, "metin": metin, "url": u, "uzanti": uzanti(u),
                          "karar": durum})


def belge_gorevleri_ekle(html, sayfa_url, kap, kuyruk, gorulen, dis, atlanan_kisisel):
    """Bir bilgi sayfasındaki belge bağlantılarını indirme kuyruğuna ekler."""
    for metin, u in blok_linkleri(html, sayfa_url):
        if not uzanti(u):
            if not site_ici_mi(u, kap.ayarlar):
                dis.append({"kaynak_sayfa": sayfa_url, "metin": metin, "url": u})
            continue
        karar = kap.dosya_karari(u, metin)
        if karar == "indir" and u not in gorulen:
            gorulen.add(u)
            kuyruk.append({"url": u, "tur": "bilgi_belge", "kaynak": "bilgi_sayfasi",
                           "kaynak_sayfa": sayfa_url, "baglanti_metni": metin})
        elif karar == "kisisel_veri_riski":
            atlanan_kisisel.append({"kaynak_sayfa": sayfa_url, "metin": metin, "url": u})
        elif karar == "dis_site":
            dis.append({"kaynak_sayfa": sayfa_url, "metin": metin, "url": u})


def sayfa_kaydet(icerik, url, tur):
    klasor = HAM / "sayfalar" / tur
    klasor.mkdir(parents=True, exist_ok=True)
    yol = klasor / dosya_adi_uret(url, ".html")
    yol.write_bytes(icerik)
    return {"durum": "ok", "yerel_yol": str(yol.relative_to(VERI)), "boyut": len(icerik),
            "sha256": icerik_hash(icerik)}


def belge_kaydet(icerik, url):
    klasor = HAM / "belgeler"
    klasor.mkdir(parents=True, exist_ok=True)
    yol = klasor / dosya_adi_uret(url, uzanti(url) or ".bin")
    yol.write_bytes(icerik)
    sonuc = {"durum": "ok", "yerel_yol": str(yol.relative_to(VERI)), "boyut": len(icerik),
             "sha256": icerik_hash(icerik)}
    if uzanti(url) == ".pdf" and not icerik.startswith(b"%PDF"):
        sonuc["uyari"] = "pdf_imzasi_yok"
    return sonuc


def yan_listeleri_yaz(ekler, dis, atlanan_kisisel):
    def csv_yaz(ad, satirlar, alanlar):
        with open(HAM / ad, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=alanlar)
            w.writeheader()
            for s in satirlar:
                w.writerow({k: s.get(k, "") for k in alanlar})
    if ekler:
        csv_yaz("duyuru_ekleri.csv", ekler, ["duyuru_url", "metin", "url", "uzanti", "karar"])
    if dis:
        csv_yaz("dis_baglantilar_bilgi_sayfalari.csv", dis, ["kaynak_sayfa", "metin", "url"])
    if atlanan_kisisel:
        csv_yaz("atlanan_kisisel_veri_riskli.csv", atlanan_kisisel, ["kaynak_sayfa", "metin", "url"])


def tarama_raporu_yaz(sayac, sure, istek, limit):
    kayitlar = manifest_oku()
    ok = [k for k in kayitlar.values() if k.get("durum") == "ok"]
    tur_say = Counter(k["tur"] for k in ok)
    tur_boyut = Counter()
    for k in ok:
        tur_boyut[k["tur"]] += k.get("boyut", 0)
    hatalar = [k for k in kayitlar.values() if k.get("durum") != "ok"]
    kanonik = Counter(k.get("kanonik_url") for k in ok if k.get("kanonik_url"))
    kopyalar = {u: n for u, n in kanonik.items() if n > 1}
    s = ["# Tarama Raporu", "", f"Oluşturulma: {simdi()}  ",
         f"Bu çalıştırma: {dict(sayac)} — {sure / 60:.1f} dk, {istek} istek"
         + (f" (deneme: --limit {limit})" if limit else ""), "",
         "## Toplam (tüm çalıştırmalar, manifest'e göre)", "", "| tür | adet | ham boyut |", "|---|---|---|"]
    s += [f"| {t} | {n} | {boyut_yaz(tur_boyut[t])} |" for t, n in tur_say.most_common()]
    s += [f"| **toplam** | **{len(ok)}** | **{boyut_yaz(sum(tur_boyut.values()))}** |", ""]
    s += [f"## Hatalı / atlanan kayıtlar: {len(hatalar)}", ""]
    s += [f"- {k['durum']} — {k['tur']} — {k['url']}" for k in hatalar]
    uyarilar = [k for k in ok if k.get("uyari")]
    if uyarilar:
        s += ["", "## Uyarılar", ""] + [f"- {k['uyari']} — {k['url']}" for k in uyarilar]
    s += ["", f"## Aynı sayfaya giden farklı adresler (kanonik URL'ye göre): {len(kopyalar)}", ""]
    s += [f"- {u} ({n} kez)" for u, n in kopyalar.items()]
    s += ["", "Yan listeler: duyuru_ekleri.csv, dis_baglantilar_bilgi_sayfalari.csv, "
              "atlanan_kisisel_veri_riskli.csv (varsa)"]
    (HAM / "tarama_raporu.md").write_text("\n".join(s) + "\n", encoding="utf-8")


# ===========================================================================
def main():
    ap = argparse.ArgumentParser(description="Pilot kapsam tarayıcısı")
    mod = ap.add_mutually_exclusive_group(required=True)
    mod.add_argument("--plan", action="store_true", help="Kuru çalışma: indirilecekleri listele")
    mod.add_argument("--indir", action="store_true", help="Plandaki adresleri indir")
    ap.add_argument("--limit", type=int, default=None, help="En fazla bu kadar adres indir (deneme için)")
    ap.add_argument("--yenile", action="store_true", help="Daha önce indirilenleri de yeniden indir")
    arg = ap.parse_args()
    ayarlar = ayarlari_yukle()
    logger = log_kur("02_tarama")
    if arg.plan:
        plan_olustur(ayarlar, logger)
    else:
        indir(ayarlar, logger, limit=arg.limit, yenile=arg.yenile)


if __name__ == "__main__":
    main()
