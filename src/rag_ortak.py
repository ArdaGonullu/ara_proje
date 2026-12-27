"""
rag_ortak.py — RAG demosunun ortak parçaları (05_indeks.py ve 06_sor.py kullanır).

  ModelIstemcisi : Embedding ve dil modellerine OpenAI uyumlu API üzerinden bağlanır.
                   Şu an Ollama (http://localhost:11434/v1); GPU sunucusunda vLLM.
                   Sunucu değişince sadece config.yaml'daki rag.api_adresi değişir.
  Indeks         : Parçaların vektörlerini diskte saklar ve kosinüs benzerliğiyle arar.
                   İsteğe bağlı güncellik ayarı eski dönem duyurularını aramadan çıkarır
                   veya puanını düşürür (config: rag.guncellik).
                   İsteğe bağlı hibrit arama: embedding benzerliği + kelime eşleşmesi (BM25)
                   (config: rag.arama), eş anlamlı genişletme (rag.es_anlamlilar) ve
                   yeniden sıralama modeli (reranker; rag.reranker).
                   ~500 parça için ayrı bir vektör veritabanına gerek yok; tek bir matris
                   yeterli ve her adımı görünür. (Gerçek sistemde Qdrant/FAISS gibi bir
                   vektör veritabanı kullanılabilir.)
"""
import hashlib
import json
import math
import re
from collections import Counter
from datetime import date, datetime

import numpy as np
import requests

from ortak import VERI

INDEKS_KLASORU = VERI / "indeks"
PARCALAR = VERI / "islenmis" / "chunks.jsonl"


class BaglantiHatasi(RuntimeError):
    pass


