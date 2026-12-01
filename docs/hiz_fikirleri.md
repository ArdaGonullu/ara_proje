# Hız Fikirleri — Ana Liste (D36+)

Okuma (prefill) ve yazma (decode) hızı için aklımıza gelen her fikir burada durur, kaybolmasın diye.

**Nasıl kullanılır**
- Her deneyden sonra **Durum** sütunu güncellenir.
- Ayrıntı ve kaynaklar `docs/hiz_arastirmasi.md` dosyasında. Bölüm numaraları (§) o dosyaya ait.

**Durum etiketleri:** ⏳ betikte, sırada · 🔬 ölçüldü · ✅ benimsendi · ❌ reddedildi · 💤 sonraya (onay ya da emek bekliyor)

**Referans (D32/D35).** Bir cevap ortalama ~7,5 sn sürüyor:
- reranker 0,95 sn
- okuma 3,5 sn, saniyede ~668 token
- yazma 4,4 sn, saniyede ~46 token (MTP ile)

İlk kelime ~3,7 sn'de geliyor. D14'e göre kapasiteyi de okuma sınırlıyor.

---

## A. Okuma (prefill)

| # | Fikir | Beklenen | Risk | İndirme | Nerede | Durum |
|---|---|---|---|---|---|---|
| O1 | **Gemma 4 KV-paylaşımlı katman budaması** (#31356, 03.11 21:30). Bizim derlemede yoksa v1.1.0'ı ayrı klasörde derle | ×1,3–1,6 okuma (tahmin) | düşük | llama.cpp kaynak kodu (git) | A0 kontrol, `hiz_b.sh` | ❌ — D36 A0: derleme tam da 6cb3e67 (#31356) commit'inde, budama ZATEN VAR. Okuma şu an budamalı hızda (~%55 FP32 verim) → kalan pay ancak çekirdek düzeyinde (O10) |
| O2 | Flash attention: üretimde `auto` → muhtemelen açık. D6'da okumayı %5–7 yavaşlatmıştı → `-fa off` | %0–7 | yok | — | A0 log, A1, A3 | ❌ — D36 A3: `-fa off` okumayı +%4,5 hızlandırdı ama yazmayı **−%22** yavaşlattı (MTP doğrulamasında FA önemli) → `auto` (açık) kalsın |
| O3 | Ortam değişkenleri: `GGML_CUDA_GRAPH_OPT=1`, `GGML_CUDA_DISABLE_FUSION=1` | %0–5 | yok | — | A1 | ❌ — D36 A1: GRAPH_OPT pp 756 / tg 29,1, DISABLE_FUSION 747 / 28,2 — kazanç yok |
| O4 | **Bağlamdaki fazlalığı ölç**: talimat / başlıklar / parça metinleri / soru token dökümü. Sonra gereksiz kısmı at | %0–20 (dökümle belli olacak) | düşük; kör puanlama | — | `10_hiz.py` (her koşuda) | 🔬 — D36: kullanıcı mesajı ort. 1.660 token = başlıklar 207 (%12, parça başı ~57) + parça metinleri 1.426 + soru 14. Fazlalık küçük; başlığı kısaltmak ≈ −0,1 sn ama tarih/belge adı gerekli → düşük öncelik |
| O5 | Cümle düzeyinde bağlam budama: bge-m3 cümle embedding'iyle ya da XProvence ile | −%20–50 token | **koşul/istisna kaybı**; kör puanlama | XProvence: ~2 GB + PyTorch, ticari olmayan lisans | — | ❌ Arda kararı (28.11): fine-tuning öncesi yapılmayacak — kalite riski. Öncelik kalite |
| O6 | Dinamik parça eşiğini sıkılaştırmak (goreli:3 → 2,5 vb.) | %10–20 | D33'te kaliteye dokunmuştu | — | — | ❌ Arda kararı (28.11): fine-tuning öncesi yapılmayacak — kalite riski. Öncelik kalite |
| O7 | Parça KV önbelleğini önceden hesaplamak (TurboRAG / CacheBlend / Block-Attention) | okuma ≪ 1 sn (teoride) | llama.cpp'de yok, büyük mühendislik, kalite riski | — | rapor: ileri çalışma | ❌ Arda kararı (28.11): fine-tuning öncesi yapılmayacak — araştırma projesi. Öncelik kalite |
| O8 | Parçaları sabit sırada dizmek → ardışık sorularda ortak önek önbellekten | küçük | sıra kaliteyi etkileyebilir | — | — | ❌ Arda kararı (28.11): fine-tuning öncesi yapılmayacak — kazanç çok küçük. Öncelik kalite |
| O9 | `-b`/`-ub` 1024 / 4096 yeniden taraması (D6'da 2048 seçildi), yeni derlemede | küçük | yok | — | `hiz_b.sh` B3 | ❌ — D37a: v1.1.0'da -ub 1024 / 2048 / 4096 = 724 / 760 / 759 → 2048 doğru, değişiklik yok |
| O11 | Önek önbelleği isabeti: ardışık sorularda ilk parça ne sıklıkla aynı? (O8'e değer mi?) | karar verisi | yok | — | loglardan, GPU'suz | ❌ Arda kararı (28.11): fine-tuning öncesi yapılmayacak — kazanç çok küçük. Öncelik kalite |
| O10 | Kendi CUDA çekirdeği: okuma, FP32 cuBLAS GEMM ile zaten tepe gücün ~%80'inde. Yalnızca profil başka bir şey gösterirse | düşük | emek | — | A5 nvprof | ❌ — D36b profil: okumada FP32 sgemm %71 pay ve tepe gücün ~%80'inde → çekirdek düzeyinde büyük pay yok. FA çekirdekleri ~%12 (v1.1.0 FA yeniden yazımıyla değişebilir → Y4) |

## B. Yazma (decode)

| # | Fikir | Beklenen | Risk | İndirme | Nerede | Durum |
|---|---|---|---|---|---|---|
| Y1 | **Q4_0 formatı**. Aynı mimarideki GTX 970'te K-quant'lardan %45–60 hızlı. Önce `test-backend-ops` ile çekirdek hızına bak | 29 → ~40–50 tok/sn (MTP'siz, tahmin) | **kalite**; kör puanlama şart | ~4,6 GB GGUF (+MTP başı) | A2 ve B4 karar verisi | 🔬 — D37b/c: ggml-org Q4_0 yazma +%25–30, cevap −1,0 sn; kalite −2,2 puan/100 (p≈0,3, anlamlı değil ama yön olumsuz; 'iki koşul birlikte' hatası 2 soruda). Naive dönüşüm → **Y12 (QAT) denenecek**, bu dosya üretime alınmadı |
| Y2 | Q8_0 / Q5 / Q6 formatları: çekirdek hızına göre | ? | kalite daha iyi, boyut büyük | evet | A2, B4 | ❌ — D36c: q8_0 yazmada q4_K'den yavaş (267 vs 207 µs), q5_K da yavaş → indirilmez. (q4_1 q4_0'dan %3 hızlı ama hazır dosyası yok) |
| Y3 | MTP taraması: n_max 2/4/5, p_min 0,5 (n_max 4/6). Taban n_max 3 | ±%0–5 | yok | — | A4 | 🔬 — D36: p_min 0,75 +%2,5 (Q4_K_M). D37b Q4_0'da: p_min 0,75 kabul %66→%80 ama hız ~aynı (60,3 vs ggml MTP 60,6); n4/n5 yavaş → format değişse de n_max 3 doğru |
| Y4 | llama.cpp v1.1.0: yazma tarafında da iyileştirme var mı | ? | düşük | git | `hiz_b.sh` B3/B5 | ❌ (şimdilik) — D39: QAT ile 157 soruda −0,06 sn (~%1), kalite eşit; geçiş riskine değmez. Derleme ~/fbe-rag/llama-yeni'de hazır |
| Y5 | CUDA graph yaması: Volta öncesinde kodda kapalı, tek satırla açılabilir | %0–15 | orta (neden kapatıldığı belirsiz) | — | `hiz_b.sh` B6 (git worktree, ayrı derleme) | ❌ — D37a: graph debug ile devreye girdiği doğrulandı (16× reused), hız yine aynı → yazmadaki ~%19 boşluk başlatma yükü değil |
| Y6 | `-bs` backend sampling (deneysel) | %0–5 | deneysel | — | A3 `bs` | ❌ — D36 A3: etkisi yok (30/30 aynı cevap, hız ±%0) |
| Y7 | Profil: yazmada zaman hangi çekirdeklerde, MMVQ + dp4a öykünmesi mi | karar verisi | yok | — | A5 nvprof | 🔬 — D36b: yazmada matvec GPU zamanının ~%80'i (Q4_K 13,1 + Q6_K 9,5 ms/token), bant genişliği verimi ~%38; ~%19 başlatma boşluğu (~1.100 çekirdek/token) |
| Y8 | Kendi MMVQ çekirdeği (sm_52 için, dp4a'sız) | ? — profil gösterirse | emek yüksek | — | — | ❌ Arda kararı (28.11): fine-tuning öncesi yapılmayacak — kazanç ~0,3–0,5 sn, emeğe değmez. Öncelik kalite |
| Y9 | Format değişirse MTP'yi yeniden tara | — | — | — | Y1 sonrası | 🔬 — D37b: ggml-Q4_0'da n_max 3 en iyi (n4/n5 yavaş, p_min etkisiz). QAT'ta ayrıca taranmadı (aynı format, aynı sonuç beklenir) |
| Y12 | **Google resmî QAT Q4_0** (`google/gemma-4-E4B-it-qat-q4_0-gguf`, 5,15 GB) + Unsloth QAT MTP başı. Q4_0'a göre eğitildiği için kalite kaybı daha az beklenir; hız ggml-org Q4_0'a yakın beklenir | yazma +%20–30, kalite ? | indirme | evet (5,2 GB) | `hiz_qat.sh` (D38) | ✅ **ÜRETİM** (D39, 28.11; Arda 'son nokta' olarak kabul etti) — −1,0 sn, kalite eşdeğer |
| Y13 | **Katman başı gömme tablosunu (PLE, 2,2 GB) ve token_embd'yi (0,5 GB) GPU'ya taşımak** (`-ot token_embd=CUDA0`). llama.cpp bunları 'girdi katmanı' sayıp CPU'da tutuyor → her kelimede grafik 2 parça (splits = 2, D37 debug logu). VRAM'de yer var | ? (yazmadaki açıklanamayan boşluğun bir kısmı) | yok (aynı hesap) | — | `hiz_d.sh` (D40) | ⏳ `hiz_d.sh` (D40) — Arda onayladı |
| Y14 | Yazma boşluğunu QAT ile yeniden profillemek (GPU meşgul süresi vs gerçek süre) | karar verisi (Y8 için) | yok | — | `hiz_d.sh` D2 | ⏳ `hiz_d.sh` (D40) — Arda onayladı |
| Y10 | Model dosyasındaki tensör tiplerini gör (hangi katman Q4_K, hangisi Q6_K) | karar verisi | yok | — | A0 `gguf_dump` | 🔬 — D36 A0: 189 Q4_K + 191 Q6_K tensör; PLE ve token_embd Q6_K → Q6_K payı yüksek, Q4_0 gerekçesi güçlendi |
| Y11 | Cevap uzunluğu (token sayısı): yazma süresi doğrudan buna bağlı; kaliteyle birlikte | değişken | kalite (D34'te 110 kelime reddedildi) | — | — | ❌ Arda kararı (28.11): fine-tuning öncesi yapılmayacak — kalite riski. Öncelik kalite |

## C. Reranker (ilk kelimeden önceki ~1 sn)

| # | Fikir | Beklenen | Risk | İndirme | Nerede | Durum |
|---|---|---|---|---|---|---|
| R1 | Toplu işleme: `-np 16 -c 32768 -b 4096 -ub 4096` (şu an -np 8, -ub 2048) | 0,95 → 0,6–0,8 sn | VRAM | — | A3 `faoff_rrtoplu` | ❌ — D36 A3: reranker −np 16 −ub 4096 **%12 daha yavaş** → mevcut −np 8 kalsın |
| R2 | Aday sayısı 10 → 8 / 6 (Hit@k önbellekten ölçülür) | ~0,1 sn/aday | Hit@5 kaybı | — | A0b | ❌ — D36 A0b: Hit@5 6 aday %85, 8 aday %87, 10 aday %88. Arda kararı (28.11): 10 aday kalsın |
| R3 | Daha küçük çok dilli reranker: jina-reranker-v2-base-multilingual (~305 MB, NC lisans) / gte-multilingual-reranker-base. ~×3,5 daha az hesap | ? | Türkçe kalite; llama.cpp uyumu belirsiz | evet | — | ❌ Arda kararı (28.11): fine-tuning öncesi yapılmayacak — indirme + kalite belirsiz, kazanç küçük. Öncelik kalite |
| R4 | Reranker'a parçanın yalnızca ilk ~256 tokenını vermek | uzun parçalarda kazanç | Hit@k | — | kod değişikliği | ❌ Arda kararı (28.11): fine-tuning öncesi yapılmayacak — kazanç ~0,2–0,35 sn, değmez. Öncelik kalite |

## D. İkisi birden

| # | Fikir | Beklenen | Risk | İndirme | Durum |
|---|---|---|---|---|---|
| H1 | Gemma 4 E2B | ~×1,7–2 | **büyük kalite kaybı olabilir** | ~3,4 GB | ❌ Arda kararı (28.11): fine-tuning öncesi yapılmayacak — kalite riski. Öncelik kalite |

## E. Kapasite (aynı anda çok kullanıcı)

| # | Fikir | Beklenen | Durum |
|---|---|---|---|
| K1 | Yeni derlemede `-np 2`: çok yuvalı budama (#32342) yalnızca b12588+'da var. D14'te 2 dizide toplam verim ×1,9 idi | kapasite ↑, tek kullanıcı süresi ≈ | 💤 (B sonrası) |
| K2 | Okuma hızlanırsa kapasite de artar (D14: kapasiteyi okuma sınırlıyor) — yük testini tekrarla | — | 💤 |

## F. Ölçüm notu
- **Puanlayıcı gürültüsü (D38):** aynı 140 cevap iki ayrı puanlayıcı turunda %93 aynı kod; toplam normal ±1, katı ±3 puan (140 soruda). Bundan küçük farklar 'eşit' sayılmalı.
- **Isınma etkisi (D36d):** dinlenmiş kart ilk ölçümde okumada +%9, yazmada +%12 hızlı. Karşılaştırmalar ısınma + A/B/A/B sırasıyla yapılmalı. Fan/saat ayarı lab kuralıyla yasak.

## Denendi, işe yaramadı ya da etkisiz (tekrar denemeyelim)
- n-gram speculative: yavaşlattı (D9/D10).
- KV önbelleğini q8_0 nicemlemek: Maxwell'de yazmayı yavaşlatıyor [araştırma §3].
- `GGML_CUDA_FORCE_MMQ` ve `FORCE_CUBLAS`: sm_52'de etkisiz. `DMMV_X`, `GGML_CUDA_F16` ve `PEER_MAX_BATCH_SIZE` artık yok.
- `-np 4` (paralel yuva): kapasiteyi düşürdü (D35).
- IQ formatları Maxwell'de yavaş. Ayrı küçük taslak model MTP'den kötü [araştırma].
- **Yasak (lab kuralı):** GPU saat ve güç sınırı değişikliği, sürücü ya da sistem paketi.
