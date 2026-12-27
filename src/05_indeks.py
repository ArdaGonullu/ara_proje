"""
05_indeks.py — İNDEKSLEME ve ARAMA (RETRIEVAL) DEĞERLENDİRMESİ

  python src/05_indeks.py                       -> parçaları embedding'e çevirip indeksi oluşturur
  python src/05_indeks.py --ara "soru"          -> bir soru için en ilgili 5 parçayı gösterir (deneme)
  python src/05_indeks.py --degerlendir         -> test setinin GELİŞTİRME kümesiyle arama başarısını ölçer
  python src/05_indeks.py --degerlendir --kume kilitli --final
                                                -> kilitli küme (yalnızca final ölçümünde!)
  python src/05_indeks.py --kontrol             -> test setindeki her kaynağın indekste karşılığı var mı?
  python src/05_indeks.py --degerlendir --guncellik yok,cikar,ceza:0.05
  python src/05_indeks.py --degerlendir --arama yogun,rrf,agirlik:0.3
                                                -> arama yöntemlerini (embedding / hibrit) karşılaştırır
  python src/05_indeks.py --degerlendir --genisletme yok,var --reranker 0,20,30
                                                -> eş anlamlı genişletme ve yeniden sıralama (ilk N aday)
  python src/05_indeks.py --degerlendir --yeniden-yazma yok,birlikte,birlikte-rr
                                                -> soruyu dil modeliyle mevzuat diline çevirip onunla da arama
                                                -> eski dönem duyuruları için farklı ayarları karşılaştırır

Değerlendirme ne ölçer?
  Test setindeki her soru (ana soru + 2 alternatif ifade) için sistemin bulduğu ilk k parça
  arasında, sorunun "Kaynak Belge" sütunundaki kaynakların bulunup bulunmadığına bakılır.
    Kaynak Belge sütunu:  "A + B"   -> cevap için hem A hem B gerekli
                          "A / B"   -> A veya B'den biri yeterli (aynı bilgi iki yerde var)
    Kod -> belge eşleşmesi test setinin 'Kaynaklar' sayfasındaki URL'lerle yapılır.
    Maddelere bölünmüş belgelerde (yönetmelik, uygulama esasları) parçanın maddesi de
    'Madde / Fıkra' sütunundaki maddelerden biri olmalıdır; diğer belgelerde belge yeterlidir.
  Ölçütler:
    Hit@k : gerekli kaynakların HEPSİ ilk k sonuç içinde mi? (k = 1, 3, 5, 10)
    Kısmi@5: gerekli kaynaklardan EN AZ BİRİ ilk 5'te mi? (çok kaynaklı sorular için)
    MRR   : tüm kaynakların bulunduğu sıranın tersi ortalaması (1. sıradaysa 1, 2.'deyse 0.5 ...)
  Dil modeli kullanılmaz; sadece "doğru kaynağı bulabiliyor muyuz?" sorusu ölçülür.
  Ayrıca kapsam içi ve kapsam dışı soruların en yüksek benzerlik skorlarına bakarak
  "bilmiyorum" demek için bir benzerlik eşiği önerir.

Kümeler: Geliştirme kümesi sistemi iyileştirirken serbestçe kullanılır. Kilitli küme proje
sonuna kadar ölçülmez (sonuçlarına bakıp sistemi ona göre ayarlarsak final sayıları şişer).
"""
import argparse
import csv
import json
import re
import socket
import statistics
import sys
import time
from collections import defaultdict
from datetime import datetime
from urllib.parse import unquote

from openpyxl import load_workbook

from ortak import PROJE_KOKU, VERI, ayarlari_yukle, log_kur, url_normallestir
from rag_ortak import (YENIDEN_YAZMA_SURUMU, BaglantiHatasi, Indeks, ModelIstemcisi, indeks_ayarla,
                       sorgu_yeniden_yaz)

TEST_SETI = PROJE_KOKU / "test_seti" / "test_seti_v1_1.xlsx"
SONUC = VERI / "degerlendirme"
MADDE_REF = re.compile(r"(Geçici\s+)?Madde\s+(\d+)", re.IGNORECASE)
KUME_ADI = {"gelistirme": "Geliştirme", "kilitli": "Kilitli", "tumu": None}
K_LISTESI = (1, 3, 5, 10, 20)


def ilerleme_yaz(i, n):
    sys.stdout.write(f"\r   {i}/{n} parça işlendi")
    sys.stdout.flush()
    if i == n:
        print()


def indeks_getir(istemci, ayarlar, logger, yeniden=False):
    model = ayarlar["rag"]["embedding_modeli"]
    indeks = None if yeniden else Indeks.yukle()
    if indeks is not None and indeks.guncel_mi() and indeks.bilgi["embedding_modeli"] == model:
        return indeks
    if indeks is not None:
        logger.info("Parçalar veya embedding modeli değişmiş; indeks yeniden oluşturuluyor.")
    logger.info(f"İndeks oluşturuluyor (embedding modeli: {model}) ...")
    t0 = time.time()
    indeks = Indeks.olustur(istemci, model, ilerleme=ilerleme_yaz)
    logger.info(f"İndeks hazır: {indeks.bilgi['parca_sayisi']} parça, {indeks.bilgi['boyut']} boyut, "
                f"{time.time() - t0:.0f} sn. Kayıt: veri/indeks/")
    return indeks


