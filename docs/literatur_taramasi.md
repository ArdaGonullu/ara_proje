# Literatür Taraması: Türkçe Mevzuat Soru-Cevap Sistemi (BLM3010)

*Hazırlanma tarihi: 26 Kasım 2026. Ara Rapor-2'deki "yöntem gerekçesi" ve kaynakça bölümleri ile önümüzdeki deney planı için hazırlandı.*

**Yöntem notu.** Bu taramadaki her kaynak web araması ile bulundu ve en azından özeti okundu. Her kaynağın yanında okuma düzeyi yazıyor. "Tam metin (ilgili bölümler)" ibaresi, makalenin tam metninin açıldığı ve bizi ilgilendiren bölümlerinin (yöntem, deney düzeni, ilgili tablolar) okunduğu anlamına geliyor. Bu ibare makalenin baştan sona okunduğu anlamına gelmiyor. Sayısal sonuçlar yalnızca kaynakta açıkça yazıyorsa aktarıldı. Bir konferansın kabul bilgisi doğrulanamadıysa kaynak "arXiv ön baskısı" olarak verildi. **"Bizim tahminimiz"** diye işaretlenen sayılar literatürden alınmadı; kendi ölçümlerimizden (ör. prefill hızı yaklaşık 670 token/sn, cevap yazma hızı yaklaşık 46 token/sn) yapılmış kaba hesaplar.

Aktarılabilirlik ölçeği: **Doğrudan uyar** / **Dikkatli** (bulgunun yönü büyük olasılıkla geçerli ama büyüklüğü belirsiz) / **Uymaz**.

---

> **Doğrulama notu (26.11.2026, Claude):** Kaynakların bir kısmı ana oturumda bağımsız olarak yeniden kontrol edildi: [4] Cuconasu vd. 2025 (EMNLP 2025 ana konferansı, aclanthology 2025.emnlp-main.1422 — doğrulandı), [6] Adaptive-k (özet doğrulandı; token tasarrufu sabit k'ya değil tüm bağlama göre — 1. bölümdeki ifade buna göre düzeltildi), [14] Rana 2026 (%87,5 hazırlama hatası ve tek model Qwen2.5-7B-Instruct — doğrulandı; arXiv ön baskısı, hakemsiz), [40] RAGTurk (SIGTURK 2026, aclanthology 2026.sigturk-1.15 — kaydı doğrulandı). Diğer kaynaklar taramayı yapan ajanın okuma düzeyi notlarıyla verildi; rapora girecek olanların özetleri yine kontrol edilmeli.

## 1. Kısa özet: en önemli çıkarımlar ve önerilen deneyler (öncelik sırasıyla)

1. **Reranker aday sayısını kalıcı olarak 10'a indirin.** Kendi ölçümümüze göre 10, 20 ve 30 aday aynı başarıyı veriyor. Literatür de okuyucu modelin performansının aramanın kapsamından (recall) çok önce doyduğunu gösteriyor [1]. *Beklenen etki:* soru başına yaklaşık 1,0 sn kazanç, kalite değişmez. *Maliyet:* sıfır.
2. **Olumsuz talimatları tamamen kaldırın; istenmeyen cümleyi kodla silin.** "X'i ekleme" demek X'i akla getiriyor (priming). Bir 7B modelde ihlallerin %87,5'inin bu yolla oluştuğu gösterildi [14]. Olumsuz talimatlarda büyüyen modellerin daha kötü sonuç verdiği de raporlandı [12]. Bizim 157 cevabın 120'sinde görülen sorun bu etkinin tipik bir örneği. *Beklenen etki:* bu hata türü deterministik olarak sıfırlanır. *Maliyet:* çok düşük (bir düzenli ifade (regex) filtresi).
3. **Tarih hesabını tamamen koda taşıyın.** Küçük açık modellerin zaman çıkarımında insanlardan belirgin biçimde geride kaldığı gösterildi [20]. Eski belgeler bağlama girdiğinde de doğruluk ciddi biçimde düşüyor [22]. "X ay önce yayımlandı" notu yetmeyebilir, çünkü duyurunun **yayın tarihi** ile duyurudaki **etkinlik veya son başvuru tarihi** farklı şeyler. Kod, metindeki tarihi bugünle karşılaştırıp hazır bir etiket vermeli: "Bu duyurudaki son tarih (12.03.2025) GEÇMİŞTİR". *Beklenen etki:* zamanla ilgili hatalarda büyük azalma. *Maliyet:* düşük.
4. **Dinamik parça sayısını (adaptive-k) en az 2, en fazla 5 parça sınırıyla deneyin.** Puan dağılımındaki kırılmaya göre kesmenin sabit k ile aynı ya da daha iyi doğruluk verdiği, tüm bağlamı vermeye göre de 10 kata kadar daha az token kullandığı raporlandı; en iyi sabit k (sonradan seçilmiş) bazı durumlarda yine de daha iyi [6]. Yüksek puanlı ama yanlış parçaların (hard negatives / distracting passages) kaliteyi düşürdüğü de gösterildi [3][5]. *Beklenen etki (bizim tahminimiz):* ortalama 3 parçaya inilirse prefill yaklaşık 3,5 sn'den 2 sn'ye iner. Gereksiz parça da azaldığı için kalite aynı kalır ya da hafifçe artar. *Maliyet:* düşük (deney zaten sürüyor).
5. **Parçaları daha da kısaltmak (hipotez).** *Düzeltme (ana oturum):* mevzuat parçaları D22'den beri zaten en fazla 200 kelime (ortalama ~165 kelime); dolayısıyla "400'den 200'e inip prefill'i yarıya indirmek" kazancı zaten alınmış durumda. Bundan sonraki adım ancak 100-120 kelimelik parçalar + "en iyi parçanın aynı maddedeki komşusunu ekle" kuralı olabilir; bu, koşul ve istisnaların komşu parçada kalma riskini artırır ve ölçülmeden önerilemez. *Maliyet:* orta (yeniden parçalama + indeksleme + gemma koşusu).
6. **Talimatı az sayıda olumlu kurala indirin; örnekleri (few-shot) önbelleğe alınan sabit kısma koyun.** Talimat sayısı arttıkça uyumun düştüğü ve öne yazılan talimatların kayırıldığı gösterildi [15]. Bu, v2'deki 8-10 kuralın neden ters teptiğini açıklıyor. Örnekler modele içerikten çok biçim öğretiyor [16], bu yüzden kaynak gösterme ve cevap yapısı için uygunlar. *Maliyet:* düşük. Örnekler sistem talimatının sabit önekinde (prefix) kalırsa önbellekten okunur ve prefill maliyeti neredeyse sıfır olur [39].
7. **Değerlendirmeyi güçlendirin.** 40-50 soruluk bir alt kümeyi ikinci bir kişi kör puanlasın ve Cohen kappa raporlansın. Yüzde uyumun tek başına yanıltıcı olduğu, küçük yargıç modellerin hoşgörülü (lenient) davrandığı gösterildi [50]. Ayrıca 140 soruluk kümede tek bir sistemin %80 civarındaki başarısının %95 güven aralığı yaklaşık ±6-7 puan (bizim hesabımız). Birkaç puanlık farkları eşleştirilmiş testle doğrulayın. *Maliyet:* düşük (insan zamanı).
8. **Bağlam yeterliliğine dayalı üç kademeli cevap verin.** Reranker puanı yüksekse model cevap versin, orta düzeydeyse "belgelerde açıkça yer almıyor, ancak…" diye çekince koysun, düşükse reddetsin. Bağlamın yeterli olup olmadığına bakarak cevap vermemeyi seçmenin, verilen cevaplardaki doğru oranını artırdığı gösterildi [57]. Küçük açık modellerin bağlam yeterliyken bile uydurduğu ya da cevap vermediği de raporlandı [57]. CRAG'daki "hafif değerlendirici" fikrinin [56] bizdeki karşılığı zaten reranker. *Maliyet:* sıfır, yalnızca eşik ayarı.
9. **Contextual retrieval'ı ancak hata analizinden sonra deneyin.** Önce kaçan %14'lük sorulara bakın. Bu soruların parçaları bağlam eksikliği yüzünden ("bu madde kapsamında…" gibi göndermeler) kaçıyorsa, 565 parçaya bir kerelik model üretimi bağlam cümlesi eklemek uygun olur [26]. Bizim başlıklarımız bu kazancın yapısal kısmını zaten sağlıyor olabilir. Bunu ölçmenin ucuz yolu başlıksız bir indeksle ablasyon. *Maliyet:* sorgu anında sıfır, bir kerelik üretim saatler mertebesinde (bizim tahminimiz).
10. **İnce ayarı (LoRA) bilgi ezberletmek için değil, kaynak kullanma davranışını öğretmek için yapın.** Örnek yapısı RAFT tarzı olmalı: doğru parça + çeldirici parçalar + alıntılı gerekçe + [n] ile kaynak + "belgelerde yok" örnekleri [28]. Yeni bilgiyi ince ayarla öğretmenin uydurmayı artırdığı [29] ve bilgi eklemede RAG'ın ince ayardan üstün olduğu [30] gösterildi. *Maliyet:* yüksek (veri üretimi, Maxwell GPU'da eğitim). Bu adımı Ara Rapor-2'den sonraya planlayın.

**Gecikme hedefi (bizim tahminimiz; ana oturumda düzeltildi).** 1. ve 4. maddeler uygulanır ve cevap ~200 yerine ~130 tokenla sınırlanırsa: reranker ~1,0 sn + prefill ~2,7 sn (dinamik k ile girdi ~%24 kısalır; D32 ön analizi) + cevap yazma ~2,8 sn (~46 token/sn) ≈ **6,5 sn**. Cevabı kısaltmak eksiksizliği (koşul/istisna) düşürebileceği için ayrıca ölçülmeli.

---

## 2. Araştırma soruları

### 2.1. Bağlama verilecek parça sayısı: dinamik k, budama, sıkıştırma

**Ne biliniyor?**