class ModelIstemcisi:
    def __init__(self, ayarlar):
        r = ayarlar["rag"]
        self.adres = r["api_adresi"].rstrip("/")
        # Embedding modeli ayrı bir sunucudaysa (llama.cpp'de böyle) onun adresi; yoksa aynı adres
        self.embedding_adresi = (r.get("embedding_api_adresi") or r["api_adresi"]).rstrip("/")
        self.oturum = requests.Session()
        self.oturum.headers.update({"Authorization": f"Bearer {r.get('api_anahtari', 'yok')}"})
        self.ek_parametreler = r.get("ek_parametreler") or {}
        # Sohbet şablonunda "system" rolü olmayan modeller (ör. Gemma 2 tabanlı COSMOS): talimat ilk kullanıcı
        # mesajının başına eklenir
        self.sistem_rolsuz = [m.lower() for m in (r.get("sistem_rolsuz_modeller") or [])]
        # Bazı modellerde düşünme (thinking) modunu kapatmak için son kullanıcı mesajına eklenen ifade
        # (ör. Qwen3 tabanlı Trendyol-LLM-8B-T1: "/no_think")
        self.mesaj_sonu_ekleri = {k.lower(): v for k, v in (r.get("mesaj_sonu_ekleri") or {}).items()}
        # Cevap için en fazla üretilecek token (düşünme dahil); 07_cevap --en-fazla-token ile değiştirilebilir
        self.varsayilan_token = int(r.get("en_fazla_cevap_token") or 600)
        rr = r.get("reranker") or {}
        self.reranker_adresi = (rr.get("api_adresi") or "http://127.0.0.1:8082/v1").rstrip("/")
        self.reranker_modeli = rr.get("model") or "bge-reranker-v2-m3"
        self.reranker_en_fazla_karakter = int(rr.get("en_fazla_karakter") or 4000)

    def _istek(self, yol, govde=None, akis=False, zaman_asimi=300, adres=None):
        taban = adres or self.adres
        try:
            if govde is None:
                yanit = self.oturum.get(taban + yol, timeout=30)
            else:
                yanit = self.oturum.post(taban + yol, json=govde, stream=akis, timeout=zaman_asimi)
        except requests.ConnectionError:
            raise BaglantiHatasi(
                f"Model sunucusuna bağlanılamadı ({taban}). Sunucu çalışıyor mu? "
                "Mac: Uygulamalar'dan Ollama'yı açın. Titan sunucusu: ~/fbe-rag/llama/baslat.sh")
        if yanit.status_code >= 400:
            mesaj = yanit.text[:300]
            if "not found" in mesaj.lower():
                model = (govde or {}).get("model", "?")
                raise BaglantiHatasi(f"Model bulunamadı: {model}. Model adı config'teki adla aynı mı? "
                                     f"(Ollama'da kurmak için: ollama pull {model})")
            raise BaglantiHatasi(f"Sunucu hata döndü ({yanit.status_code}): {mesaj}")
        return yanit

    def modeller(self):
        return [m["id"] for m in self._istek("/models").json().get("data", [])]

    def embedding_modelleri(self):
        return [m["id"] for m in self._istek("/models", adres=self.embedding_adresi).json().get("data", [])]

    def gom(self, metinler, model, parti=16, ilerleme=None):
        """Metinleri vektöre çevirir; birim uzunluğa normalize edilmiş float32 matris döndürür."""
        vektorler = []
        for i in range(0, len(metinler), parti):
            yanit = self._istek("/embeddings", {"model": model, "input": metinler[i:i + parti]},
                                adres=self.embedding_adresi).json()
            veri = sorted(yanit["data"], key=lambda d: d["index"])
            vektorler.extend(d["embedding"] for d in veri)
            if ilerleme:
                ilerleme(min(i + parti, len(metinler)), len(metinler))
        m = np.asarray(vektorler, dtype=np.float32)
        return m / np.clip(np.linalg.norm(m, axis=1, keepdims=True), 1e-12, None)

    def yeniden_sirala(self, sorgu, belgeler):
        """Reranker modeline (llama.cpp --reranking) sorgu-belge çiftlerini puanlatır.
        Belgelerle aynı sırada puan listesi döndürür (yüksek = daha ilgili)."""
        if not belgeler:
            return []
        kisa = [b[:self.reranker_en_fazla_karakter] for b in belgeler]
        yanit = self._istek("/rerank", {"model": self.reranker_modeli, "query": sorgu, "documents": kisa,
                                        "top_n": len(kisa)}, adres=self.reranker_adresi).json()
        puan = [None] * len(kisa)
        for r in yanit.get("results", []):
            puan[r["index"]] = float(r.get("relevance_score", r.get("score")))
        if any(x is None for x in puan):
            raise BaglantiHatasi("Reranker cevabında eksik puan var: " + json.dumps(yanit)[:200])
        return puan

    def sohbet(self, model, mesajlar, sicaklik=0.1, en_fazla_token=None):
        """Akışlı (stream) cevap: üretilen metni parça parça döndürür (generator).
        Son öğe olarak {'kullanim': {...}} sözlüğü döner (token sayıları)."""
        en_fazla_token = en_fazla_token or self.varsayilan_token
        if any(m in str(model).lower() for m in self.sistem_rolsuz) and mesajlar and mesajlar[0]["role"] == "system":
            sistem, kalan = mesajlar[0]["content"], [dict(m) for m in mesajlar[1:]]
            if kalan and kalan[0]["role"] == "user":
                kalan[0]["content"] = f"{sistem}\n\n{kalan[0]['content']}"
            mesajlar = kalan
        ek = next((v for k, v in self.mesaj_sonu_ekleri.items() if k in str(model).lower()), None)
        if ek and mesajlar and mesajlar[-1]["role"] == "user":
            mesajlar = [dict(m) for m in mesajlar]
            mesajlar[-1]["content"] = f"{mesajlar[-1]['content']} {ek}"
        govde = {"model": model, "messages": mesajlar, "temperature": sicaklik,
                 "max_tokens": en_fazla_token, "stream": True,
                 "stream_options": {"include_usage": True}, **self.ek_parametreler}
        yanit = self._istek("/chat/completions", govde, akis=True)
        # Akış (text/event-stream) yanıtlarında kodlama belirtilmezse requests Latin-1 varsayar ve
        # Türkçe karakterler bozulur ("ÅŸ"); sunucular UTF-8 gönderdiği için açıkça belirtiyoruz.
        yanit.encoding = "utf-8"
        kullanim = None
        for satir in yanit.iter_lines(decode_unicode=True):
            if not satir or not satir.startswith("data:"):
                continue
            veri = satir[5:].strip()
            if veri == "[DONE]":
                break
            parca = json.loads(veri)
            if parca.get("usage"):
                kullanim = parca["usage"]
            for secim in parca.get("choices", []):
                icerik = (secim.get("delta") or {}).get("content")
                if icerik:
                    yield icerik
        yield {"kullanim": kullanim}


