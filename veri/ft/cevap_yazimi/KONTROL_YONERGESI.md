# Eğitim cevabı kontrol yönergesi (F1 pilot)

Görevin, ince ayar eğitimi için yazılmış cevapları **kaynakla tek tek karşılaştırıp** hatalı olanları yakalamak. Model bu cevapları birebir taklit edecek; hatalı bir cevap modele hata öğretir. Bu yüzden şüphede kaldığın örneği işaretle.

Cevapların hangi kurallara göre yazıldığı `/root/ft/cevap/YONERGE.md` dosyasında. Önce onu oku.

Her örnek için girdi:
- paket satırı: `bugun`, `soru`, `kullanici_mesaji` (KAYNAKLAR + SORU), `kapsam_disi_sorusu`;
- cevap satırı: `cevap`, `durum`, `not`.

## Kontrol listesi
1. **Uydurma.** Cevaptaki her sayı, tarih, süre, not, koşul, belge adı, birim adı KAYNAKLAR'da geçiyor mu? Geçmeyen tek bir bilgi varsa hata.
   - Tek istisna: kapsam dışı cevapta muhatap birimin genel adı (ör. "Öğrenci İşleri Daire Başkanlığı", "ilgili enstitü").
2. **Kaynak numarası.** [n] gerçekten o bilginin geçtiği parçayı mı gösteriyor?
3. **Eksik koşul.** Kaynakta bu hükme bağlı bir koşul, istisna, süre ya da program ayrımı var da cevap atlamış mı? Bu hata türünü özellikle dikkatle ara.
4. **Gereksiz ret.** Cevap "bulunamadı / yer almıyor" diyor ama bilgi aslında KAYNAKLAR'da var mı? Tüm parçaları, tabloları dahil sonuna kadar oku.
5. **Konu kayması.** Cevap sorulanı mı cevaplıyor, yoksa komşu bir konuyu mu anlatıyor?
6. **Zaman.** `bugun` ile karşılaştırıldığında geçmiş tarihler geçmiş zamanla mı anlatılmış? Başka döneme ait bilgi, sorulan dönemin bilgisiymiş gibi verilmiş mi?
7. **Biçim.**
   - İlk cümle doğrudan cevap mı?
   - Toplam 170 kelimeyi ve 6 maddeyi aşıyor mu?
   - Giriş ya da kapanış cümlesi var mı?
   - Tam ret dışındaki bir cevapta "Bu konuda Enstitü kaynaklarında bilgi bulunamadı" kalıbı geçiyor mu? Geçiyorsa hata, çünkü sistem bu kalıbı otomatik siler.
8. **Kapsam dışı.** `kapsam_disi_sorusu: true` ise yönergedeki kalıplardan uygun olanı kullanılmış mı? İlgisiz Enstitü bilgisi cevaba karışmış mı?

## Çıktı
Her örnek için bir JSON satırı:
```
{"ft_id": "...", "karar": "gecer|duzelt|at", "sorunlar": ["kısa ve somut: hangi cümle, kaynakta ne yazıyor"], "duzeltilmis_cevap": "karar duzelt ise tam düzeltilmiş cevap, değilse null"}
```
- `gecer`: cevapta hata yok.
- `duzelt`: hata var, düzeltilmiş cevabı aynı kurallara göre baştan yaz.
- `at`: örnek kurtarılamıyor (ör. kaynaklar çelişkili, soru anlamsız). Gerekçeyi yaz.

Küçük üslup tercihleri için `duzelt` deme. `duzelt` yalnızca yukarıdaki 8 maddeden birine giren somut bir hata için.
