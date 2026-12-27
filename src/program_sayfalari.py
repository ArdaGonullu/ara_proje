"""
program_sayfalari.py — 24.12.2026'da eklenen kaynakların dönüştürücüleri (03b_tablo_duzelt.py kullanır).

  - 140 lisansüstü program sayfası: "1. Başvuru Koşulları" ve "2. Eğitim Müfredatı" açılır pencereleri
  - 3 program listesi (tezsiz / tezli / doktora): anabilim dalı → program + en az ALES ve dil puanı
  - SKS ücret duyuruları, ÖSYM dil sınavı eşdeğerlik tabloları
  - "Sıkça Yapılan Hatalar" kılavuzundaki Lorem ipsum dolgu yazısının silinmesi
Bilgi EKLEMEZ: her sayı ve ad kaynaktan okunur. Beklenmeyen bir yapı görülürse UYARI verilir.
"""
import re
from collections import Counter

from bs4 import BeautifulSoup

from ortak import icerik_alani, url_normallestir

LISTELER = {"tezsiz-yuksek-lisans": "tezsiz yüksek lisans", "tezli-yuksek-lisans": "tezli yüksek lisans", "doktora": "doktora"}
EN_FAZLA = 210                      # ders listesi parçası (kelime)
ORTAK_DERS = re.compile(r"^(yüksek lisans tezi|doktora tezi|(ph\.d\.|m\.sc\.) thesis|dönem projesi|seminer|seminar|uzmanlık alan|speciali[sz](ed|ation) field course|"
                        r"araştırma yöntemleri (ve )?bilimsel etik|research methods and scientific ethics)", re.I)


def tek(x):
    return re.sub(r"\s+", " ", str(x or "").replace("\u200b", "").replace("\xa0", " ")).strip()


def kucuk(x):
    return tek(x).replace("İ", "i").replace("I", "ı").lower()


def satirlar(el):
    """Kutudaki metinler: <br> ya da ayrı etiketle ayrılmış her parça bir satır (kaynak koddaki satır sonu ayraç değildir)."""
    return [s for s in (tek(x) for x in el.stripped_strings) if s]


def program_mi(html):
    return 'class="basvuru-card"' in html


def program_oku(html):
    """→ {'kart': [(başlık, [satır…])], 'ders': [(kod, ad)…]}"""
    D = icerik_alani(html).find_all("details")
    kart = []
    for c in D[0].find_all(class_="basvuru-card"):
        b = satirlar(c.find(class_="basvuru-card-title")); alan = b[0].startswith("Alan")
        ic = [s for x in c.find_all(class_="basvuru-card-content") for s in (satirlar(x) if alan else [tek(x.get_text(" "))]) if s]
        kart.append((b[0].rstrip(":"), b[1:] + ic))          # bir sayfada (BÖTE) liste başlık kutusunun içine yazılmış
    ders = []
    for tr in D[1].find_all("tr"):
        h = [tek(x.get_text(" ")) for x in tr.find_all(["td", "th"])]
        if len(h) > 1 and h[0] and h[1] and h[0] != "Ders Kodu":
            ders.append((h[0], h[1]))
    return {"kart": kart, "ders": ders}


def anabilim_dallari(liste_html, liste_url):
    """Liste sayfası → [(anabilim dalı, program adı, program sayfası ya da None)]"""
    L, gorulen = [], set()
    for d in icerik_alani(liste_html).find_all("details"):
        ad = tek(d.find("summary").get_text(" "))
        if d.find("details"): continue                               # dış kutu ("Disiplinlerarası Programlar" vb.): içindekiler ayrıca okunur
        for li in d.find_all("li"):
            t = tek(li.get_text(" ")); a = li.find("a", href=re.compile(r"/node/\d+"))
            if t and (ad, t) not in gorulen:                          # "Yapı" programı hem İnşaat'ta hem Mimarlık'ta var
                gorulen.add((ad, t)); L.append((ad, t, url_normallestir(a["href"], liste_url) if a else None))
        for a in d.find_all("a", href=re.compile(r"/node/\d+")):     # liste imi olmadan yazılmış programlar
            t = tek(a.get_text(" "))
            if t and (ad, t) not in gorulen:
                gorulen.add((ad, t)); L.append((ad, t, url_normallestir(a["href"], liste_url)))
    return L