# ---------------------------------------------------------------------------
# Güncellik: aynı duyurunun eski dönem sürümleri ("2025-2026 Bahar ... Ders Kayıtları",
# "2024-2025 Bahar ... Ders Kayıtları") güncel sürümün önüne geçmesin.
YIL_ARALIGI = re.compile(r"(20\d\d)\s*-\s*(20\d\d)")


def seri_anahtari(baslik):
    """Başlıktan dönem bilgilerini atar: aynı duyurunun farklı dönem sürümleri aynı anahtarı alır."""
    t = str(baslik).replace("İ", "i").replace("I", "ı").lower()
    t = re.sub(r"\((güncelleme|son başvuru)[^)]*\)?", " ", t)
    t = YIL_ARALIGI.sub(" ", t)
    t = re.sub(r"\b20\d\d\b", " ", t)
    t = re.sub(r"eğitim[- ]öğretim yılı|güz|bahar|dönemi|dönem|yarıyılı|yarıyıl|lisansüstü", " ", t)
    t = re.sub(r"başvurusu|başvuruları", "başvuru", t)
    t = re.sub(r"\bhk\b\.?|\bhakkında\b", " ", t)
    t = re.sub(r"[^0-9a-zçğıöşü]+", " ", t)
    return " ".join(t.split())


def guncellik_bilgisi(parcalar):
    """Yayın tarihi olan belgeler (duyurular ve ekleri) için {doc_id: {'eski', 'neden', 'yas_yil'}}.

    Bir belge 'eski' sayılır, eğer:
      (a) aynı seride (başlığı dönem bilgisi dışında aynı) daha yeni tarihli bir belge varsa, veya
      (b) başlığında belirli bir dönem (Güz/Bahar) ve güncelden eski bir akademik yıl varsa
          (ör. "2025-2026 Güz ... Kayıt ve Başvuru Takvimi"; güncel yıl 2026-2027), veya
      (c) başlığındaki akademik yıl, güncel akademik yıldan 2 veya daha fazla eskiyse.
    Yaş, havuzdaki en yeni yayın tarihine göre hesaplanır (çalıştırma gününe göre değil; tekrarlanabilir)."""
    belgeler = {}
    for p in parcalar:
        if p.get("yayin_tarihi") and p["doc_id"] not in belgeler:
            belgeler[p["doc_id"]] = p
    if not belgeler:
        return {}
    tarih = {d: date.fromisoformat(p["yayin_tarihi"][:10]) for d, p in belgeler.items()}
    referans = max(tarih.values())
    yillar = [int(m.group(1)) for p in belgeler.values() for m in [YIL_ARALIGI.search(p["baslik"])] if m]
    guncel_yil = max(yillar) if yillar else referans.year
    seriler = {}
    for d, p in belgeler.items():
        seriler.setdefault(seri_anahtari(p["baslik"]), []).append(d)
    bilgi = {}
    for anahtar, uyeler in seriler.items():
        en_yeni = max(uyeler, key=lambda d: tarih[d])
        for d in uyeler:
            m = YIL_ARALIGI.search(belgeler[d]["baslik"])
            neden = None
            if d != en_yeni:
                neden = f"daha yeni sürümü var: {belgeler[en_yeni]['baslik'][:60]}"
            elif m and int(m.group(1)) < guncel_yil and re.search(r"güz|bahar", belgeler[d]["baslik"].lower()):
                neden = f"geçmiş dönem: {m.group(0)} (güncel: {guncel_yil}-{guncel_yil + 1})"
            elif m and int(m.group(1)) <= guncel_yil - 2:
                neden = f"akademik yıl {m.group(0)} (güncel: {guncel_yil}-{guncel_yil + 1})"
            bilgi[d] = {"eski": bool(neden), "neden": neden,
                        "yas_yil": (referans - tarih[d]).days / 365.25}
    return bilgi