def parca_etiketi(p):
    if p.get("madde_no"):
        return f"Madde {p['madde_no']}" + (f" ({p['madde_basligi']})" if p.get("madde_basligi") else "") \
               + f" — {p['baslik'][:50]}"
    return f"{p['baslik'][:70]} [{p['kaynak_turu']}]"


def url_anahtari(url):
    """Aynı belgeye giden farklı yazımları (%C4%B1 / ı, büyük-küçük harf) aynı anahtara indirir."""
    return unquote(url_normallestir(str(url))).lower()


# ---------------------------------------------------------------------------
# Test seti
def test_setini_oku(yol, kume):
    wb = load_workbook(yol, read_only=True)

    def sayfa_oku(ad):
        satirlar = list(wb[ad].iter_rows(values_only=True))
        basliklar = [str(b).strip() if b else "" for b in satirlar[0]]
        return [dict(zip(basliklar, s)) for s in satirlar[1:] if s and s[0]]

    sorular, kapsam_disi = sayfa_oku("Sorular"), sayfa_oku("Kapsam Dışı")
    kaynaklar = {str(r["Kod"]).strip(): r for r in sayfa_oku("Kaynaklar")} if "Kaynaklar" in wb.sheetnames else {}
    sorular = [s for s in sorular if (s.get("Ekip Doğrulaması") or "") != "Çıkarılsın"]
    kapsam_disi = [s for s in kapsam_disi if (s.get("Ekip Doğrulaması") or "") != "Çıkarılsın"]
    hedef = KUME_ADI[kume]
    if hedef:
        sorular = [s for s in sorular if s.get("Küme") == hedef]
        kapsam_disi = [s for s in kapsam_disi if s.get("Küme") == hedef]
    return sorular, kapsam_disi, kaynaklar


def beklenen_maddeler(madde_metni):
    return {("Geçici " if m.group(1) else "") + m.group(2) for m in MADDE_REF.finditer(madde_metni or "")}


def kaynak_gruplari(metin):
    """'A + B / C' -> [['A'], ['B', 'C']]  (her grup gerekli, grup içinden biri yeterli)"""
    return [[k.strip() for k in parca.split("/") if k.strip()]
            for parca in str(metin or "").split("+") if parca.strip()]


class Eslestirici:
    """Kaynak kodlarını indeksteki parçalarla eşleştirir."""

    def __init__(self, indeks, kaynaklar, ayarlar):
        yeni = ayarlar["rag"].get("kaynak_yeni_adres") or {}
        self.kod_url = {kod: url_anahtari(yeni.get(r["URL"], r["URL"])) for kod, r in kaynaklar.items() if r.get("URL")}
        self.kod_tur = {kod: r.get("Tür") or "?" for kod, r in kaynaklar.items()}
        # Eski test setleri (Kaynaklar sayfası olmayan v0) için config'teki kısaltmalar
        self.eski = ayarlar["rag"].get("kaynak_kisaltmalari") or {}
        self.url_kod = {u: k for k, u in self.kod_url.items()}
        self.maddeli = {url_anahtari(p["url"]) for p in indeks.parcalar if p.get("madde_no")}

    def tanimli_mi(self, kod):
        return kod in self.kod_url or kod in self.eski

    def parca_uyar_mi(self, p, kod, maddeler):
        u = url_anahtari(p["url"])
        if kod in self.kod_url:
            if u != self.kod_url[kod]:
                return False
        elif kod in self.eski:
            if self.eski[kod].lower() not in u:
                return False
        else:
            return False
        if u in self.maddeli and maddeler:
            return p.get("madde_no") in maddeler
        return True

    def kod_etiketi(self, p):
        kod = self.url_kod.get(url_anahtari(p["url"]))
        if kod and p.get("madde_no"):
            return f"{kod} Md.{p['madde_no']}"
        return kod or parca_etiketi(p)

    def tur(self, gruplar):
        turler = {self.kod_tur.get(k, "?") for g in gruplar for k in g[:1]}
        return turler.pop() if len(turler) == 1 else "karma"


def siralar_bul(sonuclar, gruplar, maddeler, es):
    """Her kaynak grubu için ilk eşleşen parçanın sırası (yoksa None)."""
    out = []
    for grup in gruplar:
        sira = next((i for i, (_, p) in enumerate(sonuclar, 1)
                     if any(es.parca_uyar_mi(p, kod, maddeler) for kod in grup)), None)
        out.append(sira)
    return out


def kontrol(indeks, ayarlar, logger, test_seti):
    """Test setindeki her kaynak grubunun indekste en az bir parçayla eşleştiğini doğrular."""
    sorular, _, kaynaklar = test_setini_oku(test_seti, "tumu")
    es = Eslestirici(indeks, kaynaklar, ayarlar)
    sorunlar = []
    for s in sorular:
        gruplar, maddeler = kaynak_gruplari(s.get("Kaynak Belge")), beklenen_maddeler(s.get("Madde / Fıkra"))
        if not gruplar:
            sorunlar.append((s["ID"], "Kaynak Belge boş"))
        for grup in gruplar:
            tanimsiz = [k for k in grup if not es.tanimli_mi(k)]
            if tanimsiz:
                sorunlar.append((s["ID"], f"tanımsız kod: {', '.join(tanimsiz)}"))
            elif not any(es.parca_uyar_mi(p, kod, maddeler) for p in indeks.parcalar for kod in grup):
                sorunlar.append((s["ID"], f"indekste karşılığı yok: {' / '.join(grup)} (maddeler: "
                                          f"{', '.join(sorted(maddeler)) or '—'})"))
    for sid, m in sorunlar:
        logger.warning(f"{sid}: {m}")
    logger.info(f"Kontrol: {len(sorular)} soru, {len(sorunlar)} sorun.")
    return sorunlar