def abd_adi(ad):
    return ad if "Anabilim Dalı" in ad else ad + " Anabilim Dalı"


def degerler(p, ne):
    return next((v for b, v in p["kart"] if ne in b), None)


def puan(p, ne):
    """'80' | 'T.C. uyruklu 60, uluslararası 55' | None (sayı yoksa)"""
    v = degerler(p, ne) or []
    if len(v) == 1 and re.match(r"^\d{2}\b", v[0]): return v[0]
    if v and all(re.search(r": ?\d{2}$", x) for x in v): return "; ".join(v)
    return None


def program_parcalari(ad, abd, p, kontrol):
    """Bir program sayfası → hazır parçalar."""
    basliklar = [b for b, _ in p["kart"]]
    kontrol(sum(b.startswith("Alan İçi") for b in basliklar) == 1 and sum(b.startswith("Alan Dışı") for b in basliklar) == 1
            and "Minimum ALES (Sayısal) Puanı" in basliklar and "Minimum Yabancı Dil Puanı" in basliklar, f"{ad}: kutular beklenen gibi değil {basliklar}")
    S = [f"{ad} başvuru koşulları:"]; ek = []
    for ne, yaz in (("Minimum ALES", "En az (minimum) ALES sayısal puanı"), ("Minimum Yabancı Dil", "En az (minimum) yabancı dil puanı")):
        v = degerler(p, ne)
        x = "; ".join(v) if v else "sayfada belirtilmemiş"
        if "Doktora" in ad and ne == "Minimum ALES":             # Usul ve Esaslar Madde 8: lisans derecesiyle doktora
            x += " (tezli yüksek lisans mezunları için; lisans mezunu olarak doğrudan / bütünleşik doktoraya başvuranlardan yönetmelik en az 80 ister)"
        if "Tezsiz" not in ad and ne == "Minimum Yabancı Dil" and v:   # Madde 9 alt sınırları
            alt = (60 if "İngilizce" in ad else 55) if "Doktora" in ad else (55 if "İngilizce" in ad else 50); say = [int(y) for y in re.findall(r"\b\d{2}\b", x)]
            if say and min(say) < alt:
                x += f" (program sayfasında böyle yazıyor; ancak yönetmelik Madde 9 bu tür programlar için en az {alt} ister, Enstitüden teyit edilmelidir)"
                kontrol(False, f"{ad}: dil puanı {min(say)}, yönetmelik alt sınırı {alt} (sitedeki değer şüpheli, metne not eklendi)")
        S.append(f"- {yaz}: {x}")
    for b, v in p["kart"]:
        if b.startswith("Minimum"): continue
        if b.startswith("Alan İçi"): S.append("- Alan içi sayılan bölümler / programlar (mezunları alan içi adaydır): " + ", ".join(dict.fromkeys(v)))
        elif b.startswith("Alan Dışı"): S.append("- Alan dışı sayılan bölümler / programlar: " + ", ".join(dict.fromkeys(v)))
        else:
            m = ""
            for x in v: m += (" " if m.endswith(":") else "; " if m and not m.endswith((",", ".")) else " " if m else "") + x
            ek.append(f"- {b}: {m}")
    S[3:3] = ek
    P = [{"bolum": f"{abd}, Başvuru Koşulları (ALES, yabancı dil, alan içi / alan dışı)", "metin": "\n".join(S)}]
    # --- müfredat
    diger = re.compile(r"doktora|ph\.d", re.I) if "Doktora" not in ad else re.compile(r"yüksek lisans|m\.sc", re.I)
    zorunlu, secmeli, gz = [], [], set()
    for kod, ders in p["ders"]:
        if ORTAK_DERS.match(ders):
            n = kucuk(re.sub(r"\(.*?\)", "", ders))
            if not diger.search(ders) and n not in gz: gz.add(n); zorunlu.append(f"{kod} {ders}")
        else: secmeli.append(f"{kod} {ders}")
    if not kontrol(len(zorunlu) == (2 if "Tezsiz" in ad else 4), f"{ad}: ortak zorunlu dersler sayfada eksik/karışık {zorunlu}; 'Zorunlu' satırı yazılmadı"):
        secmeli = zorunlu + secmeli; zorunlu = []
    secmeli = list(dict.fromkeys(secmeli))
    bol, g = [], []
    for s in secmeli:
        if g and len(" ".join(g + [s]).split()) > EN_FAZLA: bol.append(g); g = []
        g.append(s)
    bol.append(g)
    if len(bol) > 1 and len(" ".join(bol[-1]).split()) < 40:
        son = bol.pop(); bol[-1] += son
    for i, g in enumerate(bol):
        no = f" ({i + 1}/{len(bol)})" if len(bol) > 1 else ""
        m = f"{ad} eğitim müfredatındaki dersler{no}:\n" + (f"Zorunlu: {'; '.join(zorunlu)}.\n" if i == 0 and zorunlu else "") + f"{'Seçmeli dersler' if zorunlu else 'Dersler'}: {'; '.join(g)}." + ("\nMüfredat listesidir; dersin içinde bulunulan yarıyılda açılıp açılmadığını göstermez." if i == len(bol) - 1 else "")
        P.append({"bolum": f"{abd}, Eğitim Müfredatı / ders listesi{no}", "metin": m})
    return P


