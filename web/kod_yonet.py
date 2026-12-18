"""
web/kod_yonet.py — erişim kodlarını yönetir (kapının çalıştığı makinede çalıştırılır).

  python web/kod_yonet.py ekle --ad "Ayşe Yılmaz" --rol uzman      → yeni kod üretir, BİR KEZ gösterir
  python web/kod_yonet.py ekle --ad "Jüri" --rol uzman
  python web/kod_yonet.py ekle --ad "Demo (öğrenci)" --rol ogrenci
  python web/kod_yonet.py listele                                  → kodları listeler (kodun kendisi değil)
  python web/kod_yonet.py iptal m03                                → kodu kapatır; oturumu da düşer

Roller: ogrenci (yalnızca soru sorar) · uzman (memur: değerlendirme paneli, sahne arkası) · yonetici (içgörü panosu)
Kodlar KAPI_VERI_DIZINI'ndeki kodlar.json'da tutulur (varsayılan ~/.fbe_kapi); yalnızca özetleri saklanır.
"""
import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import erisim  # noqa: E402

ON_EK = {"ogrenci": "o", "uzman": "m", "yonetici": "y"}


def oku():
    if erisim.KODLAR.exists():
        return json.loads(erisim.KODLAR.read_text(encoding="utf-8"))
    return {"kodlar": []}


def yaz(veri):
    gecici = erisim.KODLAR.with_suffix(".tmp")
    gecici.write_text(json.dumps(veri, ensure_ascii=False, indent=2), encoding="utf-8")
    os.chmod(gecici, 0o600)
    gecici.replace(erisim.KODLAR)


def main():
    ap = argparse.ArgumentParser(description="Erişim kodları")
    alt = ap.add_subparsers(dest="komut", required=True)
    e = alt.add_parser("ekle")
    e.add_argument("--ad", required=True, help="kime/neye verildiği (ör. memurun adı, 'Jüri')")
    e.add_argument("--rol", required=True, choices=erisim.ROLLER)
    alt.add_parser("listele")
    i = alt.add_parser("iptal")
    i.add_argument("id")
    arg = ap.parse_args()

    anahtar = erisim._anahtar()
    veri = oku()
    if arg.komut == "ekle":
        sayi = 1 + sum(1 for k in veri["kodlar"] if k["id"].startswith(ON_EK[arg.rol]))
        kid = f"{ON_EK[arg.rol]}{sayi:02d}"
        kod = erisim.yeni_kod()
        veri["kodlar"].append({"id": kid, "ad": arg.ad, "rol": arg.rol, "ozet": erisim.kod_ozeti(kod, anahtar),
                               "olusturma": datetime.now().isoformat(timespec="seconds"), "aktif": True})
        yaz(veri)
        print(f"Kod oluşturuldu ({kid} · {arg.ad} · {arg.rol}):\n\n    {kod}\n")
        print("Bu kod bir daha GÖSTERİLMEZ; şimdi kopyalayıp ilgili kişiye iletin.")
    elif arg.komut == "listele":
        if not veri["kodlar"]:
            print("Henüz kod yok. Örnek: python web/kod_yonet.py ekle --ad \"Jüri\" --rol uzman")
        for k in veri["kodlar"]:
            durum = "aktif" if k.get("aktif", True) else "İPTAL"
            print(f"{k['id']:<5} {k['rol']:<9} {durum:<6} {k['olusturma']}  {k['ad']}")
    elif arg.komut == "iptal":
        for k in veri["kodlar"]:
            if k["id"] == arg.id:
                k["aktif"] = False
                yaz(veri)
                print(f"{arg.id} iptal edildi; bu kodla açılmış oturumlar bir sonraki istekte kapanır.")
                return
        print(f"{arg.id} bulunamadı. Kodları görmek için: python web/kod_yonet.py listele")
        sys.exit(1)


if __name__ == "__main__":
    main()
