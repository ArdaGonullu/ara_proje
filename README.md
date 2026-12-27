# FBE Mevzuat Asistanı

Yıldız Teknik Üniversitesi Fen Bilimleri Enstitüsü (FBE) öğrencilerinin idari sorularını, enstitünün kendi belgelerine dayanarak Türkçe cevaplayan ve her bilginin kaynağını gösteren bir soru-cevap sistemi. İnternetteki bir yapay zekâ servisine bağlı değildir; 2015 model tek bir ekran kartında çalışır.

BLM3010 Bilgisayar Projesi, Aralık 2026. Hazırlayanlar: Şerif Arda Gönüllü ve Defne Yıldız. Danışman: Doç. Dr. Hamza Osman İlhan.

## Hangi sorunu çözüyor?

Bir yüksek lisans öğrencisi "Kaydımı nasıl dondururum?" diye merak ettiğinde cevap bir yerlerde yazılıdır, ama nerede? Yönetmelik, usul ve esaslar, kılavuzlar, duyurular ve program sayfaları yüzlerce belgeye dağılmış durumda. Üstelik mevzuatta "dondurmak" diye bir kelime yoktur, konu "izin" başlığı altındadır.

ChatGPT gibi genel bir modele sormak da çözüm değildir. Bu modeller enstitünün kurallarını bilmez ve bilmediğinde inandırıcı bir cevap uydurabilir. Bizim sistemimiz önce ilgili belgeyi bulur, sonra yalnızca o belgeye bakarak cevap yazar.

![Web arayüzü](docs/arayuz.png)

Sistemin verdiği cevaplardan bir örnek:

> **Soru:** jüri tezimi savunmaya bile almadan başarısız sayabilir mi
>
> **Cevap:** Evet, tez savunma sınavına alınmadan önce jüri tezinizi başarısız sayabilir: tezin bilimsel olarak savunmaya uygun olmadığının veya yayınların tez çalışmasından üretilmediğinin oy çokluğu/oy birliği ile tespit edilmesi durumunda öğrenci tez savunma sınavına alınmayarak başarısız sayılır [1]. Bu durum ayrıntılı bir tutanakla Anabilim/Anasanat Dalı Başkanlığı aracılığıyla Enstitüye iletilir [1].
>
> **[1]** Lisansüstü Eğitim ve Öğretim Yönetmeliği Uygulama Usul ve Esasları, Madde 30

## Nasıl çalışıyor?

```mermaid
flowchart LR
    subgraph hazirlik["Hazırlık (belgeler değişince)"]
        A[Enstitü sitesi] --> B[İndir ve temizle] --> C[Parçalara böl] --> D[(Arama dizini<br>951 parça)]
    end
    subgraph cevap["Her soruda"]
        S[Soru] --> E[Hibrit arama<br>10 aday] --> F[Yeniden sıralama] --> G{Yeterince<br>ilgili mi?}
        G -- hayır --> H[Kapsam dışı mesajı]
        G -- evet --> I[İnce ayarlı<br>dil modeli] --> J[Kaynaklı cevap]
    end
    D -.-> E
```

1. **Belgeler hazırlanır.** Enstitü sitesindeki mevzuat, bilgi sayfaları, kılavuzlar ve duyurular indirilip temizlenir. 332 belge, her biri tek bir konuyu anlatan 951 kısa parçaya bölünür.
2. **Soru gelince arama yapılır.** Hem anlamca yakın hem de aynı kelimeleri içeren parçalar aranır, en iyi 10 aday seçilir. Küçük bir sözlük öğrenci dilini mevzuat diline bağlar ("vize" → "yarıyıl içi değerlendirme").
3. **Adaylar yeniden sıralanır.** Başka bir model soruyla her parçayı birlikte okuyup puanlar. En iyi puan bile düşükse sistem konunun kapsam dışında olduğunu söyler, cevap uydurmaya çalışmaz.
4. **Cevap yazılır.** En uygun 2–5 parça dil modeline verilir. Model yalnızca bunlara dayanarak yazar ve her bilginin yanına kaynak numarası koyar.

### Terimler

| Terim | Ne demek? |
|---|---|
| Dil modeli | Metin yazan yapay zekâ. Burada Google'ın herkese açık Gemma 4 E4B modeli kullanılıyor. |
| RAG | "Önce bul, sonra yaz" yöntemi. Model cevabı ezberinden değil, o an önüne konan belgeden yazar. |
| Embedding | Bir metnin anlamını sayılarla ifade etmek. Anlamı yakın metinlerin sayıları da yakın olur, böylece anlama göre arama yapılır. |
| BM25 | Kelime eşleşmesine dayanan klasik arama. "ALES", "F0" gibi kısa terimlerde anlam aramasından iyidir. |
| İnce ayar | Hazır bir modeli örneklerle eğitip davranışını değiştirmek. Burada bilgi öğretmek için değil, soruya nasıl cevap verileceğini öğretmek için kullanıldı. |
| LoRA | İnce ayarı küçük bir ek parçayla yapan, tek ekran kartına sığan yöntem. |
| Niceleme (4 bit) | Modeli sıkıştırmak. Bellekten yer kazandırır ve hızlandırır. |

