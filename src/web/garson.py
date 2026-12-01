"""
src/web/garson.py — cevapla()'yı DEĞİŞTİRMEDEN akışlı olaylara çeviren sarmalayıcı ("garson").

Neden böyle? Web'de çalışan kodun, ölçtüğümüz kodun ta kendisi olması için. 06_sor.py, rag_ortak.py ve
config.yaml'a dokunulmaz; garson yalnızca cevapla()'ya parametre olarak verilen istemcinin üstüne bir katman
giydirir ve cevapla()'nın kendi adımlarını (arama → model → temizlik) sırasıyla izler.

Bir sorunun olayları (sırayla):
  durum      "araniyor"                         — soru işlenmeye başladı (kuyruktan çıktı)
  kaynaklar  [{n, baslik, url, ..., rerank_puani, uygunluk}, ...]
             — arama bitti, model çağrılmak üzere (cevaptaki [n] bu listedeki n'yi gösterir).
               Kapsam dışı sorularda model çağrılmadığı için bu olay GELMEZ.
  metin      "…"                                — modelin yazdığı metin parçaları
  bitti      {cevap, kapsam_disi, bilgi_yok, kisaltildi, sure, ...}  — son, temizlenmiş hâl
  hata       {tur: "baglanti" | "ic_hata", mesaj}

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
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import requests                                        # noqa: E402

from ortak import ayarlari_yukle                       # noqa: E402
from rag_ortak import BaglantiHatasi, Indeks, ModelIstemcisi, indeks_ayarla   # noqa: E402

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

    def olay(self, tur, veri):
        self.kuyruk.put((tur, veri))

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

    def sohbet(self, model, mesajlar, *a, **k):
        cevap_cagrisi = any(m.get("role") == "user" and str(m.get("content", "")).startswith("KAYNAKLAR:")
                            for m in mesajlar)
        for parca in self._gercek.sohbet(model, mesajlar, *a, **k):
            if cevap_cagrisi and isinstance(parca, str):
                self._siparis.kelime(parca)
            yield parca
        if cevap_cagrisi:
            self._siparis.akis_bitti()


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
            sonuc = gercek_ara(*a, **k)
            if self._ara_kaydi is not None:
                rr = getattr(self.indeks, "son_rerank_puanlari", None)
                self._ara_kaydi.append((sonuc, list(rr) if rr else None))
            return sonuc
        self.indeks.ara = kayitli_ara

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

    def servis(self, soru):
        """Bir soruyu cevaplar; olayları (tur, veri) sözlükleri olarak sırayla üretir (generator).
        Tüketici yarıda bıraksa bile cevap arka planda tamamlanır ve kilit bırakılır."""
        kuyruk = queue.Queue()
        sip = _Siparis(kuyruk)

        def is_():
            with self._kilit:
                sip.t0 = time.time()
                self._aktif, self._ara_kaydi = sip, []
                _SIRADAKI[0] = self
                sip.olay("durum", "araniyor")
                try:
                    sip.model = self.sohbet_modeli()
                    sonuc = sor.cevapla(soru, _GarsonIstemci(self.istemci, sip), self.indeks, self.ayarlar,
                                        sip.model, yazdir=False)
                    sip.olay("bitti", self._ozet(sonuc, sip))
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
        cevap = sonuc["cevap"]
        kullanim = sonuc.get("kullanim") or {}
        cikti = kullanim.get("completion_tokens")
        en_iyi_rr = sonuc.get("en_iyi_rr")
        return {
            "cevap": cevap,
            "ham_cevap": "".join(sip.ham) if sip.ham else None,
            "kapsam_disi": bool(sonuc.get("kapsam_disi")),
            # Modelin kendi reddi: cevabın tamamı ret cümlesinden ibaret
            "bilgi_yok": not sonuc.get("kapsam_disi") and sor.RET_KALIBI.sub("", cevap).strip() == "",
            "ret_kalibi_temizlendi": bool(sonuc.get("ret_kalibi_temizlendi")),
            # finish_reason henüz okunmuyor: çıktı üst sınıra ulaştıysa cevap kısaltılmış demektir
            "kisaltildi": cikti is not None and cikti >= self.en_fazla_token,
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
            "model": sip.model, "talimat_surumu": r.get("talimat_surumu", "v1"),
            "ayar_parmak_izi": self.parmak_izi,
            "ayarlar": {"getirilecek_parca": r.get("getirilecek_parca"),
                        "reranker_aday": self.indeks.reranker_aday, "dinamik_k": r.get("dinamik_k"),
                        "sicaklik": r.get("sicaklik", 0.1), "komsu_parca": r.get("komsu_parca"),
                        "kosullu_yeniden_yazma": r.get("kosullu_yeniden_yazma"),
                        "cekince_esigi": r.get("cekince_esigi")},
        }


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
        elif tur == "bitti":
            ozet = {a: b for a, b in veri.items() if a not in ("cevap", "ham_cevap")}
            print(f"\n\n[bitti] {json.dumps(ozet, ensure_ascii=False)}")
            print("\nTEMİZ CEVAP:\n" + veri["cevap"])
        else:
            print(f"[{tur}] {veri}")


if __name__ == "__main__":
    main()
