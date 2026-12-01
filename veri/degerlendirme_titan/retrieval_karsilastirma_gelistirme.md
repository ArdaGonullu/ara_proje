# Arama ayarı karşılaştırması — gelistirme kümesi

- Tarih: 27.11.2026 01:11 | Makine: node2 | Eski dönem olarak işaretli: 77 parça

Güncellik: yok = değişiklik yok · cikar = eski dönem duyuruları aramaya girmez · ceza:x = eski dönem duyurularının benzerliğinden x düşülür · yas:x = tarihli belgelerin benzerliğinden yaş(yıl) × x düşülür

Arama: yogun = yalnızca embedding · bm25 = yalnızca kelime eşleşmesi · rrf = iki sıralamanın birleşimi (Reciprocal Rank Fusion) · agirlik:x = ölçeklenmiş puanların ağırlıklı toplamı (BM25 ağırlığı x)

Genişletme: sorgudaki günlük ifadelere mevzuattaki karşılıkları eklenir (yalnızca kelime araması için; config: rag.es_anlamlilar) · reranker N: ilk N aday yeniden sıralama modeliyle (bge-reranker-v2-m3) yeniden sıralanır · yazma: yok = orijinal soru · birlikte = soru dil modeliyle mevzuat diline çevrilir, arama iki sorguyla yapılır, reranker orijinal soruyu görür · birlikte-rr = reranker de çeviriyi görür

## Hit@3 / Hit@5 (MRR)