# ---------------------------------------------------------------------------
def degerlendir(istemci, indeks, ayarlar, logger, test_seti, kume, guncellikler=None, aramalar=None,
                genisletmeler=None, rerankerlar=None, yazmalar=None):
    """guncellikler / aramalar / genisletmeler / rerankerlar: denenecek ayar listeleri (ör. ["yok", "ceza:0.1"],
    ["yogun", "rrf"], [False, True], [0, 20]); verilmezse config'teki (indekse uygulanmış) değer. Sorgu
    vektörleri bir kez hesaplanır, reranker puanları önbelleğe alınır; her ayar birleşimi için ölçüm
    tekrarlanır; birden fazla birleşim varsa karşılaştırma tablosu yazılır."""
    yy = ayarlar["rag"].get("yeniden_yazma") or {}
    varsayilan_yazma = (yy.get("mod") or "birlikte") if yy.get("kullan") else "yok"
    listeler = [guncellikler or [indeks.guncellik], aramalar or [indeks.arama],
                genisletmeler or [indeks.genisletme], rerankerlar or [indeks.reranker_aday],
                yazmalar or [varsayilan_yazma]]
    import itertools
    varyantlar = list(itertools.product(*listeler))
    etiket = [lambda g: g, lambda a: a, lambda e: "genişletme " + ("rr" if e == "rr" else ("var" if e else "yok")),
              lambda n: f"reranker {n}" if n else "reranker yok", lambda y: f"yazma {y}"]
    sorular, kapsam_disi, kaynaklar = test_setini_oku(test_seti, kume)
    if not sorular:
        logger.error(f"'{kume}' kümesinde soru yok. Test setindeki 'Küme' sütununu kontrol edin.")
        sys.exit(1)
    es = Eslestirici(indeks, kaynaklar, ayarlar)
    model = ayarlar["rag"]["embedding_modeli"]
    K = max(K_LISTESI)

    sorgular = []   # (soru_satırı, varyant, metin)
    for s in sorular:
        for varyant, sutun in (("ana", "Ana Soru"), ("alternatif 1", "Alternatif İfade 1"),
                               ("alternatif 2", "Alternatif İfade 2")):
            if s.get(sutun):
                sorgular.append((s, varyant, str(s[sutun])))
    logger.info(f"Küme: {kume} | {len(sorular)} soru, {len(sorgular)} sorgu, {len(kapsam_disi)} kapsam dışı soru")
    t0 = time.time()
    vektorler = istemci.gom([q[2] for q in sorgular], model)
    kd_vektorler = istemci.gom([str(s["Soru"]) for s in kapsam_disi], model) if kapsam_disi else []
    sure = time.time() - t0
    # Sorguları yeniden yazma (gerekiyorsa): dil modeliyle bir kez, önbellekli
    yazim = {}          # metin -> (yeniden yazılmış metin, vektör)
    yazma_sure = None
    if any(v[4] != "yok" for v in varyantlar):
        yz_model = yy.get("model") or ayarlar["rag"]["dil_modelleri"][0]
        yo = YazmaOnbellek(yz_model)
        metinler = [q[2] for q in sorgular] + [str(s["Soru"]) for s in kapsam_disi]
        logger.info(f"Sorgular yeniden yazılıyor ({yz_model}, {len(metinler)} sorgu; önbellekte "
                    f"{sum(1 for m in metinler if yo.var_mi(m))}) ...")
        sureler = []
        try:
            for i, m in enumerate(metinler, 1):
                if not yo.var_mi(m):
                    yeni, sn = sorgu_yeniden_yaz(istemci, yz_model, m)
                    yo.ekle(m, yeni)
                    sureler.append(sn)
                    if len(sureler) % 50 == 0:
                        logger.info(f"   yeniden yazma: {len(sureler)} sorgu, ort. {sum(sureler) / len(sureler):.2f} sn/sorgu"
                                    f" — örnek: «{m[:50]}» → «{yeni[:80]}»")
        finally:
            yo.kaydet()
        yazma_sure = round(sum(sureler) / len(sureler), 2) if sureler else None
        vek = istemci.gom([yo.al(m) or m for m in metinler], model)
        yazim = {m: (yo.al(m), v) for m, v in zip(metinler, vek)}
    eski_sayi = int(indeks._eski.sum())
    logger.info(f"Güncellik: havuzda eski dönem olarak işaretlenen {eski_sayi} parça "
                f"({sum(v['eski'] for v in indeks.guncellik_bilgisi.values())} belge)")
    onbellek = RerankOnbellek(istemci, logger) if any(v[3] for v in varyantlar) else None
    ozetler = {}
    try:
        for ayar in varyantlar:
            degisen = [etiket[i](ayar[i]) for i in range(5) if len(listeler[i]) > 1]
            ad = " + ".join(degisen)
            ozetler[ad or "config"] = _olc(ayar, sorgular, vektorler, kapsam_disi, kd_vektorler, indeks, es, ayarlar,
                                           logger, test_seti, kume, sorular, model, sure,
                                           ek="" if len(varyantlar) == 1 else ad, onbellek=onbellek,
                                           yazim=yazim, yazma_sure=yazma_sure)
    finally:
        if onbellek:
            onbellek.kaydet()
    if len(varyantlar) > 1:
        karsilastirma_yaz(ozetler, kume, indeks)
    en_iyi = max(ozetler, key=lambda a: (ozetler[a]["sonuclar"]["genel"]["hit@5"], ozetler[a]["sonuclar"]["genel"]["mrr"]))
    g = ozetler[en_iyi]["sonuclar"]["genel"]
    logger.info("=" * 70)
    logger.info(f"BİTTİ — {len(ozetler)} ayar ölçüldü. En iyi Hit@5: {g['hit@5']:.0%} (MRR {g['mrr']:.2f})"
                + (f" → {en_iyi}" if len(ozetler) > 1 else ""))
    logger.info("Rapor: veri/degerlendirme/" + (f"retrieval_karsilastirma_{kume}.md" if len(ozetler) > 1
                                                 else f"retrieval_raporu_{kume}.md"))
    logger.info("=" * 70)


