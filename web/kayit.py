"""
web/kayit.py — soru, geri bildirim ve uzman değerlendirmesi kayıtları (SQLite) + kişisel veri maskeleme.

Dosya: <KAPI_VERI_DIZINI>/kayitlar.sqlite3 (varsayılan ~/.fbe_kapi; proje klasörünün DIŞINDA, yalnızca sahibi okur).

Kayıt kuralı:
  • uzman/yonetici → her şey yazılır (soru, cevap, değerlendirme, yorum).
  • ogrenci        → sayısal alanlar her zaman; soru, cevap ve yorum METNİ yalnızca öğrenci kaydı açıksa. Açmak/kapatmak:
                     bash web/ogrenci_kaydi.sh ac|kapat (🖥️ MAC) → <veri dizini>/OGRENCI_KAYDI_ACIK dosyası; kapıyı yeniden
                     başlatmak gerekmez. Demo adresinde KAPI_OGRENCI_METNI=1 ile açıktır.
  • Bütün metinler önce maskelenir (maskele()): e-posta, telefon, T.C. kimlik no, uzun sayı.

Kayıtlar hiçbir yerde kendiliğinden SİLİNMEZ. Veritabanına yazılamayan kayıt yazilamayan_kayitlar.jsonl dosyasına düşer ve
sonraki yazmada ya da kapı açılışında veritabanına alınır. Günlük yedek: web/gunluk_bakim.py (bekçi çalıştırır).
"""
import json
import logging
import os
import re
import sqlite3
import threading
import uuid
from datetime import datetime

import erisim

DOSYA = erisim.VERI / "kayitlar.sqlite3"
YEDEK_DOSYA = erisim.VERI / "yazilamayan_kayitlar.jsonl"
OGRENCI_ANAHTARI = erisim.VERI / "OGRENCI_KAYDI_ACIK"
LOG = logging.getLogger("kapi")


def metin_yazilir(rol):
    """Bu rolün soru/cevap/yorum metinleri kaydediliyor mu? (her kayıtta bakılır; yeniden başlatma gerekmez)"""
    return rol in ("uzman", "yonetici") or os.environ.get("KAPI_OGRENCI_METNI") == "1" or OGRENCI_ANAHTARI.exists()


SEMA = """
CREATE TABLE IF NOT EXISTS sorular (
  id TEXT PRIMARY KEY, zaman TEXT NOT NULL, kod_id TEXT, rol TEXT, kaynak_turu TEXT,  -- serbest | test
  test_id TEXT, soru TEXT, cevap TEXT, ham_cevap TEXT,
  kapsam_disi INTEGER, bilgi_yok INTEGER, kisaltildi INTEGER, ret_kalibi_temizlendi INTEGER,
  hata TEXT, kuyruk_bekleme REAL, toplam_sure REAL, sure REAL, ilk_token REAL, ilk_metin REAL,
  girdi_token INTEGER, cikti_token INTEGER, en_iyi_rr REAL, esik REAL,
  model TEXT, talimat_surumu TEXT, ayar_parmak_izi TEXT, ayarlar TEXT, kaynaklar TEXT, atiflar TEXT,
  sahne TEXT,  -- sahne arkası özeti (adaylar, puanlar, kararlar, süreler); METİN İÇERMEZ (sahne_ozeti())
  suzgec TEXT,     -- talimat süzgeci devreye girdiyse: soru | cikti
  ayrildi INTEGER  -- kullanıcı cevap bitmeden sayfadan ayrıldı (cevap yine de tamamlanıp kaydedilir)
);
CREATE TABLE IF NOT EXISTS geri_bildirim (
  id INTEGER PRIMARY KEY AUTOINCREMENT, soru_id TEXT NOT NULL REFERENCES sorular(id), zaman TEXT NOT NULL,
  kod_id TEXT, puan INTEGER NOT NULL CHECK (puan IN (-1, 1)), yorum TEXT, UNIQUE (soru_id, kod_id)
);
CREATE TABLE IF NOT EXISTS degerlendirme (
  id INTEGER PRIMARY KEY AUTOINCREMENT, soru_id TEXT NOT NULL REFERENCES sorular(id), zaman TEXT NOT NULL,
  kod_id TEXT, kod TEXT NOT NULL CHECK (kod IN ('D','K','Y','U','R')), kucuk_eksik INTEGER,
  kaynak_dogru TEXT, dogru_parca_id TEXT, dogru_kaynak_yok INTEGER, dogrusu TEXT, notlar TEXT,
  UNIQUE (soru_id, kod_id)
);
CREATE INDEX IF NOT EXISTS sorular_zaman ON sorular(zaman);
"""