# ---------------------------------------------------------------------------
# Kelime tabanlı arama (BM25). Embedding "F0", "ALES", ders adı gibi birebir geçen kısa terimleri
# iyi yakalayamıyor; BM25 tam bu terimlerde güçlü. Türkçe eklemeli bir dil olduğu için kelimeler
# ilk 5 harfine indirilir ("başvurusu", "başvuruları" → "başvu"): Türkçe bilgi erişiminde basit ve
# etkili bilinen bir kök bulma yaklaşımı (Can vd., 2008, "Information retrieval on Turkish texts").
DURAK = set("ve ile bir bu şu o da de mi mı mu mü ne için gibi daha en çok ama veya ya ki ise olan olarak "
            "her hangi nasıl neden kadar sonra önce var yok mı mıdır midir değil ben sen biz siz "
            "miyim mıyım muyum müyüm misin mısın musun müsün miyiz mıyız nedir demek acaba".split())


def tokenler(metin, kok=5):
    t = str(metin).replace("İ", "i").replace("I", "ı").lower()
    out = []
    for w in re.findall(r"[0-9a-zçğıöşüâîû]+", t):
        if w in DURAK:
            continue
        out.append(w[:kok] if kok and len(w) > kok else w)
    return out


def sorgu_genislet(metin, sozluk):
    """Sorguda geçen günlük ifadelerin mevzuattaki karşılıklarını sorguya ekler (yalnızca BM25 için).
    sozluk: {"vize": "ara sınav yarıyıl içi", ...}; anahtar kelime başı olarak aranır ("vizeye" de eşleşir)."""
    if not sozluk:
        return metin
    kucuk = str(metin).replace("İ", "i").replace("I", "ı").lower()
    ekler = [deger for anahtar, deger in sozluk.items()
             if re.search(r"(?<![0-9a-zçğıöşü])" + re.escape(anahtar.lower()), kucuk)]
    return metin + (" " + " ".join(ekler) if ekler else "")


class BM25:
    def __init__(self, belgeler, k1=1.5, b=0.75):
        self.k1, self.b = k1, b
        self.tf = [Counter(tokenler(d)) for d in belgeler]
        self.uz = np.array([sum(c.values()) for c in self.tf], dtype=np.float32)
        self.ort = float(self.uz.mean()) if len(self.uz) else 1.0
        df = Counter(w for c in self.tf for w in c)
        n = len(belgeler)
        self.idf = {w: math.log(1 + (n - f + 0.5) / (f + 0.5)) for w, f in df.items()}
        self.ters = {}
        for i, c in enumerate(self.tf):
            for w in c:
                self.ters.setdefault(w, []).append(i)

    def skorla(self, sorgu):
        s = np.zeros(len(self.tf), dtype=np.float32)
        for w in set(tokenler(sorgu)):
            if w not in self.idf:
                continue
            for i in self.ters[w]:
                f = self.tf[i][w]
                s[i] += self.idf[w] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * self.uz[i] / self.ort))
        return s


def dosya_ozeti(yol):
    return hashlib.sha256(yol.read_bytes()).hexdigest()[:16]


PROGRAM_SAYFASI = re.compile(r"(Tezli Yüksek Lisans|Tezsiz Yüksek Lisans|Doktora) Programı|Tezsiz Yüksek Lisans \(II\. Öğretim\)$")