def kisa_ad(t):
    return tek(re.sub(r"\s*(Tezli|Tezsiz) Yüksek Lisans( Programı)?|\s*Doktora( Programı)?", " ", t))


def liste_parcalari(tur, L, prog):
    """Program listesi sayfası: anabilim dalına göre programlar + ALES/dil puanına göre gruplar."""
    G = {}
    for abd, t, u in L:
        p = prog.get(u); a, d = (puan(p, "ALES"), puan(p, "Yabancı Dil")) if p else (None, None)
        G.setdefault(abd, []).append(kisa_ad(t) + (f" (ALES {a}, dil {d or 'belirtilmemiş'})" if a else ""))
    ust = f"YTÜ Fen Bilimleri Enstitüsü {tur} programları ({len(L)} program), anabilim dallarına göre" + \
          ("; parantezde en az ALES ve en az yabancı dil puanı" if tur != "tezsiz yüksek lisans" else "") + ":"
    P, S = [], []
    for abd, v in G.items():
        s = f"- {abd_adi(abd)}: " + "; ".join(v)
        if S and len(" ".join(S + [s]).split()) > 190: P.append(S); S = []
        S.append(s)
    P.append(S)
    P = [{"bolum": f"Program listesi ({i + 1}/{len(P)})", "metin": ust + "\n" + "\n".join(x)} for i, x in enumerate(P)]
    if tur != "tezsiz yüksek lisans":
        for ne, ad in (("ALES", "ALES sayısal"), ("Yabancı Dil", "yabancı dil")):
            g = {}
            for abd, t, u in L:
                if prog.get(u): g.setdefault(puan(prog[u], ne) or "belirtilmemiş", []).append(kisa_ad(t))
            cok = max(g, key=lambda k: len(g[k]))
            S = [f"- {k}: {', '.join(v)} ({len(v)} program)" for k, v in sorted(g.items(), reverse=True) if k != cok] + [f"- {cok}: diğer tüm {tur} programları ({len(g[cok])} program)"]
            P.append({"bolum": f"En az {ad} puanına göre programlar", "metin": f"YTÜ Fen Bilimleri Enstitüsü {tur} programlarının istediği en az (minimum) {ad} puanı, puana göre gruplu:\n" + "\n".join(S)})
    return P


