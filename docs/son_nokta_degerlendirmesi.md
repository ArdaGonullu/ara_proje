# Fine-Tuning Öncesi Son Nokta Değerlendirmesi

*28.11.2026. Kaynak: `deney_kaydi.md` D36–D41b. Bütün kalite puanları kör puanlamadan alınmıştır: bağımsız puanlayıcı ajanlar cevabın hangi sistemden geldiğini bilmeden puanlar.*

## 1. Dondurulan sistem

| Bileşen | Seçim | Gerekçe |
|---|---|---|
| Cevap modeli | Gemma 4 E4B, **Google resmî QAT Q4_0** GGUF | Q4_K_M'ye göre cevap başına −1,0 sn, kalite eşdeğer (D38) |
| Asistan kafası (spekülatif çözme) | Unsloth QAT MTP başı, n_max 3 | Cevabı değiştirmez, yalnızca hızlandırır (kabul %72) |
| Çalıştırıcı | llama.cpp 6cb3e67 (3 Kasım), sm_52 için kaynaktan derleme | v1.1.0 yalnızca %1 hızlı (D39) |
| Flash attention | açık (`auto`) | Kapatılınca yazma −%22 (D36) |
| Arama | bge-m3 + BM25 (0,2), sözlük genişletmesi `rr`, bge-reranker-v2-m3 (10 aday), eşik −5,5, dinamik parça `goreli:3` | D29–D35 |
| Talimat | v1kt (tarih bilgili) | D31 |

## 2. Kalite

| Küme | Soru | Normal | Katı | D / K / Y / U / R |
|---|---|---|---|---|
| Geliştirme (ayar yapılan küme) | 157 | **83,1** | **60,2** | 121 / 19 / 15 / 0 / 2 |
| **Kilitli (hiç kullanılmamış)** | 68 | **80,1** | **58,1** | 48 / 13 / 5 / 0 / 2 |
| — kilitli, Claude'un yazdığı | 42 | 84,5 | 64,3 | |
| — kilitli, **danışman hocanın yazdığı** | 18 | **69,4** | **38,9** | |

**Puanlama.** D = 1, K = 0,5. "Katı" puanda, küçük bir ayrıntısı eksik olan doğru cevap 0,5 sayılır.

**Uyum yok.** Geliştirme ile kilitli küme arasındaki fark (−3 puan), 68 soruluk örneklemin hata payı (~±4) içinde kalıyor. Aynı yazarın sorularında ise iki küme aynı sonucu veriyor (83,2 ile 84,5). Yani sistem geliştirme kümesine aşırı uymamış.

**Asıl bulgu.** Bir alan uzmanının yazdığı sorularda puan 15 puan daha düşük. Gerçek kullanıcı soruları test kümesinden daha zor olabilir. Bu yüzden:
- Defne'nin yazacağı bağımsız küme önemli.
- Fine-tuning verisinde gerçekçi bir soru üslubu gerekiyor.

**Uydurma.** İki kümede de sıfır.

**Puanlayıcı güvenilirliği.** Aynı cevaplar iki ayrı turda farklı puanlayıcılara verildi. Kod uyuşması %93–95; toplam puan normalde ±1, katıda ±3 oynadı (D38, D41a). İnsan–puanlayıcı uyumu (kappa) henüz ölçülmedi.

### Nerede zayıf?
- **Zorluk.**
  - Geliştirme: Kolay 81,6 / Orta 89,4 / **Zor 71,0**
  - Kilitli: Kolay 96,9 / Orta 81,7 / **Zor 57,1**
- **Soru tipleri.**
  - Zayıf: netleştirme gerektiren belirsiz sorular, çelişkili ya da çok kaynaklı sorular, zamana bağlı koşullar (~33–50).
  - Güçlü: koşul/kural 82–88, olgusal 84–100, güncel takvim 75–100.
- **Kategoriler** (iki kümede de zayıf): yayın şartı (33–38), başvuru ve kabul (50–73), kontenjan (kilitli 33).

### Hataların kaynağı

| | Geliştirme | Kilitli |
|---|---|---|
| D olmayan kapsam içi cevap | 30 | 17 |
| — doğru kaynak ilk 5'te yok (**arama hatası**) | 6 | 5 |
| — kaynak modelin önündeyken yanlış veya eksik kullanılmış (**üretim hatası**) | **24 (%80)** | **12 (%70)** |

Kalan hataların büyük kısmı üretimden geliyor. Fine-tuning'in hedefi tam olarak bu.

**Hata türleri** (iki küme toplamı, D olmayan 56 cevap):

| Hata türü | Sayı |
|---|---|
| Eksik koşul | 16 |
| Konu kayması | 10 |
| Kapsam dışında yanlış yönlendirme | 9 |
| Yanlış bilgi | 7 |
| Zaman (geçmişi gelecek gibi sunmak) | 4 |
| Gereksiz ret | 4 |
| Eski kural | 3 |
| Çelişkili | 2 |
| Diğer | 1 |

