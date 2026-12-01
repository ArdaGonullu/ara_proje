# Arama ayarı karşılaştırması — kilitli kümesi

- Tarih: 28.11.2026 11:30 | Makine: node2 | Eski dönem olarak işaretli: 77 parça

Güncellik: yok = değişiklik yok · cikar = eski dönem duyuruları aramaya girmez · ceza:x = eski dönem duyurularının benzerliğinden x düşülür · yas:x = tarihli belgelerin benzerliğinden yaş(yıl) × x düşülür

Arama: yogun = yalnızca embedding · bm25 = yalnızca kelime eşleşmesi · rrf = iki sıralamanın birleşimi (Reciprocal Rank Fusion) · agirlik:x = ölçeklenmiş puanların ağırlıklı toplamı (BM25 ağırlığı x)

Genişletme: sorgudaki günlük ifadelere mevzuattaki karşılıkları eklenir (yalnızca kelime araması için; config: rag.es_anlamlilar) · reranker N: ilk N aday yeniden sıralama modeliyle (bge-reranker-v2-m3) yeniden sıralanır · yazma: yok = orijinal soru · birlikte = soru dil modeliyle mevzuat diline çevrilir, arama iki sorguyla yapılır, reranker orijinal soruyu görür · birlikte-rr = reranker de çeviriyi görür

## Hit@3 / Hit@5 (MRR)

| grup | sorgu | genişletme yok | genişletme rr |
|---|---|---|---|
| genel | 180 | 79% / 85% (0.68) | 83% / 86% (0.69) |
| v0 soruları (S001–S058) | 60 | 75% / 80% (0.60) | 80% / 82% (0.64) |
| kategori: Başvuru ve kabul | 9 | 44% / 44% (0.38) | 44% / 44% (0.38) |
| kategori: Danışman | 18 | 83% / 94% (0.76) | 83% / 94% (0.76) |
| kategori: Ders kaydı | 6 | 50% / 50% (0.31) | 50% / 50% (0.31) |
| kategori: Dersler ve değerlendirme | 15 | 93% / 93% (0.81) | 93% / 93% (0.88) |
| kategori: Doktora yeterlik | 6 | 67% / 83% (0.40) | 83% / 83% (0.42) |
| kategori: Geçişler | 12 | 50% / 50% (0.35) | 50% / 50% (0.35) |
| kategori: Kayıt | 3 | 100% / 100% (0.50) | 100% / 100% (0.50) |
| kategori: Kontenjan | 9 | 100% / 100% (0.89) | 100% / 100% (0.83) |
| kategori: Mezuniyet | 12 | 75% / 83% (0.73) | 67% / 83% (0.66) |
| kategori: Takvim ve duyurular | 6 | 83% / 100% (0.68) | 83% / 100% (0.68) |
| kategori: Tez ve jüri | 9 | 100% / 100% (1.00) | 100% / 100% (0.87) |
| kategori: Tez yazımı | 6 | 100% / 100% (1.00) | 100% / 100% (1.00) |
| kategori: Tez önerisi ve TİK | 6 | 83% / 83% (0.66) | 83% / 83% (0.66) |
| kategori: Tezsiz YL ve dönem projesi | 3 | 100% / 100% (1.00) | 100% / 100% (1.00) |
| kategori: Yayın şartı | 12 | 83% / 100% (0.70) | 92% / 100% (0.73) |
| kategori: Özel durumlar | 3 | 100% / 100% (0.83) | 100% / 100% (0.83) |
| kategori: Özel programlar | 3 | 100% / 100% (0.56) | 100% / 100% (0.56) |
| kategori: Öğrenci affı | 3 | 0% / 0% (0.11) | 0% / 0% (0.11) |
| kategori: Öğrenim süreleri | 12 | 50% / 75% (0.41) | 83% / 83% (0.49) |
| kategori: İletişim | 3 | 100% / 100% (0.61) | 100% / 100% (0.61) |
| kategori: İzin ve ek süre | 24 | 96% / 96% (0.88) | 100% / 100% (0.94) |
| kaynak türü: Bilgi belgesi | 33 | 82% / 88% (0.70) | 79% / 88% (0.66) |
| kaynak türü: Bilgi sayfası | 18 | 83% / 89% (0.64) | 83% / 89% (0.64) |
| kaynak türü: Duyuru | 6 | 50% / 50% (0.31) | 50% / 50% (0.31) |
| kaynak türü: Mevzuat | 105 | 87% / 92% (0.79) | 92% / 94% (0.81) |
| kaynak türü: karma | 18 | 39% / 44% (0.21) | 44% / 44% (0.23) |
| zorluk: Kolay | 48 | 94% / 94% (0.82) | 94% / 94% (0.80) |
| zorluk: Orta | 90 | 74% / 82% (0.62) | 78% / 82% (0.62) |
| zorluk: Zor | 42 | 74% / 81% (0.66) | 81% / 86% (0.70) |

## Genel ölçütler

| ayar | Hit@1 | Hit@3 | Hit@5 | Hit@10 | Hit@20 | Kısmi@5 | MRR | eşik 0,50'de kapsam içi ret | eşik 0,50'de kapsam dışı kabul | reranker sn/sorgu | yeniden yazma sn/sorgu | reranker eşik önerisi |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| genişletme yok | 54% | 79% | 85% | 90% | 90% | 92% | 0.68 | 1% | 75% | 0.983 | — | -0.076 (dengeli %79; kapsam dışı en yüksek 1.571) |
| genişletme rr | 54% | 83% | 86% | 91% | 91% | 93% | 0.69 | 1% | 75% | 0.995 | — | -0.66 (dengeli %77; kapsam dışı en yüksek 3.41) |

Not: reranker süresi yalnızca önbellekte olmayan çiftler için ölçülür (aynı çift ikinci kez puanlanmaz).

Her ayarın ayrıntılı raporu: veri/degerlendirme/retrieval_raporu_kilitli_<ayar>.md