# ---------------------------------------------------------------- SKS ücret duyuruları
SKS = [("tezli-yl-prog", "tezli yüksek lisans", "katkı payı"), ("tezli-2.ogretim", "II. öğretim (ikinci öğretim) tezli yüksek lisans", "öğrenim ücreti"),
       ("tezsiz-yl", "tezsiz yüksek lisans (II. öğretim)", "öğrenim ücreti"), ("doktora", "doktora", "katkı payı"),
       ("yabanci-uyruklu", "tezli lisansüstü (tezli yüksek lisans ve doktora), yabancı uyruklu öğrenci", "öğrenim ücreti")]
SKS_CUMLE = [r"İkinci Bir Yükseköğretimde Kayıtlı Olanların Katkı Payı Tutarı [\d.,]+-? ?TL", r"% 100 Yabancı dille .*?ödeyeceklerdir\.", r"Öğrenim Ücreti Tutarı Güz Yarıyılı: [\d.,]+-?TL",
             r"Farklı bir yükseköğretimde kaydı olmayan .*?yapmayacaklardır\.", r"Tezsiz YL /Tezli 2\.Öğretim / Lisans- .*?yapmayacaklardır\.", r"İkinci Bir Yükseköğretimde Kaydı Olan .*?ödeyeceklerdir\.",
             r"Tezli 2\.Öğretime kayıt yaptıracak .*?ödemeyeceklerdir\.", r"Tezsiz Yüksek Lisans Programlarını kazanan yabancı .*?ödeyeceklerdir\.", r"Tezsiz YL Programlarına kayıt yaptıran yabancı .*?ödeyeceklerdir\.",
             r"Aşağıda belirtilen program ücretleri yıllık .*?ödenecektir\. İkinci taksit .*?ödenecektir\.", r"Kredi Kartı ile ödeme ve taksitlendirme seçeneğimiz yoktur\. ?\(.*?\)", r"Engelli öğrencilerimiz .*?yoktur\.",
             r"13\.06\.2006 tarihli .*?düzenlenememektedir\.", r"İkinci bir (?:Tezli|Yüksek Lisans / Doktora) .*?yaptıramazlar\.", r"Kayıt hakkı kazanıp, .*?iadesi yapılmamaktadır\.",
             r"15 Ağustos 2026 tarih .*?hükmü yer almaktadır\.", r"2026 -2027 eğitim öğretim yılı bahar yarıyılında çeşitli .*?gerekmektedir"]


