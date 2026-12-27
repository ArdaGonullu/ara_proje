"""
src/web/garson.py — cevapla()'yı DEĞİŞTİRMEDEN akışlı olaylara çeviren sarmalayıcı ("garson").

Neden böyle? Web'de çalışan kodun, ölçtüğümüz kodun ta kendisi olması için. 06_sor.py, rag_ortak.py ve
config.yaml'a dokunulmaz; garson yalnızca cevapla()'ya parametre olarak verilen istemcinin üstüne bir katman
giydirir ve cevapla()'nın kendi adımlarını (arama → model → temizlik) sırasıyla izler.

Bir sorunun olayları (sırayla):
  durum      "araniyor"                         — soru işlenmeye başladı (kuyruktan çıktı)
             {tekrar, toplam}                   — yalnızca ikinci model tanımlıysa: aynı model yeniden deneniyor
  kaynaklar  [{n, baslik, url, ..., rerank_puani, uygunluk}, ...]
             — arama bitti, model çağrılmak üzere (cevaptaki [n] bu listedeki n'yi gösterir).
               Kapsam dışı sorularda model çağrılmadığı için bu olay GELMEZ.
  metin      "…"                                — modelin yazdığı metin parçaları
  sahne      {asama: "arama" | "tamam", aramalar: [{adaylar: [...]}], genisletme, esik, dinamik, zaman, ...}
             — SAHNE ARKASI: aramanın iç adımları (sözlük genişletmesi, reranker öncesi/sonrası 10 aday ve
               puanları, eşik ve dinamik kesme kararları, aşama süreleri). "arama" kaynaklardan hemen sonra
               (kapsam dışında gelmez), "tamam" bitti'den hemen önce (süreler dahil, her zaman gelir).
               Yalnızca İZLENİR: cevapla()'nın çağırdığı fonksiyonlar aynı argümanlarla çağrılır, sonuçları
               değiştirilmeden geri verilir (eslik_testi.py bunu da doğrular).
  bitti      {cevap, kapsam_disi, bilgi_yok, kisaltildi, sure, ...}  — son, temizlenmiş hâl
  hata       {tur: "baglanti" | "ic_hata" | "dis_*", mesaj}

Model seçimi (yalnızca uzman/yönetici; kapı denetler): servis(soru, model="<ad>") verilirse arama, kaynaklar ve
talimat AYNEN kalır, yalnızca cevap çağrısı ikinci modele gider (src/web/dis_model.py). model=None → bizim model, yol değişmez.

Ret cümlesi: model bazen doğru cevabın sonuna "Bu konuda Enstitü kaynaklarında bilgi bulunamadı…" ekliyor;
cevapla() bunu sonda siliyor. Garson, bu cümlenin başlangıcına benzeyen kuyruğu akışta bir an geride tutar,
cümle gelirse göstermez; 'bitti' olayındaki temiz metin her durumda son sözü söyler.

Elle deneme (🔴 TITAN, venv açık, üç sunucu çalışırken, ölçüm sürmüyorken):
  python src/web/garson.py "Kaydımı nasıl dondururum?"
"""
import hashlib
import json
import math
import queue
import re
import sys
import threading
import time
from importlib import import_module
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent          # .../proje/src
for _yol in (str(SRC), str(Path(__file__).resolve().parent)):
    if _yol not in sys.path:
        sys.path.insert(0, _yol)

import requests                                        # noqa: E402

import dis_model                                       # noqa: E402  (src/web/dis_model.py)
import suzgec                                          # noqa: E402  (src/web/suzgec.py)
from ortak import ayarlari_yukle                       # noqa: E402
from rag_ortak import BaglantiHatasi, Indeks, ModelIstemcisi, indeks_ayarla, sorgu_genislet   # noqa: E402

sor = import_module("06_sor")

RET_BASI = "Bu konuda Enstitü kaynaklarında bilgi bulunamadı"
_SIRADAKI = [None]                                    # o an soru işleyen Mutfak (tek)
ATIF = re.compile(r"\[(\d{1,2}(?:\s*,\s*\d{1,2})*)\]")      # [2] ve [1, 4] biçimleri


