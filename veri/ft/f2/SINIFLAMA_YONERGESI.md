# Gerçek öğrenci mesajlarını sınıflama ve temizleme yönergesi (F2)

Girdi: YTÜ Fen Bilimleri Enstitüsü'ne (FBE) öğrencilerin yazdığı gerçek mesajlar. Kişisel bilgiler önceden
maskelendi ([AD], [NO], [TEL], [EPOSTA]); yine de metinde isim, numara, kişisel ayrıntı kalmış olabilir.
Her satırda: `id`, `kategori` (Enstitüdeki iç sınıf), `konu` (öğrencinin başlığı), `mesaj`, `memur_cevap` (yalnız ipucu).

Amaç: bir soru-cevap modelini **gerçek öğrenci üslubuyla** eğitmek için soru üretmek. Cevap yazmıyorsun.

## 1. Tür (tek seçim)
- `genel` — Cevabı Enstitü mevzuatında, duyurularında ya da bilgi sayfalarında bulunabilecek ve **aynı durumdaki
  her öğrenci için geçerli** bir kural, koşul, süre, hak, belge ya da süreç sorusu. Öğrenci kendi durumunu anlatsa da
  cevap kurala bağlıysa `genel`dir. Örn. "2 dönemdir uzatmadayım, bu dönem de bitiremezsem kaydım silinir mi?",
  "danışman ataması için ne yapmam gerekiyor", "yayın şartını sağlamadan mezun olabilir miyim".
- `kisisel` — Cevap için memurun öğrencinin kaydına bakması ya da bir işlem yapması gerekir (onay, kontrol,
  belge gönderme, listeye ekleme, "dilekçemi aldınız mı", "notum neden girilmedi", "şablonumu kontrol eder misiniz").
- `sistem` — Teknik arıza veya hesap sorunu (OBS, e-Enstitü, Turnitin anahtarı/linki, şifre, sayfa açılmıyor, yükleme hatası).
- `kapsam_disi` — Başka birimin ya da kurumun işi (yurt, burs, öğrenci kartı/turnike, yemekhane, lisans işleri,
  SKS, başka üniversite, askerlik şubesi, vize/oturum vb.).
- `anlamsiz` — Soru yok ya da bağlamsız (yalnız teşekkür, "ektedir", yarım cümle, önceki yazışmaya atıf).

Kararsız kaldığında: kurala dayalı genel bir cevap verilebiliyorsa `genel`, verilemiyorsa `kisisel`.

## 2. Temiz soru (`sorular` alanı)
`genel`, `kisisel`, `sistem` ve `kapsam_disi` için mesajdaki ihtiyacı **öğrencinin kendi sözleriyle** yaz:
- **Üslubu koru:** günlük dil, kısaltmalar, "hocam", küçük yazım hataları, kendi durumunu anlatma biçimi kalsın.
  Ders kitabı diline çevirme, kibarlaştırma, düzeltme. Bu verinin değeri tam olarak bu üslup.
- **Yalnızca şunları çıkar:** selam ve hitap ("Merhaba", "Tolgahan Bey", "Sayın hocam"), isimler, [AD]/[NO]/[TEL]/[EPOSTA],
  öğrenci/TC numarası, telefon, imza ve kapanış ("İyi çalışmalar, saygılarımla"), "ekte gönderiyorum" gibi ek dosyaya
  atıflar, kişiyi tanıtacak ayrıntılar (tam tarih + kişisel olay birlikteyse genelleştir).
- **Tek başına anlaşılır olsun:** "yukarıdaki konu", "bu durum" gibi atıfları mesajdaki bilgiyle doldur.
- Bir mesajda birbirinden bağımsız birden fazla soru varsa **en fazla 3** ayrı soru yaz.
- **Yeni bilgi ekleme, soruyu cevaplama, memur cevabındaki bilgiyi soruya taşıma.**
- Program türü mesajda geçiyorsa (tezli/tezsiz YL, doktora, bütünleşik) koru; geçmiyorsa ekleme.
- Uzunluk: genelde 1–3 cümle; durum anlatımı gerekiyorsa en fazla ~60 kelime.

## 3. Ek etiketler
- `konu`: 2–4 kelimelik konu etiketi (ör. "azami süre", "yayın şartı", "danışman ataması", "ders kaydı", "harç").
- `program`: `tezli_yl` | `tezsiz_yl` | `doktora` | `belirtilmemis`.
- `zaman`: soru belirli bir tarih/son gün/takvim soruyorsa `true`.

## Çıktı
Her girdi satırı için bir JSON satırı:
```
{"id": "...", "tur": "genel|kisisel|sistem|kapsam_disi|anlamsiz", "sorular": ["..."], "konu": "...", "program": "...", "zaman": false}
```
`anlamsiz` için `sorular: []`. Çıktıda hiçbir isim, numara, e-posta, telefon, [AD]/[NO] işareti bulunmamalı.
