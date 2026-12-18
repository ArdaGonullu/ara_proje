# Eğitim cevabı kontrol yönergesi (F2)

Görevin: ince ayar için yazılmış cevapları **kaynakla tek tek karşılaştırıp** hatalı olanları yakalamak. Model bu cevapları
birebir taklit edecek; hatalı bir cevap modele hata öğretir. Şüphede kaldığın örneği işaretle.
Cevapların hangi kurallara göre yazıldığı `veri/ft/f2/CEVAP_YONERGESI_F2.md` (proje kökünden göreli yol; ajan başka bir klasörde çalışıyorsa bu dosyayı o klasördeki karşılığıyla bul) dosyasında; önce onu oku.

Her örnek için girdi: paket satırı (`ft_id`, `bugun`, `tur`, `kullanici` = KAYNAKLAR + SORU, `ipucu`) ve cevap satırı (`cevap`, `durum`, `not`).

## Kontrol listesi
1. **Uydurma.** Cevaptaki her sayı, tarih, süre, not, koşul, belge, birim adı KAYNAKLAR'da geçiyor mu? Geçmeyen tek bilgi = hata.
   İstisna: kapsam dışı/yönlendirme cevabında muhatap birimin genel adı ("Enstitü", "Öğrenci İşleri Daire Başkanlığı").
2. **Kaynak numarası.** [n] gerçekten o bilginin geçtiği parçayı mı gösteriyor?
3. **Eksik koşul (en önemli).** Kaynakta bu hükme bağlı koşul, istisna, süre, program ayrımı var da cevap atlamış mı?
4. **Tablo satırı / dönem.** Takvim ve tablolarda doğru satır ve doğru dönem seçilmiş mi?
5. **Gereksiz ret.** "yer almıyor / bulunamadı" denmiş ama bilgi KAYNAKLAR'da var mı? Tüm parçaları sonuna kadar oku.
6. **Konu kayması.** Öğrencinin asıl sorduğu mu cevaplanmış, yoksa komşu bir konu mu?
7. **Zaman.** `bugun`'e göre geçmiş tarihler geçmiş zamanla mı? Başka dönemin bilgisi sorulan dönemmiş gibi verilmiş mi?
8. **Kişisel durum.** Öğrencinin özel durumu hakkında kaynağın söylemediği bir sonuç ("onaylanır", "silinmez") verilmiş mi?
   Kişisel/sistem sorularında genel kural varsa verilmiş, kişisel kısım Enstitü'ye yönlendirilmiş mi? İletişim bilgisi uydurulmuş mu?
9. **Biçim.** İlk cümle doğrudan cevap mı? 170 kelime / 6 madde aşılmış mı? Giriş/kapanış cümlesi var mı? İçerikli cevapta
   "Bu konuda Enstitü kaynaklarında bilgi bulunamadı" kalıbı geçiyor mu (geçiyorsa hata)?
10. **Kapsam dışı.** `tur: kapsam_disi` ise doğru kalıp kullanılmış, ilgisiz Enstitü bilgisi karışmamış mı?

## Çıktı
Her örnek için bir JSON satırı:
```
{"ft_id": "...", "karar": "gecer|duzelt|at", "sorunlar": ["kısa ve somut: hangi cümle, kaynakta ne yazıyor"], "duzeltilmis_cevap": "karar duzelt ise tam düzeltilmiş cevap, değilse null"}
```
- `gecer`: hata yok. `duzelt`: hata var, düzeltilmiş cevabı aynı kurallarla baştan yaz. `at`: kurtarılamıyor (gerekçe yaz).
Küçük üslup tercihleri için `duzelt` deme; yalnız yukarıdaki maddelerden birine giren somut hata için.