def uygunluk(ham):
    """Reranker'ın sınırsız puanını (logit) 0–1 aralığına çevirir: 1/(1+e^-x). Kayıtlarda ham değer de tutulur."""
    if ham is None:
        return None
    return 1.0 / (1.0 + math.exp(-max(-60.0, min(60.0, ham))))


def _bekletilecek(tampon):
    """Tamponun sonu ret cümlesinin başlangıcına benziyorsa o kadar karakter geride tutulur."""
    for k in range(min(len(RET_BASI), len(tampon)), 0, -1):
        if tampon.endswith(RET_BASI[:k]):
            return k
    return 0


class _Siparis:
    """Tek bir sorunun olay akışı: metni süzer (ret cümlesi) ve olayları kuyruğa koyar."""

    def __init__(self, kuyruk):
        self.kuyruk = kuyruk
        self.t0 = time.time()
        self.ham = []                  # modelin yazdığı her şey (ham_cevap)
        self.tampon = ""
        self.ret_goruldu = False
        self.ilk_metin = None          # kullanıcının ilk kelimeyi gördüğü an (sn)
        self.kaynaklar = None
        self.model = None
        self.dis = None                # ikinci model seçildiyse adı; None → bizim model
        self.bitis = None              # dış modelin bitiş nedeni (STOP, MAX_TOKENS ...)
        self.suzgec = None             # talimat süzgeci: "soru" | "cikti" (src/web/suzgec.py)
        self.soru = None
        self.aramalar = []             # sahne arkası: her indeks.ara() çağrısı için bir kayıt
        self.zaman = {}                # sahne arkası: aşama süreleri (sn)
        self.cevap_zamani = None       # (başlangıç, ilk kelime, son) — cevap çağrısı

    def zaman_ekle(self, asama, sure):
        self.zaman[asama] = self.zaman.get(asama, 0.0) + sure

    def olay(self, tur, veri):
        self.kuyruk.put((tur, veri))

    def tekrar(self, deneme, toplam):    # Google yoğun: ekranda "yeniden deneniyor (2/4)" görünsün
        self.olay("durum", {"tekrar": deneme, "toplam": toplam})

    def _gonder(self, metin):
        if metin:
            if self.ilk_metin is None:
                self.ilk_metin = time.time() - self.t0
            self.olay("metin", metin)

    def kelime(self, parca):
        self.ham.append(parca)
        if self.ret_goruldu:
            return
        self.tampon += parca
        i = self.tampon.find(RET_BASI)
        if i >= 0:                     # ret cümlesi geldi: öncesini gönder, sonrasını 'bitti'ye bırak
            self._gonder(self.tampon[:i])
            self.tampon, self.ret_goruldu = "", True
            return
        tut = _bekletilecek(self.tampon)
        kes = len(self.tampon) - tut
        self._gonder(self.tampon[:kes])
        self.tampon = self.tampon[kes:]

    def akis_bitti(self):
        if not self.ret_goruldu:
            self._gonder(self.tampon)
        self.tampon = ""


class _GarsonIstemci:
    """Gerçek ModelIstemcisi'nin üstüne giydirilen katman. Her şeyi olduğu gibi gerçek istemciye iletir;
    yalnızca CEVAP çağrısındaki (kullanıcı mesajı 'KAYNAKLAR:' ile başlayan) kelimelerin bir kopyasını
    web'e aktarır. Sorgu yeniden yazma gibi başka model çağrıları akışa karışmaz."""

    def __init__(self, gercek, siparis):
        self._gercek = gercek
        self._siparis = siparis

    def __getattr__(self, ad):                       # gom, yeniden_sirala, modeller ... aynen
        return getattr(self._gercek, ad)

    def gom(self, *a, **k):                          # yalnızca süre ölçülür
        t = time.time()
        try:
            return self._gercek.gom(*a, **k)
        finally:
            self._siparis.zaman_ekle("embedding", time.time() - t)

    def sohbet(self, model, mesajlar, *a, **k):
        cevap_cagrisi = any(m.get("role") == "user" and str(m.get("content", "")).startswith("KAYNAKLAR:")
                            for m in mesajlar)
        t_bas, t_ilk = time.time(), None
        dis = self._siparis.dis if cevap_cagrisi else None
        akis = dis_model.sohbet(dis, mesajlar, self._siparis.tekrar) if dis else self._gercek.sohbet(model, mesajlar, *a, **k)
        denetim = suzgec.Cikti(mesajlar) if cevap_cagrisi else None
        for parca in akis:
            if dis and isinstance(parca, dict):
                self._siparis.bitis = parca.get("bitis")
            if isinstance(parca, str) and t_ilk is None:
                t_ilk = time.time()
            if cevap_cagrisi and isinstance(parca, str):
                if denetim.sizdi(parca):             # model talimatı yazmaya başladı: cevabı durdur
                    self._siparis.ham.append(parca)
                    self._siparis.suzgec, self._siparis.tampon = "cikti", ""
                    akis.close()
                    break
                self._siparis.kelime(parca)
            yield parca
        if cevap_cagrisi:
            self._siparis.cevap_zamani = (t_bas, t_ilk, time.time())
            self._siparis.akis_bitti()
        else:                                        # ör. koşullu sorgu yeniden yazma
            self._siparis.zaman_ekle("yeniden_yazma", time.time() - t_bas)


