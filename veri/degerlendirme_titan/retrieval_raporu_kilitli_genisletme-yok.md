# Arama (Retrieval) Değerlendirmesi — kilitli kümesi (güncellik: ceza:0.1, arama: agirlik:0.2, genişletme: yok, reranker: 10, yeniden yazma: yok)

- Tarih: 28.11.2026 11:29 | Makine: node2
- Embedding modeli: bge-m3 | İndeks: 565 parça (2026-11-23T15:07:12)
- Test seti: 60 soru, 180 sorgu (ana + alternatif ifadeler)

## Sonuçlar

| grup | sorgu | Hit@1 | Hit@3 | Hit@5 | Hit@10 | Hit@20 | Kısmi@5 | MRR |
|---|---|---|---|---|---|---|---|---|
| genel | 180 | 54% | 79% | 85% | 90% | 90% | 92% | 0.68 |
| v0 soruları (S001–S058) | 60 | 43% | 75% | 80% | 85% | 85% | 87% | 0.60 |
| varyant: alternatif 1 | 60 | 53% | 80% | 87% | 93% | 93% | 93% | 0.68 |
| varyant: alternatif 2 | 60 | 50% | 77% | 83% | 92% | 92% | 90% | 0.65 |
| varyant: ana | 60 | 60% | 82% | 85% | 85% | 85% | 93% | 0.71 |
| zorluk: Kolay | 48 | 71% | 94% | 94% | 96% | 96% | 94% | 0.82 |
| zorluk: Orta | 90 | 46% | 74% | 82% | 89% | 89% | 94% | 0.62 |
| zorluk: Zor | 42 | 55% | 74% | 81% | 86% | 86% | 86% | 0.66 |
| kaynak sayısı: tek kaynak | 156 | 63% | 87% | 93% | 97% | 97% | 93% | 0.76 |
| kaynak sayısı: çok kaynaklı (+) | 24 | 0% | 29% | 33% | 46% | 46% | 88% | 0.17 |
| kaynak türü: Bilgi belgesi | 33 | 55% | 82% | 88% | 91% | 91% | 97% | 0.70 |
| kaynak türü: Bilgi sayfası | 18 | 50% | 83% | 89% | 94% | 94% | 89% | 0.64 |
| kaynak türü: Duyuru | 6 | 0% | 50% | 50% | 83% | 83% | 100% | 0.31 |
| kaynak türü: Mevzuat | 105 | 68% | 87% | 92% | 96% | 96% | 92% | 0.79 |
| kaynak türü: karma | 18 | 0% | 39% | 44% | 50% | 50% | 83% | 0.21 |
| sorunun kaynağı: Claude | 126 | 59% | 82% | 87% | 90% | 90% | 92% | 0.71 |
| sorunun kaynağı: Hoca | 54 | 44% | 74% | 81% | 91% | 91% | 93% | 0.61 |
| tip: Belirsiz | 12 | 42% | 83% | 100% | 100% | 100% | 100% | 0.65 |
| tip: Karma | 3 | 33% | 100% | 100% | 100% | 100% | 100% | 0.61 |
| tip: Kaynakta bilgi yok | 6 | 33% | 67% | 67% | 83% | 83% | 67% | 0.49 |
| tip: Koşul/kural | 54 | 70% | 87% | 93% | 93% | 93% | 94% | 0.79 |
| tip: Koşullu | 24 | 46% | 67% | 83% | 92% | 92% | 83% | 0.62 |
| tip: Mevzuatta kesin cevap yok | 3 | 100% | 100% | 100% | 100% | 100% | 100% | 1.00 |
| tip: Olgusal | 24 | 62% | 96% | 96% | 100% | 100% | 96% | 0.79 |
| tip: Prosedür | 30 | 33% | 63% | 63% | 73% | 73% | 93% | 0.49 |
| tip: Yanlış öncüllü | 3 | 100% | 100% | 100% | 100% | 100% | 100% | 1.00 |
| tip: Yanlış öncüllü + koşullu | 3 | 0% | 0% | 0% | 0% | 0% | 67% | 0.00 |
| tip: Zamana bağlı | 12 | 50% | 83% | 92% | 100% | 100% | 100% | 0.70 |
| tip: Çıkarım | 3 | 100% | 100% | 100% | 100% | 100% | 100% | 1.00 |
| tip: Öznel / tahmin | 3 | 33% | 67% | 67% | 100% | 100% | 67% | 0.54 |
| kategori: Başvuru ve kabul | 9 | 33% | 44% | 44% | 56% | 56% | 67% | 0.38 |
| kategori: Danışman | 18 | 61% | 83% | 94% | 100% | 100% | 94% | 0.76 |
| kategori: Ders kaydı | 6 | 17% | 50% | 50% | 50% | 50% | 100% | 0.31 |
| kategori: Dersler ve değerlendirme | 15 | 67% | 93% | 93% | 100% | 100% | 93% | 0.81 |
| kategori: Doktora yeterlik | 6 | 0% | 67% | 83% | 100% | 100% | 100% | 0.40 |
| kategori: Geçişler | 12 | 25% | 50% | 50% | 50% | 50% | 83% | 0.35 |
| kategori: Kayıt | 3 | 0% | 100% | 100% | 100% | 100% | 100% | 0.50 |
| kategori: Kontenjan | 9 | 78% | 100% | 100% | 100% | 100% | 100% | 0.89 |
| kategori: Mezuniyet | 12 | 67% | 75% | 83% | 83% | 83% | 83% | 0.73 |
| kategori: Takvim ve duyurular | 6 | 50% | 83% | 100% | 100% | 100% | 100% | 0.68 |
| kategori: Tez ve jüri | 9 | 100% | 100% | 100% | 100% | 100% | 100% | 1.00 |
| kategori: Tez yazımı | 6 | 100% | 100% | 100% | 100% | 100% | 100% | 1.00 |
| kategori: Tez önerisi ve TİK | 6 | 50% | 83% | 83% | 100% | 100% | 83% | 0.66 |
| kategori: Tezsiz YL ve dönem projesi | 3 | 100% | 100% | 100% | 100% | 100% | 100% | 1.00 |
| kategori: Yayın şartı | 12 | 50% | 83% | 100% | 100% | 100% | 100% | 0.70 |
| kategori: Özel durumlar | 3 | 67% | 100% | 100% | 100% | 100% | 100% | 0.83 |
| kategori: Özel programlar | 3 | 33% | 100% | 100% | 100% | 100% | 100% | 0.56 |
| kategori: Öğrenci affı | 3 | 0% | 0% | 0% | 67% | 67% | 100% | 0.11 |
| kategori: Öğrenim süreleri | 12 | 17% | 50% | 75% | 92% | 92% | 75% | 0.41 |
| kategori: İletişim | 3 | 33% | 100% | 100% | 100% | 100% | 100% | 0.61 |
| kategori: İzin ve ek süre | 24 | 79% | 96% | 96% | 96% | 96% | 96% | 0.88 |