RAG ile ince ayarın birlikte kullanılmasının sebebi şudur: mevzuat sık değişir, bu yüzden **bilgi** belgelerde durmalıdır. Eksik bilgi karşısında ne yapılacağı, koşulların nasıl aktarılacağı gibi **davranışlar** ise örnekle öğretilir.

## Sonuçlar

| Ne ölçüldü? | Sonuç |
|---|---|
| Belge verilmeden, modelin kendi bilgisiyle doğruluk | %9,3 |
| Aynı model, RAG ile | %78,9 |
| Doğru belgenin ilk 5 sonuçta bulunması | %67 → %88 |
| İnce ayar, gerçek öğrenci sorularında (90 soru) | %51,7 → %68,3 (p = 0,002) |
| İnce ayar, test setinde | anlamlı fark yok |
| Cevap süresi (ortanca) | ilk kelime 3,4 sn, tamamı 6,9 sn |
| Kapasite | dakikada 8,5 cevap |

En büyük katkıyı RAG sağladı. İnce ayar ise gerçek öğrencilerin uzun, kişisel ve kaynaklarda yalnızca kısmen cevabı olan sorularında işe yaradı. Karşılaştırma puanlarını kendiniz hesaplayabilirsiniz, kurulum gerekmez:

```bash
python src/sonuc_tablosu.py
```

Cevaplar, hangi sistemden geldiği gizlenerek bir dil modeline puanlatıldı. Yöntemin ayrıntısı ve bütün deneyler [final raporunda](docs/final_rapor.pdf) ve [deney kaydında](docs/deney_kaydi.md).

### Sınırlılıklar

- Puanların insan değerlendirmesiyle uyumu henüz ölçülmedi.
- Danışmanımızın yazdığı 17 zor soruda doğruluk daha düşük: %61,8 (diğer sorularda %86,7).
- Model bazen doğru hükmü verip bir koşulu atlayabiliyor. Bu yüzden cevaplar bağlayıcı değildir, sayfada da böyle yazar.
- Sunucu soruları sırayla cevaplar. Aynı anda çok soru gelirse bekleme uzar.

## Klasörler

| Klasör | İçinde ne var? |
|---|---|
| [`src/`](src) | Sistemin kendisi: belge toplama, arama, cevap üretimi, ince ayar verisi, değerlendirme |
| [`web/`](web) | Kullanıcının gördüğü site ve giriş, kayıt, güvenlik işleri |
| [`sunucu/`](sunucu) | Laboratuvar sunucusunda kurulum ve çalıştırma betikleri |
| [`egitim/`](egitim) | İnce ayarın yapıldığı Colab defterleri |
| [`test_seti/`](test_seti) | 225 soruluk test seti |
| [`veri/`](veri) | Belge parçaları ve soru bazında sonuçlar |
| [`docs/`](docs) | Final raporu, deney kaydı, literatür taraması |
| `config.yaml` | Bütün ayarlar, her birinin neden seçildiği yanında yazar |

Kodu ilk kez inceliyorsanız önce `src/06_sor.py` dosyasına bakın: bir sorunun cevaba dönüştüğü yer orası.

## Kendi bilgisayarında dene

Python 3.9 veya üstü ve [Ollama](https://ollama.com) yeterli. Belgeler hazır parçalar hâlinde depoda durduğu için siteyi yeniden taramak gerekmez.

```bash
git clone https://github.com/ArdaGonullu/ara_proje.git
cd ara_proje
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

ollama pull bge-m3            # arama modeli
ollama pull gemma4:e4b        # cevap modeli

python src/05_indeks.py       # arama dizinini kurar (bir kez)
python src/06_sor.py --model gemma4:e4b --soru "Tezli yüksek lisansın süresi ne kadar?"
```

Bu kurulum raporda ölçülen sistemin sade hâlidir: ince ayarlı model ve yeniden sıralama sunucusu olmadan çalışır, sonuçlar bu yüzden biraz farklıdır. Tam kurulum için [`sunucu/`](sunucu) klasörüne bakın.

## Tüm çalışma nerede?

Burada yalnızca sistemi anlamak ve çalıştırmak için gerekenler var. Bütün deney betikleri, ara sonuçlar, model cevapları, puanlamalar ve ince ayar verisi **[`arsiv` etiketinde](https://github.com/ArdaGonullu/ara_proje/tree/arsiv)** duruyor. Oradaki `ARSIV.md` neyin nerede olduğunu anlatır.

Öğrencilerin enstitüye yazdığı mesajların kendisi hiçbir sürümde yoktur, çünkü bu mesajlar gerçek kişilere ait. Arşivde yalnızca onlardan ayıklanan, ad ve iletişim bilgisi içermeyen sorular bulunur.