class Mutfak:
    """Bir kez yüklenir (indeks, ayarlar, istemci); her soru için servis() çağrılır.
    Aynı anda yalnızca BİR soru işlenir (kilit): Indeks son reranker puanlarını kendi içinde tuttuğu ve
    sohbet sunucusu tek yuvalı olduğu için."""

    def __init__(self, istemci=None):
        self.ayarlar = ayarlari_yukle()                 # config.yaml + (varsa) config.yerel.yaml — BİR KEZ
        r = self.ayarlar["rag"]
        self.istemci = istemci or ModelIstemcisi(self.ayarlar)
        self.indeks = Indeks.yukle()
        if self.indeks is None:
            raise RuntimeError("İndeks bulunamadı. Önce: python src/05_indeks.py")
        indeks_ayarla(self.indeks, self.ayarlar, self.istemci)
        # Bu sürecin cevaplarının hangi ayarlarla üretildiğini gösteren parmak izi (rag bölümünün özeti)
        self.parmak_izi = hashlib.sha256(json.dumps(r, sort_keys=True, ensure_ascii=False, default=str)
                                         .encode("utf-8")).hexdigest()[:12]
        ke = r.get("kapsam_esigi") or {}
        self.esik = float(ke["reranker_esigi"]) if ke.get("yontem") == "reranker" else None
        self.en_fazla_token = getattr(self.istemci, "varsayilan_token", 600)
        self._kilit = threading.Lock()
        self._aktif = None
        self._ara_kaydi = None
        self._sar()

    # -- cevapla()'nın içini izlemek için iki dinleyici (dosyalar değişmez; yalnızca bu süreçte geçerli) --
    def _sar(self):
        gercek_ara = self.indeks.ara

        def kayitli_ara(*a, **k):
            sip = self._aktif
            if sip is not None:
                sip.aramalar.append({"ek_metin": k.get("ek_metin"),
                                     "k": a[1] if len(a) > 1 else k.get("k", 5)})
            sonuc = gercek_ara(*a, **k)
            rr = getattr(self.indeks, "son_rerank_puanlari", None)
            if self._ara_kaydi is not None:
                self._ara_kaydi.append((sonuc, list(rr) if rr else None))
            if sip is not None:
                sip.aramalar[-1].update(_donen=list(sonuc), _rr_son=list(rr) if rr else None)
            return sonuc
        self.indeks.ara = kayitli_ara

        # Sahne arkası: reranker ÖNCESİ adaylar (_ara) ve reranker'ın ham puanları. Indeks.ara bunları
        # self._ara(...) ve self.reranker(...) ile çağırdığı için örnek (instance) özniteliği olarak sarılır.
        gercek__ara = self.indeks._ara

        def kayitli__ara(*a, **k):
            sip, t = self._aktif, time.time()
            sonuc = gercek__ara(*a, **k)
            if sip is not None and sip.aramalar:
                sip.aramalar[-1]["_aday"] = list(sonuc)
                sip.zaman_ekle("arama", time.time() - t)
            return sonuc
        self.indeks._ara = kayitli__ara

        gercek_rr = self.indeks.reranker
        if gercek_rr is not None:
            def kayitli_rr(sorgu, belgeler):
                sip, t = self._aktif, time.time()
                try:
                    puan = gercek_rr(sorgu, belgeler)
                finally:
                    if sip is not None:
                        sip.zaman_ekle("reranker", time.time() - t)
                if sip is not None and sip.aramalar:
                    sip.aramalar[-1].update(_rr_ham=list(puan), rr_sorgusu=sorgu)
                return puan
            self.indeks.reranker = kayitli_rr

        if not getattr(sor.baglam_olustur, "_garson", False):
            gercek_baglam = sor.baglam_olustur

            def kayitli_baglam(sonuclar, *a, **k):
                m = _SIRADAKI[0]
                if m is not None and m._aktif is not None:
                    m._kaynaklari_gonder(sonuclar)
                return gercek_baglam(sonuclar, *a, **k)
            kayitli_baglam._garson = True
            sor.baglam_olustur = kayitli_baglam

    def _kaynaklari_gonder(self, sonuclar):
        """Modele giden parçaları (dinamik kesme ve komşu ekleme SONRASI, cevaptaki [n] sırasıyla) gönderir."""
        kayit = self._ara_kaydi or []
        secilen = kayit[0] if kayit else None
        # cevapla()'daki kural (D34-F): yeniden yazılmış arama daha yüksek puan verdiyse o kullanılır.
        # Bu yalnızca GÖSTERİLEN puanları etkiler; cevabın kendisi cevapla()'dan gelir.
        if len(kayit) >= 2 and kayit[0][1] and kayit[-1][1] and kayit[-1][1][0] > kayit[0][1][0]:
            secilen = kayit[-1]
        puan, arananlar = {}, set()
        if secilen:
            arananlar = {p["chunk_id"] for _, p in secilen[0]}
            if secilen[1]:
                puan = {p["chunk_id"]: x for (_, p), x in zip(secilen[0], secilen[1])}
        liste = []
        for n, (benzerlik, p) in enumerate(sonuclar, 1):
            ham = puan.get(p["chunk_id"])
            liste.append({
                "n": n, "chunk_id": p.get("chunk_id"), "doc_id": p.get("doc_id"),
                "baslik": p.get("baslik"), "url": p.get("url"), "kaynak_turu": p.get("kaynak_turu"),
                "yayin_tarihi": p.get("yayin_tarihi"), "madde_no": p.get("madde_no"),
                "madde_basligi": p.get("madde_basligi"), "baglam_basligi": p.get("baglam_basligi"),
                "metin": p.get("metin"), "benzerlik": round(float(benzerlik), 4),
                "rerank_puani": None if ham is None else round(ham, 4), "uygunluk": uygunluk(ham),
                "komsu": bool(arananlar) and p.get("chunk_id") not in arananlar})
        self._aktif.kaynaklar = liste
        self._aktif.olay("kaynaklar", liste)
        try:                                      # sahne arkası hiçbir zaman cevabı engellemesin
            self._aktif.olay("sahne", self._sahne(self._aktif, "arama", kapsam_disi=False))
        except Exception as e:                    # noqa: BLE001
            self._aktif.olay("sahne", {"asama": "arama", "hata": f"{type(e).__name__}: {e}"})

    # -- sahne arkası --
    def _secilen_arama(self, aramalar):
        """cevapla()'daki D34-F kuralı: yeniden yazılmış arama daha yüksek en iyi puan verdiyse o kullanılır."""
        if len(aramalar) >= 2:
            ilk, son = aramalar[0].get("_rr_son"), aramalar[-1].get("_rr_son")
            if ilk and son and son[0] > ilk[0]:
                return len(aramalar) - 1
        return 0

    def _sahne(self, sip, asama, kapsam_disi, sonuc=None):
        r = self.ayarlar["rag"]
        ind = self.indeks
        ceza = float(getattr(ind, "rr_eski_ceza", 0) or 0)
        eski_idler = getattr(ind, "_eski_idler", set())
        gonderilen = {k["chunk_id"]: k["n"] for k in (sip.kaynaklar or [])}
        secilen = self._secilen_arama(sip.aramalar)
        aramalar, aday_idleri = [], set()
        for j, ar in enumerate(sip.aramalar):
            rr_ham = ar.get("_rr_ham")
            ham = ar.get("_aday") or []
            adaylar = ham[:len(rr_ham)] if rr_ham is not None else ham[:ar.get("k", 5)]
            donen = [p["chunk_id"] for _, p in ar.get("_donen") or []]
            # Reranker sırasıyla seçilip modele gidenler: cevapla()'nın kullandığı dinamik_kes ile aynı hesap.
            # Modele gidip burada olmayanlar komşu parça olarak eklenmiştir (komşu, aday listesinde aşağıda da olabilir).
            secilenler = {p["chunk_id"] for _, p in
                          sor.dinamik_kes(ar.get("_donen") or [], ar.get("_rr_son"), r.get("dinamik_k"))}
            satirlar = []
            for i, (benzerlik, p) in enumerate(adaylar):
                h = rr_ham[i] if rr_ham is not None else None
                eski = p.get("chunk_id") in eski_idler
                son = None if h is None else (h - ceza if (ceza and eski) else h)
                satirlar.append({
                    "arama_sirasi": i + 1, "chunk_id": p.get("chunk_id"), "doc_id": p.get("doc_id"),
                    "baslik": p.get("baslik"), "url": p.get("url"), "kaynak_turu": p.get("kaynak_turu"),
                    "yayin_tarihi": p.get("yayin_tarihi"), "madde_no": p.get("madde_no"),
                    "madde_basligi": p.get("madde_basligi"), "baglam_basligi": p.get("baglam_basligi"),
                    "metin": p.get("metin"), "benzerlik": round(float(benzerlik), 4), "eski": eski,
                    "rr_ham": None if h is None else round(h, 4), "rr": None if son is None else round(son, 4),
                    "uygunluk": uygunluk(son)})
            if rr_ham is not None:      # Indeks.ara ile aynı sıralama (eşitlikte ilk gelen önde)
                for poz, i in enumerate(sorted(range(len(satirlar)), key=lambda i: -satirlar[i]["rr"]), 1):
                    satirlar[i]["rr_sirasi"] = poz
            else:
                for x in satirlar:
                    x["rr_sirasi"] = x["arama_sirasi"]
            for x in satirlar:
                cid = x["chunk_id"]
                if j != secilen:
                    x["durum"] = "kullanilmadi"
                elif cid in gonderilen and cid in secilenler:
                    x["durum"], x["n"] = "modele_gitti", gonderilen[cid]
                elif cid in gonderilen:
                    x["durum"], x["n"] = "komsu_olarak_gitti", gonderilen[cid]
                elif kapsam_disi:
                    x["durum"] = "esik_alti"
                elif cid in donen:
                    x["durum"] = "dinamik_kesildi"
                else:
                    x["durum"] = "ilk_k_disinda"
            if j == secilen:
                aday_idleri = {x["chunk_id"] for x in satirlar if x["durum"] == "modele_gitti"}
            aramalar.append({"tur": "yeniden_yazilmis" if ar.get("ek_metin") else "ilk", "ek_metin": ar.get("ek_metin"),
                             "secildi": j == secilen, "rr_sorgusu": ar.get("rr_sorgusu"),
                             "adaylar": sorted(satirlar, key=lambda x: x["rr_sirasi"])})
        sozluk = getattr(ind, "es_anlamlilar", None) or {}
        gen = getattr(ind, "genisletme", False)
        soru = sip.soru or ""
        eklenen = [{"ifade": a, "karsilik": d} for a, d in sozluk.items()
                   if gen and sorgu_genislet(soru, {a: d}) != soru]
        sec = sip.aramalar[secilen] if sip.aramalar else {}
        en_iyi = (sec.get("_rr_son") or [None])[0]
        dk = r.get("dinamik_k")
        dinamik = {"ayar": dk}
        if dk and dk != "yok" and en_iyi is not None and not kapsam_disi:
            _, *d = str(dk).split(":")
            fark = float(d[0]) if d else 3.0
            dinamik.update(sinir_puan=round(en_iyi - fark, 4), en_az=int(d[1]) if len(d) > 1 else 2)
        ke = r.get("kapsam_esigi") or {}
        sahne = {
            "asama": asama, "sorgu": soru,
            "genisletme": {"acik": gen, "eklenen": eklenen,
                           "bm25_sorgusu": sorgu_genislet(soru, sozluk) if gen else soru},
            "arama_ayari": {"yontem": getattr(ind, "arama", None), "guncellik": getattr(ind, "guncellik", None),
                            "reranker_aday": getattr(ind, "reranker_aday", 0), "eski_ceza": ceza,
                            "getirilecek_parca": r.get("getirilecek_parca")},
            "aramalar": aramalar,
            "komsu": [{"n": k["n"], "chunk_id": k["chunk_id"], "baslik": k.get("baslik")}
                      for k in (sip.kaynaklar or []) if k["chunk_id"] not in aday_idleri],
            "esik": {"yontem": ke.get("yontem"), "esik": self.esik, "en_iyi_rr": None if en_iyi is None else round(en_iyi, 4),
                     "gecti": not kapsam_disi},
            "dinamik": dinamik,
        }
        if asama == "tamam":
            z = {a: round(b, 3) for a, b in sip.zaman.items()}
            if sip.cevap_zamani:
                t_bas, t_ilk, t_son = sip.cevap_zamani
                if t_ilk is not None:
                    z["okuma"] = round(t_ilk - t_bas, 3)            # girdiyi okuma (prefill) + ilk kelime
                    z["yazma"] = round(t_son - t_ilk, 3)
            toplam = (sonuc or {}).get("sure")
            if toplam is not None:
                z["toplam"] = round(toplam, 3)
                z["diger"] = round(max(0.0, toplam - sum(v for a, v in z.items() if a != "toplam")), 3)
            cikti = ((sonuc or {}).get("kullanim") or {}).get("completion_tokens")
            if cikti and z.get("yazma"):
                z["yazma_hizi"] = round(cikti / z["yazma"], 1)     # token/sn
            sahne["zaman"] = z
        return sahne

    # -- dışarıya açılan kısım --
    def sohbet_modeli(self):
        """8080'de baslat.sh hangi modeli açtıysa onun adı (kodda model adı/yolu yazılmaz)."""
        adlar = self.istemci.modeller()
        if not adlar:
            raise BaglantiHatasi("Sohbet sunucusu model bildirmedi.")
        return adlar[0]

    def saglik(self, zaman_asimi=2.0):
        """Üç model sunucusunun durumu (llama.cpp /health). Bakımda sayfası buna göre açılır."""
        def kok(adres):
            return re.sub(r"/v1/?$", "", adres.rstrip("/"))
        hedefler = {"sohbet": kok(self.istemci.adres), "embedding": kok(self.istemci.embedding_adresi),
                    "reranker": kok(self.istemci.reranker_adresi)}
        durum = {}
        for ad, adres in hedefler.items():
            try:
                durum[ad] = requests.get(adres + "/health", timeout=zaman_asimi).status_code == 200
            except requests.RequestException:
                durum[ad] = False
        model = None
        if durum["sohbet"]:
            try:
                model = self.sohbet_modeli()
            except Exception:                            # noqa: BLE001
                pass
        return {"hazir": all(durum.values()), "sunucular": durum, "model": model,
                "talimat_surumu": self.ayarlar["rag"].get("talimat_surumu", "v1"), "ayar_parmak_izi": self.parmak_izi}

    def hazir_bekle(self, gerekenler=("sohbet", "embedding", "reranker"), en_fazla=180, aralik=3):
        """Sunucular yeni başlatıldıysa modeller belleğe yüklenirken 503 ("Loading model") döner.
        Gerekli sunucular hazır olana kadar bekler (en fazla 'en_fazla' sn). Döndürür: hazır mı."""
        t0 = time.time()
        while True:
            durum = self.saglik()["sunucular"]
            eksik = [a for a in gerekenler if not durum.get(a)]
            if not eksik:
                return True
            if time.time() - t0 > en_fazla:
                print(f"Sunucular {en_fazla} sn içinde hazır olmadı: {', '.join(eksik)}. "
                      "Çalışıyorlar mı? (~/fbe-rag/llama/baslat.sh, loglar: ~/fbe-rag/llama/*.log)")
                return False
            print(f"  sunucular yükleniyor ({', '.join(eksik)})… {time.time() - t0:.0f} sn", flush=True)
            time.sleep(aralik)

    def servis(self, soru, model=None):
        """Bir soruyu cevaplar (model: None → bizim model; dis_model.MODELLER'den biri → ikinci model); olayları (tur, veri) sözlükleri olarak sırayla üretir (generator).
        Tüketici yarıda bıraksa bile cevap arka planda tamamlanır ve kilit bırakılır."""
        kuyruk = queue.Queue()
        sip = _Siparis(kuyruk)
        sip.soru = soru
        if model is not None and model not in dis_model.MODELLER:
            raise ValueError(f"bilinmeyen model: {model}")
        sip.dis = model
        if suzgec.soru_engelli(soru):                    # talimatı isteyen soru: model hiç çağrılmaz
            sip.suzgec, sip.model = "soru", model
            yield {"tur": "bitti", "veri": self._ozet({"cevap": suzgec.SABIT_MESAJ, "kapsam_disi": False}, sip)}
            return

        def is_():
            with self._kilit:
                sip.t0 = time.time()
                self._aktif, self._ara_kaydi = sip, []
                _SIRADAKI[0] = self
                sip.olay("durum", "araniyor")
                try:
                    sip.model = sip.dis or self.sohbet_modeli()
                    sonuc = sor.cevapla(soru, _GarsonIstemci(self.istemci, sip), self.indeks, self.ayarlar,
                                        sip.model, yazdir=False)
                    ozet = self._ozet(sonuc, sip)
                    try:                                  # sahne arkası hiçbir zaman cevabı engellemesin
                        sip.olay("sahne", self._sahne(sip, "tamam", bool(sonuc.get("kapsam_disi")), sonuc))
                    except Exception as e:                # noqa: BLE001
                        sip.olay("sahne", {"asama": "tamam", "hata": f"{type(e).__name__}: {e}"})
                    sip.olay("bitti", ozet)
                except dis_model.DisModelHatasi as e:
                    sip.olay("hata", {"tur": e.tur, "mesaj": e.mesaj})
                except BaglantiHatasi as e:
                    sip.olay("hata", {"tur": "baglanti", "mesaj": str(e)})
                except Exception as e:                    # noqa: BLE001
                    sip.olay("hata", {"tur": "ic_hata", "mesaj": f"{type(e).__name__}: {e}"})
                finally:
                    self._aktif, self._ara_kaydi = None, None
                    _SIRADAKI[0] = None

        threading.Thread(target=is_, daemon=True, name="garson").start()
        while True:
            tur, veri = kuyruk.get()
            yield {"tur": tur, "veri": veri}
            if tur in ("bitti", "hata"):
                return

    def _ozet(self, sonuc, sip):
        r = self.ayarlar["rag"]
        cevap = suzgec.SABIT_MESAJ if sip.suzgec else sonuc["cevap"]
        kullanim = sonuc.get("kullanim") or {}
        cikti = kullanim.get("completion_tokens")
        en_iyi_rr = sonuc.get("en_iyi_rr")
        return {
            "cevap": cevap, "suzgec": sip.suzgec,
            "ham_cevap": "".join(sip.ham) if sip.ham else None,
            "kapsam_disi": bool(sonuc.get("kapsam_disi")),
            # Modelin kendi reddi: cevabın tamamı ret cümlesinden ibaret
            "bilgi_yok": not sonuc.get("kapsam_disi") and sor.RET_KALIBI.sub("", cevap).strip() == "",
            "ret_kalibi_temizlendi": bool(sonuc.get("ret_kalibi_temizlendi")),
            # finish_reason henüz okunmuyor: çıktı üst sınıra ulaştıysa cevap kısaltılmış demektir
            "kisaltildi": (sip.bitis == "MAX_TOKENS") if sip.dis
                          else cikti is not None and cikti >= self.en_fazla_token,
            "atiflar": sorted({int(n) for grup in ATIF.findall(cevap) for n in re.split(r"\s*,\s*", grup)}),
            "kaynak_sayisi": len(sip.kaynaklar or []),
            "sure": round(sonuc.get("sure") or 0.0, 3),
            "ilk_token": None if sonuc.get("ilk_token") is None else round(sonuc["ilk_token"], 3),
            "ilk_metin": None if sip.ilk_metin is None else round(sip.ilk_metin, 3),
            "girdi_token": kullanim.get("prompt_tokens"), "cikti_token": cikti,
            "en_iyi_rr": None if en_iyi_rr is None else round(en_iyi_rr, 4),
            "en_iyi_uygunluk": uygunluk(en_iyi_rr), "esik": self.esik,
            "yeniden_yazma": sonuc.get("yeniden_yazma"), "cekince": sonuc.get("cekince"),
            "komsu_eklenen": sonuc.get("komsu_eklenen"),
            "model": sip.model, "dis_model": bool(sip.dis), "dusunme_token": kullanim.get("dusunme_token"),
            "en_fazla_token": dis_model.EN_FAZLA_TOKEN if sip.dis else self.en_fazla_token,
            "talimat_surumu": r.get("talimat_surumu", "v1"),
            "ayar_parmak_izi": self.parmak_izi,
            "ayarlar": {"getirilecek_parca": r.get("getirilecek_parca"),
                        "reranker_aday": self.indeks.reranker_aday, "dinamik_k": r.get("dinamik_k"),
                        "sicaklik": r.get("sicaklik", 0.1), "komsu_parca": r.get("komsu_parca"),
                        "kosullu_yeniden_yazma": r.get("kosullu_yeniden_yazma"),
                        "cekince_esigi": r.get("cekince_esigi")},
        }