def sks(dok, pdf, kontrol):
    kim, ne = next((k, n) for a, k, n in SKS if a in dok["url"])
    m = tek(" ".join(s.get_text() for s in pdf)); don = "2026-2027 Bahar yarıyılında"
    tar = lambda x: re.sub(r"\s*[–-]\s*", " – ", tek(x))
    asil = re.search(r"Asil Kayıt Hakkı Kazanan Adaylar: (.+?) \(Saat: 12\.00", m); tur = re.findall(r"(\d)\. Tur (.+?) \(Saat: 12\.00", m)
    kontrol(asil and len(tur) == 3, f"SKS {kim}: ödeme tarihleri okunamadı")
    cum = [tek(x.group(0)).rstrip(".") + "." for d in SKS_CUMLE for x in [re.search(d, m)] if x]
    cum = [re.sub(r"(\d),00\.?-? ?TL", r"\1,00 TL", c).replace("Öğrenim Ücreti Tutarı Güz Yarıyılı:", "Yarıyıllık öğrenim ücreti tutarı (belgede 'Güz Yarıyılı' olarak yazılmış):").replace("% 100", "%100").replace("2026 -2027", "2026-2027").replace("Aşağıda belirtilen program ücretleri", "Bu program ücretleri").replace(".).", ".)") for c in cum]
    U = []
    if "tezsiz-yl" in dok["url"]:                             # ücretler satır hizasından okunur; SBE programları alınmaz
        w = pdf[1].get_text("words"); ust = min(x[1] for x in w if x[4] == "FEN"); alt = min(x[1] for x in w if x[4] == "SOSYAL"); sat = {}
        for x in w:
            if ust + 8 < x[1] < alt - 3: sat.setdefault(next((y for y in sat if abs(y - x[1]) < 4), x[1]), []).append(x)
        for y in sorted(sat):
            s = " ".join(x[4] for x in sorted(sat[y], key=lambda x: x[0])); g = re.match(r"(.+?) \(Tezsiz İ\.Ö\.?\) ([\d.]+,00)$", s)
            if g: U.append(f"- {g.group(1).replace('Elektronik ve Hab. Müh', 'Elektronik ve Haberleşme Mühendisliği').replace('Teknoloji ve İnovasyon', 'Teknoloji ve İnovasyon Yönetimi')} tezsiz yüksek lisans (II. öğretim): yıllık {g.group(2)} TL")
        kontrol(len(U) == 6, f"SKS tezsiz: 6 program beklenirken {len(U)}")
    elif "tezli-2" in dok["url"]:
        for s in pdf:
            for t in s.find_tables().tables:
                for r in t.extract():
                    h = [tek(x) for x in r]
                    if re.match(r"[\d.]+,00$", h[-1]) and "ÖĞRETİM" in h[0]:
                        U.append(f"- {h[0].split(' TEZLİ')[0].replace('I', 'ı').replace('İ', 'i').lower().title().replace('I', 'ı') if False else {'E': 'Endüstri Mühendisliği', 'M': 'Mühendislik Yönetimi'}[h[0][0]]} tezli yüksek lisans (II. öğretim): dönem başına {h[1]} TL, 4 dönemde toplam {h[-1]} TL")
        kontrol(len(U) == 2, f"SKS tezli 2. öğretim: 2 program beklenirken {len(U)}")
    yab = "yabanci" in dok["url"]     # 24.12: model 35.000 TL'yi herkesin ücreti sanmıştı; "kimin ücreti" hem başlıkta hem tutar satırında yazar
    A = [f"{don} YABANCI UYRUKLU öğrencilerin tezli yüksek lisans ve doktora {ne} (İLK KEZ kayıt yaptıracak yabancı uyruklu adaylar için tutar, ödeme tarihleri ve kurallar):" if yab else
         f"{don} {kim} programını kazanıp İLK KEZ kayıt yaptıracak adaylarda {ne} (harç): kim öder, kim ödemez, tutarı, ödeme tarihleri ve kuralları:" if ne == "katkı payı" else
         f"{don} {kim} programını kazanıp İLK KEZ kayıt yaptıracak adaylar için {ne} tutarı, ödeme tarihleri ve kuralları:", *U]
    tutar = [c for c in cum if re.search(r"Tutarı|tutarı|yabancı dille|kaydı olmayan|yıllık olup|Katkı payı ücreti", c, re.I) and "iadesi" not in c and "çeşitli nedenlerden" not in c]
    if ne == "katkı payı":           # kim öder / kim ödemez: kaynaktaki 5 dolambaçlı cümle, anlamı aynı kalacak şekilde sade yazılır
        t669 = re.search(r"Katkı Payı Tutarı ([\d.,]+)-? ?TL", m)
        tam = [any(c.startswith(b) and c.endswith(s) for c in cum) for b, s in (("Farklı bir yükseköğretimde kaydı olmayan", "ödemesi yapmayacaklardır."), ("Tezsiz YL /Tezli 2.Öğretim / Lisans- Ön lisans 2.Öğretim ve Özel -Vakıf", "ödemesi yapmayacaklardır."),
               ("İkinci Bir Yükseköğretimde Kaydı Olan", "Örgün /Açık Öğretim / Uzaktan AÖF Programlarında kayıtlı olmaları durumunda katkı payı ödeyeceklerdir."), ("%100 Yabancı dille", "bir buçuk katı fazla ödeyeceklerdir."))]
        if kontrol(all(tam) and t669, f"SKS {kim}: katkı payı cümleleri değişmiş {tam}, sadeleştirme yapılmadı"):
            sade = ["Başka bir üniversitede kaydı OLMAYAN öğrenci katkı payı (harç) ÖDEMEZ.",
                    f"Başka bir devlet üniversitesinde örgün, açık öğretim veya uzaktan (AÖF) bir programda kaydı devam eden öğrenci katkı payı ÖDER: {t669.group(1).rstrip('.')} TL. %100 yabancı dille eğitim yapan programlarda katkı payı bir buçuk katı fazla ödenir.",
                    "Kaydı tezsiz yüksek lisansta, II. öğretim tezli yüksek lisansta, II. öğretim lisans / ön lisansta ya da özel / vakıf üniversitesinde olan öğrenci katkı payı ÖDEMEZ."]
            at = ("Farklı bir yükseköğretimde", "Tezsiz YL /Tezli 2", "İkinci Bir Yükseköğretimde", "%100 Yabancı")
            tutar = sade; cum = [c for c in cum if not c.startswith(at)]
    if yab and kontrol(sum(c.startswith("Yarıyıllık öğrenim ücreti tutarı") for c in tutar) == 1, "SKS yabancı uyruklu: tutar satırı değişmiş"):
        tutar2 = [c.replace("Yarıyıllık öğrenim ücreti tutarı", "YABANCI UYRUKLU öğrencinin yarıyıllık öğrenim ücreti") for c in tutar]
    else: tutar2 = tutar
    A += ["- " + c for c in tutar2] + [f"- Ödeme tarihleri: asil kayıt hakkı kazananlar {tar(asil.group(1))}; yedekler " + ", ".join(f"{n}. tur {tar(t)}" for n, t in tur) + " (son gün saat 12.00'ye kadar)."]
    A += ["- Ödeme İş Bankası ATM, İnternet Bankacılığı veya İşCep'ten öğrenci numarası ile yapılır (Üniversite Ödemeleri > Yıldız Teknik Üniversitesi > Harç Ödemeleri); banka şubesinden yapılmaz. İş Bankası hesabı olmayan, ATM'den kartsız işlemle ödeyebilir."]
    # 11625 sayılı karar cümlesi "ücret iadesi yapılmaz" cümlesinin dayanağıdır: tek cümlede birleştirilir
    A += ["- " + c.replace("ücret iadesi yapılmamaktadır.", "ücret iadesi yapılmamaktadır (11625 sayılı Cumhurbaşkanı Kararnamesi, madde 15).") for c in cum if c not in tutar and "11625" not in c]
    kontrol(any("11625 sayılı" in c for c in cum) and any("(11625" in x for x in A), f"SKS {kim}: iade cümlesi değişmiş")
    kontrol("İş Bankası ATM, İnternet Bankacılığı ve İşCep" in m and "Banka Şubelerinden İşlem yapılmamaktadır" in m and "Kartsız" in m, f"SKS {kim}: ödeme yöntemi cümlesi değişmiş")
    return [{"bolum": "Tutar, ödeme tarihleri, ödeme yöntemi ve iade", "metin": "\n".join(A)}], f"{len(U)} program ücreti, {len(cum)} cümle"