class Indeks:
    def __init__(self, vektorler, parcalar, bilgi):
        self.vektorler, self.parcalar, self.bilgi = vektorler, parcalar, bilgi
        self.guncellik = "yok"          # config: rag.guncellik ("yok" | "cikar" | "ceza:0.05" | "yas:0.05")
        self.arama = "yogun"            # config: rag.arama ("yogun" | "bm25" | "rrf" | "agirlik:0.3")
        self._bm25 = None
        self.es_anlamlilar = {}         # config: rag.es_anlamlilar (BM25 sorgusunu genişletir)
        self.genisletme = False         # config: rag.genisletme
        self.reranker = None            # yeniden sıralayıcı: f(sorgu, [metin, ...]) -> [puan, ...]
        self.reranker_aday = 0          # config: rag.reranker.aday_sayisi (0 = kapalı)
        g = guncellik_bilgisi(parcalar)
        self.guncellik_bilgisi = g
        self._eski = np.array([g.get(p["doc_id"], {}).get("eski", False) for p in parcalar])
        self._eski_idler = {p["chunk_id"] for p in parcalar if g.get(p["doc_id"], {}).get("eski", False)}
        # D34-C: reranker eski dönem duyurularını yeniden öne çıkarabiliyor (güncellik cezası yalnızca ilk aramada);
        # > 0 ise eski parçaların reranker puanından bu kadar düşülür. config: rag.reranker.eski_ceza
        self.rr_eski_ceza = 0.0
        # 24.12: 140 program sayfası birbirine çok benzer; ilk adaylar arasında en fazla bu kadarı yer alır (0 = sınırsız).
        # config: rag.en_fazla_program_parcasi
        self.program_siniri = 0
        self.ucret_siniri = 0           # aynı sınır SKS ücret duyuruları için (5 benzer belge). config: rag.en_fazla_ucret_parcasi
        self._ucret = ["//sks.yildiz.edu.tr" in p["url"] for p in parcalar]
        self._program = [bool(PROGRAM_SAYFASI.search(p["baslik"])) and "/node/" in p["url"] for p in parcalar]
        self._yas = np.array([g.get(p["doc_id"], {}).get("yas_yil", 0.0) for p in parcalar], dtype=np.float32)

    @classmethod
    def olustur(cls, istemci, model, ilerleme=None):
        parcalar = [json.loads(s) for s in PARCALAR.read_text(encoding="utf-8").splitlines() if s.strip()]
        vektorler = istemci.gom([p["gomme_metni"] for p in parcalar], model, ilerleme=ilerleme)
        bilgi = {"embedding_modeli": model, "boyut": int(vektorler.shape[1]), "parca_sayisi": len(parcalar),
                 "olusturma": datetime.now().isoformat(timespec="seconds"), "parcalar_ozeti": dosya_ozeti(PARCALAR)}
        INDEKS_KLASORU.mkdir(parents=True, exist_ok=True)
        np.save(INDEKS_KLASORU / "vektorler.npy", vektorler)
        (INDEKS_KLASORU / "parcalar.jsonl").write_text(
            "\n".join(json.dumps(p, ensure_ascii=False) for p in parcalar) + "\n", encoding="utf-8")
        (INDEKS_KLASORU / "indeks_bilgisi.json").write_text(json.dumps(bilgi, ensure_ascii=False, indent=2),
                                                             encoding="utf-8")
        return cls(vektorler, parcalar, bilgi)

    @classmethod
    def yukle(cls):
        if not (INDEKS_KLASORU / "vektorler.npy").exists():
            return None
        vektorler = np.load(INDEKS_KLASORU / "vektorler.npy")
        parcalar = [json.loads(s) for s in (INDEKS_KLASORU / "parcalar.jsonl").read_text(encoding="utf-8").splitlines() if s.strip()]
        bilgi = json.loads((INDEKS_KLASORU / "indeks_bilgisi.json").read_text(encoding="utf-8"))
        return cls(vektorler, parcalar, bilgi)

    def guncel_mi(self):
        """chunks.jsonl indeks oluşturulduktan sonra değiştiyse False."""
        return PARCALAR.exists() and self.bilgi.get("parcalar_ozeti") == dosya_ozeti(PARCALAR)

    def benzerlikler(self, sorgu_vektoru, guncellik=None):
        """Tüm parçaların (güncellik ayarı uygulanmış) kosinüs benzerlikleri."""
        skorlar = self.vektorler @ sorgu_vektoru
        yontem, _, deger = (guncellik or self.guncellik or "yok").partition(":")
        if yontem == "cikar":
            skorlar = np.where(self._eski, -np.inf, skorlar)
        elif yontem == "ceza":
            skorlar = skorlar - self._eski * float(deger or 0.05)
        elif yontem == "yas":
            skorlar = skorlar - self._yas * float(deger or 0.05)
        elif yontem != "yok":
            raise ValueError(f"Bilinmeyen güncellik ayarı: {guncellik or self.guncellik}")
        return skorlar

    def en_iyi_benzerlik(self, sorgu_vektoru, guncellik=None):
        """Kapsam dışı eşiği için: en benzer parçanın kosinüs benzerliği (arama yönteminden bağımsız)."""
        return float(np.max(self.benzerlikler(sorgu_vektoru, guncellik)))

    def ara(self, sorgu_vektoru, k=5, guncellik=None, arama=None, sorgu_metni=None, genisletme=None,
            reranker_aday=None, puan_ver=None, ek_vektor=None, ek_metin=None, rr_metni=None):
        """Arama + isteğe bağlı yeniden sıralama.
        reranker_aday: ilk N aday yeniden sıralanır (0/None = kapalı; verilmezse self.reranker_aday).
        puan_ver: yeniden sıralayıcı fonksiyon (verilmezse self.reranker). Dönüş: [(benzerlik, parça), ...]
        (benzerlik her zaman kosinüs; yeniden sıralama puanı parçanın 'rerank_puani' alanına yazılmaz,
        bkz. son_rerank_puanlari).
        ek_vektor / ek_metin: sorgunun yeniden yazılmış hâli (varsa); embedding tarafında iki sorgudan yüksek olan
        benzerlik alınır, kelime aramasında iki metin birlikte aranır. rr_metni: reranker'a verilecek sorgu
        (verilmezse sorgu_metni)."""
        n = self.reranker_aday if reranker_aday is None else reranker_aday
        fonk = puan_ver or self.reranker
        if not n or fonk is None:
            self.son_rerank_puanlari = None
            return self._ara(sorgu_vektoru, k, guncellik, arama, sorgu_metni, genisletme, ek_vektor, ek_metin)
        adaylar = self._ara(sorgu_vektoru, max(n, k), guncellik, arama, sorgu_metni, genisletme, ek_vektor,
                            ek_metin)[:n]
        try:
            gen = self.genisletme if genisletme is None else genisletme
            if not rr_metni and gen == "rr" and sorgu_metni:
                # D35: eş anlamlı genişletmeyi reranker sorgusuna da uygula ("vize" → "+ ara sınav ...")
                rr_metni = sorgu_genislet(sorgu_metni, self.es_anlamlilar)
            puanlar = fonk(rr_metni or sorgu_metni, [p["gomme_metni"] for _, p in adaylar])
        except BaglantiHatasi as e:
            if getattr(self, "reranker_zorunlu", True):
                raise
            print(f"UYARI: reranker kullanılamıyor, yeniden sıralama olmadan devam ediliyor ({e})")
            self.reranker_aday = 0
            self.son_rerank_puanlari = None
            return adaylar[:k]
        if self.rr_eski_ceza:
            puanlar = [x - self.rr_eski_ceza if adaylar[i][1]["chunk_id"] in self._eski_idler else x
                       for i, x in enumerate(puanlar)]
        sira = sorted(range(len(adaylar)), key=lambda i: -puanlar[i])
        self.son_rerank_puanlari = [puanlar[i] for i in sira]
        return [adaylar[i] for i in sira][:k]

    def _ara(self, sorgu_vektoru, k=5, guncellik=None, arama=None, sorgu_metni=None, genisletme=None,
             ek_vektor=None, ek_metin=None):
        """(Yeniden sıralama öncesi) en ilgili k parçayı [(benzerlik, parça), ...] olarak döndürür. 'benzerlik' her zaman kosinüs
        benzerliğidir (güncellik ayarı uygulanmış); sıralama ise arama yöntemine göre yapılır.

        guncellik (verilmezse self.guncellik):
          "yok"        : değişiklik yok
          "cikar"      : eski dönem duyuruları aramaya hiç girmez
          "ceza:0.05"  : eski dönem duyurularının benzerliğinden 0,05 düşülür
          "yas:0.05"   : tarihli her belgenin benzerliğinden yaşı (yıl) × 0,05 düşülür
        arama (verilmezse self.arama):
          "yogun"        : yalnızca embedding benzerliği
          "bm25"         : yalnızca kelime eşleşmesi (karşılaştırma için)
          "rrf"          : iki sıralamanın birleşimi, Reciprocal Rank Fusion (Cormack vd., 2009), k=60
          "agirlik:0.3"  : ağırlıklı birleşim; 0..1'e ölçeklenmiş puanlar, BM25 ağırlığı 0,3
        Hibrit aramada güncellik ayarı "yok" değilse eski dönem parçaları BM25 tarafında dışarıda bırakılır."""
        cos = self.benzerlikler(sorgu_vektoru, guncellik)
        if ek_vektor is not None:
            cos = np.maximum(cos, self.benzerlikler(ek_vektor, guncellik))
        if ek_metin and sorgu_metni is not None:
            sorgu_metni = f"{sorgu_metni} {ek_metin}"
        yontem, _, deger = (arama or self.arama or "yogun").partition(":")
        if yontem == "yogun":
            sirala = cos
        else:
            if sorgu_metni is None:
                raise ValueError("Hibrit/BM25 arama için sorgu_metni gerekli")
            if self._bm25 is None:
                self._bm25 = BM25([p["gomme_metni"] for p in self.parcalar])
            gen = self.genisletme if genisletme is None else genisletme
            bm = self._bm25.skorla(sorgu_genislet(sorgu_metni, self.es_anlamlilar) if gen else sorgu_metni)
            if (guncellik or self.guncellik or "yok") != "yok":
                bm = np.where(self._eski, 0.0, bm)
            if yontem == "bm25":
                sirala = bm + 1e-6 * cos          # eşitlikte embedding belirlesin
            elif yontem == "rrf":
                sira_d = np.empty(len(cos)); sira_d[np.argsort(-cos)] = np.arange(1, len(cos) + 1)
                sira_b = np.empty(len(bm)); sira_b[np.argsort(-bm, kind="stable")] = np.arange(1, len(bm) + 1)
                sirala = 1 / (60 + sira_d) + np.where(bm > 0, 1 / (60 + sira_b), 0.0)
            elif yontem == "agirlik":
                a = float(deger or 0.3)
                gecerli = np.isfinite(cos)
                lo, hi = cos[gecerli].min(), cos[gecerli].max()
                d = np.where(gecerli, (cos - lo) / max(hi - lo, 1e-9), 0.0)
                b = bm / bm.max() if bm.max() > 0 else bm
                sirala = (1 - a) * d + a * b
            else:
                raise ValueError(f"Bilinmeyen arama yöntemi: {arama or self.arama}")
        sira = np.argsort(-sirala)
        if self.program_siniri or self.ucret_siniri:
            secilen, n, m = [], 0, 0
            for i in sira[:k + int(sum(self._program)) + int(sum(self._ucret))]:
                if self._program[i] and self.program_siniri:
                    if n >= self.program_siniri:
                        continue
                    n += 1
                if self._ucret[i] and self.ucret_siniri:
                    if m >= self.ucret_siniri:
                        continue
                    m += 1
                secilen.append(i)
                if len(secilen) == k:
                    break
            sira = secilen
        sira = sira[:k]
        return [(float(cos[i]), self.parcalar[i]) for i in sira]


