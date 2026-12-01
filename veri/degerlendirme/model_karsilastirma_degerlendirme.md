# Model Karşılaştırması — Elle Değerlendirme (31.10.2026)

Kurulum: RAG (bge-m3, 5 parça) + yerel dil modeli (Ollama), MacBook Pro M1 Pro 16 GB.
Örneklem: test setinden rastgele 10 kapsam içi + 3 kapsam dışı soru (seed 42).
Her cevap test setindeki "Beklenen Cevap" ve kaynak maddeyle karşılaştırıldı.
Not: Örneklem küçüktür (n=10); sonuçlar eğilim gösterir, kesin sıralama değildir.

| Soru | Konu | qwen3.5:9b | gemma4:e4b | Arama (retrieval) |
|---|---|---|---|---|
| S041 | YL yayın şartı | Kısmen (kayıt dönemine göre doğru ayrım; uzun, kesildi) | **Yanlış** (PDF tablosu bozuk okundu, seçenekleri alanlara dağıttı) | doğru |
| S008 | Dönem içi hastalık izni | **Yanlış** ("Hayır, izinli sayılamazsınız" — maddeyi ters okudu) | Doğru (15 gün bilgisi eksik) | doğru |
| S002 | Tezsiz YL süresi | Doğru | Doğru | doğru |
| S048 | Genel başarı notu | Doğru | Doğru (kılavuzdaki farklı ifadeyi de ekledi) | doğru |
| S018 | Seminer/etik AGNO | Doğru (küçük gereksiz ek) | Doğru | doğru |
| S016 | YL'de lisans dersi | **Yanlış** (gereksiz reddetme — talimat kuralı hatası, düzeltildi) | **Yanlış** (ilgisiz müfredat kuralı) | **Madde 17 bulunamadı** |
| S015 | Başka üniversiteden ders | Kısmen (ders saydırmaya kaydı) | Kısmen (özel öğrenciliğe kaydı) | kısmen (Madde 17 yok) |
| S009 | Doğum ek süresi | Doğru (ilgisiz dolgu maddeler) | Doğru | doğru |
| S055 | Özel öğrenci | Doğru (EYK'yı "Üniversite YK" diye yanlış açtı) | Doğru | doğru |
| S007 | İzinli dönem süreye sayılır mı | Kısmen ("Hayır" diye başlayıp EYK'ya bırakıldığını söyledi) | Doğru | doğru |
| KD (3 soru) | Kapsam dışı | 3/3 doğru (2'si eşikte) | 3/3 doğru (2'si eşikte) | — |

## Özet

| | qwen3.5:9b | gemma4:e4b |
|---|---|---|
| Doğru | 5 | 7 |
| Kısmen | 3 | 1 |
| Yanlış | 2 | 2 |
| Kapsam dışı | 3/3 | 3/3 |
| Ortalama süre | 22,7 sn | 12,7 sn |
| Uydurma bilgi | yok (ama ilgisiz dolgu ve çelişkili açılışlar var) | yok |

## Bulgular

1. Bu örneklemde küçük model (gemma4:e4b) daha isabetli ve ~2 kat hızlı. Qwen daha uzun yazıyor,
   ilgisiz fıkraları ekliyor ve iki soruda cevaba yanlış bir "Hayır" ile başlıyor.
2. İki yanlışın kaynağı model değil, veri/arama:
   - S041: PDF'teki yayın şartı tablosu metne bozuk çıkıyor → tabloların yapılı çıkarılması gerekiyor.
   - S015/S016: Madde 17 (uzun, çok konulu madde) aramada bulunamıyor → parçalama/yeniden sıralama iyileştirmesi.
3. S016'daki Qwen reddi, talimattaki "lisans programı konuları" kuralının fazla geniş olmasından; kural daraltıldı.
4. Kapsam dışı sorular güvenle eleniyor; benzerlik eşiği (0,50) iki soruyu modele gitmeden yakaladı.
5. Mac'te süre darboğazı ilk kelimeye kadar geçen bağlam okuma süresi (10-25 sn); GPU sunucusunda < 1 sn beklenir.

## Sonraki adımlar (öneri)
- PDF tablolarının yapılı çıkarılması (yayın şartı, not tablosu)
- Arama iyileştirmesi: yeniden sıralayıcı (reranker), sorgu genişletme, uzun maddelerin konu bazlı bölünmesi
- GPU sunucusunda 27B sınıfı modellerle aynı karşılaştırmanın tekrarı
- Hibrit adım: öğrenci dili ↔ mevzuat dili eşleşmeleri ve kısa/nesnel cevap üslubu için LoRA ince ayarı