Okuma: Hit@5 = gerekli kaynakların hepsinin ilk 5 sonuç arasında bulunma oranı (modele şu an 5 parça veriliyor). Kısmi@5 = en az bir gerekli kaynağın bulunma oranı; tek kaynaklı sorularda Hit@5 ile aynıdır. Hit@10 = 'parça sayısını artırsak ne kazanırız' sorusuna cevap verir.

## Kapsam dışı soruları ayırt etme (benzerlik eşiği)

- Kapsam içi sorgularda en iyi skor: ortanca 0.635, en düşük 0.428
- Kapsam dışı sorularda en iyi skor: ortanca 0.583, en yüksek 0.651
- **Önerilen eşik: 0.6** (dengeli doğruluk %74); config.yaml'daki şu anki değer: 0.5

| ID | kapsam dışı soru | en iyi skor | en yakın parça |
|---|---|---|---|
| K013 | itü de yüksek lisans kontenjanları nedir | 0.651 | BEL-TezsizYLKontenjan |
| K003 | Lisans öğrencisiyim, çift anadal başvurusu için not ortalama | 0.646 | Lisansustu basvuru kilavuzu [bilgi_belge] |
| K018 | lisans diplomamı kaybettim, yenisini nasıl alırım | 0.598 | DUY-27588 |
| K012 | fenerbahçe yüksek lisans programının kontenjanı nedir | 0.591 | BEL-TezliYLKontenjan |
| K006 | Bana bilgisayar mühendisliğinde bir tez konusu önerir misin? | 0.575 | Başvuru Yapabilecek Programlar [bilgi_belge] |
| K007 | Yapay zekâ alanında hangi dergiler Q1? | 0.529 | MEV-MakaleTez Md.4 |
| K011 | hangi takımlısın | 0.416 | BEL-TezliYLKontenjan |
| K002 | Bugün yemekhanede ne var? | 0.405 | Fen Bilimleri Enstitüsü Lisansüstü Programlar İletişim Bilgi |

