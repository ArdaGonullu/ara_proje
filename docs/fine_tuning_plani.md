# Fine-Tuning Planı (RAFT + LoRA) — taslak v1

*28.11.2026. Dayanak: `docs/son_nokta_degerlendirmesi.md` (D41). Bu plan Arda ile birlikte gözden geçirilip güncellenecek.*

## 0. Amaç ve başarı ölçütü

**Amaç.** Model önüne konan kaynağı doğru kullanmayı öğrensin. Bilgi ezberletmek hedef değil. Son nokta değerlendirmesinde kalan hataların ~%75'inde doğru kaynak modelin önündeydi; fine-tuning bu "üretim hatası" payını hedefliyor.

**Başarı ölçütü (geliştirme kümesi, tam kör puanlama).**

| Ölçüt | Hedef |
|---|---|
| Normal / katı puan | Şu an **83,1 / 60,2** → hedef **≥ 86 / ≥ 64** |
| Uydurma (U) | Şu an 0 → **0 kalmalı** |
| Kapsam dışı "Kısmen"ler | Şu an 6 → **≤ 1** |
| Hız | Cevap süresi en fazla **%5** kötüleşebilir (asistan kafası kabul oranı da ölçülecek) |
| Kilitli küme | Aynı yönde iyileşme. Asıl ilgi: **hocanın sorularındaki** değişim (şu an 69,4 / 38,9) |

## 1. Hedef davranışlar
Son nokta değerlendirmesindeki 56 hatadan çıkarıldı. Parantez içinde hatanın türü ve sayısı var.

1. **Koşulları eksiksiz aktarmak** (eksik koşul, 16). Program türüne göre ayrım (YL / doktora; lisans ya da YL derecesiyle kabul). "Birlikte gerekir" ile "biri yeterli" ayrımı.
2. **Doğru maddeye odaklanmak** (konu kayması, 10). Kaynak öndeyken komşu konuyu anlatmamak.
3. **Kapsam dışı sorularda doğru davranmak** (9). "Bu konu Enstitünün kapsamı dışında" deyip doğru birimi (SKS, Öğrenci İşleri, Uluslararası İlişkiler…) göstermek.
4. **Doğru sayı ve kural** (yanlış bilgi, 7). Tablodaki doğru satırı ve dönemi seçmek.
5. **Zaman** (4 + eski kural 3). Geçmiş duyuruyu geçmiş gibi sunmak, eski kural ile güncel kuralı ayırmak.
6. **Gereksiz ret yapmamak** (4). Belirsiz sorularda netleştirmek ya da durumları ayırarak cevaplamak.
7. **Gerçek kullanıcı üslubuna dayanıklılık.** Kısa, belirsiz, yazım hatalı, senaryo biçiminde sorular. Hocanın sorularında puan 15 düşüyor.

## 2. Yöntem
- **RAFT (Retrieval-Augmented Fine-Tuning).** Eğitim örneği, sistemin çalışırken gördüğünün birebir aynısı:
  - Girdi: sistem talimatı (v1kt) + **bizim arama hattımızın getirdiği parçalar** + soru.
  - Hedef çıktı: kaynağa dayalı, koşulları eksiksiz cevap.
  - Örneklerin bir kısmında doğru parça bilerek çıkarılır, model "kaynaklarda yok" demeyi öğrenir.
- **QLoRA.** Taban model 4-bit dondurulur, yalnızca küçük LoRA matrisleri eğitilir.
  - Başlangıç ayarları: r = 16, alpha = 16–32, öğrenme hızı 1e-4–2e-4, 2 tur.
  - Kayıp yalnızca cevap tokenları üzerinden hesaplanır.
  - En uzun dizi ~4.096 token (girdilerimiz ortalama ~2.500).
- **Başlangıç modeli.** `google/gemma-4-e4b-it-qat-q4_0-unquantized`, yani **üretimdeki QAT modelinin sıkıştırılmamış kaynağı** (ayrıntı §5).
- **Araç ve ortam.** Unsloth, Kaggle Notebook (T4 / P100, haftada ~30 saat, oturum en fazla 12 saat). Yetmezse ücretli seçenek.
- **Titan'da eğitim yapılmaz:**
  - Unsloth, Triton derleyicisine dayanıyor ve Triton Maxwell'i desteklemiyor.
  - PyTorch'un Maxwell destekleyen son sürümü 2.14.
  - Bellek yetersiz.
  - **Titan yalnızca çalıştırma ve değerlendirme için kullanılır.**

## 3. Eğitim verisi

**Hedef:** ~2.000 örnek (eğitim %90 / doğrulama %10). Doğrulama payı üretilen veriden ayrılır, geliştirme kümesinden değil.

