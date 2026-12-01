"""
01_kesif.py — KEŞİF ADIMI: siteyi taramadan önce tanımak

Bu script siteye en fazla ~40 istek atar, toplu indirme YAPMAZ. Şunları yapar:
  1. robots.txt'yi indirir: hangi yollara girmememizin istendiğine bakar.
  2. Site haritası (sitemap.xml) var mı diye bakar.
  3. config.yaml'daki örnek sayfaların HAM HTML'ini kaydeder.
     -> Ana içeriğin HTML'de hangi etiketin içinde olduğunu bu dosyalara
        bakarak belirleyeceğiz (tahmin yerine gerçek veriye dayanmak için).
  4. Örnek sayfalardaki tüm linkleri çıkarır ve türlerine göre sayar.
  5. Mevzuat sayfalarındaki belge bağlantılarını bulur ve boyutlarını
     indirmeden (sadece başlık bilgisiyle) ölçer.
  6. Duyurular sayfasındaki yıl filtresini ve sayfalamayı tespit eder,
     pilot kapsam (2025-2026 duyuruları) için gerçek sayıyı tahmin eder.
Sonuçlar: veri/kesif/ klasörüne yazılır (kesif_raporu.md en önemlisi).

Çalıştırma (proje klasöründe, sanal ortam aktifken):
    python src/01_kesif.py
"""
import csv
import json
import re
from collections import Counter
from datetime import datetime
from urllib.parse import parse_qs, unquote, urlparse

from bs4 import BeautifulSoup

from ortak import (VERI, KibarOturum, ayarlari_yukle, log_kur, site_ici_mi,
                   url_normallestir)

DOSYA_UZANTILARI = (".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
                    ".odt", ".zip", ".rar")
# Duyuru listesindeki tarih bağlantıları "06Eki", "28Eyl" biçiminde
TARIH_METNI = re.compile(r"^\d{1,2}\s*[A-Za-zÇĞİÖŞÜçğıöşü]{3}$")


# ---------------------------------------------------------------------------
# Küçük yardımcılar
# ---------------------------------------------------------------------------
def dosya_linki_mi(url):
    yol = unquote(urlparse(url).path).lower()
    return yol.endswith(DOSYA_UZANTILARI)


def boyut_yaz(bayt):
    if bayt is None:
        return "?"
    bayt = float(bayt)
    for birim in ("B", "KB", "MB", "GB"):
        if bayt < 1024:
            return f"{bayt:.0f} {birim}" if birim == "B" else f"{bayt:.1f} {birim}"
        bayt /= 1024
    return f"{bayt:.1f} TB"


def linkleri_cikar(html, sayfa_url):
    """Sayfadaki tüm <a href> bağlantılarını [(metin, tam_url), ...] olarak döndürür."""
    corba = BeautifulSoup(html, "lxml")
    sonuc = []
    for a in corba.find_all("a", href=True):
        href = a["href"].strip()
        if not href or href.startswith(("mailto:", "tel:", "javascript:", "#")):
            continue
        sonuc.append((a.get_text(" ", strip=True), url_normallestir(href, sayfa_url)))
    return sonuc


def son_sayfa_no(linkler):
    """Drupal sayfalaması ?page=N (0'dan başlar). En büyük N'i bulur."""
    en_buyuk = 0
    for _, url in linkler:
        sayfa = parse_qs(urlparse(url).query).get("page")
        if sayfa and sayfa[0].isdigit():
            en_buyuk = max(en_buyuk, int(sayfa[0]))
    return en_buyuk


def duyuru_ogesi_sayisi(linkler):
    """Liste sayfasındaki duyuru sayısı = tarih metinli (06Eki gibi) farklı node linki sayısı."""
    return len({url for metin, url in linkler if TARIH_METNI.match(metin) and "/node/" in url})