# ---------------------------------------------------------------- ÖSYM eşdeğerlik tabloları
def osym(dok, pdf, kontrol):
    H = "KPDS/ÜDS/YDS/e-YDS"; T = []
    for s in pdf:
        for t in s.find_tables().tables:
            r = [[tek(x) for x in y] for y in t.extract()]; ad = {"TestDaF": "TestDaF", "Deutsches Sprachdiplom (DSD) Stufe II": "DSD II", "GOETHE INSTITUT": "Goethe Institut"}.get(r[0][0], r[0][0]); alt, S = "", []
            for h in r[1:]:
                d = [x for x in h if x and x not in (H, "Puan Aralığı")]
                if not d: continue
                if not (h[-1].isdigit() and len(d) > 1): alt = d[0]; continue
                if ad == "TORFL" and d[0].startswith("Level"): alt = d.pop(0)
                S.append(f"{(alt + ' ') if alt else ''}{' '.join(d[:-1])} = {d[-1]}")
            kontrol(all(re.search(r"= \d{2,3}$", x) for x in S) and len(S) >= 2, f"ÖSYM {ad}: tablo okunamadı"); T.append((ad, S))
    kontrol(len(T) == 15, f"ÖSYM: 15 tablo beklenirken {len(T)}")
    P, L, dil = [], [], {"TestDaF": "Almanca", "DSD II": "Almanca", "TELC Deutsch": "Almanca", "Goethe Institut": "Almanca", "DELF & DALF": "Fransızca", "CELI": "İtalyanca", "DELE": "İspanyolca", "TORFL": "Rusça"}
    for ad, S in T:
        m = f"{ad} ({dil.get(ad, 'İngilizce')}) puanının YDS (KPDS / ÜDS / YDS / e-YDS) karşılığı, ÖSYM eşdeğerlik tablosu (11.03.2025):\n" + ("\n".join("- " + ad + " " + x.replace(" = ", " puan = YDS ") for x in S) if ad in ("TOEFL iBT", "PTE Academic") else "; ".join(x.replace(" = ", " = YDS ") for x in S))
        if L and (len(m.split()) + len(" ".join(x[1] for x in L).split()) > 170 or ad in ("TOEFL iBT", "PTE Academic") or L[-1][0] in ("TOEFL iBT", "PTE Academic")):
            P.append({"bolum": ", ".join(x[0] for x in L), "metin": "\n".join(x[1] for x in L)}); L = []
        L.append((ad, m))
    P.append({"bolum": ", ".join(x[0] for x in L), "metin": "\n".join(x[1] for x in L)})
    m = dok["metin"]; kur = [tek(x) for x in re.findall(r"(?m)^(?:Eşdeğerliği kabul edilmiş|Uluslararası Yabancı Dil sınavları Eşdeğerlikleri Dokümanı’nda|Son güncelleme tarihinden önce|İlgili sınavlar için eşdeğerlik tespiti).*$", m)]
    kontrol(len(kur) == 4, f"ÖSYM: 4 kural cümlesi beklenirken {len(kur)}")
    P.insert(0, {"bolum": "Genel kurallar (geçerlilik süresi, hangi sınavlar)", "metin": "ÖSYM uluslararası yabancı dil sınavları eşdeğerlik kuralları (güncelleme 11.03.2025). Eşdeğer sayılan sınavlar: " + ", ".join(a for a, _ in T) + ".\n" + "\n".join("- " + x for x in kur)})
    dok["baslik"] = "ÖSYM Yabancı Dil Sınavları Eşdeğerlikleri (TOEFL, PTE ve diğer sınavların YDS karşılığı)"
    return P, f"{len(T)} tablo, {sum(len(s) for _, s in T)} satır"