### Fine-tuning hedefleri
1. **Koşulları eksiksiz aktarmak.** Program türüne göre ayrım (YL/doktora, lisans/YL derecesiyle kabul) ve "birlikte gerekir" koşulları.
2. **Doğru maddeye odaklanmak.** Kaynak modelin önünde olduğu halde komşu bir konuyu anlatmamak.
3. **Kapsam dışı sorularda doğru davranmak.** "Bu konu Enstitünün kapsamı dışında" deyip doğru birime yönlendirmek (SKS, Öğrenci İşleri, Uluslararası İlişkiler…). Hepsi aynı kalıp hata.
4. **Zaman.** Geçmiş tarihli duyuruyu gelecek gibi sunmamak, eski kuralı güncelden ayırmak (S104, S159, S062).
5. **Belirsiz sorularda** netleştirme istemek ya da durumları ayırarak cevap vermek.
6. **Gerçekçi soru üslubu.** Uzman ve öğrenci dilindeki sorulara dayanıklılık.

## 3. Hız (Titan X Maxwell, 2015)

| Ölçüm | Ortalama | Medyan | En yavaş %10 |
|---|---|---|---|
| **İlk kelime** (geliştirme, gerçek akış) | **3,83 sn** | 3,50 | 5,47 |
| **Toplam cevap** (geliştirme) | **6,99 sn** | 6,59 | 11,57 |
| İlk kelime / toplam (kilitli) | 3,83 / 6,86 sn | 3,60 / 6,26 | 5,71 / 10,68 |
| Girdi okuma hızı | 643 token/sn | 647 | 601 (p10) – 683 (p90) |
| Cevap yazma hızı (asistan kafasıyla) | 58 token/sn | 59 | 50 (p10) – 65 (p90) |
| Reranker | 1,02 sn | 1,00 | 1,19 |

**Süre dökümü** (ortalama):

| Aşama | Süre |
|---|---|
| Embedding | 0,03 sn |
| Reranker | 1,0 sn |
| Girdi okuma (~1.700 yeni token; 680 tokenlık talimat önbellekte) | 2,6 sn |
| Cevap yazma (~190 token) | 3,3 sn |

- **İlk kelimeyi en çok girdi uzunluğu belirliyor.** En uzun örnek 6.864 token ve ilk kelime 12 sn'de geliyor.
- **Toplam süreyi en çok cevap uzunluğu belirliyor.** Kolay sorular ortalama 5,7 sn, zor sorular 8,0 sn.
- **Kapsam dışı eşikte dönen sorular** ~0,9 sn'de cevaplanıyor.

### Hız yolculuğu (D3 → D39)
| Adım | Etki |
|---|---|
| Ollama + Vulkan → kaynaktan CUDA derlemesi (sm_52) | okuma 31 → 731 token/sn (×24) |
| `-ub 2048` | okuma +%9 |
| Asistan kafası (MTP) | yazma 28,7 → 46,7 token/sn (×1,6) |
| Reranker 20 → 10 aday, dinamik parça, sıcaklık 0 | cevap ~7,5 sn (D33) |
| Profil çıkarma + format çekirdek testi → **QAT Q4_0** | yazma 47 → 59 token/sn, cevap **−1,0 sn** |

### Denenip reddedilenler (ölçümle)
- **Flash attention'ı kapatmak:** yazma −%22.
- **CUDA graph yaması:** devreye girdiği doğrulandı, ama etkisi yok.
- **llama.cpp v1.1.0:** yalnızca −%1.
- **Gömme tablolarını GPU'ya taşımak:** etkisi yok, üstelik cevapları değiştiriyor.
- **Reranker:** toplu çalıştırma %12 daha yavaş. 8 aday seçeneği Arda'nın kararıyla alınmadı.
- **Küçük ayarlar:** `-bs`, ortam değişkenleri, asistan kafası parametreleri, `-ub`. Hepsi etkisiz.
- **Diğer formatlar:** Q8_0 daha yavaş. ggml-org Q4_0 hızlı ama kalitesi −2,2 puan.

### Bilerek yapılmayanlar (kalite önceliği / değmez)
- **Daha küçük model (E2B):** büyük kalite kaybı riski.
- **Kalite riskli kısaltmalar:** cevabı kısaltmak, parça sayısını azaltmak, bağlam budama.
- **Büyük mühendislik işleri:** kendi CUDA yazma çekirdeğimiz (profile göre en fazla ~0,3–0,5 sn), parça KV önbelleği.

## 4. Ölçüm notları
- **Isınma.** Kart ısınınca ~%10 yavaşlıyor (82 °C). Karşılaştırmalar ısınma + sıralı tekrar (A/B/A/B) ile yapıldı.
- **Belirlenimcilik.** Aynı ayarla yeniden başlatılan sunucu birebir aynı cevabı veriyor. Cevabı değiştirmeyen hız ayarları için kalite ölçümüne gerek yok.
- **Kilitli küme.** Bu ölçümden sonra kilitli kümeye göre hiçbir ayar yapılmadı. Bir sonraki kullanımı fine-tuning sonrasıdır.