# ---------------------------------------------------------------------------
# Maskeleme: tarihler (29.06.2026, 2026-06-29) ve yıllar dokunulmadan kalır.
_EPOSTA = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_TELEFON = re.compile(r"(?<!\d)(?:\+?90[\s.-]?)?\(?0?5\d{2}\)?[\s.-]?\d{3}[\s.-]?\d{2}[\s.-]?\d{2}(?!\d)")
_TC = re.compile(r"(?<!\d)[1-9]\d{10}(?!\d)")
_UZUN_SAYI = re.compile(r"(?<!\d)(?<!\d[.,/-])\d{8,}(?!\d|[.,/-]\d)")   # 21011045 evet; 1.234.567,89 / tarih hayır


def maskele(metin):
    if metin is None:
        return None
    s = _EPOSTA.sub("[E-POSTA]", str(metin))
    s = _TELEFON.sub("[TELEFON]", s)
    s = _TC.sub("[KİMLİK NO]", s)
    return _UZUN_SAYI.sub("[NUMARA]", s)


def sahne_ozeti(v, metin_yaz=True):
    """Garsonun 'tamam' sahnesinden kayda girecek kısım: parça kimlikleri, sıralar, puanlar, kararlar, süreler.
    Soru metni, yeniden yazılmış sorgu ve parça metinleri ALINMAZ. Öğrencide sözlükte eşleşen ifadeler de
    (sorunun kelimeleri oldukları için) yazılmaz, yalnızca sayısı yazılır."""
    if not v or v.get("hata"):
        return {"hata": v.get("hata")} if v else None
    alanlar = ("chunk_id", "arama_sirasi", "rr_sirasi", "rr", "rr_ham", "benzerlik", "eski", "durum", "n")
    eslesen = [e.get("ifade") for e in (v.get("genisletme") or {}).get("eklenen", [])]
    return {
        "sozluk": eslesen if metin_yaz else len(eslesen),
        "arama_ayari": v.get("arama_ayari"),
        "aramalar": [{"tur": a.get("tur"), "secildi": a.get("secildi"),
                      "adaylar": [{k: x.get(k) for k in alanlar} for x in a.get("adaylar", [])]}
                     for a in v.get("aramalar", [])],
        "komsu": [k.get("chunk_id") for k in v.get("komsu", [])],
        "esik": v.get("esik"), "dinamik": v.get("dinamik"), "zaman": v.get("zaman"),
    }


