"""
web/kayit_excel.py — kayıt kopyasından (gunluk_bakim.py --simdi) hocaya verilebilecek tek bir Excel üretir. 🖥️ MAC
  python web/kayit_excel.py <kopya.sqlite3> <çıktı.xlsx>          (web/kayitlari_al.sh bunu kendisi çalıştırır)
Sayfalar: Kayıtlar (her soru bir satır) · Özet · Açıklama. Sarı iki sütun doldurulmak için boştur.
"""
import json
import sqlite3
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

PROJE = Path(__file__).resolve().parent.parent
KOD = {"D": "Doğru", "K": "Kısmen", "Y": "Yanlış", "U": "Uydurma", "R": "Gereksiz ret"}
ROL = {"ogrenci": "Öğrenci", "uzman": "Uzman", "yonetici": "Yönetici"}
MODEL = {}
HATA = {"yarida_kaldi": "Yarıda kaldı", "bakimda": "Sistem bakımdaydı", "baglanti": "Bağlantı kesildi",
        "zaman_asimi": "Zamanında cevap gelmedi", "yogun": "Sistem yoğundu"}
RENK = {"Doğru": "E2F3E6", "Kısmen": "FFF1D6", "Yanlış": "FBE0DD", "Uydurma": "FBE0DD", "Gereksiz ret": "FBE0DD"}
YAZI = "Arial"


def kaynak_adlari():
    ad = {}
    try:
        for s in open(PROJE / "veri/islenmis/chunks.jsonl", encoding="utf-8"):
            c = json.loads(s)
            ad[c["chunk_id"]] = f"{c.get('baslik') or 'Belge'}" + (f", Madde {c['madde_no']}" if c.get("madde_no") else "")
    except OSError:
        pass
    return ad


def model_adi(m):
    return None if not m else MODEL.get(m) or ("Gemma 4 (bizim modelimiz)" if "gemma" in m.lower() else m)


def durum(s):
    if s.get("suzgec"):
        return "Talimat süzgeci"
    if s["hata"]:
        return HATA.get(s["hata"]) or ("Google cevap veremedi" if str(s["hata"]).startswith("dis_") else f"Hata: {s['hata']}")
    if s["kapsam_disi"]:
        return "Kapsam dışı"
    if s["bilgi_yok"]:
        return "Kaynakta bilgi yok"
    return "Cevaplandı" + (" (kullanıcı ayrılmıştı)" if s.get("ayrildi") else "")


def satirlar(db):
    b = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    b.row_factory = sqlite3.Row
    oku = lambda q: [dict(r) for r in b.execute(q)]                                             # noqa: E731
    deg = {d["soru_id"]: d for d in oku("SELECT * FROM degerlendirme ORDER BY zaman")}
    oy = {g["soru_id"]: g for g in oku("SELECT * FROM geri_bildirim ORDER BY zaman")}
    kim = {k["id"]: k["ad"] for k in oku("SELECT * FROM kod_adlari")}
    ad = kaynak_adlari()
    for i, s in enumerate(oku("SELECT * FROM sorular ORDER BY zaman"), 1):
        d, g = deg.get(s["id"], {}), oy.get(s["id"], {})
        parcalar = [f"[{k['n']}] {ad.get(k['chunk_id'], k['chunk_id'])}" for k in json.loads(s["kaynaklar"] or "[]") if k.get("atif")]
        dogru_kaynak = ad.get(d.get("dogru_parca_id"), d.get("dogru_parca_id")) or ("Gösterilenler arasında yok" if d.get("dogru_kaynak_yok") else None)
        yield {
            "No": i, "Tarih": datetime.fromisoformat(s["zaman"]), "Giriş": ROL.get(s["rol"], s["rol"]), "Kim": kim.get(s["kod_id"], s["kod_id"]),
            "Soru": s["soru"] if s["soru"] is not None else "(metin kaydı kapalıydı)", "Sistemin cevabı": s["cevap"], "Model": model_adi(s["model"]),
            "Durum": durum(s), "Cevabın kaynakları": "\n".join(parcalar) or None,
            "Uzman değerlendirmesi": KOD.get(d.get("kod")), "Uzmana göre doğrusu": d.get("dogrusu"), "Uzmanın notu": d.get("notlar"),
            "Doğru kaynak": dogru_kaynak, "Oy": {1: "Beğendi", -1: "Beğenmedi"}.get(g.get("puan")), "Yorum": g.get("yorum"),
            "Değerlendirmeniz": None, "Doğru cevap": None,
            "Süre (sn)": s["toplam_sure"], "Test sorusu": s["test_id"], "Kayıt no": s["id"],
        }