Not: Benzerlik eşiği tek başına yeterli olmayabilir; dil modeline verilen 'bağlamda yoksa bilmiyorum de' talimatı ikinci savunma hattıdır.

## İlk 5'te tam bulunamayan sorgular

Biçim: beklenen kaynak (madde) → ilk 5 sonuç. 'grup sıraları' her gerekli kaynağın ilk 10'daki sırası ('-' = ilk 10'da yok).

- **S003** (alternatif 2) Doktorada azami süre ne kadar?  
  beklenen: UUE-2026 (6) · grup sıraları: 10  
  bulunan: BEL-DersKayitDikkat-2026G | BEL-DersKayitDikkat-2026G | BEL-DersKayitDikkat-2026G | BS-Doktora | BS-Doktora
- **S005** (ana) Kaydımı nasıl dondururum?  
  beklenen: UUE-2026 (42) · grup sıraları: -  
  bulunan: BEL-KayitSilmeKilavuzu | 2026-2027 Eğitim Öğretim Yılı Güz Yarıyılı Lisansüstü Programlarımızın [duyuru] | 2026-2027 Güz Yarıyılı Lisansüstü Programları için 3. Tur Yedek Kayıt  [duyuru] | 2026-2027 Güz Yarıyılı Lisansüstü Programları için 1. Tur Yedek Kayıt  [duyuru] | 2026-2027 Güz Yarıyılı Lisans
- **S018** (alternatif 2) Bilimsel etik dersinden geçmek için kaç almam gerekiyor?  
  beklenen: UUE-2026 (22, 23) · grup sıraları: 6  
  bulunan: UUE-2026 Md.19 | BS-Doktora | DUY-27672 | Tezli Yüksek Lisans [bilgi_sayfa] | BS-TezsizYL
- **S031** (alternatif 1) TİK toplantıları ne sıklıkla yapılıyor?  
  beklenen: UUE-2026 (33) · grup sıraları: 8  
  bulunan: BS-Doktora | UUE-2026 Md.34 | UUE-2026 Md.39 | Tez İzleme İşlemleri Kılavuzu [bilgi_belge] | BS-Doktora
- **S038** (ana) Mezun olmak için genel not ortalamam en az kaç olmalı?  
  beklenen: UUE-2026 (40) · grup sıraları: -  
  bulunan: Lisansustu basvuru kilavuzu [bilgi_belge] | Lisansustu basvuru kilavuzu [bilgi_belge] | 2026 2027 ek yerlestirme guz aday degerlendirme jurisi [bilgi_belge] | BS-GenelBasvuru | Lisansustu basvuru kilavuzu [bilgi_belge]
- **S038** (alternatif 2) Doktoradan mezun olmak için ortalama kaç olmalı?  
  beklenen: UUE-2026 (40) · grup sıraları: -  
  bulunan: BS-Doktora | BEL-DersKayitDikkat-2026G | Doktora Programları [bilgi_sayfa] | Doktora Programları [bilgi_sayfa] | Lisansustu basvuru kilavuzu [bilgi_belge]
- **S053** (ana) Daha önce aldığım dersleri saydırabilir miyim?  
  beklenen: UUE-2026 + FBE Formlar sayfası (27) · grup sıraları: 1 ; -  
  bulunan: UUE-2026 Md.27 | UUE-2026 Md.27 | UUE-2026 Md.25 | UUE-2026 Md.25 | Ders Saydırma Formu [bilgi_belge]
- **S053** (alternatif 1) Ders saydırma başvurusu ne zamana kadar yapılır?  
  beklenen: UUE-2026 + FBE Formlar sayfası (27) · grup sıraları: 1 ; -  
  bulunan: UUE-2026 Md.27 | UUE-2026 Md.27 | Ders Saydırma Formu [bilgi_belge] | BS-ShiningStar-Guncel | DUY-27681
- **S053** (alternatif 2) Yatay geçişle geldim, eski derslerimden kaç tanesi sayılır?  
  beklenen: UUE-2026 + FBE Formlar sayfası (27) · grup sıraları: 1 ; -  
  bulunan: UUE-2026 Md.27 | UUE-2026 Md.27 | Lisansüstü Programlara Yatay Geçiş [bilgi_sayfa] | UUE-2026 Md.12 | UUE-2026 Md.19