# ---------------------------------------------------------------------------
# Sorguyu yeniden yazma: öğrencinin günlük diliyle sorduğu soruyu (ör. "vizeye giremedim") arama için
# mevzuat diline çevirir. Arama hem orijinal hem yeniden yazılmış soruyla yapılır (D23).
YENIDEN_YAZMA_SURUMU = "v1"
YENIDEN_YAZMA_ISTEMI = (
    "Sen bir arama yardımcısısın. Sana Yıldız Teknik Üniversitesi Fen Bilimleri Enstitüsü'nde lisansüstü eğitimle "
    "ilgili bir öğrenci sorusu verilecek. Bu soruyu, yönetmeliklerde ve enstitünün resmi duyurularında geçen "
    "terimlerle yeniden yaz.\n"
    "Kurallar:\n"
    "- Soruyu CEVAPLAMA; sadece yeniden yazılmış soruyu yaz.\n"
    "- Tek bir cümle yaz.\n"
    "- Öğrencilerin günlük konuşmada kullandığı veya kısalttığı ifadeleri yönetmelikteki resmi karşılıklarıyla değiştir.\n"
    "- Sorudaki program türü (tezli/tezsiz yüksek lisans, doktora), dönem, sayı ve ders adı gibi ayrıntıları koru.\n"
    "- Bilmediğin bir şeyi ekleme.")