# ---------------------------------------------------------------- Lorem ipsum dolgusu
LOREM = set("lorem ipsum dolor sit amet consectetur adipiscing elit sed do eiusmod tempor incididunt ut labore et dolore magna aliqua enim ad minim veniam quis nostrud exercitation ullamco laboris nisi "
            "aliquip ex ea commodo consequat duis aute irure in reprehenderit voluptate velit esse cillum eu fugiat nulla pariatur excepteur sint occaecat cupidatat non proident sunt culpa qui officia "
            "deserunt mollit anim id est laborum aborum".split())


def dolgu_sil(metin):
    """Art arda en az 3 Latince dolgu kelimesini ve içindekiler noktalarını siler; Türkçe açıklamalara dokunmaz."""
    cikti = []
    for s in metin.split("\n"):
        k = s.split(" "); tut, i = [], 0
        while i < len(k):
            j = i
            while j < len(k) and re.sub(r"[^a-zçğıöşü]", "", k[j].lower()) in LOREM and re.sub(r"\W", "", k[j]): j += 1
            if j - i >= 3: i = j
            else: tut += k[i:max(j, i + 1)]; i = max(j, i + 1)
        cikti.append(re.sub(r"\.{5,}", " ", " ".join(tut)).strip())
    return re.sub(r"\n{3,}", "\n\n", "\n".join(cikti)).strip()