# ---------------------------------------------------------------------------
def main():
    ayarlar = ayarlari_yukle()
    logger = log_kur("01_kesif")
    taban = ayarlar["site"]["taban_url"]
    kesif = VERI / "kesif"
    (kesif / "ornek_html").mkdir(parents=True, exist_ok=True)
    (kesif / "mevzuat_sayfalari").mkdir(parents=True, exist_ok=True)

    oturum = KibarOturum(ayarlar, logger)
    onbellek = {}   # aynı sayfayı iki kez istememek için: url -> yanıt
    ozet = {"tarih": datetime.now().isoformat(timespec="seconds")}

    def getir(url):
        if url not in onbellek:
            onbellek[url] = oturum.get(url)
        return onbellek[url]

    # ---------------- 1) robots.txt ----------------
    logger.info("1/6 robots.txt kontrol ediliyor")
    yanit = oturum.robots_yukle(taban)
    robots_metni = yanit.text if (yanit is not None and yanit.status_code == 200) else ""
    (kesif / "robots.txt").write_text(robots_metni, encoding="utf-8")
    satirlar = [s.strip() for s in robots_metni.splitlines()]
    ozet["robots"] = {
        "bulundu": bool(robots_metni),
        "disallow": [s.split(":", 1)[1].strip() for s in satirlar if s.lower().startswith("disallow:")],
        "sitemap": [s.split(":", 1)[1].strip() for s in satirlar if s.lower().startswith("sitemap:")],
        "crawl_delay": oturum.robots.crawl_delay(oturum.user_agent),
        "kullanilan_bekleme_sn": oturum.gecikme,
    }

    # ---------------- 2) sitemap ----------------
    logger.info("2/6 site haritası aranıyor")
    ozet["sitemap"] = {"bulundu": False}
    for aday in (ozet["robots"]["sitemap"] or [taban + "/sitemap.xml"])[:3]:
        yanit = getir(url_normallestir(aday))
        if yanit is None or yanit.status_code != 200:
            continue
        metin = yanit.text
        if "<urlset" in metin or "<sitemapindex" in metin:
            (kesif / "sitemap.xml").write_text(metin, encoding="utf-8")
            ozet["sitemap"] = {
                "bulundu": True,
                "url": aday,
                "tur": "indeks (alt haritalar var)" if "<sitemapindex" in metin else "tek harita",
                "loc_sayisi": len(re.findall(r"<loc>", metin)),
            }
            break

    # ---------------- 3) örnek sayfalar ----------------
    logger.info("3/6 örnek sayfaların ham HTML'i kaydediliyor")
    ornekler = []
    basliklar = {}
    tum_linkler = {}   # url -> metin (bütün örnek sayfalardan)
    for ad, yol in ayarlar["kesif"]["ornek_sayfalar"].items():
        url = url_normallestir(yol, taban)
        yanit = getir(url)
        if yanit is None:
            ornekler.append({"ad": ad, "url": url, "durum": "HATA"})
            continue
        (kesif / "ornek_html" / f"{ad}.html").write_bytes(yanit.content)
        ornekler.append({
            "ad": ad, "url": url, "durum": yanit.status_code,
            "tur": yanit.headers.get("Content-Type", "-"),
            "boyut": len(yanit.content),
            "yonlendirme": yanit.url if url_normallestir(yanit.url) != url else "",
        })
        basliklar[ad] = {k: yanit.headers.get(k) for k in
                         ("Last-Modified", "ETag", "Cache-Control", "Content-Type", "Server", "X-Generator")}
        if yanit.status_code == 200 and "html" in yanit.headers.get("Content-Type", ""):
            for metin, link in linkleri_cikar(yanit.text, yanit.url):
                tum_linkler.setdefault(link, metin)
    ozet["ornek_sayfalar"] = ornekler
    (kesif / "ornek_basliklar.json").write_text(json.dumps(basliklar, ensure_ascii=False, indent=2), encoding="utf-8")

    # ---------------- 4) link envanteri ----------------
    logger.info("4/6 link envanteri çıkarılıyor")

    def kategori(url):
        if not site_ici_mi(url, ayarlar):
            return "dis_site: " + urlparse(url).netloc
        if dosya_linki_mi(url):
            return "dosya"
        ilk = urlparse(url).path.strip("/").split("/")[0]
        return "/" + ilk if ilk else "/ (anasayfa)"

    sayac = Counter()
    with open(kesif / "link_envanteri.csv", "w", newline="", encoding="utf-8-sig") as f:
        yazici = csv.writer(f)
        yazici.writerow(["kategori", "metin", "url"])
        for link, metin in sorted(tum_linkler.items()):
            kat = kategori(link)
            sayac[kat] += 1
            yazici.writerow([kat, metin, link])
    ozet["link_envanteri"] = {"toplam_farkli_link": len(tum_linkler), "kategoriler": dict(sayac.most_common())}

    # ---------------- 5) mevzuat belgeleri ----------------
    logger.info("5/6 mevzuat sayfaları ve belgeleri inceleniyor")
    anasayfa_linkleri = set()
    if onbellek.get(url_normallestir("/", taban)) is not None:
        anasayfa_linkleri = {u for _, u in linkleri_cikar(onbellek[url_normallestir("/", taban)].text, taban)}
    mevzuat_sayfalari = sorted({u for u in tum_linkler
                                if site_ici_mi(u, ayarlar) and urlparse(u).path.startswith("/mevzuat/")})
    mevzuat = []
    for sayfa_url in mevzuat_sayfalari:
        yanit = getir(sayfa_url)
        if yanit is None or yanit.status_code != 200:
            mevzuat.append({"sayfa": sayfa_url, "hata": getattr(yanit, "status_code", "baglanti")})
            continue
        slug = urlparse(sayfa_url).path.rstrip("/").split("/")[-1]
        (kesif / "mevzuat_sayfalari" / f"{slug}.html").write_bytes(yanit.content)
        baslik = BeautifulSoup(yanit.text, "lxml").title
        linkler = linkleri_cikar(yanit.text, yanit.url)
        # Sayfaya özgü bağlantılar = anasayfada (menü/altbilgi) bulunmayanlar
        ozgu = [(m, u) for m, u in linkler if u not in anasayfa_linkleri and u != sayfa_url]
        arsiv_mi = slug == "arsiv"
        belgeler = []
        for metin, u in ozgu:
            if dosya_linki_mi(u):
                bilgi = {"metin": metin, "url": u, "site_ici": site_ici_mi(u, ayarlar)}
                if not arsiv_mi and bilgi["site_ici"]:
                    h = oturum.head(u)   # indirmeden boyut öğren
                    if h is not None:
                        bilgi.update({
                            "durum": h.status_code,
                            "boyut": int(h.headers["Content-Length"]) if h.headers.get("Content-Length", "").isdigit() else None,
                            "tur": h.headers.get("Content-Type"),
                            "son_degisiklik": h.headers.get("Last-Modified"),
                        })
                belgeler.append(bilgi)
            elif not site_ici_mi(u, ayarlar) and not any(s in u for s in ("twitter.com", "facebook.com", "linkedin.com")):
                belgeler.append({"metin": metin, "url": u, "site_ici": False, "not": "dış bağlantı (dosya değil)"})
        mevzuat.append({
            "sayfa": sayfa_url,
            "baslik": baslik.get_text(strip=True) if baslik else "",
            "arsiv": arsiv_mi,
            "belgeler": belgeler,
        })
    ozet["mevzuat"] = mevzuat

    # ---------------- 6) duyurular: filtre ve sayfalama ----------------
    logger.info("6/6 duyuru listesi, filtreler ve sayfalama inceleniyor")
    duyuru_url = url_normallestir("/duyurular", taban)
    yanit = getir(duyuru_url)
    duyuru = {}
    if yanit is not None and yanit.status_code == 200:
        corba = BeautifulSoup(yanit.text, "lxml")
        linkler = linkleri_cikar(yanit.text, yanit.url)
        duyuru["sayfa_basina_duyuru"] = duyuru_ogesi_sayisi(linkler)
        duyuru["son_sayfa_indeksi"] = son_sayfa_no(linkler)
        duyuru["tahmini_toplam"] = duyuru["sayfa_basina_duyuru"] * (duyuru["son_sayfa_indeksi"] + 1)
        # Formlar (filtre <select> ile yapılıyorsa burada görünür)
        formlar = []
        for form in corba.find_all("form"):
            alanlar = []
            for alan in form.find_all(["select", "input"]):
                secenekler = [o.get("value") for o in alan.find_all("option")][:20]
                alanlar.append({"etiket": alan.name, "name": alan.get("name"), "type": alan.get("type"),
                                "secenekler": secenekler})
            formlar.append({"action": form.get("action"), "method": form.get("method"), "alanlar": alanlar})
        duyuru["formlar"] = formlar
        # Sorgu parametreli bağlantılar (filtre link ile yapılıyorsa burada görünür)
        parametreli = {}
        for metin, u in linkler:
            if urlparse(u).path == "/duyurular" and urlparse(u).query:
                for anahtar in parse_qs(urlparse(u).query):
                    parametreli.setdefault(anahtar, [])
                    if len(parametreli[anahtar]) < 15:
                        parametreli[anahtar].append({"metin": metin, "url": u})
        duyuru["parametreli_baglantilar"] = parametreli
        # Yıl filtresi bağlantısı varsa pilot yıllar için gerçek sayıyı ölç
        yillar = [str(y) for y in ayarlar["kapsam"]["duyurular"]["yillar"]]
        yil_olcumleri = {}
        for metin, u in linkler:
            if metin.strip() in yillar and urlparse(u).path == "/duyurular" and metin.strip() not in yil_olcumleri:
                y2 = getir(u)
                if y2 is not None and y2.status_code == 200:
                    l2 = linkleri_cikar(y2.text, y2.url)
                    adet = duyuru_ogesi_sayisi(l2)
                    son = son_sayfa_no(l2)
                    (kesif / "ornek_html" / f"duyuru_liste_{metin.strip()}.html").write_bytes(y2.content)
                    yil_olcumleri[metin.strip()] = {"url": u, "ilk_sayfadaki_duyuru": adet,
                                                    "son_sayfa_indeksi": son,
                                                    "tahmini_toplam_ust_sinir": adet * (son + 1)}
        duyuru["pilot_yil_olcumleri"] = yil_olcumleri
    ozet["duyurular"] = duyuru
    ozet["toplam_istek"] = oturum.istek_sayisi

    # ---------------- Rapor ----------------
    (kesif / "kesif_ozet.json").write_text(json.dumps(ozet, ensure_ascii=False, indent=2), encoding="utf-8")
    rapor_yaz(ozet, kesif / "kesif_raporu.md")
    logger.info(f"Bitti. Toplam {oturum.istek_sayisi} istek atıldı. Rapor: veri/kesif/kesif_raporu.md")