- **S054** (ana) Lisans öğrencisiyken yüksek lisans dersi alabilir miyim?  
  beklenen: UUE-2026 + FBE Formlar sayfası (17, 19, 7) · grup sıraları: 2 ; -  
  bulunan: Shining Star Programı Kapsamında Lisansüstü Programlardan Ders Almak İ [duyuru] | UUE-2026 Md.17 | UUE-2026 Md.15 | BS-Doktora | DUY-27681
- **S054** (alternatif 1) Shining Star programı nedir, kimler katılabilir?  
  beklenen: UUE-2026 + FBE Formlar sayfası (17, 19, 7) · grup sıraları: 7 ; -  
  bulunan: Shining Star Programı Kapsamında Lisansüstü Programlardan Ders Almak İ [duyuru] | BEL-Senato-2025-12 | Shining Star Programı Kapsamında Yüksek Lisans Programlarına Başvurula [duyuru] | BS-ShiningStar-Guncel | 2025-2026 Bahar Dönemi Öncesinde Shining Star Programı Kapsamında Ders [bilgi_sayfa]
- **S054** (alternatif 2) 4. sınıftayım, lisansüstü ders alıp sonra yüksek lisansa sınavsız geçebilir miyim?  
  beklenen: UUE-2026 + FBE Formlar sayfası (17, 19, 7) · grup sıraları: 9 ; -  
  bulunan: Shining Star Programı Kapsamında Lisansüstü Programlardan Ders Almak İ [duyuru] | UUE-2026 Md.14 | BS-Doktora | BEL-DersKayitDikkat-2026G | UUE-2026 Md.13
- **S061** (alternatif 2) yeterlik başvurusu ne zaman başlıyor  
  beklenen: DUY-27672 + UUE-2026 / BS-Doktora (31) · grup sıraları: 1 ; 6  
  bulunan: DUY-27672 | Yabancı Uyruklu Öğrenci Adaylarımızın Dikkatine [duyuru] | DUY-27672 | BEL-DersKayitDikkat-2026G | DUY-27672
- **S066** (ana) Af başvuruları hakkında bilgi verir misin ?  
  beklenen: DUY-27642 + DUY-27669 (—) · grup sıraları: 1 ; -  
  bulunan: DUY-27642 | DUY-27642 | DUY-27642 | OBS Lisansüstü Başvuru Kılavuzu [bilgi_belge] | OBS Lisansüstü Başvuru Kılavuzu [bilgi_belge]
- **S066** (alternatif 1) öğrenci affından nasıl yararlanırım, kaydım silinmişti  
  beklenen: DUY-27642 + DUY-27669 (—) · grup sıraları: 1 ; 6  
  bulunan: DUY-27642 | DUY-27642 | UUE-2026 Md.Geçici 1 | DUY-27642 | BEL-KayitSilmeKilavuzu
- **S066** (alternatif 2) af başvurusu için hangi belgeler lazım, son tarih ne  
  beklenen: DUY-27642 + DUY-27669 (—) · grup sıraları: 1 ; 6  
  bulunan: DUY-27642 | DUY-27642 | DUY-27642 | OBS Lisansüstü Başvuru Kılavuzu [bilgi_belge] | DUY-27603
- **S069** (alternatif 1) dersler kolaymış, yüksek lisansı erken bitirebilir miyim  
  beklenen: UUE-2026 (25, 6) · grup sıraları: 9  
  bulunan: BEL-DersKayitDikkat-2026G | UUE-2026 Md.17 | UUE-2026 Md.19 | BEL-DersKayitDikkat-2026G | UUE-2026 Md.27
- **S073** (ana) Bilgisayar mühendisliği yüksek lisans mezunuyum. Doktorada yapay zeka bölümünde yapmak istiyorum. Bilimsel hazırlık zorunlu olur mu bana ?  
  beklenen: UUE-2026 + BS-DoktoraProgramlari (24) · grup sıraları: 1 ; -  
  bulunan: UUE-2026 Md.24 | UUE-2026 Md.24 | BS-Doktora | Lisansustu basvuru kilavuzu [bilgi_belge] | Tezli Yüksek Lisans [bilgi_sayfa]