def sorgu_yeniden_yaz(istemci, model, soru):
    """Soruyu mevzuat diline çevirir (tek cümle). Dönüş: (metin, süre_sn)."""
    import time as _t
    t0 = _t.time()
    parcalar = []
    for p in istemci.sohbet(model, [{"role": "system", "content": YENIDEN_YAZMA_ISTEMI},
                                    {"role": "user", "content": str(soru)}], sicaklik=0.0, en_fazla_token=96):
        if isinstance(p, str):
            parcalar.append(p)
    metin = " ".join("".join(parcalar).split()).strip().strip('"“”\'')
    return metin, _t.time() - t0


def indeks_ayarla(indeks, ayarlar, istemci=None, reranker_zorunlu=False):
    """config.yaml'daki arama ayarlarını indekse uygular (06_sor ve 05_indeks ortak kullanır).
    reranker_zorunlu=False: reranker sunucusu yoksa (ör. Mac) uyarı verip onsuz devam edilir (06_sor);
    ölçümde (05_indeks) True: yanlışlıkla reranker'sız sonuç raporlanmasın."""
    indeks.reranker_zorunlu = reranker_zorunlu
    r = ayarlar["rag"]
    indeks.guncellik = r.get("guncellik", "yok")
    indeks.arama = r.get("arama", "yogun")
    indeks.es_anlamlilar = r.get("es_anlamlilar") or {}
    indeks.genisletme = "rr" if r.get("genisletme") == "rr" else bool(r.get("genisletme"))  # "rr": BM25 + reranker
    rr = r.get("reranker") or {}
    indeks.reranker_aday = int(rr.get("aday_sayisi") or 0) if rr.get("kullan") else 0
    indeks.rr_eski_ceza = float(rr.get("eski_ceza") or 0)
    indeks.program_siniri = int(r.get("en_fazla_program_parcasi") or 0)
    indeks.ucret_siniri = int(r.get("en_fazla_ucret_parcasi") or 0)
    if istemci is not None:
        indeks.reranker = istemci.yeniden_sirala
    return indeks


DUSUNME = re.compile(r"<think>.*?</think>", re.DOTALL)


def dusunmeyi_temizle(metin):
    """Düşünen modellerin (Qwen3 tabanlı) cevaba sızan <think>...</think> bölümünü atar.
    Dönüş: (temiz metin, düşünme bulundu mu)."""
    temiz = DUSUNME.sub("", metin)
    if "<think>" in temiz:                     # kapanmamış düşünme (cevap kesilmiş)
        temiz = temiz.split("<think>")[0]
    return temiz.strip(), temiz != metin.strip() or "<think>" in metin