def rapor_yaz(o, yol):
    s = [f"# Keşif Raporu — fbe.yildiz.edu.tr", "", f"Oluşturulma: {o['tarih']}  ", f"Toplam istek: {o['toplam_istek']}", ""]
    r = o["robots"]
    s += ["## 1. robots.txt", f"- Bulundu: {r['bulundu']}",
          f"- Crawl-delay: {r['crawl_delay']} (kullanılan bekleme: {r['kullanilan_bekleme_sn']} sn)",
          f"- Disallow kuralı sayısı: {len(r['disallow'])}"]
    s += [f"  - `{d}`" for d in r["disallow"][:40]]
    s += [f"- Sitemap satırları: {r['sitemap'] or 'yok'}", ""]
    sm = o["sitemap"]
    s += ["## 2. Site haritası", f"- Bulundu: {sm['bulundu']}"]
    if sm["bulundu"]:
        s += [f"- URL: {sm['url']}", f"- Tür: {sm['tur']}", f"- <loc> sayısı: {sm['loc_sayisi']}"]
    s += ["", "## 3. Örnek sayfalar", "", "| ad | durum | boyut | yönlendirme |", "|---|---|---|---|"]
    for x in o["ornek_sayfalar"]:
        s.append(f"| {x['ad']} | {x['durum']} | {boyut_yaz(x.get('boyut'))} | {x.get('yonlendirme', '')} |")
    s += ["", "## 4. Link envanteri", f"- Farklı link sayısı: {o['link_envanteri']['toplam_farkli_link']}", ""]
    s += [f"- {k}: {v}" for k, v in o["link_envanteri"]["kategoriler"].items()]
    s += ["", "## 5. Mevzuat"]
    toplam_boyut = 0
    for m in o["mevzuat"]:
        s += ["", f"### {m.get('baslik', '')}", f"{m['sayfa']}" + ("  *(arşiv — sadece liste)*" if m.get("arsiv") else "")]
        if "hata" in m:
            s.append(f"- HATA: {m['hata']}")
            continue
        for b in m["belgeler"]:
            if b.get("boyut"):
                toplam_boyut += b["boyut"]
            ek = f" — {boyut_yaz(b.get('boyut'))}" if "boyut" in b else ""
            ek += f" — {b['not']}" if b.get("not") else ""
            s.append(f"- [{b['metin'] or 'bağlantı'}]({b['url']}){ek}")
    s += ["", f"**Güncel mevzuat belgelerinin toplam boyutu (arşiv hariç): {boyut_yaz(toplam_boyut)}**"]
    d = o["duyurular"]
    s += ["", "## 6. Duyurular"]
    if d:
        s += [f"- Sayfa başına duyuru: {d['sayfa_basina_duyuru']}",
              f"- Son sayfa indeksi: {d['son_sayfa_indeksi']} (0'dan başlar)",
              f"- Tahmini toplam duyuru: ~{d['tahmini_toplam']}",
              f"- Form sayısı: {len(d['formlar'])}",
              f"- Sorgu parametreleri: {list(d['parametreli_baglantilar'].keys())}"]
        for yil, olcum in d["pilot_yil_olcumleri"].items():
            s.append(f"- {yil}: ilk sayfada {olcum['ilk_sayfadaki_duyuru']} duyuru, son sayfa indeksi "
                     f"{olcum['son_sayfa_indeksi']} → en fazla ~{olcum['tahmini_toplam_ust_sinir']} duyuru")
        if not d["pilot_yil_olcumleri"]:
            s.append("- Yıl filtresi bağlantı olarak bulunamadı; kesif_ozet.json içindeki formlar/parametreler incelenecek.")
    yol.write_text("\n".join(s) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
