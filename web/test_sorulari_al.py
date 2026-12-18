"""
web/test_sorulari_al.py — memur panelindeki "Sıradaki test sorusu" için soruları test setinden alır.

YALNIZCA GELİŞTİRME kümesi alınır; kilitli küme memurlara asla gösterilmez (son ölçüm kirlenmesin).
Beklenen cevaplar ve kaynaklar ALINMAZ (değerlendirme kör olsun). Kapsam dışı sorular da alınır
(memur "doğru şekilde reddetti mi?" diye bakar).

Kullanım (🔴 TITAN, proje klasöründe, venv açık):
  python web/test_sorulari_al.py
Yazdığı dosya: <KAPI_VERI_DIZINI>/test_sorulari.json (varsayılan ~/.fbe_kapi). Kapı dosyayı kendiliğinden yeniden okur.
"""
import json
import os
import sys
from datetime import datetime
from importlib import import_module
from pathlib import Path

KLASOR = Path(__file__).resolve().parent
sys.path.insert(0, str(KLASOR))
sys.path.insert(0, str(KLASOR.parent / "src"))
import erisim  # noqa: E402


def main():
    deg = import_module("05_indeks")
    sorular, kapsam_disi, _ = deg.test_setini_oku(deg.TEST_SETI, "gelistirme")
    liste = []
    for s in sorular:
        metin = " ".join(str(s.get("Ana Soru") or "").split())
        if s.get("ID") and metin:
            liste.append({"id": str(s["ID"]).strip(), "soru": metin, "tur": "kapsam_ici"})
    for s in kapsam_disi:
        metin = " ".join(str(s.get("Soru") or "").split())
        if s.get("ID") and metin:
            liste.append({"id": str(s["ID"]).strip(), "soru": metin, "tur": "kapsam_disi"})
    kimlikler = [x["id"] for x in liste]
    if len(set(kimlikler)) != len(kimlikler):
        print("UYARI: test setinde tekrar eden ID var; tekrarlar atlandı.")
        gorulen, tekil = set(), []
        for x in liste:
            if x["id"] not in gorulen:
                gorulen.add(x["id"]); tekil.append(x)
        liste = tekil
    erisim._anahtar()                                   # veri dizini yoksa oluştur (izin 700)
    hedef = erisim.VERI / "test_sorulari.json"
    gecici = hedef.with_suffix(".tmp")
    gecici.write_text(json.dumps({"olusturma": datetime.now().isoformat(timespec="seconds"),
                                  "kaynak": f"{deg.TEST_SETI.name} · geliştirme kümesi", "sorular": liste},
                                 ensure_ascii=False, indent=1), encoding="utf-8")
    os.chmod(gecici, 0o600)
    gecici.replace(hedef)
    ici = sum(1 for x in liste if x["tur"] == "kapsam_ici")
    print(f"{len(liste)} test sorusu yazıldı ({ici} kapsam içi + {len(liste) - ici} kapsam dışı) → {hedef}")


if __name__ == "__main__":
    main()