| grup | sorgu | genişletme yok | genişletme var | genişletme rr |
|---|---|---|---|---|
| genel | 420 | 79% / 86% (0.70) | 79% / 87% (0.71) | 80% / 88% (0.72) |
| v0 soruları (S001–S058) | 114 | 70% / 83% (0.56) | 69% / 82% (0.56) | 68% / 82% (0.56) |
| kategori: Başvuru ve kabul | 39 | 74% / 82% (0.57) | 74% / 82% (0.59) | 74% / 82% (0.59) |
| kategori: Belge ve formlar | 9 | 89% / 89% (0.69) | 89% / 89% (0.69) | 89% / 89% (0.69) |
| kategori: Danışman | 15 | 93% / 93% (0.91) | 93% / 93% (0.91) | 100% / 100% (0.97) |
| kategori: Ders kaydı | 30 | 83% / 90% (0.75) | 83% / 90% (0.75) | 80% / 90% (0.72) |
| kategori: Ders yükü | 9 | 33% / 89% (0.24) | 33% / 89% (0.24) | 33% / 89% (0.24) |
| kategori: Dersler ve değerlendirme | 39 | 56% / 59% (0.51) | 56% / 59% (0.54) | 59% / 62% (0.58) |
| kategori: Doktora yeterlik | 12 | 67% / 83% (0.40) | 67% / 83% (0.40) | 67% / 83% (0.40) |
| kategori: Erasmus | 6 | 100% / 100% (0.92) | 100% / 100% (0.92) | 100% / 100% (0.92) |
| kategori: Etik | 6 | 100% / 100% (1.00) | 100% / 100% (1.00) | 100% / 100% (1.00) |
| kategori: Geçişler | 3 | 67% / 67% (0.50) | 67% / 67% (0.50) | 67% / 67% (0.50) |
| kategori: Kayıt | 18 | 72% / 78% (0.63) | 72% / 78% (0.63) | 83% / 83% (0.69) |
| kategori: Mezuniyet | 48 | 88% / 90% (0.78) | 88% / 90% (0.78) | 88% / 90% (0.78) |
| kategori: Ortak dersler | 3 | 100% / 100% (0.78) | 100% / 100% (0.78) | 100% / 100% (0.78) |
| kategori: Takvim ve duyurular | 27 | 78% / 85% (0.73) | 78% / 85% (0.73) | 74% / 85% (0.73) |
| kategori: Tez ve jüri | 33 | 85% / 97% (0.86) | 85% / 100% (0.87) | 88% / 100% (0.89) |
| kategori: Tez yazımı | 30 | 90% / 100% (0.85) | 90% / 100% (0.85) | 87% / 100% (0.83) |
| kategori: Tez önerisi ve TİK | 12 | 100% / 100% (0.74) | 100% / 100% (0.74) | 92% / 100% (0.67) |
| kategori: Tezsiz YL ve dönem projesi | 18 | 94% / 94% (0.84) | 94% / 94% (0.84) | 100% / 100% (0.89) |
| kategori: Yayın şartı | 9 | 78% / 100% (0.69) | 78% / 100% (0.69) | 78% / 100% (0.70) |
| kategori: Ödüller ve etkinlikler | 3 | 100% / 100% (1.00) | 100% / 100% (1.00) | 100% / 100% (1.00) |
| kategori: Özel durumlar | 3 | 0% / 0% (0.04) | 0% / 0% (0.04) | 0% / 0% (0.04) |
| kategori: Özel öğrenci | 6 | 83% / 83% (0.53) | 83% / 83% (0.53) | 83% / 83% (0.53) |
| kategori: Öğrenci affı | 3 | 67% / 100% (0.75) | 67% / 100% (0.75) | 67% / 100% (0.75) |
| kategori: Öğrenim süreleri | 12 | 50% / 67% (0.37) | 50% / 67% (0.38) | 58% / 75% (0.46) |
| kategori: İletişim ve sistemler | 9 | 78% / 78% (0.79) | 78% / 78% (0.79) | 78% / 78% (0.79) |
| kategori: İzin ve ek süre | 18 | 89% / 94% (0.84) | 94% / 100% (0.87) | 94% / 100% (0.89) |
| kaynak türü: Bilgi belgesi | 99 | 86% / 93% (0.80) | 86% / 93% (0.80) | 86% / 94% (0.80) |
| kaynak türü: Bilgi sayfası | 54 | 85% / 87% (0.76) | 85% / 87% (0.76) | 85% / 87% (0.76) |
| kaynak türü: Duyuru | 30 | 87% / 90% (0.81) | 90% / 93% (0.85) | 90% / 93% (0.85) |
| kaynak türü: Mevzuat | 222 | 77% / 86% (0.66) | 77% / 86% (0.67) | 79% / 88% (0.69) |
| kaynak türü: karma | 15 | 20% / 33% (0.13) | 20% / 33% (0.13) | 13% / 33% (0.11) |
| zorluk: Kolay | 114 | 82% / 89% (0.72) | 82% / 89% (0.72) | 81% / 89% (0.72) |
| zorluk: Orta | 213 | 82% / 88% (0.73) | 82% / 88% (0.73) | 82% / 89% (0.73) |
| zorluk: Zor | 93 | 69% / 80% (0.61) | 70% / 82% (0.64) | 75% / 85% (0.68) |

## Genel ölçütler

| ayar | Hit@1 | Hit@3 | Hit@5 | Hit@10 | Hit@20 | Kısmi@5 | MRR | eşik 0,50'de kapsam içi ret | eşik 0,50'de kapsam dışı kabul | reranker sn/sorgu | yeniden yazma sn/sorgu | reranker eşik önerisi |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| genişletme yok | 60% | 79% | 86% | 89% | 89% | 89% | 0.70 | 5% | 76% | — | — | -1.46 (dengeli %82; kapsam dışı en yüksek 4.425) |
| genişletme var | 60% | 79% | 87% | 90% | 90% | 89% | 0.71 | 5% | 76% | 0.111 | — | -1.46 (dengeli %82; kapsam dışı en yüksek 4.425) |
| genişletme rr | 61% | 80% | 88% | 90% | 90% | 90% | 0.72 | 5% | 76% | 0.921 | — | -1.46 (dengeli %84; kapsam dışı en yüksek 4.425) |

Not: reranker süresi yalnızca önbellekte olmayan çiftler için ölçülür (aynı çift ikinci kez puanlanmaz).

Her ayarın ayrıntılı raporu: veri/degerlendirme/retrieval_raporu_gelistirme_<ayar>.md
