"""
web/gunluk_bakim.py — kayıtların günlük yedeği + 30 günden eski ERİŞİM kayıtlarının (IP satırları) temizliği.
Bekçi (sunucu/web/bekci.sh) 5 dakikada bir çağırır; iş günde bir kez yapılır. Yalnızca standart kütüphane kullanır.

  python web/gunluk_bakim.py            günlük iş (bugün yapıldıysa hiçbir şey yapmaz)
  python web/gunluk_bakim.py --simdi    şimdi tam bir kopya alır, dosyanın yolunu yazar (web/kayitlari_al.sh kullanır)

SORULAR, CEVAPLAR VE DEĞERLENDİRMELER HİÇBİR ZAMAN SİLİNMEZ: bu betik asıl veritabanını yalnızca OKUR.
Silinenler: loglar/web_kapi-YYYYMMDD.log (30 günden eski) ve son 30 günün dışında kalan yedek KOPYALAR (her ayın ilk
kopyası sonsuza dek durur). Yeni kopyadaki kayıt sayısı eskisinden azsa hiçbir kopya silinmez ve uyarı yazılır.
"""
import json
import os
import re
import shutil
import sqlite3
import sys
from datetime import datetime, timedelta
from pathlib import Path

VERI = Path(os.environ.get("KAPI_VERI_DIZINI") or Path.home() / ".fbe_kapi").expanduser()
DB, YEDEK = VERI / "kayitlar.sqlite3", VERI / "yedek"
KAPI_LOG = Path(os.environ.get("KAPI_LOG") or Path(__file__).resolve().parent.parent / "loglar" / "web_kapi.log")
GUN = 30
TABLOLAR = ("sorular", "geri_bildirim", "degerlendirme")
simdi = datetime.now()


def yaz(m):
    print(f"{simdi:%F %T} bakım: {m}", flush=True)


def say(dosya):
    b = sqlite3.connect(f"file:{dosya}?mode=ro", uri=True)
    try:
        return {t: b.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in TABLOLAR}
    finally:
        b.close()


def kopyala(hedef):
    """Site çalışırken tutarlı kopya (SQLite'ın kendi yedekleme yolu) + bütünlük kontrolü + kod adları tablosu."""
    gecici = hedef.with_suffix(".gecici")
    gecici.unlink(missing_ok=True)
    k, h = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=30), sqlite3.connect(gecici)
    try:
        k.backup(h)
        h.execute("PRAGMA journal_mode=DELETE")
        if h.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise RuntimeError("kopyanın bütünlük kontrolü başarısız")
        h.execute("CREATE TABLE IF NOT EXISTS kod_adlari (id TEXT PRIMARY KEY, ad TEXT, rol TEXT)")
        try:   # kodların kendisi/özeti kopyaya GİRMEZ; yalnızca kimlik, kime verildiği, rol
            ham = json.loads((VERI / "kodlar.json").read_text(encoding="utf-8"))
            for x in (ham.get("kodlar", []) if isinstance(ham, dict) else ham):
                h.execute("INSERT OR REPLACE INTO kod_adlari VALUES (?,?,?)", (x.get("id"), x.get("ad"), x.get("rol")))
        except (OSError, ValueError):
            pass
        h.commit()
    finally:
        k.close()
        h.close()
    os.chmod(gecici, 0o600)
    gecici.rename(hedef)
    return say(hedef)


def gunluk():
    hedef = YEDEK / f"kayitlar-{simdi:%Y%m%d}.sqlite3"
    if DB.exists() and not hedef.exists():
        onceki = sorted(YEDEK.glob("kayitlar-????????.sqlite3"))
        yeni = kopyala(hedef)
        yaz(f"yedek alındı: {hedef.name} ({yeni['sorular']} soru, {yeni['degerlendirme']} değerlendirme)")
        eski = say(onceki[-1]) if onceki else {t: 0 for t in TABLOLAR}
        if any(yeni[t] < eski[t] for t in TABLOLAR):
            yaz(f"KAYIT UYARISI: kayıt sayısı azalmış (önceki {eski}, şimdi {yeni}); eski kopyalar silinmedi")
        else:
            sinir, aylar = f"{simdi - timedelta(days=GUN):%Y%m%d}", set()
            for d in onceki:
                gun = d.stem[-8:]
                if gun[:6] not in aylar:
                    aylar.add(gun[:6])                       # ayın ilk kopyası kalır
                elif gun < sinir:
                    d.unlink()
    if (VERI / "yazilamayan_kayitlar.jsonl").exists():
        yaz("KAYIT UYARISI: yazilamayan_kayitlar.jsonl veritabanına alınmayı bekliyor")
    arsiv = KAPI_LOG.with_name(f"web_kapi-{simdi:%Y%m%d}.log")
    if KAPI_LOG.exists() and KAPI_LOG.stat().st_size and not arsiv.exists():
        shutil.copyfile(KAPI_LOG, arsiv)
        os.chmod(arsiv, 0o600)
        os.truncate(KAPI_LOG, 0)                             # kapı dosyayı ekleme kipinde açtı; yazmaya baştan devam eder
        yaz(f"erişim kaydı döndürüldü: {arsiv.name}")
    for d in KAPI_LOG.parent.glob("web_kapi-*.log"):
        m = re.fullmatch(r"web_kapi-(\d{8})\.log", d.name)
        if m and m.group(1) < f"{simdi - timedelta(days=GUN):%Y%m%d}":
            d.unlink()
            yaz(f"30 günden eski erişim kaydı silindi: {d.name}")


if __name__ == "__main__":
    YEDEK.mkdir(mode=0o700, parents=True, exist_ok=True)
    if "--simdi" in sys.argv:
        if not DB.exists():
            sys.exit(f"HATA: {DB} yok (henüz kayıt yapılmamış)")
        h = YEDEK / "son_kopya.sqlite3"
        n = kopyala(h)
        print(f"{h}\n{n['sorular']} soru, {n['degerlendirme']} değerlendirme, {n['geri_bildirim']} oy")
        if (VERI / "yazilamayan_kayitlar.jsonl").exists():
            print("KAYIT UYARISI: yazilamayan_kayitlar.jsonl veritabanına alınmayı bekliyor")
    else:
        gunluk()