- **Daha fazla parça her zaman daha iyi değil.** Liu vd. [1] açık alan soru-cevap deneyinde okuyucu modelin performansının aramanın kapsamından çok önce doyduğunu buldu. GPT-3.5-Turbo'da 20 yerine 50 belge vermek yalnızca yaklaşık %1,5, Claude-1.3'te yaklaşık %1 kazandırdı. Yazarlar ilgili belgeleri öne alan yeniden sıralamayı ya da listeyi kısaltmayı öneriyor, ancak bunları test etmiyor.
- **Ters U eğrisi ve zor çeldiriciler.** Jin vd. [3] (ICLR 2025) parça sayısı arttıkça kalitenin önce yükselip sonra düştüğünü gösterdi. Çalışılan modeller Gemma-7B, Gemma-2-9B, Mistral-Nemo-12B ve Gemini-1.5-Pro. Düşüşün ana nedeni, aramanın getirdiği "zor negatifler" (hard negatives), yani konuya yakın ama cevabı içermeyen parçalar. Güçlü yoğun arama modeli (e5) ile düşüş BM25'e göre daha dikti, çünkü çeldiricileri daha "ikna edici".
- **Yüksek puanlı çeldiriciler zararlı.** Cuconasu vd. [5] (SIGIR 2024) yüksek puanlı ama cevabı içermeyen parçaların doğruluğu düşürdüğünü gösterdi. Şaşırtıcı biçimde rastgele belge eklemek bazı düzenlerde doğruluğu %35'e kadar artırdı. Bu ikinci bulgu bizim için uygulanacak bir öneri değil, ama "ilgili görünen gürültünün" asıl tehlike olduğunu gösteriyor. Cuconasu vd. [4] ayrıca yoğun arama modellerinin ilk 10 sonucunda, sorguların %60'ından fazlasında en az bir "zor çeldirici" bulunduğunu raporladı (BGE + reranker için ortalama %65,53).
- **Puan dağılımına göre uyarlamalı k.** Taguchi vd. [6] "Adaptive-k" yönteminde benzerlik puanlarının dağılımındaki en büyük kırılma noktasından keserek parça sayısını her soru için ayrı seçti. Ek model çağrısı ya da eğitim gerekmiyor. Sabit k ile aynı ya da daha iyi doğruluğu, tüm bağlamı vermeye göre 10 kata kadar daha az tokenla elde ettiler. Okuyucu modeller büyüktü (GPT-4o, GPT-4o-mini, Gemini-2.5-Flash, Llama-4); embedding modelleri İngilizceydi.
- **Öğrenilmiş seçici.** Meng vd. [7] reranker'ın her parçayı ayrı puanlayıp sabit Top-K almasının çok adımlı sorularda yetersiz kaldığını savunuyor. LoRA ile ince ayar yapılmış Qwen2.5-7B'yi, gereken parça kümesini kendisi seçen bir "Dynamic Passage Selector" olarak eğittiler. Arama modeli BGE-M3, karşılaştırılan reranker'lardan biri de bizim kullandığımız bge-reranker-v2-m3. Sabit k ile değerlendirilen reranker'ların çoğunda en iyi ayar K=5 çıktı.
- **Sıkıştırma ve budama.** RECOMP [8] (ICLR 2024) getirilen belgeleri özetleyip orijinalin yaklaşık %6'sına kadar kısalttı ve az performans kaybı raporladı. Belgeler işe yaramıyorsa boş özet döndürerek bağlamı hiç eklememe ("selective augmentation") fikri bizim reddetme mekanizmamıza yakın. Provence [9] (ICLR 2025) reranker ile cümle düzeyinde budamayı tek bir DeBERTa modelinde birleştirdi. Budama oranı veri kümesine göre yaklaşık %50-80 arasında değişti ve performans kaybı "ihmal edilebilir" düzeyde kaldı. Ancak model **yalnızca İngilizce** veriyle eğitildi. Toplu (batch) 1'de üretimdeki hızlanma yaklaşık 1,2 kat. LLMLingua [10] (EMNLP 2023) istemleri (prompt) 20 kata kadar sıkıştırdı, ancak sıkıştırıcının kendisi de bir dil modeli çağrısı.
- Shi vd. [11] (ICML 2023) modellerin ilgisiz bağlamdan kolayca etkilendiğini gösterdi. Önerdikleri hafifletmelerden biri istemde "ilgisiz bilgiyi dikkate alma" demek.

**Bizim deneylerimizle ilişkisi.**
- Şu an denenen "en iyiden 3 puandan fazla geride kalanları at" kuralı, Adaptive-k'nın [6] basit bir sürümü. Literatür bu yönü destekliyor. Önerimiz bir **alt sınır** koymak (en az 2 parça), çünkü "koşul ve istisnaları yaz" kuralı tek başına eksiksizliği artırdı. İstisnalar çoğu zaman ikinci parçada duruyor. Raporlanması gerekenler: ortalama parça sayısı, prefill süresi ve eksiksizlik puanı (K/D oranı) birlikte.
- Reranker'da 10 = 20 = 30 aday sonucu Liu vd.'nin [1] doyma bulgusuyla tutarlı.
- Eşik değerini sabit bir sayı yerine göreli kırılmaya (en büyük ardışık puan farkı) göre seçen ikinci bir varyant denenebilir. Bu, Adaptive-k'nın [6] doğrudan uygulaması olur.
- Provence tarzı cümle budama Türkçe için hazır değil. Bizdeki karşılığı, parçaları reranker ile cümle ya da fıkra düzeyinde puanlamak olabilir. Bu da reranker çağrı sayısını artırır (bkz. 2.10).

**Aktarılabilirlik.** Dinamik k fikri: **doğrudan uyar** (eğitim yok, dil bağımsız). Sayısal kazanç miktarları: **dikkatli** (büyük modeller ve İngilizce veri). Provence, RECOMP ve LLMLingua'nın hazır modelleri: **uymaz** (İngilizce eğitimli, ek model çağrısı var).

---

### 2.2. Konum etkisi ("Lost in the Middle") ve parça sıralaması

**Ne biliniyor?**

- Liu vd. [1] (TACL 2024) 10, 20 ve 30 belgelik bağlamlarda ilgili bilginin başta ya da sonda olduğu durumda performansın en yüksek, ortada olduğu durumda belirgin biçimde düşük olduğunu gösterdi (U eğrisi). Modeller MPT-30B-Instruct, LongChat-13B, GPT-3.5-Turbo ve Claude-1.3'tü. En kötü durumlarda GPT-3.5-Turbo, 20-30 belgeyle, hiç belge verilmeyen koşulun (closed-book) altına düştü.
- Hsieh vd. [2] (Findings of ACL 2024) bu etkiyi modellerin içsel, U biçimli dikkat yanlılığına (attention bias) bağladı ve dikkat kalibrasyonuyla RAG'da 15 puana kadar iyileşme raporladı. Bu yöntem model içine müdahale gerektiriyor.
- Jin vd. [3] eğitimsiz bir "yeniden sıralama" (retrieval reordering) önerdi: en yüksek puanlı parçaları bağlamın başına ve sonuna, düşük puanlıları ortaya yerleştirmek (d1, d3, …, d4, d2 biçiminde).
- **Gerçekçi koşullarda etki küçük.** Cuconasu vd. [4] (EMNLP 2025) Llama-3.2-3B, Llama-3.1-8B, Qwen2.5-7B ve Llama-3.3-70B ile kontrollü düzende konuma bağlı 5 puana kadar fark buldu. Gerçekçi RAG düzeninde ise etki "marjinal" çıktı. k=5, BGE + reranker ve Qwen2.5-7B düzeninde karıştırma (71,00), en ilgili sıralama (71,73) ve en az çeldirici sıralama (70,80) arasındaki fark istatistiksel olarak anlamsızdı. Yazarlara göre karmaşık sıralama stratejileri rastgele karıştırmadan iyi değil.
- Anthropic'in istem rehberi [19] uzun belgeleri istemin başına, soruyu sona koymayı öneriyor ve bunun testlerinde kaliteyi %30'a kadar artırdığını belirtiyor. Bu öneri 20 bin token üzeri girdiler ve Claude modelleri için.

**Bizim deneylerimizle ilişkisi.** Bizim bağlamımız kısa: 5 parça, yaklaşık 2.300 token. Liu vd.'nin [1] deneylerindeki 10-30 belgelik bağlamlardan çok daha kısa. Bizim düzenimize en yakın kanıt (k=5, reranker, 3-8B modeller) Cuconasu vd. [4], ve bu çalışma sıralamanın marjinal olduğunu söylüyor. Bu yüzden sıralama deneyi **düşük öncelikli**. Yine de maliyeti sıfır olduğu için iki varyant tek bir koşuda denenebilir: (a) en iyi parça soruya en yakın konumda (ters sıra), (b) Jin vd.'nin [3] "sandviç" sırası. Dikkat edilecek nokta: sıra değişince [n] numaraları da değişir. Kaynak doğruluğu puanlamasında bunu hesaba katın. Asıl kazanç sıralamadan değil, çeldirici parçayı hiç vermemekten (2.1) gelecek gibi görünüyor.

**Aktarılabilirlik.** 3-8B modellerdeki bulgu [4]: **doğrudan uyar** (4B modelimizin boyut aralığında). Liu vd.'nin uzun bağlam bulguları: **dikkatli** (bizim bağlamımız kısa). Dikkat kalibrasyonu [2]: **uymaz** (llama.cpp ile model içine müdahale pratik değil).

---

### 2.3. Küçük modellerde talimat biçimi: kural listesi, örnekli talimat, olumsuz talimatlar

**Ne biliniyor?**

- **Talimat yoğunluğu.** IFScale [15] 20 modelde talimat sayısı arttıkça uyumun düştüğünü gösterdi. 500 talimatta en iyi öncü modeller bile %68'de kaldı. Model boyutu ve akıl yürütme yeteneği farklı bozulma biçimleriyle ilişkili çıktı. İstemde **önce yazılan talimatlar kayırılıyor**.
- **Olumsuz talimat ve ters ölçekleme.** Jang vd. [12] OPT ve GPT-3 ailelerinde (125M-175B) olumsuzlanmış istemlerde model büyüdükçe performansın düştüğünü (inverse scaling) gösterdi. Bu, az örnekli (few-shot) istemde ve ince ayarda da geçerliydi. Karşı bulgu olarak Vrabcová vd. [13] çok dilli bir doğal dil çıkarımı (NLI) veri kümesinde büyük modellerin olumsuzlamayı **daha iyi** işlediğini buldu ve olumsuzlama dayanıklılığının dile bağlı olduğunu raporladı. Yani literatür bu konuda tam uzlaşmış değil, ama iki çalışma da küçük modellerin olumsuzlamada zorlandığı yönünde birleşiyor.
- **"Pembe fil" etkisinin mekanizması.** Rana [14] Qwen2.5-7B-Instruct'ta yasaklanan kelimeyi istemde anmanın modeli o kelimeye hazırladığını (priming) gösterdi. İhlallerin %87,5'i bu "hazırlama hatası"ndan kaynaklandı. Yazarın önerileri yasaklı ifadeyi hiç anmamak, olumlu yeniden ifade etmek ve kritik uygulamalarda çıktıyı sonradan filtrelemek. Sınırlılık: tek bir 7B model ve tek kelimelik hedefler.
- **Pratik rehber.** Anthropic dokümantasyonu [19] "ne yapmaması gerektiğini değil, ne yapması gerektiğini söyleyin" ilkesini öneriyor. Örnek: "markdown kullanma" yerine "akıcı düzyazı paragraflarıyla yaz". Örnekler için önerileri gerçek kullanıma benzer, birbirinden farklı (istenmeyen kalıpların kopyalanmaması için) ve etiketle ayrılmış 3-5 örnek.
- **Örnekler neyi öğretir?** Min vd. [16] (EMNLP 2022) örneklerdeki doğru etiketlerin rastgele değiştirilmesinin sınıflandırmada performansı pek düşürmediğini gösterdi. Örnekler daha çok çıktı biçimini, etiket uzayını ve girdi dağılımını öğretiyor. Ponce ve Etchegoyhen [17] küçük (1-2B) ve çok dilli modellerde örnekli öğrenmenin (URIAL) talimat ince ayarı kadar güvenilir olmadığını, İngilizce dışında daha da zayıfladığını buldu. Lim ve Lim [18] ise basit biçim talimatlarında 3 örnek eklemenin istatistiksel olarak anlamlı kazanç vermediğini raporladı.
- **Biçim zorlaması akıl yürütmeyi bozabilir.** Tam vd. [58] (EMNLP 2024 Industry) JSON gibi katı biçim kısıtlarının akıl yürütme performansını düşürdüğünü, kısıt katılaştıkça kaybın arttığını gösterdi.