| Tür | Pay | Öğrettiği |
|---|---|---|
| Normal kapsam içi (doğru parça bağlamda) | ~%55 | Davranış 1, 2, 4 |
| Yanıltıcı komşu parçası bol | ~%10 | Davranış 2 |
| Doğru parça çıkarılmış | ~%10 | "Kaynaklarda yok"; uydurmamak |
| Kapsam dışı | ~%10 | Davranış 3 |
| Tarihli duyuru / eski kural | ~%10 | Davranış 5 |
| Belirsiz soru (netleştirme ya da durum ayırma) | ~%5 | Davranış 6 |

**Soru üslubu (bilinçli çeşitlilik):**
- Kısa ve belirsiz ("sınav ne zaman olacak").
- Yazım hatalı, günlük dil.
- Senaryo ("yakında doğum yapacağım, dondurabilir miyim?").
- Resmî.
- Çok parçalı.
- Mevzuat dilinden uzak ifadeler.

Hocanın sorularının **özelliklerinden** yararlanılır: kolay soru yok, uzun ve çok koşullu beklenen cevap, belirsiz ve zamana bağlı sorular. Kilitli kümenin kendi soruları **kesinlikle kullanılmaz**.

**Üretim hattı:**
1. **Konu planı.** Parça envanterinden kategori × belge türü kapsama matrisi çıkarılır. Geliştirme ve kilitli kümenin konularını da kapsar, ama farklı sorularla.
2. **Soru üretimi** (Claude).
3. **Sızıntı ayıklama.** Geliştirme ve kilitli kümedeki 225 soru ve onların alternatif ifadeleriyle bge-m3 benzerliği eşiğin üstünde olan her soru atılır.
4. **Bağlam.** Titan'da üretimdeki arama hattıyla getirilir (bge-m3 + BM25 + sözlük + reranker + dinamik parça). Eğitimde çalışma anındakiyle aynı dağılım görülsün diye.
5. **Cevap yazımı** (Claude). Doğru parçadan, v1kt kurallarına uygun: koşullar eksiksiz, kaynak gösterimi üretimdeki biçimde.
6. **Kontrol.**
   - İkinci bir ajan her cevabı kaynakla karşılaştırır (uydurma, eksik koşul, yanlış madde).
   - Arda ve Defne rastgele ~50 örneğe bakar.
7. **Biçim.** Gemma 4 sohbet şablonu (üretimdeki `--jinja` şablonunun aynısı).

## 4. Aşamalar

| # | Aşama | Kim | Süre | Çıktı |
|---|---|---|---|---|
| F0 | Hesaplar: Kaggle (telefon doğrulaması → internet erişimi), Hugging Face (Gemma lisans onayı), danışmana bilgi | Arda | ½ gün | erişim |
| F1 | **Pilot (uçtan uca boru hattı testi):** 100 örnek, kısa eğitim, LoRA → GGUF, Titan'da QAT dosyası + `--lora` ile çalıştırma, 30 soruluk hız ve duman testi | Claude (defter + betik), Arda (çalıştırma) | 1 gün | Boru hattı çalışıyor mu, hız etkisi ne |
| F2 | Veri üretimi (§3) | Claude; kontrol Arda + Defne | 2–4 gün | ~2.000 örnek |
| F3 | Eğitim (1–2 aday ayar) | Kaggle | 1–2 gün | LoRA adaptörleri |
| F4 | Dönüştürme: yol A (birleştir → Q4_0) ve yol B (ayrı LoRA) | Kaggle / Titan | ½ gün | GGUF dosyaları |
| F5 | Değerlendirme | Titan + Claude | 1 gün | Karar |

F5'in içeriği:
1. Geliştirme kümesi tam kör puanlama, en fazla 2–3 aday için.
2. Seçilen aday için kilitli küme (`--final`, ikinci ve son kullanım).
3. Hız ve asistan kafası kabul oranı.
4. Hata türü dağılımı (önce / sonra).

**Toplam:** ~1–1,5 hafta.

## 5. QAT dayanıklılığını korumak
- Eğitim GGUF dosyası üzerinde yapılamaz: GGUF çalıştırma biçimidir, 4-bit sayılarla gradyan hesaplanamaz. Bu yüzden eğitim, Google'ın **aynı QAT modelinin sıkıştırılmamış (16-bit) hâlinden** başlar. Model aynı, yalnızca son sıkıştırma adımı yapılmamış.
- **Yol B (önce denenir).**
  - Üretimdeki QAT GGUF dosyası **hiç değişmez**. LoRA, llama.cpp'ye ayrı bir eklenti olarak yüklenir (`--lora`).
  - Geri dönüş = eklentiyi kaldırmak.
  - Bedeli: çalışma anında ek küçük matris çarpımları, yani biraz yavaşlama (ölçülecek).
