# Arşiv: projenin bütün çalışması

Bu sürüm, projede yapılan her şeyi olduğu gibi saklar: işe yarayan yaramayan bütün deneyler, ara sonuçlar ve veriler. Düzenli ve kısa hâli için ana dala (`main`) bakın.

| Klasör | İçerik |
|---|---|
| `deney_kaydi.md` | Deneylerin günlüğü. Başlangıç noktası burası olsun |
| `src/`, `sunucu/`, `web/` | Bütün kodlar ve tek seferlik deney betikleri. `web/statik_yeni` canlıdaki tasarım, `web/statik` öncekidir |
| `kaggle/` | İnce ayar defterlerinin bütün sürümleri (pilot, 1.000 ve 2.000 örnek) |
| `docs/` | Planlar, hız araştırması, literatür taraması |
| `test_seti/` | Test setinin üç sürümü |
| `veri/kesif`, `veri/ham` | Site keşfi ve indirilen dosyaların listesi |
| `veri/islenmis`, `veri/indeks` | Belgelerin temiz metni, parçalar ve arama dizini |
| `veri/degerlendirme_titan` | Sunucudaki arama, hız ve kapasite ölçümleri |
| `veri/degerlendirme/cevaplar` | Modellerin test sorularına verdiği cevaplar |
| `veri/degerlendirme/puanlama` | Kör puanlama paketleri, puanlar ve gerekçeleri |
| `veri/sonuclar` | Rapordaki karşılaştırmaların soru bazında puanları |
| `veri/ft` | İnce ayar verisi (aşağıda) |

## İnce ayar verisi ve gerçek öğrenci soruları

Enstitüye yazılmış 89.336 öğrenci mesajından yola çıkıldı:

1. Ad, numara ve iletişim bilgileri maskelendi (`src/13_yazisma_ayikla.py`).
2. Çok kısa ve tekrar eden mesajlar elendi, 40.789 aday kaldı.
3. Benzer mesajlar kümelendi, yaklaşık 6.000 küme oluştu (`veri/ft/f2/kumeler.json`).
4. Kümelerden seçilen mesajlardaki sorular ayıklandı: 2.910 mesajdan 3.188 soru (`veri/ft/f2/tum_sinif.json`).
5. Bunlardan 2.000'i eğitim için (`f2_sorular.jsonl`), 100'ü sistemi gerçek sorularla sınamak için (`gercek_100_girdi.jsonl`) ayrıldı.
6. Cevaplar yazılıp kontrol edildikten sonra 1.980 örneklik eğitim dosyası oluştu (`f2_egitim_2000.jsonl`).

## Burada olmayanlar

- Öğrenci mesajlarının ve personel cevaplarının kendisi: gerçek kişilere ait, maskelemeden sonra bile bazılarında isim kalabiliyor.
- Sitenin kullanım kayıtları.
- Eğitilmiş model dosyaları ve ham PDF'ler: boyutları büyük. PDF'ler `src/02_tarama.py` ile yeniden iner.
- Rapor kapsamına girmeyen birkaç yan deneme.
