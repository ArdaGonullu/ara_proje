# İyileştirme planı (26.11.2026) — kalite ↑ ve süre ↓

Durum (D31): gemma4 rag5 + reranker eşiği (−5,5) + talimat v1kt + ret cümlesi temizliği.
Kör puan: normal 81,1 · katı 60,0 · kapsam dışı 13/17 · ortalama **10,2 sn** (ilk token 5,8 sn + yazma 4,5 sn).
Ortalama girdi ~3100 token, çıktı ~200 token (~44 token/sn). Aramanın doğru kaynağı hiç bulamadığı soru: ~11/140.

Sürenin yarıdan fazlası ilk kelimeden önce geçiyor (arama + reranker + girdiyi okuma) → hızda asıl hedef burası.

## Aşama 1 — ucuz ölçümler (LLM yok, dakikalar)
1. **Zaman dökümü:** embedding / reranker / prefill / yazma ayrı ayrı; sistem talimatı önbellekten mi okunuyor (llama.cpp prompt cache)?
2. **Reranker aday sayısı:** 12 / 20 / 30 → Hit@5 ve arama süresi.
3. **Parçalara bağlam başlığı** (belge › bölüm › madde; "contextual retrieval") → yeniden indeksle, Hit@5.
4. **Eski sürüm ayıklama** (aynı belgenin eski sürümü güncel sanılıyor: S151, S159).

## Aşama 2 — gemma koşuları (~27 dk/koşu, kör puanlama)
5. **Dinamik parça sayısı** (reranker puanına göre 2–5 parça) → kalite + hız.
6. **Tarih notunu kod hesaplasın** ("bu duyuru 5 ay önce yayımlandı") → S104 tipi hatalar.
7. **Parça sırası** (en ilgili başta/sonda; "lost in the middle").
8. **Few-shot:** talimata 2 örnek cevap (net hüküm + koşullar).
9. **Sıcaklık 0.**
10. **Cevap uzunluğu:** v1kt'de 166 → 203 token; gereksiz tekrarı kes.

## Paralel
- Kısa literatür taraması (contextual retrieval, parent-document/komşu parça, lost in the middle, few-shot, dinamik k) → raporun gerekçe kısmı.
- Defne: şüpheli beklenen cevaplar (S159, S039), kilitli küme doğrulaması.
- Demo: akış (streaming) → kullanıcı ilk kelimeyi görme süresi; hedef < 3 sn.
- Sonra: fine-tuning (kalan davranış hataları: tarih çıkarımı, yanlış "Evet", sayı karıştırma).