**Bizim deneylerimizle ilişkisi.**
- *v2'deki 8-10 kuralın ters tepmesi:* IFScale [15] ile tutarlı. Kurallar arttıkça her birine uyum düşüyor ve sondaki kurallar ihmal ediliyor. Öneri: en fazla 4-5 kural ve en önemlisi en başta.
- *"Bu cümleyi EKLEME" talimatının 157 cevabın 120'sinde tersine çalışması:* Rana [14] bu durumu birebir tarif ediyor; Jang vd. [12] de bunu destekliyor. Öneri: (1) cümleyi talimattan tamamen çıkarın, (2) kodda düzenli ifadeyle silin. Bu deterministik ve maliyetsiz. Kalıcı çözüm, davranışı ince ayarla öğretmek (2.6).
- *"Evet/Hayır ile başla" kuralının yanlış evet/hayır üretmesi:* Burada iki etki birleşiyor olabilir. (a) Model gerekçeyi okumadan önce karar vermeye zorlanıyor. Bu, biçim kısıtının akıl yürütmeyi bozduğu bulgusuyla [58] benzeşiyor, ancak bu bir analoji, doğrudan test edilmedi. (b) Mevzuat cevaplarının önemli bir kısmı koşula bağlı, ve ikili seçenek modeli yanlış bir kesinliğe itiyor. Öneri: üçüncü bir seçenek ekleyin ("Duruma göre değişir: …") ya da hükmü ilgili maddeyi aktardıktan sonra yazdırın.
- *"Koşul ve istisnaları da yaz" kuralının tek başına işe yaraması:* Olumlu, somut ve tek bir kural olması Anthropic rehberiyle [19] uyumlu. Bu kural korunmalı.
- *Few-shot deneyi:* Min vd.'ye [16] göre örneklerin asıl katkısı biçimde (kaynak gösterme biçimi, koşulların sunuluşu, kısa ve net hüküm) olacak. Doğru hükmü bulmaya katkıları sınırlı olabilir. İki örnek farklı türden seçilmeli: biri koşullu bir yönetmelik hükmü, biri kapsam dışı ya da "belgelerde yok" türü. Aksi halde model örneğin içeriğini kopyalayabilir [19]. Örnekleri sistem talimatının sabit kısmına koyun ki önbellekten okunsun (2.7).

