import re
AY = {a: i + 1 for i, a in enumerate("ocak şubat mart nisan mayıs haziran temmuz ağustos eylül ekim kasım aralık".split())}
YOK = re.compile(r"(yer alm[ıi]yor|bulunm[ıu]yor|belirtilmiyor|belirtilmemi[şs]|bilgi bulunamad[ıi]|yer almamaktad[ıi]r|bilgi yok|açık bir (hüküm|bilgi))", re.I)
KIP = re.compile(r"\b\w+(m[ıiuü][şs]t[ıiuü]r|m[ıiuü][şs]|d[ıiuü]|t[ıiuü]|acak|ecek|acakt[ıi]r|ecekt[ıi]r)\b", re.I)
TAR = re.compile(r"(\d{1,2})[./](\d{1,2})[./](20\d\d)|(\d{1,2}) (Ocak|Şubat|Mart|Nisan|Mayıs|Haziran|Temmuz|Ağustos|Eylül|Ekim|Kasım|Aralık) (20\d\d)", re.I)
def cumleler(c):
    """Cevabı cümle/satır parçalarına böler; parçalar metnin içinde AYNEN geçer (geri koymak için)."""
    out = []
    for satir in c.split("\n"):
        for p in re.split(r"(?<=[.!?])\s+(?=[A-ZÇĞİÖŞÜ*\d\"'(])", satir):
            if p.strip(): out.append(p)
    return out
def tarihler(s):
    L = []
    for t in TAR.finditer(s):
        L.append((int(t.group(3)), int(t.group(2)), int(t.group(1))) if t.group(1) else (int(t.group(6)), AY[t.group(5).lower()], int(t.group(4))))
    return L
def bugun_oku(p):
    m = re.search(r"Bugünün tarihi: (\d+) (\w+) (\d{4})", p); return (int(m.group(3)), AY[m.group(2).lower()], int(m.group(1)))
def soru_oku(p):
    return p.rsplit("SORU:", 1)[-1].split("<turn|>")[0].strip()