class YazmaOnbellek:
    """Yeniden yazılmış sorguları (model, istem sürümü, soru) anahtarıyla saklar.
    Diskte: veri/degerlendirme/yeniden_yazma_onbellek.jsonl"""

    def __init__(self, model):
        self.on = f"{model}|{YENIDEN_YAZMA_SURUMU}|"
        self.yol = SONUC / "yeniden_yazma_onbellek.jsonl"
        self.d, self.yeni = {}, {}
        if self.yol.exists():
            for satir in self.yol.read_text(encoding="utf-8").splitlines():
                if satir.strip():
                    x = json.loads(satir)
                    self.d[x["k"]] = x["y"]

    def var_mi(self, m):
        return self.on + m in self.d

    def al(self, m):
        return self.d.get(self.on + m)

    def ekle(self, m, y):
        self.d[self.on + m] = self.yeni[self.on + m] = y

    def kaydet(self):
        if self.yeni:
            SONUC.mkdir(parents=True, exist_ok=True)
            with open(self.yol, "a", encoding="utf-8") as f:
                for k, y in self.yeni.items():
                    f.write(json.dumps({"k": k, "y": y}, ensure_ascii=False) + "\n")
            self.yeni = {}


class RerankOnbellek:
    """Reranker puanlarını (model, sorgu, parça metni) anahtarıyla saklar: aynı çift bir daha puanlanmaz.
    Diskte: veri/degerlendirme/rerank_onbellek.jsonl (model değişirse anahtar değişir)."""

    def __init__(self, istemci, logger):
        import hashlib
        self.h = lambda s: hashlib.sha1(s.encode("utf-8")).hexdigest()[:20]
        self.istemci, self.logger = istemci, logger
        self.yol = SONUC / "rerank_onbellek.jsonl"
        self.puan, self.yeni = {}, {}
        if self.yol.exists():
            for satir in self.yol.read_text(encoding="utf-8").splitlines():
                if satir.strip():
                    d = json.loads(satir)
                    self.puan[d["k"]] = d["p"]
        self.cagri, self.sure, self.cift = 0, 0.0, 0

    def __call__(self, sorgu, metinler):
        anahtarlar = [self.h(f"{self.istemci.reranker_modeli}\x00{sorgu}\x00{m}") for m in metinler]
        eksik = [i for i, a in enumerate(anahtarlar) if a not in self.puan]
        if eksik:
            t0 = time.time()
            puanlar = self.istemci.yeniden_sirala(sorgu, [metinler[i] for i in eksik])
            self.sure += time.time() - t0
            self.cagri += 1
            self.cift += len(eksik)
            for i, pu in zip(eksik, puanlar):
                self.puan[anahtarlar[i]] = self.yeni[anahtarlar[i]] = pu
            if self.cagri % 50 == 0:
                self.logger.info(f"   reranker: {self.cagri} sorgu, {self.cift} çift, "
                                 f"ort. {self.sure / self.cagri:.2f} sn/sorgu")
        return [self.puan[a] for a in anahtarlar]

    def kaydet(self):
        if self.yeni:
            SONUC.mkdir(parents=True, exist_ok=True)
            with open(self.yol, "a", encoding="utf-8") as f:
                for k, p in self.yeni.items():
                    f.write(json.dumps({"k": k, "p": p}) + "\n")
            self.yeni = {}

    def ortalama_sure(self):
        return round(self.sure / self.cagri, 3) if self.cagri else None


def _dosya_eki(kume, ek):
    ek = ek.lower().translate(str.maketrans("çğıöşüİ", "cgiosui"))
    return kume + ("_" + re.sub(r"[^0-9a-z]+", "-", ek).strip("-") if ek else "")


