# egitim: ince ayar

Gemma 4 E4B, 1.980 örnekle Google Colab'da (NVIDIA L4) eğitildi. Defterler sırayla çalışır:

1. **`1_ince_ayar.ipynb`**: LoRA ile eğitim. Ayarlar: r = 16, α = 16, öğrenme hızı 0,0001. Üç tur eğitildi, doğrulama hatası en düşük olan ikinci tur seçildi.
2. **`2_modele_gomme.ipynb`**: Eğitilen parçayı modele gömer ve modeli yeniden 4 bit'e sıkıştırır. Ayrı dosya olarak kullanmak cevabı %14–15 yavaşlatıyordu, gömünce hız kaybı kalmadı. Sıkıştırma eğitimin etkisini zayıflattığı için gömerken 2,5 katsayısı kullanıldı.

Her örnek; sistem talimatı, aramanın o soru için gerçekten bulduğu belge parçaları, soru ve ideal cevaptan oluşur. Sorular gerçek öğrenci mesajlarından ayıklandı. İdeal cevaplar yazılı bir yönergeye göre büyük dil modelleri yardımıyla yazıldı ve belgelerle karşılaştırılarak düzeltildi. Test sorularına benzeyen örnekler çıkarıldı.

| Cevap türü | Örnek |
|---|---|
| Cevap kaynakta tam var | 444 |
| Kaynakta kısmen var | 821 |
| Kural verilip enstitüye yönlendirilen | 395 |
| Kaynakta yok | 263 |
| Kapsam dışı | 57 |

Eğitim dosyası [`arsiv` etiketinde](https://github.com/ArdaGonullu/ara_proje/tree/arsiv/veri/ft/f2) duruyor. Eğitilmiş modelin kendisi depoda yok.
