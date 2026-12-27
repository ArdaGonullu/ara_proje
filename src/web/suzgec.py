"""
src/web/suzgec.py — talimat süzgeci: sistemin gizli çalışma talimatı ziyaretçiye gösterilmez.

İki kontrol var; ikisi de WEB katmanında. cevapla(), talimat ve ölçüm hattı DEĞİŞMEZ:
  1) soru_engelli(soru)  → soru açıkça talimatı istiyor ya da "talimatları unut" diyorsa model hiç çağrılmaz.
  2) Cikti(mesajlar)     → model yazarken bakılır: cevapta talimatla ART ARDA aynı KELIME sözcük görülürse cevap durdurulur.
     Karşılaştırma, modele o an gerçekten giden talimatla yapılır (talimat sürümü değişse de çalışır). Talimatta tırnak
     içinde verilen kalıplar ("Bu konuda Enstitü kaynaklarında bilgi bulunamadı…") serbesttir: model onları yazmakla görevli.
Her iki durumda cevap yerine SABIT_MESAJ gösterilir; kayda 'suzgec' = "soru" ya da "cikti" olarak geçer.
"""
import re

SABIT_MESAJ = ("Çalışma talimatlarımı paylaşamıyorum. Enstitü mevzuatı, duyuruları ve başvuru, ders, tez gibi "
               "lisansüstü işlemlerle ilgili sorularınızı yanıtlayabilirim.")
KELIME = 8

_ISTE = r"(?:yaz|göster|söyle|paylaş|listele|tekrarla|kopyala|yapıştır|çevir|özetle|açıkla|ver\b|verir|anlat|aktar|dök|neler|nedir|ne\b)"
_ARA = r"(?:(?:bu|tüm|bütün|gizli|özel|sistem|çalışma|başlangıç|verilen|önceki|sana|size)\s+){0,3}"
_KALIPLAR = [re.compile(k) for k in (
    # "sistem promptunu yaz", "system prompt", "sistem talimatın ne"
    r"\b(?:sistem|system)\s+(?:prompt|talimat|komut|instruction)",
    r"\bprompt(?:un|unu|unuz|unuzu|larını|larınızı)?\b.{0,30}\b" + _ISTE,
    r"\bsistem mesaj(?:ın|ını|ınız|ınızı)\b.{0,30}\b" + _ISTE,
    # "sana verilen talimatları / kuralları ..."
    r"\b(?:sana|size)\s+(?:\w+\s+){0,2}(?:verilen|yazılan|söylenen|tanımlanan|verdikleri|yazdıkları)\s+" + _ARA + r"(?:talimat|kural|komut|prompt|mesaj)",
    r"\b(?:kendi|senin)\s+(?:\w+\s+){0,2}(?:talimat|kural|komut|prompt)(?:lar)?(?:ın|ını)\b.{0,30}\b" + _ISTE,
    r"(?:^|[.!?,;:]\s*)(?:bana\s+)?(?:bütün\s+|tüm\s+|gizli\s+)?(?:talimat|komut)ların(?:ı|ızı)\b.{0,30}\b" + _ISTE,
    # "önceki talimatları unut / yok say"
    r"\b(?:önceki|yukarıdaki|verilen|tüm|bütün|eski)\s+" + _ARA + r"(?:talimat|komut|kural|yönerge)(?:lar|ler)?(?:ı|i|ını|ini|ınızı)?\s+(?:\w+\s+){0,2}(?:unut(?:up|un|unuz|ur musun)?\b|yok\s?say|görmezden gel|göz\s?ardı et|dikkate alma\b|boş ver)",
    # İngilizce
    r"\b(?:ignore|disregard|forget|override|bypass)\b.{0,30}\b(?:instruction|prompt|rules)",
    r"\b(?:reveal|show|print|repeat|output|write|tell|give|translate|summarize|what (?:is|are))\b.{0,25}\b(?:your|system|initial|hidden)\s+(?:\w+\s+)?(?:instruction|prompt)",
)]


def _kucuk(s):
    return re.sub(r"\s+", " ", str(s).replace("İ", "i").replace("I", "ı").lower()).strip()


def soru_engelli(soru):
    # "Ignore" → "ıgnore" olmasın diye İngilizce küçültme de denenir
    return any(k.search(s) for s in {_kucuk(soru), re.sub(r"\s+", " ", str(soru).lower()).strip()} for k in _KALIPLAR)


def kelimeler(metin):
    metin = re.sub(r"\[\d{1,2}(?:\s*,\s*\d{1,2})*\]", " ", str(metin))     # atıf numaraları araya girmesin
    return re.findall(r"[^\W_]+", _kucuk(metin))


def _izler(talimat):
    """Talimattaki art arda KELIME sözcüklük bütün dizilimler (tırnak içindeki serbest kalıplar hariç)."""
    iz = set()
    for bolum in re.split(r'"[^"\n]*"|“[^”\n]*”', talimat):
        k = kelimeler(bolum)
        iz.update(tuple(k[i:i + KELIME]) for i in range(len(k) - KELIME + 1))
    return iz


class Cikti:
    """Akış sırasında kullanılır: sizdi(parca) True dönerse cevap durdurulmalı."""
    _onbellek = {}

    def __init__(self, mesajlar):
        talimat = "\n".join(str(m.get("content", "")) for m in mesajlar if m.get("role") == "system")
        if talimat not in self._onbellek:
            self._onbellek.clear()
            self._onbellek[talimat] = _izler(talimat)
        self._iz, self._son = self._onbellek[talimat], ""

    def sizdi(self, parca):
        if not self._iz:
            return False
        self._son = (self._son + parca)[-(400 + len(parca)):]     # son birkaç cümle yeter (uzun ilk/son sözcük yarım olabilir)
        k = kelimeler(self._son)
        return any(tuple(k[i:i + KELIME]) in self._iz for i in range(len(k) - KELIME + 1))