def _olc(ayar, sorgular, vektorler, kapsam_disi, kd_vektorler, indeks, es, ayarlar, logger, test_seti, kume,
         sorular, model, sure, ek="", onbellek=None, yazim=None, yazma_sure=None):
    guncellik, arama, genisletme, aday, yazma = ayar
    yazim = yazim or {}

    def yazma_secenek(metin):
        if yazma == "yok" or metin not in yazim:
            return {}
        yeni, vek = yazim[metin]
        o = {"ek_vektor": vek, "ek_metin": yeni}
        if yazma == "birlikte-rr":
            o["rr_metni"] = f"{metin} ({yeni})"
        return o
    K = max(K_LISTESI)
    secenek = dict(guncellik=guncellik, arama=arama, genisletme=genisletme, reranker_aday=aday, puan_ver=onbellek)
    satirlar, gruplar = [], defaultdict(list)
    t_bas = time.time()
    for (s, varyant, metin), v in zip(sorgular, vektorler):
        sonuclar = indeks.ara(v, K, sorgu_metni=metin, **secenek, **yazma_secenek(metin))
        rr = indeks.son_rerank_puanlari
        kg, maddeler = kaynak_gruplari(s.get("Kaynak Belge")), beklenen_maddeler(s.get("Madde / Fıkra"))
        g_siralar = siralar_bul(sonuclar, kg, maddeler, es)
        tam = max(g_siralar) if g_siralar and all(g_siralar) else None
        ilk = min((x for x in g_siralar if x), default=None)
        kaynak_tipi = es.tur(kg)
        cok = "çok kaynaklı (+)" if len(kg) > 1 else "tek kaynak"
        satir = {"id": s["ID"], "kume": s.get("Küme"), "varyant": varyant, "soru": metin,
                 "kategori": s.get("Kategori"), "tip": s.get("Soru Tipi"), "zorluk": s.get("Zorluk"),
                 "kaynak": s.get("Kaynak Belge"), "beklenen_madde": ", ".join(sorted(maddeler)),
                 "dogru_sira": tam or "", "ilk_kaynak_sirasi": ilk or "",
                 "grup_siralari": " ; ".join(str(x or "-") for x in g_siralar),
                 "en_iyi_skor": round(indeks.en_iyi_benzerlik(v, guncellik), 3),
                 "en_iyi_rerank": round(rr[0], 3) if rr else "",
                 "yeniden_yazim": yazim[metin][0] if (yazma != "yok" and metin in yazim) else "",
                 "bulunanlar": " | ".join(es.kod_etiketi(p) for _, p in sonuclar[:5])}
        satirlar.append(satir)
        tip_kok = (s.get("Soru Tipi") or "?").split(" (")[0]
        for anahtar in ("genel", f"varyant: {varyant}", f"zorluk: {s.get('Zorluk')}", f"tip: {tip_kok}",
                        f"kaynak türü: {kaynak_tipi}", f"kaynak sayısı: {cok}",
                        f"sorunun kaynağı: {s.get('Sorunun Kaynağı')}", f"kategori: {s.get('Kategori')}"):
            gruplar[anahtar].append((tam, ilk))
        if str(s["ID"]) <= "S058":
            gruplar["v0 soruları (S001–S058)"].append((tam, ilk))

    def olcutler(kayitlar):
        n = len(kayitlar)
        o = {"n": n, **{f"hit@{k}": sum(1 for t, _ in kayitlar if t and t <= k) / n for k in K_LISTESI}}
        o["kismi@5"] = sum(1 for _, i in kayitlar if i and i <= 5) / n
        o["mrr"] = sum(1 / t for t, _ in kayitlar if t) / n
        return o

    ic_skorlar = [r["en_iyi_skor"] for r in satirlar]
    kd_skorlar, kd_satirlar = [], []
    kd_rerank = []
    for s, v in zip(kapsam_disi, kd_vektorler):
        skor = indeks.en_iyi_benzerlik(v, guncellik)
        p = indeks.ara(v, 1, sorgu_metni=str(s["Soru"]), **secenek, **yazma_secenek(str(s["Soru"])))[0][1]
        if indeks.son_rerank_puanlari:
            kd_rerank.append(indeks.son_rerank_puanlari[0])
        kd_skorlar.append(round(skor, 3))
        kd_satirlar.append({"id": s["ID"], "soru": s["Soru"], "en_iyi_skor": round(skor, 3),
                            "en_yakin": es.kod_etiketi(p)})
    ic_rerank = [r["en_iyi_rerank"] for r in satirlar if r["en_iyi_rerank"] != ""]
    rerank_esik = None
    if ic_rerank and kd_rerank:
        def rb(e):
            return (sum(x >= e for x in ic_rerank) / len(ic_rerank) + sum(x < e for x in kd_rerank) / len(kd_rerank)) / 2
        e_ = max(sorted(set(ic_rerank + kd_rerank)), key=rb)
        rerank_esik = {"esik": round(e_, 3), "dengeli_dogruluk": round(rb(e_), 3),
                       "kapsam_ici_ortanca": round(statistics.median(ic_rerank), 3),
                       "kapsam_disi_ortanca": round(statistics.median(kd_rerank), 3),
                       "kapsam_disi_en_yuksek": round(max(kd_rerank), 3)}

    # Eşik önerisi: kapsam içi/dışı ayrımını en iyi yapan değer (iki grubun doğruluk ortalaması)
    oneri, basari = None, None
    if kd_skorlar:
        adaylar = sorted(set(ic_skorlar + kd_skorlar))

        def basari(e):
            return (sum(x >= e for x in ic_skorlar) / len(ic_skorlar) +
                    sum(x < e for x in kd_skorlar) / len(kd_skorlar)) / 2
        oneri = max(adaylar, key=basari)

    SONUC.mkdir(parents=True, exist_ok=True)
    dek = _dosya_eki(kume, ek)
    with open(SONUC / f"retrieval_detay_{dek}.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(satirlar[0].keys()))
        w.writeheader()
        w.writerows(satirlar)
    g = olcutler(gruplar["genel"])
    ozet = {"tarih": datetime.now().isoformat(timespec="seconds"), "makine": socket.gethostname(),
            "kume": kume, "guncellik": guncellik, "arama": arama, "genisletme": genisletme, "reranker_aday": aday,
            "yeniden_yazma": yazma, "yeniden_yazma_ort_sure_sn": yazma_sure if yazma != "yok" else None,
            "olcum_suresi_sn": round(time.time() - t_bas, 1),
            "reranker_ort_sure_sn": onbellek.ortalama_sure() if (onbellek and aday) else None,
            "reranker_esik_onerisi": rerank_esik, "test_seti": test_seti.name, "soru": len(sorular), "sorgu": len(sorgular),
            "kapsam_disi": len(kapsam_disi), "embedding_modeli": model,
            "embedding_adresi": ayarlar["rag"].get("embedding_api_adresi") or ayarlar["rag"]["api_adresi"],
            "indeks": indeks.bilgi, "sure_sn": round(sure, 1),
            "sonuclar": {k: olcutler(v) for k, v in gruplar.items()},
            "esik_onerisi": oneri, "esik_config": ayarlar["rag"]["benzerlik_esigi"]}
    ozet["kapsam_ici_ret_esik_config"] = sum(x < ayarlar["rag"]["benzerlik_esigi"] for x in ic_skorlar) / len(ic_skorlar)
    ozet["kapsam_disi_kabul_esik_config"] = (sum(x >= ayarlar["rag"]["benzerlik_esigi"] for x in kd_skorlar)
                                             / len(kd_skorlar)) if kd_skorlar else None
    (SONUC / f"retrieval_ozet_{dek}.json").write_text(json.dumps(ozet, ensure_ascii=False, indent=2),
                                                       encoding="utf-8")
    rapor_yaz(gruplar, olcutler, satirlar, ic_skorlar, kd_skorlar, kd_satirlar, oneri, basari,
              ayarlar, indeks, len(sorular), kume,
              f"{guncellik}, arama: {arama}, genişletme: {'rr' if genisletme == 'rr' else ('var' if genisletme else 'yok')}, reranker: {aday or 'yok'}, "
              f"yeniden yazma: {yazma}", dek)
    logger.info(f"[{kume} | güncellik={guncellik} | arama={arama} | genişletme={'rr' if genisletme == 'rr' else ('var' if genisletme else 'yok')} | "
                f"reranker={aday or 'yok'} | yazma={yazma}] Hit@1 {g['hit@1']:.0%} | Hit@3 {g['hit@3']:.0%} | "
                f"Hit@5 {g['hit@5']:.0%} | Hit@10 {g['hit@10']:.0%} | Hit@20 {g['hit@20']:.0%} | Kısmi@5 {g['kismi@5']:.0%} | MRR {g['mrr']:.2f} — "
                f"önerilen eşik: {oneri}. Rapor: veri/degerlendirme/retrieval_raporu_{dek}.md")
    return ozet


def karsilastirma_yaz(ozetler, kume, indeks):
    """Birden fazla güncellik ayarının sonuçlarını tek tabloda karşılaştırır."""
    ayarlar_ = list(ozetler)
    satir_gruplari = ["genel", "v0 soruları (S001–S058)"] + sorted(
        {k for o in ozetler.values() for k in o["sonuclar"] if k.startswith(("kaynak türü:", "zorluk:", "kategori:"))})
    s = [f"# Arama ayarı karşılaştırması — {kume} kümesi", "",
         f"- Tarih: {datetime.now():%d.%m.%Y %H:%M} | Makine: {socket.gethostname()} | "
         f"Eski dönem olarak işaretli: {int(indeks._eski.sum())} parça", "",
         "Güncellik: yok = değişiklik yok · cikar = eski dönem duyuruları aramaya girmez · ceza:x = eski dönem "
         "duyurularının benzerliğinden x düşülür · yas:x = tarihli belgelerin benzerliğinden yaş(yıl) × x düşülür", "",
         "Arama: yogun = yalnızca embedding · bm25 = yalnızca kelime eşleşmesi · rrf = iki sıralamanın birleşimi "
         "(Reciprocal Rank Fusion) · agirlik:x = ölçeklenmiş puanların ağırlıklı toplamı (BM25 ağırlığı x)", "",
         "Genişletme: sorgudaki günlük ifadelere mevzuattaki karşılıkları eklenir (yalnızca kelime araması için; "
         "config: rag.es_anlamlilar) · reranker N: ilk N aday yeniden sıralama modeliyle (bge-reranker-v2-m3) "
         "yeniden sıralanır · yazma: yok = orijinal soru · birlikte = soru dil modeliyle mevzuat diline çevrilir, "
         "arama iki sorguyla yapılır, reranker orijinal soruyu görür · birlikte-rr = reranker de çeviriyi görür", "",
         "## Hit@3 / Hit@5 (MRR)", "", "| grup | sorgu | " + " | ".join(ayarlar_) + " |",
         "|---|---|" + "---|" * len(ayarlar_)]
    for grup in satir_gruplari:
        degerler = [ozetler[a]["sonuclar"].get(grup) for a in ayarlar_]
        if not degerler[0]:
            continue
        s.append(f"| {grup} | {degerler[0]['n']} | " + " | ".join(
            f"{d['hit@3']:.0%} / {d['hit@5']:.0%} ({d['mrr']:.2f})" if d else "—" for d in degerler) + " |")
    s += ["", "## Genel ölçütler", "", "| ayar | Hit@1 | Hit@3 | Hit@5 | Hit@10 | Hit@20 | Kısmi@5 | MRR | "
          "eşik 0,50'de kapsam içi ret | eşik 0,50'de kapsam dışı kabul | reranker sn/sorgu | yeniden yazma sn/sorgu | "
          "reranker eşik önerisi |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for a in ayarlar_:
        g, o = ozetler[a]["sonuclar"]["genel"], ozetler[a]
        kd = o["kapsam_disi_kabul_esik_config"]
        re_ = o.get("reranker_esik_onerisi")
        re_m = (f"{re_['esik']} (dengeli %{re_['dengeli_dogruluk'] * 100:.0f}; kapsam dışı en yüksek "
                f"{re_['kapsam_disi_en_yuksek']})") if re_ else "—"
        s.append(f"| {a} | {g['hit@1']:.0%} | {g['hit@3']:.0%} | {g['hit@5']:.0%} | {g['hit@10']:.0%} | "
                 f"{g['hit@20']:.0%} | {g['kismi@5']:.0%} | {g['mrr']:.2f} | {o['kapsam_ici_ret_esik_config']:.0%} | "
                 f"{'—' if kd is None else format(kd, '.0%')} | {o.get('reranker_ort_sure_sn') or '—'} | "
                 f"{o.get('yeniden_yazma_ort_sure_sn') or '—'} | {re_m} |")
    s += ["", "Not: reranker süresi yalnızca önbellekte olmayan çiftler için ölçülür (aynı çift ikinci kez puanlanmaz)."]
    s += ["", "Her ayarın ayrıntılı raporu: veri/degerlendirme/retrieval_raporu_" + kume + "_<ayar>.md"]
    (SONUC / f"retrieval_karsilastirma_{kume}.md").write_text("\n".join(s) + "\n", encoding="utf-8")


def rapor_yaz(gruplar, olcutler, satirlar, ic, kd, kd_satirlar, oneri, basari, ayarlar, indeks, soru_sayisi,
              kume, guncellik="yok", dek=None):
    dek = dek or kume
    s = [f"# Arama (Retrieval) Değerlendirmesi — {kume} kümesi (güncellik: {guncellik})", "",
         f"- Tarih: {datetime.now():%d.%m.%Y %H:%M} | Makine: {socket.gethostname()}",
         f"- Embedding modeli: {indeks.bilgi['embedding_modeli']} | İndeks: {indeks.bilgi['parca_sayisi']} parça "
         f"({indeks.bilgi['olusturma']})",
         f"- Test seti: {soru_sayisi} soru, {len(satirlar)} sorgu (ana + alternatif ifadeler)", "",
         "## Sonuçlar", "",
         "| grup | sorgu | Hit@1 | Hit@3 | Hit@5 | Hit@10 | Hit@20 | Kısmi@5 | MRR |", "|---|---|---|---|---|---|---|---|---|"]
    onekler = ("varyant", "zorluk", "kaynak sayısı", "kaynak türü", "sorunun kaynağı", "tip", "kategori")
    sirali = ["genel"] + [k for k in gruplar if k.startswith("v0 ")]
    for o in onekler:
        sirali += sorted(k for k in gruplar if k.startswith(o + ":"))
    for anahtar in sirali:
        o = olcutler(gruplar[anahtar])
        s.append(f"| {anahtar} | {o['n']} | {o['hit@1']:.0%} | {o['hit@3']:.0%} | {o['hit@5']:.0%} | "
                 f"{o['hit@10']:.0%} | {o['hit@20']:.0%} | {o['kismi@5']:.0%} | {o['mrr']:.2f} |")
    s += ["", "Okuma: Hit@5 = gerekli kaynakların hepsinin ilk 5 sonuç arasında bulunma oranı (modele şu an 5 parça "
              "veriliyor). Kısmi@5 = en az bir gerekli kaynağın bulunma oranı; tek kaynaklı sorularda Hit@5 ile aynıdır. "
              "Hit@10 = 'parça sayısını artırsak ne kazanırız' sorusuna cevap verir.", ""]
    if kd:
        s += ["## Kapsam dışı soruları ayırt etme (benzerlik eşiği)", "",
              f"- Kapsam içi sorgularda en iyi skor: ortanca {statistics.median(ic):.3f}, en düşük {min(ic):.3f}",
              f"- Kapsam dışı sorularda en iyi skor: ortanca {statistics.median(kd):.3f}, en yüksek {max(kd):.3f}",
              f"- **Önerilen eşik: {oneri}** (dengeli doğruluk %{basari(oneri) * 100:.0f}); "
              f"config.yaml'daki şu anki değer: {ayarlar['rag']['benzerlik_esigi']}", "",
              "| ID | kapsam dışı soru | en iyi skor | en yakın parça |", "|---|---|---|---|"]
        s += [f"| {r['id']} | {r['soru'][:60]} | {r['en_iyi_skor']} | {r['en_yakin'][:60]} |"
              for r in sorted(kd_satirlar, key=lambda r: -r["en_iyi_skor"])]
        s += ["", "Not: Benzerlik eşiği tek başına yeterli olmayabilir; dil modeline verilen 'bağlamda yoksa "
                  "bilmiyorum de' talimatı ikinci savunma hattıdır.", ""]
    s += ["## İlk 5'te tam bulunamayan sorgular", "",
          "Biçim: beklenen kaynak (madde) → ilk 5 sonuç. 'grup sıraları' her gerekli kaynağın ilk 10'daki sırası "
          "('-' = ilk 10'da yok).", ""]
    for r in satirlar:
        if not r["dogru_sira"] or r["dogru_sira"] > 5:
            s.append(f"- **{r['id']}** ({r['varyant']}) {r['soru']}  ")
            s.append(f"  beklenen: {r['kaynak']} ({r['beklenen_madde'] or '—'}) · grup sıraları: "
                     f"{r['grup_siralari']}  ")
            s.append(f"  bulunan: {r['bulunanlar'][:300]}")
    s += ["", f"Ayrıntılar: veri/degerlendirme/retrieval_detay_{dek}.csv · "
              f"özet: veri/degerlendirme/retrieval_ozet_{dek}.json"]
    (SONUC / f"retrieval_raporu_{dek}.md").write_text("\n".join(s) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description="İndeksleme ve arama değerlendirmesi")
    ap.add_argument("--ara", metavar="SORU", help="Bir soru için en ilgili parçaları göster")
    ap.add_argument("--degerlendir", action="store_true", help="Test setiyle arama başarısını ölç")
    ap.add_argument("--kontrol", action="store_true", help="Test setindeki kaynakların indekste karşılığını kontrol et")
    ap.add_argument("--kume", choices=list(KUME_ADI), default="gelistirme",
                    help="Hangi küme ölçülsün (varsayılan: gelistirme)")
    ap.add_argument("--final", action="store_true", help="Kilitli kümeyi ölçmeye izin ver (yalnızca final ölçümü)")
    ap.add_argument("--test-seti", default=str(TEST_SETI), help="Test seti Excel dosyası")
    ap.add_argument("--yeniden", action="store_true", help="İndeksi baştan oluştur")
    ap.add_argument("--genisletme", metavar="yok,var,rr", help="Eş anlamlı genişletme: yok, var (yalnız BM25), rr (BM25 + reranker sorgusu); virgülle birden çok")
    ap.add_argument("--reranker", metavar="N,..", help="Yeniden sıralanacak aday sayıları, ör. 0,20,30 (0 = kapalı)")
    ap.add_argument("--yeniden-yazma", metavar="yok,birlikte,birlikte-rr",
                    help="Sorguyu dil modeliyle yeniden yazma ayarları (varsayılan: config rag.yeniden_yazma)")
    ap.add_argument("--arama", metavar="YONTEMLER",
                    help="Virgülle ayrılmış arama yöntemleri, ör. yogun,rrf,agirlik:0.3 (varsayılan: config)")
    ap.add_argument("--guncellik", metavar="AYARLAR",
                    help="Virgülle ayrılmış güncellik ayarları, ör. yok,cikar,ceza:0.05 (varsayılan: config)")
    arg = ap.parse_args()
    if arg.degerlendir and arg.kume in ("kilitli", "tumu") and not arg.final:
        print("Kilitli küme yalnızca final ölçümünde kullanılır. Gerçekten final ölçümüyse komuta --final ekleyin.")
        sys.exit(2)
    from pathlib import Path
    test_seti = Path(arg.test_seti)
    ayarlar = ayarlari_yukle()
    logger = log_kur("05_indeks")
    istemci = ModelIstemcisi(ayarlar)
    try:
        indeks = indeks_getir(istemci, ayarlar, logger, yeniden=arg.yeniden)
        indeks_ayarla(indeks, ayarlar, istemci, reranker_zorunlu=True)
        if arg.ara:
            v = istemci.gom([arg.ara], ayarlar["rag"]["embedding_modeli"])[0]
            print(f"\nSoru: {arg.ara}\n")
            for i, (skor, p) in enumerate(indeks.ara(v, ayarlar["rag"]["getirilecek_parca"], sorgu_metni=arg.ara), 1):
                print(f"{i}. [{skor:.3f}] {parca_etiketi(p)}")
                print("   " + p["metin"][:220].replace("\n", " ") + " ...\n")
        if arg.kontrol:
            kontrol(indeks, ayarlar, logger, test_seti)
        if arg.degerlendir:
            if kontrol(indeks, ayarlar, logger, test_seti):
                logger.warning("Yukarıdaki sorunlu sorular ölçümde 'bulunamadı' sayılacak.")
            liste = lambda x: [y.strip() for y in x.split(",")] if x else None
            gen = [("rr" if x == "rr" else x == "var") for x in liste(arg.genisletme)] if arg.genisletme else None
            rr = [int(x) for x in liste(arg.reranker)] if arg.reranker else None
            degerlendir(istemci, indeks, ayarlar, logger, test_seti, arg.kume, liste(arg.guncellik), liste(arg.arama),
                        gen, rr, liste(arg.yeniden_yazma))
    except BaglantiHatasi as e:
        logger.error(str(e))
        sys.exit(1)


if __name__ == "__main__":
    main()