def sahne_yazdir(v):
    g = v["genisletme"]
    print("\n\n[sahne arkası]")
    if g["eklenen"]:
        print("  sözlük: " + "; ".join(f"{e['ifade']} → {e['karsilik']}" for e in g["eklenen"]))
    for ar in v["aramalar"]:
        print(f"  arama ({ar['tur']}{', KULLANILDI' if ar['secildi'] else ''}) — reranker sırası / arama sırası:")
        for x in ar["adaylar"]:
            rr = "—" if x["rr"] is None else f"{x['rr']:+.2f}" + (f" (ham {x['rr_ham']:+.2f}, eski)" if x["eski"] else "")
            n = f"[{x['n']}]" if x.get("n") else "   "
            print(f"   {x['rr_sirasi']:>2} ← {x['arama_sirasi']:>2}  {n} {rr:>8}  {x['durum']:<16} "
                  f"{(x.get('baslik') or '')[:50]}{' · Madde ' + str(x['madde_no']) if x.get('madde_no') else ''}")
    if v.get("komsu"):
        print("  komşu olarak eklenen: " + ", ".join(f"[{k['n']}] {k['chunk_id']}" for k in v["komsu"]))
    e, d = v["esik"], v["dinamik"]
    print(f"  eşik {e['esik']} · en iyi {e['en_iyi_rr']} · {'geçti' if e['gecti'] else 'EŞİK ALTI (kapsam dışı)'}"
          + (f" · dinamik kesme sınırı {d['sinir_puan']} (en az {d['en_az']})" if d.get("sinir_puan") is not None else ""))
    print("  süre: " + " · ".join(f"{a} {b}" for a, b in v.get("zaman", {}).items()))