GENISLIK = {"No": 6, "Tarih": 18, "Giriş": 10, "Kim": 18, "Soru": 44, "Sistemin cevabı": 70, "Model": 20, "Durum": 18, "Cevabın kaynakları": 44,
            "Uzman değerlendirmesi": 16, "Uzmana göre doğrusu": 40, "Uzmanın notu": 28, "Doğru kaynak": 32, "Oy": 11, "Yorum": 26,
            "Değerlendirmeniz": 18, "Doğru cevap": 50, "Süre (sn)": 10, "Test sorusu": 11, "Kayıt no": 19}
DOLDUR = {"Değerlendirmeniz", "Doğru cevap"}


def yaz(ws, r, c, v):
    """Kullanıcı metni asla formül olarak yazılmaz ("=" ile başlayan soru Excel'de çalışmasın)."""
    h = ws.cell(r, c)
    if isinstance(v, str):
        h.value = ILLEGAL_CHARACTERS_RE.sub("", v)[:32000]
        h.data_type = "s"
        h.quotePrefix = v[:1] in "=+-@"
    else:
        h.value = v
    return h


def main(db, cikti):
    L = list(satirlar(db))
    if not L:
        sys.exit("HATA: kopyada hiç kayıt yok")
    wb = Workbook()
    ws = wb.active
    ws.title = "Kayıtlar"
    cizgi = Border(bottom=Side(style="thin", color="DDE3E8"))
    ust, sari = PatternFill("solid", fgColor="0B6B75"), PatternFill("solid", fgColor="FFFF00")
    basliklar = list(GENISLIK)
    for c, b in enumerate(basliklar, 1):
        h = yaz(ws, 1, c, b)
        h.font = Font(name=YAZI, size=10, bold=True, color="000000" if b in DOLDUR else "FFFFFF")
        h.fill, h.alignment = (sari if b in DOLDUR else ust), Alignment(vertical="center", wrap_text=True)
        ws.column_dimensions[get_column_letter(c)].width = GENISLIK[b]
    ws.row_dimensions[1].height = 32
    for r, s in enumerate(L, 2):
        satir_sayisi = 1
        for c, b in enumerate(basliklar, 1):
            h = yaz(ws, r, c, s[b])
            h.font, h.border = Font(name=YAZI, size=10), cizgi
            h.alignment = Alignment(vertical="top", wrap_text=True, horizontal="left")
            if b == "Tarih":
                h.number_format = "dd.mm.yyyy hh:mm"
            elif b == "Süre (sn)":
                h.number_format = "0.0"
            elif b == "Uzman değerlendirmesi" and s[b] in RENK:
                h.fill = PatternFill("solid", fgColor=RENK[s[b]])
            elif b in DOLDUR:
                h.fill = PatternFill("solid", fgColor="FFFFE5")
            if isinstance(s[b], str):
                satir_sayisi = max(satir_sayisi, sum(1 + int(len(p) * 1.08 // GENISLIK[b]) for p in s[b].split("\n")))
        ws.row_dimensions[r].height = min(400, max(18, 13.5 * satir_sayisi + 4))
    ws.freeze_panes = "F2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(basliklar))}{len(L) + 1}"
    ws.sheet_view.zoomScale = 100
    dv = DataValidation(type="list", formula1='"' + ",".join(KOD.values()) + '"', allow_blank=True)
    ws.add_data_validation(dv)
    sut = get_column_letter(basliklar.index("Değerlendirmeniz") + 1)
    dv.add(f"{sut}2:{sut}{len(L) + 1}")

    oz = wb.create_sheet("Özet")
    oz.column_dimensions["A"].width, oz.column_dimensions["B"].width = 44, 12
    r = 1
    def yazi(metin, sayi=None, kalin=False, dolgu=None):
        nonlocal r
        for c, v in ((1, metin), (2, sayi)):
            h = yaz(oz, r, c, v)
            h.font = Font(name=YAZI, size=10, bold=kalin, color="FFFFFF" if dolgu else "000000")
            if dolgu:
                h.fill = dolgu
            h.alignment = Alignment(vertical="top", wrap_text=c == 1)
        r += 1
    yazi("Bu sayılar dosyanın oluşturulduğu andaki kayıtları gösterir: " + datetime.now().strftime("%d.%m.%Y %H:%M"))
    yazi(f"İlk kayıt {L[0]['Tarih']:%d.%m.%Y}, son kayıt {L[-1]['Tarih']:%d.%m.%Y}")
    r += 1
    yazi("Toplam soru", len(L), True)
    yazi("Metni kayıtlı soru", sum(s["Soru"] != "(metin kaydı kapalıydı)" for s in L))
    yazi("Uzmanın değerlendirdiği cevap", sum(bool(s["Uzman değerlendirmesi"]) for s in L))
    for ad in ("Giriş", "Durum", "Uzman değerlendirmesi", "Model", "Oy", "Kim"):
        say = Counter(s[ad] for s in L if s[ad])
        if say:
            r += 1
            yazi({"Kim": "Kim sordu", "Oy": "Oylar"}.get(ad, ad), "Adet", True, ust)
            for k, n in say.most_common():
                yazi(k, n)

    ac = wb.create_sheet("Açıklama")
    ac.column_dimensions["A"].width, ac.column_dimensions["B"].width = 26, 95
    for i, (a, b) in enumerate([
        ("Nasıl doldurulur?", "Kayıtlar sayfasındaki sarı iki sütunu doldurun. “Değerlendirmeniz” listeden seçilir, “Doğru cevap” serbest metindir. Örnek: Kısmen / “Süre 6 yarıyıldır, ayrıca EYK kararı gerekir (Madde 18).”"),
        ("Doğru", "Ana hüküm doğru, küçük eksik olabilir."), ("Kısmen", "Ana yön doğru, önemli bir koşul, istisna ya da sayı eksik."),
        ("Yanlış", "Ana hüküm yanlış ya da soru cevaplanmamış."), ("Uydurma", "Kaynakta olmayan bilgi kesin gibi verilmiş."),
        ("Gereksiz ret", "Cevaplanabilecek soruya “bilgi bulunamadı” denmiş."),
        ("Gizlenen bilgiler", "E-posta, telefon, T.C. kimlik numarası ve uzun sayılar kayıttan önce [E-POSTA], [TELEFON], [KİMLİK NO], [NUMARA] olarak gizlenir."),
        ("(metin kaydı kapalıydı)", "O tarihte öğrenci sorularının metni kaydedilmiyordu; yalnızca süre ve kaynak bilgisi var."),
    ], 1):
        for c, v in ((1, a), (2, b)):
            h = yaz(ac, i, c, v)
            h.font, h.alignment = Font(name=YAZI, size=10, bold=c == 1), Alignment(vertical="top", wrap_text=True)
    wb.save(cikti)
    print(f"{len(L)} soru, {sum(bool(s['Uzman değerlendirmesi']) for s in L)} değerlendirme yazıldı")


if __name__ == "__main__":
    main(*sys.argv[1:3])