# ---------------------------------------------------------------------------
class Kayitci:
    def __init__(self, dosya=DOSYA):
        self.dosya = dosya
        self._kilit = threading.Lock()
        yeni = not dosya.exists()
        with self._baglan() as b:
            b.executescript(SEMA)
            # Eski veritabanına sonradan eklenen sütunlar (veri kaybı olmadan)
            var = {r[1] for r in b.execute("PRAGMA table_info(sorular)")}
            for ad, tur in (("sahne", "TEXT"), ("suzgec", "TEXT"), ("ayrildi", "INTEGER")):
                if ad not in var:
                    b.execute(f"ALTER TABLE sorular ADD COLUMN {ad} {tur}")
        if yeni:
            dosya.chmod(0o600)
        self.yedekten_al()

    # -- yazma güvencesi --
    def _yaz(self, sql, veri):
        """Yazar; olmazsa bir kez daha dener, yine olmazsa kaydı yedek dosyaya ekler. Döndürür: "tamam" | "yedek"."""
        hata = None
        for _ in range(2):
            try:
                with self._kilit, self._baglan() as b:
                    b.execute(sql, veri)
                self.yedekten_al()
                return "tamam"
            except sqlite3.IntegrityError:
                raise                                   # veri hatası: yeniden denemek işe yaramaz
            except sqlite3.Error as e:
                hata = e
        with self._kilit:
            fd = os.open(YEDEK_DOSYA, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
            with os.fdopen(fd, "a", encoding="utf-8") as f:
                f.write(json.dumps({"sql": sql, "veri": veri}, ensure_ascii=False) + "\n")
                f.flush()
                os.fsync(f.fileno())
        LOG.error(f"KAYIT UYARISI: veritabanına yazılamadı ({type(hata).__name__}: {hata}); kayıt {YEDEK_DOSYA.name} dosyasına alındı")
        return "yedek"

    def yedekten_al(self):
        """Yedek dosyada bekleyen kayıt varsa veritabanına alır (tekrar alınırsa çift kayıt oluşmaz)."""
        if not YEDEK_DOSYA.exists():
            return 0
        try:
            with self._kilit:
                satirlar = [json.loads(x) for x in YEDEK_DOSYA.read_text(encoding="utf-8").splitlines() if x.strip()]
                sorunlu = []
                with self._baglan() as b:
                    for s in satirlar:
                        try:
                            b.execute(s["sql"].replace("INSERT INTO sorular", "INSERT OR IGNORE INTO sorular", 1), s["veri"])
                        except sqlite3.IntegrityError:      # tek bozuk satır ötekileri engellemesin
                            sorunlu.append(s)
                if sorunlu:
                    LOG.error(f"KAYIT UYARISI: {len(sorunlu)} kayıt veritabanına alınamadı; alinan_kayitlar-*.jsonl içinde duruyor")
                YEDEK_DOSYA.rename(YEDEK_DOSYA.with_name(f"alinan_kayitlar-{datetime.now():%Y%m%d-%H%M%S}.jsonl"))
            LOG.info(f"yedek dosyadaki {len(satirlar)} kayıt veritabanına alındı")
            return len(satirlar)
        except (sqlite3.Error, OSError, ValueError) as e:
            LOG.error(f"KAYIT UYARISI: yedek dosya veritabanına alınamadı ({type(e).__name__}: {e})")
            return 0

    def _baglan(self):
        b = sqlite3.connect(self.dosya, timeout=4)
        b.execute("PRAGMA journal_mode=WAL")
        b.execute("PRAGMA foreign_keys=ON")
        return b

    @staticmethod
    def yeni_id():
        return uuid.uuid4().hex[:16]

    def soru_yaz(self, kid, oturum, soru, kaynaklar, bitti, hata=None, kuyruk_bekleme=None, toplam_sure=None,
                 kaynak_turu="serbest", test_id=None, sahne=None, ayrildi=False):
        """Motorun HAM olaylarından bir soru kaydı yazar. kaynaklar/bitti motordan geldiği gibi (süzülmemiş)."""
        metin_yaz = metin_yazilir(oturum["rol"])
        b = bitti or {}
        atiflar = set(b.get("atiflar") or [])
        kaynak_ozet = [{"n": k.get("n"), "chunk_id": k.get("chunk_id"), "doc_id": k.get("doc_id"),
                        "rerank_puani": k.get("rerank_puani"), "uygunluk": k.get("uygunluk"),
                        "benzerlik": k.get("benzerlik"), "komsu": k.get("komsu"), "atif": k.get("n") in atiflar}
                       for k in (kaynaklar or [])]
        satir = {
            "id": kid, "zaman": datetime.now().isoformat(timespec="seconds"), "kod_id": oturum["kid"],
            "rol": oturum["rol"], "kaynak_turu": kaynak_turu, "test_id": test_id,
            "soru": maskele(soru) if metin_yaz else None,
            "cevap": maskele(b.get("cevap")) if metin_yaz else None,
            "ham_cevap": maskele(b.get("ham_cevap")) if metin_yaz else None,
            "kapsam_disi": _int(b.get("kapsam_disi")), "bilgi_yok": _int(b.get("bilgi_yok")),
            "kisaltildi": _int(b.get("kisaltildi")), "ret_kalibi_temizlendi": _int(b.get("ret_kalibi_temizlendi")),
            "hata": hata, "kuyruk_bekleme": kuyruk_bekleme, "toplam_sure": toplam_sure,
            "sure": b.get("sure"), "ilk_token": b.get("ilk_token"), "ilk_metin": b.get("ilk_metin"),
            "girdi_token": b.get("girdi_token"), "cikti_token": b.get("cikti_token"),
            "en_iyi_rr": b.get("en_iyi_rr"), "esik": b.get("esik"), "model": b.get("model"),
            "talimat_surumu": b.get("talimat_surumu"), "ayar_parmak_izi": b.get("ayar_parmak_izi"),
            "ayarlar": json.dumps(b.get("ayarlar"), ensure_ascii=False) if b.get("ayarlar") else None,
            "kaynaklar": json.dumps(kaynak_ozet, ensure_ascii=False),
            "atiflar": json.dumps(sorted(atiflar)),
            "sahne": json.dumps(sahne_ozeti(sahne, metin_yaz), ensure_ascii=False) if sahne else None,
            "suzgec": b.get("suzgec"), "ayrildi": _int(ayrildi),
        }
        alanlar = ", ".join(satir)
        yerler = ", ".join(":" + a for a in satir)
        return self._yaz(f"INSERT INTO sorular ({alanlar}) VALUES ({yerler})", satir)

    def soru_sahibi_mi(self, soru_id, kod_id):
        with self._baglan() as b:
            r = b.execute("SELECT 1 FROM sorular WHERE id=? AND kod_id=?", (soru_id, kod_id)).fetchone()
        return r is not None

    def geri_bildirim_yaz(self, soru_id, oturum, puan, yorum=None):
        """Aynı kişi aynı cevaba tekrar oy verirse son oyu geçerli olur."""
        yorum = maskele(yorum.strip())[:1000] if (yorum and metin_yazilir(oturum["rol"])) else None
        return self._yaz("""INSERT INTO geri_bildirim (soru_id, zaman, kod_id, puan, yorum) VALUES (?,?,?,?,?)
                            ON CONFLICT(soru_id, kod_id) DO UPDATE SET zaman=excluded.zaman, puan=excluded.puan,
                            yorum=COALESCE(excluded.yorum, geri_bildirim.yorum)""",
                         (soru_id, datetime.now().isoformat(timespec="seconds"), oturum["kid"], int(puan), yorum))


def _int(x):
    return None if x is None else int(bool(x))


# ---------------------------------------------------------------------------
# Uzman değerlendirmesi
KODLAR = ("D", "K", "Y", "U", "R")
KAYNAK_YANITLARI = ("evet", "hayir", "emin_degil")


class DegerlendirmeHatasi(ValueError):
    pass


def _soru_kaydi(bag, soru_id):
    r = bag.execute("SELECT kod_id, kaynaklar, test_id FROM sorular WHERE id=?", (soru_id,)).fetchone()
    if not r:
        return None
    return {"kod_id": r[0], "kaynaklar": json.loads(r[1] or "[]"), "test_id": r[2]}


def _degerlendirme_kaydet(self, soru_id, oturum, v):
    """v: {kod, kucuk_eksik, kaynak_dogru: {n: evet|hayir|emin_degil}, dogru_parca: n | "yok" | None,
           dogrusu, notlar}. Aynı kişi aynı cevabı yeniden değerlendirirse son hâl geçerli olur."""
    kod = str(v.get("kod") or "")
    if kod not in KODLAR:
        raise DegerlendirmeHatasi("Cevap kodu seçilmedi.")
    kucuk = bool(v.get("kucuk_eksik")) if kod == "D" else False
    self.yedekten_al()                                  # sorunun kaydı yedek dosyada bekliyor olabilir
    with self._baglan() as bag:
        s = _soru_kaydi(bag, soru_id)
        if not s or s["kod_id"] != oturum["kid"]:
            raise DegerlendirmeHatasi("Bu cevap bulunamadı.")
        n_parca = {int(k["n"]): k.get("chunk_id") for k in s["kaynaklar"] if k.get("n") is not None}
        kaynak_dogru = {}
        for n, yanit in (v.get("kaynak_dogru") or {}).items():
            try:
                n = int(n)
            except (TypeError, ValueError):
                continue
            if n in n_parca and yanit in KAYNAK_YANITLARI:
                kaynak_dogru[str(n)] = {"chunk_id": n_parca[n], "yanit": yanit}
        dp, dogru_parca_id, dogru_yok = v.get("dogru_parca"), None, 0
        if dp == "yok":
            dogru_yok = 1
        elif dp is not None and str(dp).isdigit() and int(dp) in n_parca:
            dogru_parca_id = n_parca[int(dp)]
        dogrusu = maskele(str(v.get("dogrusu") or "").strip()[:3000]) or None
        notlar = maskele(str(v.get("notlar") or "").strip()[:2000]) or None
    self._yaz("""INSERT INTO degerlendirme (soru_id, zaman, kod_id, kod, kucuk_eksik, kaynak_dogru,
                         dogru_parca_id, dogru_kaynak_yok, dogrusu, notlar) VALUES (?,?,?,?,?,?,?,?,?,?)
                       ON CONFLICT(soru_id, kod_id) DO UPDATE SET zaman=excluded.zaman, kod=excluded.kod,
                         kucuk_eksik=excluded.kucuk_eksik, kaynak_dogru=excluded.kaynak_dogru,
                         dogru_parca_id=excluded.dogru_parca_id, dogru_kaynak_yok=excluded.dogru_kaynak_yok,
                         dogrusu=excluded.dogrusu, notlar=excluded.notlar""",
                    (soru_id, datetime.now().isoformat(timespec="seconds"), oturum["kid"], kod, int(kucuk),
                     json.dumps(kaynak_dogru, ensure_ascii=False), dogru_parca_id, dogru_yok, dogrusu, notlar))
    return self.ilerleme(oturum["kid"])[0]


def _ilerleme(self, kod_id):
    with self._baglan() as bag:
        toplam = bag.execute("SELECT COUNT(*) FROM degerlendirme WHERE kod_id=?", (kod_id,)).fetchone()[0]
        testler = {r[0] for r in bag.execute(
            """SELECT s.test_id FROM degerlendirme d JOIN sorular s ON s.id = d.soru_id
               WHERE d.kod_id=? AND s.test_id IS NOT NULL""", (kod_id,))}
    return toplam, testler


Kayitci.degerlendirme_yaz = _degerlendirme_kaydet
Kayitci.ilerleme = _ilerleme