def main():
    if len(sys.argv) < 2:
        print('Kullanım: python src/web/garson.py "soru"')
        sys.exit(1)
    mutfak = Mutfak()
    if not mutfak.hazir_bekle():
        sys.exit(1)
    print(f"Sağlık: {mutfak.saglik()}\n")
    for o in mutfak.servis(" ".join(sys.argv[1:])):
        tur, veri = o["tur"], o["veri"]
        if tur == "metin":
            sys.stdout.write(veri)
            sys.stdout.flush()
        elif tur == "kaynaklar":
            print(f"[kaynaklar] {len(veri)} parça:")
            for k in veri:
                rr = "—" if k["rerank_puani"] is None else f"{k['rerank_puani']:+.2f} → {k['uygunluk']:.2f}"
                print(f"  [{k['n']}] {sor.kaynak_etiketi(k)}  (reranker {rr}{', komşu' if k['komsu'] else ''})")
            print("[metin] ", end="")
        elif tur == "sahne":
            if veri.get("hata"):
                print(f"\n[sahne {veri['asama']}] HATA: {veri['hata']}")
            elif veri["asama"] == "tamam":
                sahne_yazdir(veri)
        elif tur == "bitti":
            ozet = {a: b for a, b in veri.items() if a not in ("cevap", "ham_cevap")}
            print(f"\n\n[bitti] {json.dumps(ozet, ensure_ascii=False)}")
            print("\nTEMİZ CEVAP:\n" + veri["cevap"])
        else:
            print(f"[{tur}] {veri}")


if __name__ == "__main__":
    main()