**Aktarılabilirlik.** Talimat yoğunluğu ve olumsuz talimat bulguları: **doğrudan uyar** (dil bağımsız davranışlar; Rana'nın modeli bizimkine yakın boyutta). Few-shot bulguları: **dikkatli** (Türkçe ve 4B için doğrudan kanıt yok; Ponce ve Etchegoyhen [17] İngilizce dışında zayıflama gösteriyor).

---

### 2.4. Zaman çıkarımı ve zamana duyarlı RAG

**Ne biliniyor?**

- **Modeller zaman çıkarımında zayıf.** TimeBench [20] (ACL 2024) 10 görev ve yaklaşık 19 bin örnekle en iyi modelin (GPT-4) bile az örnekli düzende insanların 19,4 puan gerisinde olduğunu buldu. Fark olay temelli zaman çıkarımında 25,2 puana çıkıyor. Tarih aritmetiğinde GPT-4 insanla eşitken diğer modeller sembolik görevlerde belirgin biçimde düştü. Performans parametre sayısıyla kabaca log-doğrusal arttı. Açık modellerin zayıflığı soyut zaman anlayışı ve zaman ilişkisi modellemedeki sınırlılıklara bağlandı. Test of Time [21] sentetik verilerle aynı yönde zayıflıkları gösterdi.
- **Eski belge, çeldiriciden daha zararlı.** HoH [22] Wikipedia sürümlerinden üretilmiş yaklaşık 96 bin soru-cevap çiftiyle güncel belgelerin yanına eski sürümleri eklemenin yaygın modellerde performansı en az %20 düşürdüğünü gösterdi. Tek bir eski parça, altı çeldirici parçadan daha fazla zarar verdi. Yalnızca eski bilgi getirildiğinde modeller çoğunlukla **kendinden emin biçimde yanlış** cevap verdi. Embedding modelleri ve reranker'lar eski parçaları ilk 5'te %50'nin üzerinde oranla getirmeyi sürdürdü. Önemli bir uyarı: aramaya zaman ağırlığı eklemek, ilgili parçaların getirilmesini azalttı.
- **Sürümlü belgelerde zaman puanı.** TempRALM [23] aynı bilginin farklı tarihli sürümleri bulunan bir indekste anlamsal puana, sorgu tarihine yakınlığı ödüllendiren bir zaman puanı ekledi ve sorgudan sonraki tarihli belgeleri dışladı. Dar bir alanda (tenis maç kayıtları) tam eşleşmede büyük artışlar raporladı. Yazarlar genellemenin test edilmediğini belirtiyor.
- **Tarihleri istemde göstermek ve sıralamak.** FreshPrompt [24] (Findings of ACL 2024) her kanıtı kaynak, tarih, başlık ve metin parçasıyla veriyor ve kanıtları eskiden yeniye sıralayarak en yeniyi soruya en yakın konuma koyuyor. GPT-4 ile tarih sırası, rastgele sıraya göre 2,2 puana kadar daha iyi sonuç verdi (katı puanlamada 74,8'e karşı 72,4). Tarih gibi alanların çıkarılması doğruluğu %1'den az düşürdü.
- ChronoQA [25] Çince haber verisinde zamana duyarlı RAG'ı ölçtü. Basit bir "zaman filtresi" yöntemi çoğu metrikte düz RAG'dan kötü çıktı, ve çok belgeli sorular tek belgelilere göre belirgin biçimde zor.

**Bizim deneylerimizle ilişkisi.**
- *"Bugünün tarihi X" kuralına rağmen modelin geçmiş etkinliği gelecek gibi anlatması:* TimeBench [20] ile tutarlı. 4B bir modelden güvenilir tarih karşılaştırması beklenmemeli.
- *Şu an denenen "bu belge X ay önce yayımlandı" notu:* Doğru yönde bir adım (FreshPrompt [24] de tarihi kanıtın yanında veriyor), ama iki eksiği var. (1) Model "4 ay önce yayımlandı" bilgisinden duyurudaki etkinliğin geçip geçmediğini çıkarmak zorunda kalıyor; bu yine bir zaman çıkarımı. (2) Duyurularda kritik tarih yayın tarihi değil, **metindeki** son başvuru ya da etkinlik tarihi. Öneri: kodda duyuru metnindeki Türkçe tarih ifadelerini (ör. "12 Mart 2025", "12.03.2025") yakalayıp bugünle karşılaştırın ve parçanın başına kesin bir etiket ekleyin: "[DURUM: Bu duyurudaki tarih (12.03.2025) GEÇMİŞTİR]". Model artık hesap yapmaz, yalnızca etiketi aktarır.
- *Yönetmeliklerin eski ve yeni sürümleri:* HoH'a [22] göre tek bir eski parça bile çok zararlı, ve aramaya zaman ağırlığı eklemek ilgili parçaları kaybettirebiliyor. Bu yüzden ağırlıklandırma yerine **kesin kural** öneriyoruz: meta veride "yürürlükten kalktı / yerine geçen belge" bilgisi varsa, eski sürümü indeksten çıkarın ya da reranker'dan sonra kodla eleyin. Mülga (yürürlükten kaldırılmış) maddeler için ayrı bir etiket kullanın.
- Tarih bilgisini istemin sabit kısmına değil, değişken kısma (parçalarla birlikte) koyun. Aksi halde önbellek her gün geçersiz olur (2.7).

**Aktarılabilirlik.** Zaman çıkarımı zayıflığı: **doğrudan uyar** (küçük açık modellerde daha da belirgin [20]). HoH'un eski belge bulguları: **doğrudan uyar** (yönetmelik sürümleri ve süresi geçmiş duyurular aynı sorun). TempRALM'ın puan formülü: **dikkatli** (dar alan; HoH ağırlıklandırmanın zararını gösteriyor).

---

### 2.5. Contextual retrieval ve parçaya bağlam eklemek

**Ne biliniyor?**

- Anthropic [26] (Eylül 2024) her parça için Claude 3 Haiku'ya tüm belgeyi ve parçayı verip parçayı belge içinde konumlandıran 50-100 tokenlık kısa bir bağlam ürettirdi. Bu bağlamı hem embedding'den hem BM25 indeksinden önce parçanın başına ekledi. Kendi veri kümelerinde ilk 20'de bulunamama oranı şöyle değişti: temel düzende %5,7, bağlamlı embedding ile %3,7, bağlamlı BM25 eklenince %2,9, reranker da eklenince %1,9 (toplamda %67 azalma). Önbellek (prompt caching) sayesinde bir kerelik maliyet düşük tutuldu. Aynı yazıdaki iki öneri bizi ilgilendiriyor: bilgi tabanı 200 bin tokenın altındaysa RAG yerine her şeyi isteme koymak, ve 5-10 yerine ilk 20 parçayı modele vermek. Bu yazı hakemli bir makale değil, bir mühendislik blog yazısı.
- **Late chunking** [27] uzun bağlamlı bir embedding modelinin önce tüm belgeyi işlemesini, parçalara ayırmanın ise havuzlama (pooling) adımından hemen önce yapılmasını öneriyor. Böylece her parçanın vektörü çevresindeki metni de yansıtıyor ve dil modeli çağrısı gerekmiyor. bge-m3 8.192 tokena kadar girdi destekliyor [48], bu da yöntemi bizim için teknik olarak mümkün kılıyor. Makalede bge-m3'ün denenip denenmediğini doğrulamadık.
- RAGTurk [40] Türkçede "cross-encoder reranker + bağlam zenginleştirme (context augmentation)" düzeninin, en iyi sonuca (%85) çok yakın bir doğruluğu (%84,6) çok daha düşük maliyetle verdiğini raporladı.

**Bizim başlıklarımızdan farkı.** Bizim "Belge | Tür | Bölüm | Madde | Yayın tarihi" başlığımız **yapısal ve deterministik**: maliyetsiz, hatasız, ama parçanın içeriğini açıklamıyor. Anthropic'in bağlam cümlesi ise **içeriğe dayalı**: "Bu parça, X yönetmeliğinin tez savunma jürisinin oluşumunu düzenleyen maddesinin devamıdır; önceki fıkradaki 'süre' doktora yeterlik sınavına atıftır" gibi göndermeleri çözebiliyor. Mevzuatta parçaların büyük kısmı zaten madde bazında bağımsız olduğu için kazancın Anthropic'in raporladığından küçük olmasını bekliyoruz. Ayrıca Anthropic'in metriği ilk 20'de bulunamama oranı, bizimki Hit@5. Doğrudan karşılaştırılamaz.

**Bizim deneylerimizle ilişkisi.**
1. **Önce ablasyon:** Başlıksız bir indeksle Hit@5 ve MRR'ı ölçün. Raporda "başlığın katkısı" diye bir sayı vermek yöntem gerekçesini güçlendirir.
2. **Hata analizi:** Kaçan %14'lük soruların parçalarına bakın. Parça "bu madde", "yukarıda belirtilen" gibi göndermelerle mi başlıyor? Kaçışın nedeni sorudaki terimle belgedeki terimin farklı olması mı (eş anlamlı sözlük reranker'la etkisizdi)? Yoksa sorunun cevabı birden çok parçaya mı dağılmış?
3. Hata analizi bağlam eksikliğine işaret ederse, 565 parça için gemma4:e4b ile bir kerelik bağlam üretimi yapın. Bizim tahminimiz: parça başına birkaç saniye, toplamda bir saatin altında. Sorgu anında ek maliyeti yok. Üretilen cümleler yalnızca arama indeksine eklenmeli, cevap modeline verilen metne eklenmemeli; aksi halde prefill uzar.
4. Anthropic'in "her şeyi isteme koy" önerisi bizim için **uymaz**. 565 parça yaklaşık 670 token/sn prefill hızıyla dakikalar sürer ve 4B modelin uzun bağlam kalitesi belirsiz.

**Aktarılabilirlik.** Yöntem: **dikkatli** (İngilizce veri ve güçlü bir bağlam üretici modelle ölçüldü; 4B modelin Türkçe bağlam cümlesi kalitesi belirsiz). Kazanç büyüklüğü: **dikkatli ve muhtemelen daha küçük** (başlıklarımız kazancın bir kısmını zaten sağlıyor).

---

### 2.6. RAG + ince ayar: RAFT ve "kaynak kullanma davranışı" öğretmek

**Ne biliniyor?**

- **RAFT** [28] (Llama-2-7B; PubMedQA, HotpotQA, Gorilla API veri kümeleri) her eğitim örneğine bir doğru belge ("oracle") ve birkaç çeldirici belge koyuyor. Hedef cevap, doğru belgeden kelimesi kelimesine alıntı içeren bir düşünce zinciri (chain-of-thought). Örneklerin bir kısmında doğru belge hiç yok. Bulgular: RAFT alana özgü ince ayarı ve RAG'lı temel modeli geçiyor; alıntılı gerekçe kısa cevaplara aşırı uyumu azaltıyor; çeldiricilerle eğitim, test sırasında farklı sayıda parça verildiğinde modeli daha dayanıklı kılıyor.
- **Yeni bilgi öğretmek riskli.** Gekhman vd. [29] (EMNLP 2024) modelin ön eğitimde görmediği bilgileri ince ayarla öğrenmesinin yavaş olduğunu ve bu örnekler öğrenildikçe uydurma eğiliminin arttığını gösterdi. Sonuçları, modelin bilgiyi esas olarak ön eğitimde edindiği ve ince ayarın o bilgiyi *kullanmayı* öğrettiği yönünde. Ovadia vd. [30] (EMNLP 2024) bilgi eklemede RAG'ın denetimsiz ince ayardan tutarlı biçimde üstün olduğunu buldu.
- **Gürültü ayıklamayı öğretmek.** InstructRAG [31] (ICLR 2025) modelin, doğru cevabın getirilen belgelerden nasıl çıktığını açıklayan gerekçeler üretmesini sağlıyor. Bu gerekçeler ya örnek olarak isteme ya da ince ayar verisine konuyor. Beş bilgi yoğun görevde en iyi karşılaştırma yöntemine göre ortalama %8,3 göreli iyileşme raporlandı. Jin vd. [3] de RAG'a özgü ince ayarın (ara akıl yürütmeli) uzun bağlamda belirgin kazanç sağladığını gösterdi. Self-RAG [55] (7B/13B, ICLR 2024) modele "arama gerekli mi, parça ilgili mi, cevap destekleniyor mu" kararlarını özel yansıma tokenlarıyla öğretti ve uzun cevaplarda kaynak doğruluğunda kazanç raporladı.
- **Donanım.** LoRA [32] (ICLR 2022) eğitilebilir parametreleri çok büyük oranda azaltıyor ve çıkarım gecikmesi eklemiyor. QLoRA [33] (NeurIPS 2023) 4-bit dondurulmuş model üzerinde LoRA eğitimiyle 65B bir modeli tek bir 48 GB GPU'da eğitti. Küçük ama yüksek kaliteli veri kümelerinin güçlü sonuç verebildiğini de raporladı.
- Kaynak gösterme kalitesinin ölçümü için ALCE [34] (EMNLP 2023) akıcılık, doğruluk ve kaynak kalitesi metrikleri tanımladı. En iyi modeller bile ELI5'te cevapların yaklaşık yarısında tam kaynak desteği sağlayamadı.

**Bizim projemiz için tasarım önerisi.**
- **Amaç bilgi değil davranış olmalı.** Gekhman vd. [29] ve Ovadia vd. [30] mevzuat içeriğini modele ezberletmenin hem verimsiz hem riskli olduğunu gösteriyor. İnce ayar şunları öğretmeli: doğru parçayı seçmek, hükmü net yazmak, koşul ve istisnaları eklemek, [n] ile kaynak göstermek, bağlamda olmayanı "belgelerde yok" diye söylemek, ve gereksiz kalıp cümleleri eklememek (talimatla çözülemeyen sorunumuz).
- **Örnek yapısı (RAFT [28] uyarlaması):** soru + kendi hattımızın getirdiği 5 parça (doğru parça + **bizim reranker'ımızın getirdiği gerçek zor çeldiriciler**) + kısa alıntılı gerekçe + hüküm + [n]. **RAFT'tan bilinçli bir sapma öneriyoruz:** RAFT doğru belgesiz örneklerde modeli ezberlenmiş bilgiyle cevap vermeye yönlendiriyor. Biz bu örneklerde hedef cevabı "belgelerde bu konuda hüküm bulunmuyor" yapmalıyız, çünkü ezberleme Gekhman vd.'nin [29] uyardığı riski doğurur.
- **Veri sızıntısı:** Eğitim ve test sorularını **belge bazında** ayırın. Geliştirme kümesindeki 140 soru eğitime girmemeli.
- **Titan X (Maxwell) uyarısı:** bf16 ve tensor çekirdeği yok, bu yüzden eğitim fp16 (kayıp ölçekleme ile) ya da fp32 ile ve yavaş olacak. 4B bir modelin QLoRA ile 12 GB'a sığması kısa dizilerde (birkaç bin token) ve gradient checkpointing ile muhtemel (bizim tahminimiz, doğrulanmadı). gemma4:e4b mimarisinin eğitim kütüphanelerince desteklenip desteklenmediği ve LoRA sonrası GGUF'a dönüştürme yolu ayrıca doğrulanmalı.

**Aktarılabilirlik.** "Bilgi değil davranış" ilkesi: **doğrudan uyar**. RAFT veri yapısı: **doğrudan uyar** (dil bağımsız). Raporlanan kazanç miktarları: **dikkatli** (7B İngilizce modeller ve İngilizce veri kümeleri). Self-RAG'ın tam eğitimi: **uymaz** (maliyet).

---

### 2.7. Gecikmeyi azaltmak: prefill, önbellek, speculative decoding, girdi kısaltma

**Ne biliniyor?**

- **Speculative decoding.** Leviathan vd. [35] (ICML 2023) küçük bir taslak modelin önerdiği tokenları büyük modelin paralel doğrulamasıyla, çıktı dağılımını değiştirmeden T5-XXL'de 2-3 kat hızlanma raporladı. Biz bunu zaten kullanıyoruz (draft-mtp).
- **İstem önbelleği (prompt caching).** Prompt Cache [36] (MLSys 2024) tekrar eden istem parçalarının (sistem talimatı, şablonlar, belgeler) dikkat durumlarını yeniden kullanarak ilk token süresinde (TTFT) GPU'da yaklaşık 8 kat iyileşme raporladı. RAGCache [37] getirilen belgelerin ara durumlarını GPU ve ana bellek arasında önbelleğe alarak TTFT'yi 4 kata kadar düşürdü. TurboRAG [38] (EMNLP 2025) her parçanın KV önbelleğini çevrimdışı hesaplayıp çıkarımda birleştirerek TTFT'yi ortalama 8,6 kat düşürdü. Ancak bunun için modelin bağımsız dikkat maskelerine uyum sağlayacak biçimde **ince ayarlanması gerekiyor** (Qwen2-7B ile yapıldı).
- **llama.cpp'de önbellek.** Topluluk belgesine göre [39] llama-server istemin ortak önekini (prefix) önbellekten kullanıyor ve yalnızca ilk farklı tokendan sonrasını yeniden hesaplıyor. `cache_prompt` varsayılan olarak açık.
- **Girdi kısaltma.** LLMLingua [10], RECOMP [8] ve Provence [9] (bkz. 2.1) girdi tokenlarını azaltıyor. Ancak üçü de İngilizce için eğitilmiş ve kendileri ek bir model çağrısı gerektiriyor. Provence toplu işlem 1'de üretimde yalnızca yaklaşık 1,2 kat hızlanma raporladı [9].

**Bizim deneylerimizle ilişkisi (süre bütçesi: yaklaşık 10 sn).**

| Bileşen | Şu an | Önerilen müdahale | Beklenen (bizim tahminimiz) |
|---|---|---|---|
| Reranker | 2,0 sn (20 aday) | 10 aday (ölçüldü: başarı aynı) | 1,0 sn |
| Prefill | 3,5 sn (~2.300 token) | Dinamik k (ort. ~3 parça) **veya** 200 kelimelik parçalar | ~1,5-2 sn |
| Cevap yazma | 4,4 sn (~200 token) | Cevap uzunluğu hedefi (~120-140 token) + gereksiz kalıp cümlenin kaldırılması | ~2,6-3 sn |
| Sistem talimatı ve few-shot | önbellekten | Sabit önekte tut, tarih ve parçaları sona koy | ~0 sn |

- **Önbellek düzeni kritik.** llama.cpp önbelleği önek eşleşmesiyle çalıştığı için [39] istem sırası şöyle olmalı: [sabit sistem talimatı + few-shot örnekleri] → [bugünün tarihi + parçalar + zaman etiketleri] → [soru]. Tarih ya da herhangi bir değişken bilgi sabit kısmın **önüne** konursa her soruda tüm talimat yeniden hesaplanır.
- Eski donanımda flash-attention olmadığı için dikkat maliyeti girdi uzunluğuyla hızla artıyor. Elimizdeki en güvenilir kaldıraç **girdi tokenlarını azaltmak**: dinamik k, kısa parça, gereksiz başlık alanlarını kısaltmak.
- TurboRAG [38] ve RAGCache [37] llama.cpp'de hazır değil, TurboRAG ayrıca ince ayar istiyor. Bu proje için **uymaz**.
- Cevap yazma süresi doğrudan token sayısıyla orantılı (yaklaşık 46 token/sn). Cevabı 60-80 token kısaltmak yaklaşık 1,5 sn kazandırır, ama "koşul ve istisnaları yaz" kuralıyla bir denge kurulmalı. Speculative decoding açıkken taslağın kabul oranı da raporlanmalı. llama.cpp'de n-gram tabanlı taslak seçenekleri olduğu biliniyor ve cevabın parçalardan alıntı içerdiği durumlarda işe yarayabilir. Ancak bu taramada ilgili belgeyi doğrulayamadık.

**Aktarılabilirlik.** Önek önbelleği ve girdi kısaltma: **doğrudan uyar**. KV önbelleği birleştirme yöntemleri [37][38]: **uymaz** (altyapı ve ince ayar gerektiriyor). Raporlanan hızlanma oranları: **dikkatli** (modern GPU'lar ve vLLM gibi sunucular üzerinde ölçüldü).

---

### 2.8. Türkçe RAG, Türkçe hukuk ve mevzuat soru-cevap, Türkçe embedding ve reranker

**Ne biliniyor?**

- **RAGTurk** [40] (SIGTURK 2026) Türkçe Wikipedia ve CulturaX'tan bir RAG veri kümesi kurdu ve RAG hattının yedi aşamasını Türkçe için karşılaştırdı. En yüksek doğruluk HyDE ile (%85; temel düzen %78,7). Cross-encoder reranker + bağlam zenginleştirme %84,6 ile çok daha düşük maliyetli ve Pareto-optimal. Bizim için en önemli bulgu: **üretici modülleri üst üste yığmak, Türkçenin biçimbilimsel (morfolojik) ipuçlarını bozarak performansı düşürebiliyor.** Basit sorgu netleştirme + sağlam reranker etkili bir alternatif olarak öneriliyor.
- **Embedding değerlendirmeleri.** TR-MTEB [41] (Findings of EMNLP 2025) 26 veri kümesi ve altı görevle Türkçe için ilk geniş kapsamlı embedding kıyaslamasını ve iki Türkçe embedding modelini sundu. TR-TEB [42] (LREC 2026) 45 açık embedding modelini Türkçe görevlerde karşılaştırdı. TurkColBERT [43] Türkçe BEIR veri kümelerinde geç etkileşimli (late-interaction, ColBERT tarzı) modellerin çoğunlukla yoğun (dense) modelleri geçtiğini raporladı. Ancak bu çalışmada hukuk veri kümesi yok ve bge-m3 değerlendirilmemiş.
- **Hukuk alanı.** Mecellem [44] Türkçe hukuk ve genel metinle sıfırdan eğitilmiş 155M ve 403M parametreli kodlayıcılar (encoder) ile hukuk metniyle sürekli ön eğitim yapılmış Qwen3-1.7B ve Qwen3-4B modelleri sundu. Bir Türkçe arama sıralamasındaki "üretim verimliliği" ölçütünde bge-m3, Mecellem modellerinin önünde yer alanlar arasında. Civelek'in yüksek lisans tezi [47] (ODTÜ 2024) Türkçe hukuk kitaplarında paragraf aramayı inceledi. Tezin tablolarında BM25'in BERTurk tabanlı yeniden sıralamaya karşı çoğu düzende güçlü kaldığı görülüyor. TurkishLegalBench [46b] yüksek mahkeme kararlarından oluşan çok görevli bir kıyaslama, ama soru-cevap görevi içermiyor.
- **Bize en yakın uygulamalar.** Atagün vd. [45] (Muğla Journal of Science and Technology, 2025) TÜBİTAK'ın sıkça sorulan sorular, çağrı ve destek programı belgeleri üzerinde Qwen-14B, Gemma3-12B, LLaMA3.1-8B ve DeepSeek-R1-14B'yi RAG ile karşılaştırdı. LLaMA3.1-8B en iyi kesinlik-kapsam dengesini verdi. Bu, kurumsal Türkçe belgelerde bize en yakın çalışma. Sarıyıldız ve Yağcı [46] Resmî Gazete üzerinde yapıyı koruyan (madde, fıkra, bent) ayrıştırma + hibrit arama (vektör + sözcük indeksi) kullandı. 25 soruluk ablasyonda bu ikisi birlikte Hit-Rate@8'i %61,6'dan %100'e çıkardı. Yazarlar değerlendirmenin küçük (33 soru, tek uzman) ve keşif amaçlı olduğunu vurguluyor. Cevap üretici bulut tabanlı büyük bir model.
- bge-m3 [48] (Findings of ACL 2024) 100'den fazla dili destekleyen, yoğun, seyrek ve çok vektörlü aramayı tek modelde birleştiren ve 8.192 tokena kadar girdi alan bir embedding modeli.

**Bizim deneylerimizle ilişkisi.**
- *Sorguyu dil modeliyle yeniden yazmanın kazanç vermemesi:* RAGTurk'ün [40] "üretici modülleri yığmak morfolojik ipuçlarını bozuyor" bulgusu bizim gözlemimizi destekliyor ve raporda gerekçe olarak kullanılabilir. HyDE bu çalışmada en iyiydi, ama bizde cevap uzunluğunda bir ek üretim demek (yaklaşık 4 sn). **Önerilmez.**
- *Hibrit arama (BM25 ağırlığı 0,2):* Civelek [47] ve Sarıyıldız ve Yağcı [46] madde numarası gibi tam eşleşmelerde sözcük temelli aramanın önemini destekliyor. Madde ve yönetmelik adı içeren sorularda BM25 ağırlığını artıran basit bir kural denenebilir.
- *bge-m3 + bge-reranker-v2-m3 seçimi:* Mecellem [44] ve TR-TEB [42] bge-m3'ün Türkçede güçlü bir referans olduğunu gösteriyor. Mecellem'in hukuk kodlayıcısı ya da TR-MTEB [41] modelleri ile kısa bir karşılaştırma (yalnızca Hit@5 ve MRR) raporu zenginleştirir. Bu düşük öncelikli, çünkü arama şu an darboğaz değil.

**Aktarılabilirlik.** RAGTurk [40]: **doğrudan uyar** (Türkçe, aynı tür hat bileşenleri; ancak veri Wikipedia, mevzuat değil). Resmî Gazete çalışması [46]: **dikkatli** (küçük değerlendirme, büyük bulut modeli). TurkColBERT [43]: **dikkatli** (hukuk verisi ve bge-m3 yok).

---

### 2.9. RAG değerlendirmesi: LLM yargıçlar, kör puanlama, puanlayıcılar arası uyum

**Ne biliniyor?**

- Zheng vd. [49] (NeurIPS 2023 Datasets and Benchmarks) güçlü yargıç modellerin (GPT-4) insan tercihleriyle %80'in üzerinde, insanlar arası uyuma yakın bir uyum gösterdiğini buldu. Konum, uzunluk (verbosity) ve kendini kayırma yanlılıklarını da belgeledi.
- Thakur vd. [50] yüzde uyumun yetersiz olduğunu gösterdi: yüzde uyumu yüksek yargıçlar bile çok farklı puanlar verebiliyor. Ana ölçüt olarak Cohen kappa kullandılar. Yalnızca Llama-3-70B (κ = 0,79) ve GPT-4 Turbo (κ = 0,84) mükemmel uyuma ulaştı; insanlar arası uyum κ = 0,96. Çoğu yargıç kararsız kaldığında "doğru" deme eğiliminde (hoşgörü yanlılığı), ve bu eğilim küçük modellerde daha belirgin. Yargıçlar eksik belirtilmiş cevaplarda zorlanıyor ve "Evet" gibi boş cevaplarla kandırılabiliyor.
- Gu vd.'nin derlemesi [51] güvenilirlik için şunları öneriyor: konum değiştirme, çoklu yargıç ya da çoklu koşu, puanlama yönergesi (rubric) ve ölçütlere ayırma, yapılandırılmış çıktı, ve mutlak puan yerine ikili karşılaştırma.
- RAGAS [52] (EACL 2024 Demo) referans cevap gerektirmeden arama ilgililiği, sadakat (faithfulness) ve cevap kalitesi metrikleri sundu. ALCE [34] kaynak gösterme kalitesi için otomatik metrikler önerdi ve bu metriklerin insan yargısıyla güçlü ilişkili olduğunu raporladı.

**Bizim yöntemimizle ilişkisi.** Kör puanlama (D/K/Y/U/R) literatürün önerdiği yanlılık önlemlerinin özüyle uyumlu: sistem adını gizlemek ve sabit bir puanlama yönergesi kullanmak [51]. Önerilen eklemeler:
1. **İkinci puanlayıcı + Cohen kappa:** 40-50 soruluk rastgele bir alt kümeyi Defne ve Arda ayrı ayrı, birbirinden bağımsız ve kör puanlasın. Kappa ile birlikte karışıklık matrisi de raporlansın (hangi kategoriler karışıyor: K ile D mi, U ile Y mi?) [50].
2. **LLM yargıç kullanılırsa:** önce insan puanlarıyla kappa'sını ölçün. Küçük yerel modelleri yargıç olarak kullanmayın; hoşgörü yanlılıkları belgelendi [50].
3. **Kaynak doğruluğunu ayrı ölçün:** Her [n] için "atıf yapılan parça bu cümleyi destekliyor mu?" sorusu ALCE [34] tarzı ayrı bir metrik olabilir. Kodla ön kontrol de mümkün: verilmeyen bir [n] numarası kullanılmış mı?
4. **İstatistiksel belirsizlik (bizim hesabımız):** n = 140 ve başarı yaklaşık %80 iken %95 güven aralığı yaklaşık ±6,6 puan. İki varyantı aynı sorular üzerinde eşleştirilmiş testle (McNemar ya da bootstrap) karşılaştırın. 2-3 puanlık farkları "iyileşme" diye raporlamayın. Kapsam dışı küme 17 soruyla çok küçük; ret oranları ayrı ve dikkatle yorumlanmalı.

*Not:* Cohen kappa'nın özgün kaynağı Cohen (1960), *Educational and Psychological Measurement*, 20(1), 37-46, doi:10.1177/001316446002000104. Kappa değerlerini yorumlamada sık kullanılan eşikler Landis ve Koch'a (1977, *Biometrics* 33(1), 159-174) ait. Bu iki künye DOI kaydı ve ikincil kaynak üzerinden doğrulandı, makalelerin kendisi ya da özetleri okunmadı. Bu yüzden aşağıdaki kaynakçaya alınmadılar. Rapora koymadan önce özetlerini kontrol edin. Ayrıca Landis ve Koch eşiklerinin ampirik dayanağının zayıf olduğu eleştirisi var; raporda "yaygın kullanılan sınıflama" diye anılması daha güvenli.

**Aktarılabilirlik.** Kappa ve yanlılık bulguları: **doğrudan uyar** (dil bağımsız yöntem). Yargıç model uyum değerleri: **dikkatli** (İngilizce, büyük modeller).

---

### 2.10. Bizim kısıtlarımıza uygun, denenmeye değer diğer teknikler

- **Bağlam yeterliliğine dayalı seçici cevap (sufficient context) [57]:** Büyük modeller bağlam yetersizken cevap vermekten kaçınmak yerine yanlış cevap veriyor. Küçük açık modeller (Gemma-2 dahil) bağlam yeterliyken bile uydurabiliyor ya da cevap vermiyor. Bağlam yeterliliğine göre seçici cevap vermek, verilen cevaplardaki doğru oranını yaklaşık 2-10 puan artırdı. *Bizdeki hafif sürüm:* reranker puanıyla üç kademe. *Maliyet:* sıfır.
- **CRAG'ın hafif sürümü [56]:** CRAG, getirilen belgelerin kalitesini hafif bir değerlendiriciyle puanlıyor ve düşük kalitede başka eylemlere geçiyor. Bizde web araması yok. Ama düşük puanda "soruyu bir kez daha, yalnızca BM25 ile ara" ya da doğrudan ret uygulanabilir. *Maliyet:* düşük.
- **Self-RAG [55]:** Yansıma tokenları için model eğitimi gerekiyor. **Uymaz.** Ancak fikri, ince ayar verisinde "parça ilgili mi?" kararını gerekçeye yazdırarak örtük biçimde kullanılabilir (2.6).
- **Önce ilgili cümleyi alıntılat, sonra cevapla (quote-first) [19], RECOMP'un çıkarımsal (extractive) fikri [8]:** Odaklanmayı artırabilir ve "Evet/Hayır" hatalarını azaltabilir. Her cevaba yaklaşık 40-80 token ekler, yani yaklaşık 1-2 sn (bizim tahminimiz). Seçenek olarak alıntıyı yalnızca model içinde kullanıp kullanıcıya göstermemek mümkün, ama süre maliyeti aynı kalır.
- **Yapılandırılmış çıktı (JSON):** Tam vd. [58] katı biçim kısıtlarının akıl yürütmeyi bozduğunu gösterdi. **Cevap için önerilmez.** Yalnızca küçük sınıflandırma alt adımlarında (ör. "kapsam içi mi?") kullanılabilir.
- **Kodla son işlem ve doğrulama:** Yasaklı cümleleri düzenli ifadeyle silin, verilmeyen [n] numaralarını yakalayın, ve tarih etiketini cevabın sonuna otomatik ekleyin. Rana [14] kritik uygulamalarda üretim sonrası filtreyi açıkça öneriyor. *Maliyet:* çok düşük.
- **Sürüm temizliği:** Yürürlükten kalkmış belge ya da madde indekste duruyorsa kodla eleyin [22].
- **Komşu parça genişletme:** 200 kelimelik parçalarla kullanılır. Komşu parça yalnızca en iyi parça bir madde sınırında kesiliyorsa eklenir. Bizim önerimiz, literatürde doğrudan karşılığını aramadık.
- **Kaçınılması gerekenler:** HyDE ve sorgu yeniden yazma (ek üretim maliyeti ve Türkçede morfolojik bozulma [40]); tüm bilgi tabanını isteme koymak [26]; KV önbelleği birleştirme yöntemleri [38].

---

## 3. Denenmeye değer yeni fikirler tablosu

| # | Fikir | Dayanak kaynak | Beklenen kazanç (kalite / hız) | Maliyet (uygulama / gecikme) | Öncelik |
|---|---|---|---|---|---|
| 1 | Reranker adayını 10'a sabitlemek | Kendi ölçümümüz; [1] | Kalite değişmez / −1,0 sn | Sıfır / − | **Hemen** |
| 2 | Olumsuz talimatları kaldırıp kodla filtrelemek | [12][14][19] | Kalıp cümle hatası tamamen gider / biraz daha kısa cevap | Çok düşük / − | **Hemen** |
| 3 | Kodla tarih durumu etiketi ("GEÇMİŞTİR / YAKLAŞIYOR") | [20][22][24] | Zamanla ilgili hatalarda büyük azalma / − | Düşük (tarih regex'i) / ~0 | **Yüksek** |
| 4 | Yürürlükten kalkmış sürümleri kodla elemek | [22][23] | Eski bilgiye dayalı yanlış cevaplar azalır / − | Düşük (meta veri) / 0 | **Yüksek** |
| 5 | Dinamik k (göreli puan kırılması, min 2, max 5) | [3][5][6] | Kalite = ya da ↑ / prefill −%20-50 (tahmin) | Düşük / − | **Yüksek** (sürüyor) |
| 6 | Az ve olumlu kural, 2 farklı türde few-shot (sabit önekte) | [15][16][19] | Biçim ve kaynak tutarlılığı ↑ / ~0 (önbellek) | Düşük / ~0 | **Yüksek** (sürüyor) |
| 7 | Üç kademeli cevap (cevapla / çekinceyle cevapla / reddet) | [56][57] | Uydurmada azalma, kapsam dışı başarısı ↑ / − | Sıfır (eşik ayarı) / 0 | **Yüksek** |
| 8 | "Evet/Hayır" yerine "Evet / Hayır / Duruma göre" ya da hükmü maddeden sonra yazdırmak | [58] (analoji), kendi gözlemimiz | Yanlış ikili hüküm ↓ / ~0 | Çok düşük / 0 | Orta |
| 9 | İkinci puanlayıcı + Cohen kappa + eşleştirilmiş test | [49][50][51] | Raporun güvenilirliği ↑ | Düşük (insan zamanı) | **Yüksek** (rapor için) |
| 10 | Cevap uzunluğu hedefi (~120-140 token) | Kendi ölçümümüz (46 token/sn) | Eksiksizlik riski / −1,5 sn | Çok düşük / − | Orta |
| 11 | 200 kelimelik parça + komşu genişletme | Kendi ölçümümüz; [1][6] | Kalite = (risk: istisnalar) / prefill ~−%40-50 (tahmin) | Orta (yeniden indeksleme) / − | Orta |
| 12 | Başlık ablasyonu (başlıksız indeks) | [26] | Raporda yöntem gerekçesi | Düşük / 0 | Orta (rapor için) |
| 13 | Kaçan %14 için hata analizi → gerekirse contextual retrieval | [26][27] | Hit@5 ↑ (büyüklüğü belirsiz) / 0 (sorgu anında) | Orta (bir kerelik üretim) / 0 | Orta |
| 14 | Kaynak doğruluğu metriği ([n] gerçekten destekliyor mu?) ve kodla [n] kontrolü | [34] | Uydurma kaynak tespiti | Düşük / 0 | Orta |
| 15 | Önce ilgili cümleyi alıntılat, sonra cevapla | [8][19] | Odak ↑, hüküm doğruluğu ↑ olabilir / +1-2 sn | Düşük / + | Düşük-orta |
| 16 | Parça sıralaması (ters sıra ya da sandviç) | [3][4] | Muhtemelen marjinal / 0 | Sıfır / 0 | Düşük |
| 17 | Madde numarası içeren sorularda BM25 ağırlığını artırmak | [46][47] | Tam eşleşme isabeti ↑ / 0 | Düşük / 0 | Düşük-orta |
| 18 | Türkçe embedding alternatifi (Mecellem, TR-MTEB modelleri) ile Hit@5 karşılaştırması | [41][42][44] | Belirsiz (bge-m3 zaten güçlü) / ? | Orta / ? | Düşük |
| 19 | RAFT tarzı LoRA ince ayarı (davranış öğretimi, zor çeldiricilerle) | [28][29][30][31][33] | Kaynak kullanımı, ret, biçim ↑; talimat kısalır / ~0 | Yüksek (veri + Maxwell'de eğitim) | Ara Rapor-2 sonrası |
| 20 | HyDE ya da sorgu yeniden yazma | [40] | Türkçede kazanç olası ama bizde ölçülmedi / +~4 sn | Orta / ++ | **Önerilmez** |
| 21 | Provence, LLMLingua, TurboRAG gibi hazır sıkıştırma ya da önbellek yöntemleri | [9][10][38] | Türkçe ve llama.cpp için hazır değil | Yüksek | **Önerilmez** |

---

## 4. Kaynakça

Okuma düzeyi her kaynağın sonunda köşeli parantez içinde.

**Bağlam, konum, parça sayısı**

[1] Liu, N. F., Lin, K., Hewitt, J., Paranjape, A., Bevilacqua, M., Petroni, F., & Liang, P. (2024). Lost in the Middle: How Language Models Use Long Contexts. *Transactions of the Association for Computational Linguistics*, 12, 157–173. https://aclanthology.org/2024.tacl-1.9/ — [Tam metin (ilgili bölümler) okundu]

[2] Hsieh, C.-Y., Chuang, Y.-S., Li, C.-L., Wang, Z., Le, L., Kumar, A., Glass, J., Ratner, A., Lee, C.-Y., Krishna, R., & Pfister, T. (2024). Found in the Middle: Calibrating Positional Attention Bias Improves Long Context Utilization. *Findings of the Association for Computational Linguistics: ACL 2024*, 14982–14995. https://arxiv.org/abs/2406.16008 — [Yalnızca özet okundu]

[3] Jin, B., Yoon, J., Han, J., & Arik, S. O. (2025). Long-Context LLMs Meet RAG: Overcoming Challenges for Long Inputs in RAG. *ICLR 2025*. https://arxiv.org/abs/2410.05983 — [Tam metin (ilgili bölümler) okundu]

[4] Cuconasu, F., Filice, S., Horowitz, G., Maarek, Y., & Silvestri, F. (2025). Do RAG Systems Really Suffer From Positional Bias? *Proceedings of EMNLP 2025*, 28022–28036. https://arxiv.org/abs/2505.15561 — [Tam metin (ilgili bölümler) okundu]

[5] Cuconasu, F., Trappolini, G., Siciliano, F., Filice, S., Campagnano, C., Maarek, Y., Tonellotto, N., & Silvestri, F. (2024). The Power of Noise: Redefining Retrieval for RAG Systems. *Proceedings of SIGIR '24*, 719–729. https://arxiv.org/abs/2401.14887 — [Yalnızca özet okundu]

[6] Taguchi, C., Maekawa, S., & Bhutani, N. (2025). Efficient Context Selection for Long-Context QA: No Tuning, No Iteration, Just Adaptive-k. arXiv ön baskısı arXiv:2506.08479. https://arxiv.org/abs/2506.08479 — [Özet ve deney düzeni okundu]

[7] Meng, S., Liu, J., Chen, Y., Mao, S., Cai, P., Yan, G., Shi, B., & Wang, D. (2025). From Ranking to Selection: A Simple but Efficient Dynamic Passage Selector for Retrieval Augmented Generation. arXiv ön baskısı arXiv:2508.09497. https://arxiv.org/pdf/2508.09497 — [Tam metin (ilgili bölümler) okundu]

[8] Xu, F., Shi, W., & Choi, E. (2024). RECOMP: Improving Retrieval-Augmented LMs with Context Compression and Selective Augmentation. *ICLR 2024*. https://arxiv.org/abs/2310.04408 — [Yalnızca özet okundu]

[9] Chirkova, N., Formal, T., Nikoulina, V., & Clinchant, S. (2025). Provence: Efficient and Robust Context Pruning for Retrieval-Augmented Generation. *ICLR 2025*. https://arxiv.org/abs/2501.16214 — [Tam metin (ilgili bölümler) okundu]

[10] Jiang, H., Wu, Q., Lin, C.-Y., Yang, Y., & Qiu, L. (2023). LLMLingua: Compressing Prompts for Accelerated Inference of Large Language Models. *Proceedings of EMNLP 2023*, 13358–13376. https://aclanthology.org/2023.emnlp-main.825 — [Yalnızca özet okundu]

[11] Shi, F., Chen, X., Misra, K., Scales, N., Dohan, D., Chi, E. H., Schärli, N., & Zhou, D. (2023). Large Language Models Can Be Easily Distracted by Irrelevant Context. *Proceedings of ICML 2023*, PMLR 202, 31210–31227. https://proceedings.mlr.press/v202/shi23a.html — [Yalnızca özet okundu]

**Talimat biçimi, olumsuzlama, örnekli öğrenme**

[12] Jang, J., Ye, S., & Seo, M. (2023). Can Large Language Models Truly Understand Prompts? A Case Study with Negated Prompts. *Proceedings of the 1st Transfer Learning for NLP Workshop*, PMLR 203, 52–62. https://proceedings.mlr.press/v203/jang23a.html — [Yalnızca özet okundu]

[13] Vrabcová, T., Kadlčík, M., Sojka, P., Štefánik, M., & Spiegel, M. (2025). Negation: A Pink Elephant in the Large Language Models' Room? arXiv ön baskısı arXiv:2503.22395. https://arxiv.org/abs/2503.22395 — [Yalnızca özet okundu]

[14] Rana, S. (2026). Semantic Gravity Wells: Why Negative Constraints Backfire. arXiv ön baskısı arXiv:2601.08070. https://arxiv.org/abs/2601.08070 — [Tam metin (ilgili bölümler) okundu]

[15] Jaroslawicz, D., Whiting, B., Shah, P., & Maamari, K. (2025). How Many Instructions Can LLMs Follow at Once? arXiv ön baskısı arXiv:2507.11538. https://arxiv.org/abs/2507.11538 — [Yalnızca özet okundu]

[16] Min, S., Lyu, X., Holtzman, A., Artetxe, M., Lewis, M., Hajishirzi, H., & Zettlemoyer, L. (2022). Rethinking the Role of Demonstrations: What Makes In-Context Learning Work? *Proceedings of EMNLP 2022*, 11048–11064. https://aclanthology.org/2022.emnlp-main.759 — [Yalnızca özet okundu]

[17] Ponce, D., & Etchegoyhen, T. (2025). In-context Learning vs. Instruction Tuning: The Case of Small and Multilingual Language Models. arXiv ön baskısı arXiv:2503.01611. https://arxiv.org/pdf/2503.01611 — [Tam metin (ilgili bölümler) okundu]

[18] Lim, H., & Lim, K. H. (2025). The Atomic Instruction Gap: Instruction-Tuned LLMs Struggle with Simple, Self-Contained Directives. arXiv ön baskısı arXiv:2510.17388. https://arxiv.org/pdf/2510.17388 — [Tam metin (ilgili bölümler) okundu]

[19] Anthropic. Prompting best practices (Claude Platform dokümantasyonu; erişim 26.11.2026). https://platform.claude.com/en/docs/build-with-claude/prompt-engineering/claude-prompting-best-practices — [Dokümantasyon okundu; hakemli değil]

**Zaman çıkarımı ve zamana duyarlı RAG**

[20] Chu, Z., Chen, J., Chen, Q., Yu, W., Wang, H., Liu, M., & Qin, B. (2024). TimeBench: A Comprehensive Evaluation of Temporal Reasoning Abilities in Large Language Models. *Proceedings of ACL 2024 (Volume 1: Long Papers)*, 1204–1228. https://aclanthology.org/2024.acl-long.66.pdf — [Tam metin (ilgili bölümler) okundu]

[21] Fatemi, B., Kazemi, M., Tsitsulin, A., Malkan, K., Yim, J., Palowitch, J., Seo, S., Halcrow, J., & Perozzi, B. (2024). Test of Time: A Benchmark for Evaluating LLMs on Temporal Reasoning. arXiv ön baskısı arXiv:2406.09170. https://arxiv.org/abs/2406.09170 — [Yalnızca özet okundu]

[22] Ouyang, J., Pan, T., Cheng, M., Yan, R., Luo, Y., Lin, J., & Liu, Q. (2025). HoH: A Dynamic Benchmark for Evaluating the Impact of Outdated Information on Retrieval-Augmented Generation. arXiv ön baskısı arXiv:2503.04800. https://arxiv.org/html/2503.04800v3 — [Tam metin (ilgili bölümler) okundu]

[23] Gade, A., & Jetcheva, J. (2024). It's About Time: Incorporating Temporality in Retrieval Augmented Language Models. arXiv ön baskısı arXiv:2401.13222. https://arxiv.org/pdf/2401.13222 — [Tam metin (ilgili bölümler) okundu]

[24] Vu, T., Iyyer, M., Wang, X., Constant, N., Wei, J., Wei, J., Tar, C., Sung, Y.-H., Zhou, D., Le, Q., & Luong, T. (2024). FreshLLMs: Refreshing Large Language Models with Search Engine Augmentation. *Findings of the Association for Computational Linguistics: ACL 2024*, 13697–13720. https://aclanthology.org/2024.findings-acl.813 — [Tam metin (ilgili bölümler) okundu]

[25] Chen, Z., Min, E., Zhao, X., Li, Y., Jia, X., Liao, J., Li, J., Wang, S., Hu, B., & Yin, D. (2025). A Question Answering Dataset for Temporal-Sensitive Retrieval-Augmented Generation (ChronoQA). arXiv ön baskısı arXiv:2508.12282. https://arxiv.org/abs/2508.12282 — [Tam metin (ilgili bölümler) okundu]

**Contextual retrieval**

[26] Anthropic (2024, 19 Eylül). Introducing Contextual Retrieval. Anthropic Engineering blogu. https://www.anthropic.com/engineering/contextual-retrieval — [Tanıtım yazısı/blog okundu]

[27] Günther, M., Mohr, I., Williams, D. J., Wang, B., & Xiao, H. (2024). Late Chunking: Contextual Chunk Embeddings Using Long-Context Embedding Models. arXiv ön baskısı arXiv:2409.04701. https://arxiv.org/abs/2409.04701 — [Yalnızca özet okundu]

**RAG + ince ayar**

[28] Zhang, T., Patil, S. G., Jain, N., Shen, S., Zaharia, M., Stoica, I., & Gonzalez, J. E. (2024). RAFT: Adapting Language Model to Domain Specific RAG. arXiv ön baskısı arXiv:2403.10131. https://arxiv.org/abs/2403.10131 — [Özet ve yöntem bölümü okundu]

[29] Gekhman, Z., Yona, G., Aharoni, R., Eyal, M., Feder, A., Reichart, R., & Herzig, J. (2024). Does Fine-Tuning LLMs on New Knowledge Encourage Hallucinations? *Proceedings of EMNLP 2024*, 7765–7784. https://aclanthology.org/2024.emnlp-main.444 — [Yalnızca özet okundu]

[30] Ovadia, O., Brief, M., Mishaeli, M., & Elisha, O. (2024). Fine-Tuning or Retrieval? Comparing Knowledge Injection in LLMs. *Proceedings of EMNLP 2024*, 237–250. https://aclanthology.org/2024.emnlp-main.15 — [Yalnızca özet okundu]

[31] Wei, Z., Chen, W.-L., & Meng, Y. (2025). InstructRAG: Instructing Retrieval-Augmented Generation via Self-Synthesized Rationales. *ICLR 2025*. https://arxiv.org/abs/2406.13629 — [Yalnızca özet okundu]

[32] Hu, E. J., Shen, Y., Wallis, P., Allen-Zhu, Z., Li, Y., Wang, S., Wang, L., & Chen, W. (2022). LoRA: Low-Rank Adaptation of Large Language Models. *ICLR 2022*. https://arxiv.org/abs/2106.09685 — [Yalnızca özet okundu]

[33] Dettmers, T., Pagnoni, A., Holtzman, A., & Zettlemoyer, L. (2023). QLoRA: Efficient Finetuning of Quantized LLMs. *Advances in Neural Information Processing Systems 36 (NeurIPS 2023)*, 10088–10115. https://proceedings.neurips.cc/paper_files/paper/2023/hash/1feb87871436031bdc0f2beaa62a049b-Abstract.html — [Yalnızca özet okundu]

[34] Gao, T., Yen, H., Yu, J., & Chen, D. (2023). Enabling Large Language Models to Generate Text with Citations. *Proceedings of EMNLP 2023*, 6465–6488. https://aclanthology.org/2023.emnlp-main.398 — [Yalnızca özet okundu]

**Gecikme**

[35] Leviathan, Y., Kalman, M., & Matias, Y. (2023). Fast Inference from Transformers via Speculative Decoding. *Proceedings of ICML 2023*, PMLR 202, 19274–19286. https://proceedings.mlr.press/v202/leviathan23a — [Yalnızca özet okundu]

[36] Gim, I., Chen, G., Lee, S., Sarda, N., Khandelwal, A., & Zhong, L. (2024). Prompt Cache: Modular Attention Reuse for Low-Latency Inference. *MLSys 2024*. https://arxiv.org/abs/2311.04934 — [Yalnızca özet okundu]

[37] Jin, C., Zhang, Z., Jiang, X., Liu, F., Liu, X., Liu, X., & Jin, X. (2024). RAGCache: Efficient Knowledge Caching for Retrieval-Augmented Generation. arXiv ön baskısı arXiv:2404.12457. https://arxiv.org/abs/2404.12457 — [Yalnızca özet okundu]

[38] Lu, S., Wang, H., Rong, Y., Chen, Z., & Tang, Y. (2025). TurboRAG: Accelerating Retrieval-Augmented Generation with Precomputed KV Caches for Chunked Text. *Proceedings of EMNLP 2025*, 6588–6601. https://aclanthology.org/2025.emnlp-main.334 — [Özet ve yöntem bölümü okundu]

[39] smahs (2025, 17 Mayıs). Tutorial: KV cache reuse with llama-server. ggml-org/llama.cpp GitHub tartışması #13606. https://github.com/ggml-org/llama.cpp/discussions/13606 — [Topluluk belgesi okundu; hakemli değil]

**Türkçe RAG, hukuk ve embedding**

[40] Köse, S. K., Baytekin, M. C., Aktaş, B., Görür, B. K., Munis, E. A., Yılmaz, D., Kartal, M. Y., & Toraman, Ç. (2026). RAGTurk: Best Practices for Retrieval Augmented Generation in Turkish. *Proceedings of the Second Workshop on NLP for Turkic Languages (SIGTURK 2026)*, 179–196. https://aclanthology.org/2026.sigturk-1.15 — [Yalnızca özet okundu]

[41] Baysan, M. S., & Güngör, T. (2025). TR-MTEB: A Comprehensive Benchmark and Embedding Model Suite for Turkish Sentence Representations. *Findings of the Association for Computational Linguistics: EMNLP 2025*, 8867–8887. https://preview.aclanthology.org/new-sigs/2025.findings-emnlp.471/ — [Yalnızca özet okundu]

[42] Arslan, Ö., Çelik, A., Aslan, Y., Durkaya, H. F., Zenginoğlu, M. F., Yılmaz, M. A., Kantarcı, M. G., & Haklıdır, M. (2026). TR-TEB: Turkish Text Embedding Benchmark. *Proceedings of the Fifteenth Language Resources and Evaluation Conference (LREC 2026)*, 11028–11044. https://aclanthology.org/2026.lrec-1.862/ — [Yalnızca özet okundu]

[43] Ezerceli, Ö., ElHussieni, M., Taş, S., Bayraktar, R., Terzioğlu, F. B., Çelebi, Y., & Asker, Y. (2025). TurkColBERT: A Benchmark of Dense and Late-Interaction Models for Turkish Information Retrieval. arXiv ön baskısı arXiv:2511.16528. https://arxiv.org/html/2511.16528v1 — [Tam metin (ilgili bölümler) okundu]

[44] Uğur, Ö., Göksu, M., Çimen, M., Yılmaz, M., Şavirdi, E., Demir, A. T., Güllüce, R., Çetin, İ., & Sağbaş, Ö. C. (2026). Mecellem Models: Turkish Models Trained from Scratch and Continually Pre-trained for the Legal Domain. arXiv ön baskısı arXiv:2601.16018. https://arxiv.org/html/2601.16018v1 — [Tam metin kısmen (ilk bölümler) okundu]

[45] Atagün, E., Güllü, M., Biroğul, S., & Barışçı, N. (2025). Retrieval-Augmented Generation in Turkish Natural Language Understanding: A Comparative Study of Large Language Models. *Mugla Journal of Science and Technology*, 11(2), 56–65. https://dergipark.org.tr/tr/download/article-file/5228394 — [Tam metin okundu]

[46] Sarıyıldız, S., & Yağcı, M. (2026). A Layout-Aware Hybrid Retrieval-Augmented Generation Framework for Mitigating Hallucination in Turkish Texts: Evidence from the Turkish Official Gazette. Preprints.org ön baskısı (sayfaya göre hakemli sürümü *Applied Sciences*, 16(21), 10554'te yayımlandı). https://www.preprints.org/manuscript/202610.0038 — [Yalnızca özet okundu]

[46b] Erkan, M. A., & Yozgatlıgil, C. (2026). TurkishLegalBench: A Comprehensive Multi-Task Benchmark Suite for Turkish Legal NLP. ODTÜ AVESİS veri paylaşım kaydı. https://avesis.metu.edu.tr/bilimsel-veri-paylasimi/83305331-30bc-402f-b55a-ebb4d219d846/turkishlegalbench-a-comprehensive-multi-task-benchmark-suite-for-turkish-legal-nlp — [Kayıt sayfasındaki özet okundu]

[47] Civelek, S. (2024). *Passage Retrieval on Turkish Legal Texts Using BERT*. Yüksek lisans tezi, Orta Doğu Teknik Üniversitesi, Fen Bilimleri Enstitüsü. https://open.metu.edu.tr/bitstream/handle/11511/111363/10672441.pdf — [Tam metin (ilgili bölümler) okundu]

[48] Chen, J., Xiao, S., Zhang, P., Luo, K., Lian, D., & Liu, Z. (2024). M3-Embedding: Multi-Linguality, Multi-Functionality, Multi-Granularity Text Embeddings Through Self-Knowledge Distillation. *Findings of the Association for Computational Linguistics: ACL 2024*, 2318–2335. https://aclanthology.org/2024.findings-acl.137 — [Yalnızca özet okundu]

**Değerlendirme**

[49] Zheng, L., Chiang, W.-L., Sheng, Y., Zhuang, S., Wu, Z., Zhuang, Y., Lin, Z., Li, Z., Li, D., Xing, E. P., Zhang, H., Gonzalez, J. E., & Stoica, I. (2023). Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena. *NeurIPS 2023 Datasets and Benchmarks Track*. https://proceedings.neurips.cc/paper_files/paper/2023/hash/91f18a1287b398d378ef22505bf41832-Abstract.html — [Yalnızca özet okundu]

[50] Thakur, A. S., Choudhary, K., Ramayapally, V. S., Vaidyanathan, S., & Hupkes, D. (2024). Judging the Judges: Evaluating Alignment and Vulnerabilities in LLMs-as-Judges. arXiv ön baskısı arXiv:2406.12624. https://arxiv.org/html/2406.12624v2 — [Tam metin (ilgili bölümler) okundu]

[51] Gu, J., Jiang, X., Shi, Z., vd. (2024; v6 2025). A Survey on LLM-as-a-Judge. arXiv ön baskısı arXiv:2411.15594. https://arxiv.org/pdf/2411.15594 — [Tam metin (ilgili bölümler) okundu]

[52] Es, S., James, J., Espinosa Anke, L., & Schockaert, S. (2024). RAGAs: Automated Evaluation of Retrieval Augmented Generation. *Proceedings of EACL 2024: System Demonstrations*, 150–158. https://aclanthology.org/2024.eacl-demo.16 — [Yalnızca özet okundu]

**Düzeltici ve seçici RAG, biçim**

[55] Asai, A., Wu, Z., Wang, Y., Sil, A., & Hajishirzi, H. (2024). Self-RAG: Learning to Retrieve, Generate, and Critique through Self-Reflection. *ICLR 2024*. https://proceedings.iclr.cc/paper_files/paper/2024/hash/25f7be9694d7b32d5cc670927b8091e1-Abstract-Conference.html — [Yalnızca özet okundu]

[56] Yan, S.-Q., Gu, J.-C., Zhu, Y., & Ling, Z.-H. (2024). Corrective Retrieval Augmented Generation. arXiv ön baskısı arXiv:2401.15884. https://arxiv.org/abs/2401.15884 — [Yalnızca özet okundu]

[57] Joren, H., Zhang, J., Ferng, C.-S., Juan, D.-C., Taly, A., & Rashtchian, C. (2025). Sufficient Context: A New Lens on Retrieval Augmented Generation Systems. *ICLR 2025*, 20310–20334. https://proceedings.iclr.cc/paper_files/paper/2025/hash/33dffa2e3d2ab74a783d1a8c292f66d9-Abstract-Conference.html — [Yalnızca özet okundu]

[58] Tam, Z. R., Wu, C.-K., Tsai, Y.-L., Lin, C.-Y., Lee, H.-Y., & Chen, Y.-N. (2024). Let Me Speak Freely? A Study on the Impact of Format Restrictions on Large Language Model Performance. *Proceedings of EMNLP 2024: Industry Track*, 1218–1236. https://aclanthology.org/2024.emnlp-industry.91 — [Yalnızca özet okundu]

*(Numaralandırmada [53] ve [54] boş bırakıldı. Cohen (1960) ve Landis ve Koch (1977) için ayrılmıştı, ancak özetleri okunmadığı için kaynakçaya alınmadılar; bkz. Bölüm 2.9'daki not.)*

---

**Raporda kullanırken dikkat edilecekler**

- arXiv ön baskıları hakemli değil. Raporda bunu belirtin ya da mümkünse hakemli kaynakları öne çıkarın: [1], [3], [4], [8], [9], [20], [24], [29], [30], [31], [40], [41], [57].
- Literatürden aktarılan sayıların neredeyse tamamı İngilizce (ya da Çince) veri ve 7B veya daha büyük modellerle elde edildi. Bizim 4B modelimize ve Türkçe mevzuata genellenmeleri için kendi ölçümlerimiz gerekli. Yukarıdaki "beklenen etki" değerleri birer hipotez olarak sunulmalı.
- "Bizim tahminimiz" diye işaretlenen gecikme değerleri, kendi ölçtüğümüz token/sn hızlarından yapılmış doğrusal kaba hesaplar.