- **S073** (alternatif 1) bilgisayar mühendisliği YL bitirdim, yapay zeka doktorasına başvurursam bilimsel hazırlık okur muyum  
  beklenen: UUE-2026 + BS-DoktoraProgramlari (24) · grup sıraları: 1 ; -  
  bulunan: UUE-2026 Md.24 | UUE-2026 Md.24 | Başvuru Yapabilecek Programlar [bilgi_belge] | Başvuru Yapabilecek Programlar [bilgi_belge] | Başvuru Yapabilecek Programlar [bilgi_belge]
- **S073** (alternatif 2) yapay zeka doktora programı var mı, bilgisayar mühendisliği YL mezunu olarak başvurabilir miyim  
  beklenen: UUE-2026 + BS-DoktoraProgramlari (24) · grup sıraları: - ; -  
  bulunan: Başvuru Yapabilecek Programlar [bilgi_belge] | Başvuru Yapabilecek Programlar [bilgi_belge] | Başvuru Yapabilecek Programlar [bilgi_belge] | Başvuru Yapabilecek Programlar [bilgi_belge] | Personel [bilgi_sayfa]
- **S075** (ana) bilgisayar mühendisliği yüksek lisans programında alan içi hangi bölümlerdir  
  beklenen: BS-LisansustuBasvuru / UUE-2026 (24, 7) · grup sıraları: -  
  bulunan: BEL-TezliYLKontenjan | BEL-DrKontenjan | Başvuru Yapabilecek Programlar [bilgi_belge] | BEL-TezliYLKontenjan | BEL-TezliYLKontenjan
- **S075** (alternatif 1) hangi bölüm mezunları bilgisayar mühendisliği YL'ye alan içi başvurabilir  
  beklenen: BS-LisansustuBasvuru / UUE-2026 (24, 7) · grup sıraları: 10  
  bulunan: OBS Lisansüstü Başvuru Kılavuzu [bilgi_belge] | Başvuru Yapabilecek Programlar [bilgi_belge] | Başvuru Yapabilecek Programlar [bilgi_belge] | Başvuru Yapabilecek Programlar [bilgi_belge] | BEL-TezsizYLKontenjan
- **S090** (ana) kapanan dersler ne zaman ve nereden ilan ediliyor  
  beklenen: BEL-DersKayitDikkat-2026G + BEL-DersKayitTakvimi (—) · grup sıraları: 1 ; -  
  bulunan: BEL-DersKayitDikkat-2026G | DUY-27681 | DUY-27675 | BEL-KapananDersler-2026G | BEL-KapananDersler-2026G
- **S090** (alternatif 1) açılmayan derslerin listesi ne zaman çıkıyor  
  beklenen: BEL-DersKayitDikkat-2026G + BEL-DersKayitTakvimi (—) · grup sıraları: 2 ; -  
  bulunan: DUY-27675 | BEL-DersKayitDikkat-2026G | BEL-DersKayitDikkat-2026G | DUY-27669 | UUE-2026 Md.17
- **S090** (alternatif 2) dersim kapandı mı nereden öğrenirim  
  beklenen: BEL-DersKayitDikkat-2026G + BEL-DersKayitTakvimi (—) · grup sıraları: 1 ; -  
  bulunan: BEL-DersKayitDikkat-2026G | DUY-27681 | DUY-27675 | BEL-KapananDersler-2026G | BEL-KapananDersler-2026G
- **S132** (alternatif 2) danışmanım kabul etti, şimdi ne yapmam lazım  
  beklenen: BEL-DanismanOneriKilavuzu / BEL-DersKayitDikkat-2026G (—) · grup sıraları: 6  
  bulunan: BS-Doktora | UUE-2026 Md.32 | BEL-DanismanDegisiklikKilavuzu | Doktora Yeterlik Kılavuzu [bilgi_belge] | BEL-DanismanDegisiklikKilavuzu
- **S183** (ana) tezli yüksek lisansta derslerimi bitirdim ama ortalamam 2.30, ne olur  
  beklenen: UUE-2026 (25, 40, 43) · grup sıraları: -  
  bulunan: Tezli Yüksek Lisans [bilgi_sayfa] | Tezli Yüksek Lisans [bilgi_sayfa] | BEL-DersKayitDikkat-2026G | Lisansustu basvuru kilavuzu [bilgi_belge] | Tezli Yüksek Lisans [bilgi_sayfa]

Ayrıntılar: veri/degerlendirme/retrieval_detay_kilitli_genisletme-yok.csv · özet: veri/degerlendirme/retrieval_ozet_kilitli_genisletme-yok.json