- **Yol A.**
  - LoRA ağırlıklara birleştirilir, sonra Q4_0'a sıkıştırılır.
  - Hız aynı kalır.
  - Risk: LoRA'nın getirdiği küçük değişiklikler Q4_0 yuvarlamasına göre eğitilmedi; QAT'ın dayanıklılığından bir miktar kayıp olabilir (D37'deki düz Q4_0'ın −2,2 puanını hatırlatır, ama LoRA değişikliği küçük olduğundan kaybın küçük olması beklenir).
  - Kör puanlamayla ölçülür.
- **Karar:** ikisi de ölçülür; kalite eşitse hızlı olan, değilse kaliteli olan seçilir.

## 6. Riskler ve önlemler

| Risk | Önlem |
|---|---|
| Gemma 4 E4B + Unsloth'ta bilinen sorun (KV paylaşımı, `use_cache=False` bozuk çıktı) | Unsloth güncel sürümü; pilotta çıktı kontrolü |
| llama.cpp'de Gemma 4 LoRA eklentisi desteği (katman başı gömmeler) | Pilotta doğrulanır; olmazsa yol A |
| Asistan kafasının kabul oranı düşer (MTP başı tabana göre eğitilmiş) | Ölçülür; gerekirse ayar taraması |
| Model üsluba aşırı uyar, genel yetenek bozulur | Küçük r, 2 tur, doğrulama kaybı izlenir, kapsam dışı ve genel sorular ölçülür |
| Geliştirme kümesine dolaylı aşırı uyum | Geliştirme kümesinde en fazla 2–3 aday ölçülür; nihai sayı kilitli küme |
| Kaggle kotası | Pilot küçük; yetmezse ücretli |
| Üretilen veride hata (Claude'un yanlış cevabı modele öğretilir) | İkinci ajan kontrolü + insan örneklem kontrolü; şüpheli örnek atılır |

## 6b. F1 pilotundan öğrenilenler (28–29.11, D42–D44)
- **Ortam:** Eğitim için en az **L4** (Colab Pro) gerekli. T4'te Unsloth Gemma 4'ü float32'ye zorluyor ve bellek yetmiyor. Uzun örnekler **atılmaz ve kırpılmaz** (kırpılan kaynak, modele uydurmayı öğretir).
- **Şablon:** Eğitim girdisi "düşünme kapalı" şablonla üretilir (`<|think|>` işareti yok); tamamlanma = cevap + `<turn|>`. HF tokenizer BOS eklemiyor, defter elle ekler (token sayısı llama.cpp ile birebir).
- **Tarih:** Her örnekte "bugün", indeksteki en yeni belgeden sonra olmalı.
- **Yol B (ayrı LoRA):** Çalışıyor ama %11 yavaş → üretim için uygun değil.
- **Yol A (göm → Q4_0):** Google'ın Q4_0 dosyası birebir yeniden üretilebiliyor (665/666 tensör aynı). Birleşik model tabanla aynı hızda. Bilinen eksik: `per_layer_model_proj` Google dosyasından kopyalanacak.
- **Açık soru:** Q4_0 yuvarlaması LoRA'nın etkisini ne kadar azaltıyor? F5'te Yol A ve Yol B, geliştirme kümesinde kör puanlamayla karşılaştırılacak. A belirgin kötü çıkarsa seçenekler: daha güçlü eğitim (daha çok adım / daha yüksek öğrenme hızı), Q4_0'ı hesaba katan eğitim, ya da daha az modüle LoRA ile Yol B.
- **Süre:** L4'te 68 örnek 2 tur 7,7 dk → ~2.000 örnek için kabaca 3–4 saat. Yol A dönüşümü ~1 saat.

## 7. Notlar
- **Dondurulmuş taban sistem korunur.** QAT GGUF + mevcut ayarlar dokunulmadan kalır. Defne'nin ve Arda'nın soruları ne zaman gelirse önce bu tabanla, sonra fine-tuning'li sistemle ölçülür. Soruların fine-tuning'den önce gelmesi **gerekmez**; yeter ki eğitim verisine girmesinler.
- **İndirmeler.** Kaggle'daki indirmeler (QAT kaynak modeli ~16 GB, Unsloth) Kaggle içinde kalır. Titan'a yalnızca LoRA / GGUF çıktıları gelir, her biri Arda'nın onayıyla.
