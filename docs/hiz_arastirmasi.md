# Hız Araştırması: GTX Titan X (Maxwell, sm_52) üzerinde Gemma 4 E4B + llama.cpp

**Tarih:** 27.11.2026 · **Kapsam:** prefill (girdi okuma), decode (cevap yazma), reranker, profil araçları, model formatı · **Sunucuda hiçbir şey çalıştırılmadı.** Bu belge yalnızca okuma ve hesaba dayanıyor.

**Yöntem notu.**
- llama.cpp için asıl kaynak **güncel kaynak kodu**. `ggml-org/llama.cpp` master'ı 26.11.2026 tarihli `9fa7a33c` commit'inde klonlandı (son sürüm etiketi `v1.1.0`, 26.11.2026; build numarası `b12800`). Kod satırları ve commit mesajları doğrudan okundu (okuma düzeyi: **kod**). GitHub PR sayfaları bu oturumdan açılamadı. PR'lar için yalnızca commit mesajı ve diff okundu, PR tartışmaları okunmadı.
- Her bulgunun yanında **"bizim donanıma uygulanabilirlik"** yazıyor: sm_52, dp4a yok, hızlı FP16 yok, tensor core yok. Pascal (P40/1080) sonuçları dp4a'lı olduğu için doğrudan aktarılamaz.
- **"Çıkarım"** etiketli her şey bizim hesabımız ya da yorumumuz, kaynakta yazmıyor.
- Kendi ölçümlerimiz `deney_kaydi.md`'den alındı (D3, D5, D6, D7, D9, D10, D12–D14, D32, D35).

> **Doğrulama notu (Claude, ana oturum).** Kritik iddiaları llama.cpp deposunu ayrıca klonlayarak kontrol ettim:
> - Commit `6cb3e672e` "gemma4: graph optimizations (massive gains on pp for E2B and E4B) (#31356)" **var**.
>   - Tarihi 2026-11-03 20:30 +0200, yani TR saatiyle 21:30.
>   - İlk geçtiği etiket `b12095`.
>   - `prune_shared` satır sayısı: commit öncesinde 0, commit'te 6, güncel kodda 8.
>   - `v1.1.0` etiketi bu commit'i içeriyor. ✔
> - `--draft-max` v1.1.0'da gerçekten kaldırılmış ("the argument has been removed"). `--spec-draft-n-max` hem eski derleme döneminde hem v1.1.0'da var. ✔
> - **Düzeltme (§4, §7.9).** Bizim reranker `-np 8 -c 16384 -b 2048 -ub 2048` ile çalışıyor, "otomatik 4 yuva" ile değil.
>   - Önerilen `-c 8192`, 16 yuvada yuva başına 512 token eder; uzun parçaları sığdırmaz.
>   - `hiz_a.sh` bu yüzden `-np 16 -c 32768 -b 4096 -ub 4096` kullanıyor.
> - **Ek bulgu: flash attention üretimde açık olabilir.**
>   - `baslat.sh` sohbet sunucusuna `-fa` vermiyor; varsayılan `auto`.
>   - D6'da FA okumayı %5–7 yavaşlatmıştı.
>   - `hiz_a.sh` A0'da log satırını yazdırıyor, A3'te `-fa off` ölçüyor.

---

## 1. Özet: en umut verici deneyler (öncelik sırasıyla)

| # | Deney | Hedef | Beklenen kazanç | Emek | Risk | İndirme? |
|---|---|---|---|---|---|---|
| **1** | **Mevcut derlemede Gemma 4 "KV paylaşan katman budaması" var mı kontrol et. Yoksa `v1.1.0`'ı ayrı dizinde derle** (§2.3) | Prefill | Budama yoksa prefill matris çarpımı işi token başına **8,1 → 4,6 GFLOP**. Teorik üst sınır ×1,74, gerçekçi beklenti **×1,3–1,6** (çıkarım). Budama zaten varsa ~0 | Düşük (tek `grep` + 20–40 dk derleme) | Düşük–orta: yeni sürümde bayrak adları değişmiş olabilir | Hayır (git) |
| **2** | **`test-backend-ops perf` ile tip başına matris-vektör hızını ölç** (q4_0 / q4_K / q6_K / q8_0, n=1…8 ve 512) (§3.3, §7.3) | Karar verisi | Model indirmeden önce Q4_0'ın Titan X'te gerçekten hızlı olup olmadığını gösterir | Çok düşük (~5 dk) | Yok | Hayır |
| **3** | **Q4_0 GGUF'a geçiş** (ggml-org, 4,59 GB) (§3.3, §6) | Decode | GTX 970'te (aynı sm_52) Gemma 4 E2B'de Q4_0, K-quant'lardan **%45–60 hızlı** [21]. Bizde tahmini decode 29 → **~40–50 token/sn** (MTP'siz), prefill ≈ aynı (çıkarım) | Düşük | **Kalite**: Q4_0 dönüşümünün doğruluk kaybı raporlanmış [26]. Kör puanlamayla ölçülmeli | **Evet** (~4,6 GB + isteğe bağlı 60–100 MB MTP) |
| **4** | **Reranker sunucusunda toplu işleme**: `-np 16 -b/-ub 4096`, 10 adayın tek ubatch'te gitmesi (§4) | Reranker | 0,95 sn → ~0,6–0,8 sn (çıkarım) | Çok düşük | Düşük (VRAM'e bakılmalı) | Hayır |
| **5** | **MTP parametre taraması**: `--spec-draft-n-max 1..4` × `--spec-draft-p-min 0/0,5/0,75` (§3.4) | Decode | Kaba modelimize göre mevcut ayar (n_max=3) zaten tepeye yakın. **±%0–5** (çıkarım). Q4_0'a geçilirse optimum kayabilir, yeniden taranmalı | Düşük | Düşük | Hayır |
| **6** | **Ucuz ortam değişkeni ve bayrak A/B'leri**: `GGML_CUDA_GRAPH_OPT=1`, `GGML_CUDA_DISABLE_FUSION=1`, `-bs` (backend sampling, deneysel) (§3.5) | Decode | %0–5 (çıkarım) | Çok düşük | Düşük (`-bs` deneysel) | Hayır |
| **7** | **CUDA graph yaması**: llama.cpp, Volta öncesi GPU'larda CUDA graph'ı kodda kapatıyor. Tek satırlık yamayla ayrı derleme (§3.5) | Decode | Kernel başlatma yükü azalırsa **%0–15** (çıkarım, doğrulanmadı) | Orta | Orta (Maxwell'de neden kapatıldığı bilinmiyor) | Hayır |
| **8** | **Reranker aday sayısını önbellekteki puanlarla simüle et** (10 → 6–8) (§4) | Reranker | ~0,1 sn/aday | Çok düşük (GPU gerekmez) | Hit@5 kaybı ölçülmeli | Hayır |
| **9** | **Cümle/fıkra düzeyinde bağlam budama** (önceden hesaplı bge-m3 cümle embedding'leri ya da XProvence) (§2.4) | Prefill | Girdi tokenlarında −%20–50 → prefill −0,7–1,5 sn (çıkarım) | Orta–yüksek | **Kalite**: koşul ve istisna cümleleri düşebilir | XProvence için evet (~2 GB, PyTorch) |
| **10** | **Gemma 4 E2B** (efektif 2,3B) (§3.5) | İkisi de | ~×1,7–2 (çıkarım) | Düşük | **Kalite kaybı büyük olabilir** | Evet (~3,4 GB) |

**Denenmesine gerek olmayan ya da etkisiz olanlar** (gerekçeleri ilgili bölümlerde):
- `GGML_CUDA_FORCE_MMQ` ve `GGML_CUDA_FORCE_CUBLAS` sm_52'de **etkisiz** (§2.1).
- `GGML_CUDA_DMMV_X`, `GGML_CUDA_F16` ve `GGML_CUDA_PEER_MAX_BATCH_SIZE` **artık yok** (§2.1).
- KV önbelleğini nicemlemek (q8_0) Maxwell'de decode'u **yavaşlatıyor** [22].
- `--cache-reuse` bizim trafikte düşük isabetli, ayrıca kalite riski var (§2.5).
- TurboRAG, CacheBlend ve Block-Attention llama.cpp'de yok, bazıları ince ayar istiyor (§2.5).
- LLMLingua Türkçe mevzuat metninde riskli (§2.4).
- Ayrı küçük taslak model işe yaramaz, MTP daha iyi (§3.4).
- IQ formatları Maxwell'de yavaş (§3.3).

**Senaryo (çıkarım, tümü tutarsa):** 1. + 3. + 4. maddeler birlikte tutarsa toplam süre kabaca **7,5 sn → 5–6 sn** olur. Hesap: reranker 0,95 → ~0,7 sn, prefill 3,5 → ~2,2–2,7 sn (yalnızca budama eksikse), decode 4,4 → ~3,0–3,4 sn. Her kalemin ayrı ölçülmesi gerekiyor.

---

## 2. Prefill (girdi okuma)

### 2.1. sm_52'de hangi CUDA kod yolu çalışıyor?

Güncel koddan (master `9fa7a33c`) çıkan karar ağacı, nicemlenmiş (Q4_K vb.) ağırlıklar için [1][2][3][4]:

| Durum | Çalışan yol | Not |
|---|---|---|
| Batch (token) sayısı ≤ 8 | **MMVQ** (`mmvq.cu`) | `MMVQ_MAX_BATCH_SIZE 8` [3]. Aktivasyonlar q8_1'e nicemlenir, nokta çarpım `ggml_cuda_dp4a` ile yapılır. sm_52'de bu bir **yazılım öykünmesi**: dört ayrı int8 çarpma + toplama (`common.cuh`: `#if __CUDA_ARCH__ >= 610 → __dp4a, değilse bayt bayt çarp`) [4] |
| Batch > 8 (prefill, uzun doğrulama) | **Ağırlıkları FP32'ye aç (dequantize) + cuBLAS FP32 GEMM** | `ggml_cuda_should_use_mmq()` en yüksek derlenmiş mimari < 610 (dp4a) ise yalnızca **Pascal+ ve MoE** için true döner. Maxwell'de yoğun (dense) model için **asla MMQ kullanılmaz** [1]. cuBLAS hesap tipi: `fast_fp16_hardware_available(520) = false` → **F32** [2][4] |
| MMQ | Kullanılmıyor | `#ifdef GGML_CUDA_FORCE_MMQ` kontrolü dp4a kontrolünden **sonra** geliyor. Bu yüzden FORCE_MMQ sm_52'de hiçbir şeyi değiştirmez [1] |
| few-row MMQ (`mmq-few.cu`) | Kullanılmıyor | Yalnızca Ampere ile Blackwell arası [3] |
| DMMV | **Kaldırıldı** | "CUDA: remove DMMV, consolidate F16 mult mat vec (#10318)" (Kasım 2024) [16]. `GGML_CUDA_DMMV_X`, `GGML_CUDA_F16`, `KQUANTS_ITER`, `MMV_Y` ve `GGML_CUDA_PEER_MAX_BATCH_SIZE` kodda artık geçmiyor (grep ile doğrulandı) |

**Güncel CMake seçenekleri** (`ggml/CMakeLists.txt` ve `docs/build.md`) [6][7]:

| Seçenek | Varsayılan | Bize etkisi |
|---|---|---|
| `GGML_CUDA_FORCE_MMQ` | OFF | **Etkisiz** (yukarıda) |
| `GGML_CUDA_FORCE_CUBLAS` | OFF | Yalnızca MMQ ve few-row MMQ'yu kapatır. İkisi de sm_52'de zaten kapalı → **etkisiz** (kod: `mmq.cu` satır 395, `mmq-few.cu` satır 874) |
| `GGML_CUDA_FA` | ON | FlashAttention kernelleri derlenir. OFF yapılırsa `-fa` hiç kullanılamaz |
| `GGML_CUDA_FA_QUANTS` | `q4_0-q4_0;q8_0-q8_0;f16-f16;bf16-bf16;f8_e4m3-f8_e4m3` | Yalnızca nicemlenmiş KV için. Bize gerek yok |
| `GGML_CUDA_GRAPHS` | llama.cpp kökünden derlenince **ON** (kök `CMakeLists.txt` satır 170–172) | Derleniyor ama **Volta öncesinde çalışma anında kapatılıyor** (§3.5) |
| `GGML_CUDA_NCCL` | ON (bulunamazsa uyarı verip geçer) | Tek GPU, etkisiz |
| `GGML_CUDA_NO_VMM`, `GGML_CUDA_NO_PEER_COPY`, `GGML_CUDA_COMPRESSION_MODE` | — | Hıza etkisi yok |

**Çalışma anı ortam değişkenleri** (kodda `getenv` ile okunanlar) [2][7]:
- `GGML_CUDA_CUBLAS_COMPUTE_TYPE` (`f32`/`f16`/`bf16`): sm_52'de `f16` vermek CUBLAS_COMPUTE_16F ister. Maxwell'de yerel FP16 aritmetiği yok, büyük ihtimalle hata verir ya da yavaşlar (çıkarım). **Önerilmez.**
- `GGML_CUDA_DISABLE_GRAPHS`, `GGML_CUDA_GRAPH_OPT` (Q/K/V'yi eşzamanlı akışlarda çalıştırır [28]), `GGML_CUDA_GRAPH_CHUNK_SIZE`, `GGML_CUDA_DISABLE_FUSION`, `GGML_CUDA_NO_PINNED`, `GGML_CUDA_ENABLE_UNIFIED_MEMORY`.
- `GGML_SCHED_DEBUG` (graf bölünmelerini yazdırır, `ggml-backend.cpp`).

**Uygulanabilirlik:** Bunların hepsi doğrudan bizim sunucu için geçerli, çünkü kaynak sm_52 dalını okuyarak çıkarıldı.

### 2.2. "Prefill FP32 tavanına yakın mı?" kontrolü

**Gemma 4 E4B yapısı** (HF `config.json` [17]): hidden 2560, FFN 10240, 42 katman (35 kayan pencere + 7 tam dikkat), 8 Q başı / 2 KV başı, head_dim 256 (tam dikkat katmanlarında 512), **`num_kv_shared_layers = 18`**, PLE boyutu 256, vocab 262144, kayan pencere 512, bağlı (tied) embedding.

Kaynakta hazır bir FLOP tablosu yok. Aşağıdaki **hesap bizim** (token başına çarp-topla sayısı; FLOP = 2 × MAC):

| Parça | Parametre (≈ token başına MAC) |
|---|---|
| Kayan pencere katmanı (Q, K, V, O + MLP + PLE kapısı ve izdüşümü) | 13,1M + 78,6M + 1,3M ≈ **93,1M** |
| Tam dikkat katmanı (head_dim 512) | 26,2M + 78,6M + 1,3M ≈ **106,2M** |
| 42 katmanın tamamı | 35×93,1 + 7×106,2 ≈ **4,00B** |
| İlk 24 katman (KV üreten; 20 kayan + 4 tam) | ≈ **2,29B** |
| `per_layer_model_proj` | 27,5M |
| LM başı (bağlı embedding, 2560×262144) | 671M (yalnızca çıktı tokenlarında) |
| `per_layer_token_embd` (10752×262144) | 2,82B parametre, **matris çarpımı değil, satır okuma (GET_ROWS)** |

Toplam ≈ 4,0 + 0,67 + 2,82 ≈ **7,5B**, yani sizin "7,5B" değerinizle örtüşüyor. "4,5B efektif" ifadesi [18] de katmanlar + LM başı (≈ 4,7B) ile uyumlu.

**Prompt tokenı başına iş:**
- **Budama yoksa** (her token 42 katmandan geçer): ≈ 4,03B MAC = **8,1 GFLOP**.
- **Budama varsa** (§2.3; KV paylaşan son 18 katman yalnızca çıktı tokenı için hesaplanır): ≈ 2,31B MAC = **4,6 GFLOP**.
- Dikkat (attention) skorları ek olarak %4–9 getirir (çıkarım).

**Tavan:** Titan X'te 3072 CUDA çekirdeği var, 1000/1075 MHz [19] → FP32 tepe 6,1–6,6 TFLOPS. D5'te sıcak kart ortalama ~1,02 GHz'de çalışıyordu → ~6,3 TFLOPS. Sıcak sürekli yük tavanı token başına iş miktarına göre şöyle (çıkarım):

| Senaryo | 668 token/sn'de efektif hız | Tepeye oranı | Bu oranda tavan |
|---|---|---|---|
| Budama yok (8,1 GFLOP + dikkat) | ≈ 5,5 TFLOPS | **~%85–88** | ~760–780 token/sn |
| Budama var (4,6 GFLOP + dikkat) | ≈ 3,2 TFLOPS | **~%50** | ~1300 token/sn (teorik) |

**Kıyas:** Aynı yongalı Tesla M40'ta (3072 çekirdek, "7 TFLOPS boost", 288 GB/s [24b]) Llama 2 7B Q4_0 pp512 = **282,65 token/sn** [20]. Bu ≈ 3,8 TFLOPS, tepenin ~%54'ü (çıkarım; daha eski bir build ve küçük batch).

**Sonuç (çıkarım).** Sizin "prefill FP32 tavanına yakın" yorumunuz **yalnızca budama yoksa** doğru. O durumda %85+ verimlilik, dequantize + SGEMM yolu için şüphe uyandıracak kadar yüksek, ama imkânsız değil. Budama varsa ~%50 verimdeyiz ve kalan pay ancak kernel işiyle (cuBLAS dışı bir yolla) alınabilir; bu da gerçekçi değil. Hangisinin geçerli olduğu bir `grep` ile kesinleşiyor (§2.3, §7.1).

### 2.3. En önemli bulgu: Gemma 4 prefill budaması (`prune_shared`)

- **Commit `6cb3e672`, "gemma4: graph optimizations (massive gains on pp for E2B and E4B) (#31356)"**, 03.11.2026 10:30 PST (Türkiye saatiyle 21:30) [9].
- Fikir: KV paylaşan katmanlar KV önbelleğine yazmıyor. Bu yüzden ilk KV paylaşan katmandan önce **çıktı istenmeyen prompt satırları atılıyor**. E4B'de 42 katmanın son 18'i bu durumda. Kod: `src/models/gemma4.cpp` satır 222–268 [8].
- Aynı commit **MTP ile uyumu da sağlıyor**. Taslak bağlamı hedefin KV'sini paylaştığında (Gemma 4 asistanı), hedeften yalnızca son satırın gizli durumu ("masked h_nextn") çekiliyor. Böylece budama MTP açıkken de çalışıyor [9][11]. Bunun öncesinde (ya da başka spekülatif modlarda) MTP her satırın gizli durumunu istediği için budama yapılamıyordu.
- **Sizin derlemeniz:** D3, 03.11.2026'da derlendi. Commit o gün Türkiye saatiyle 21:30'da girdi. **Derlemeniz büyük ihtimalle bunu içermiyor (çıkarım).** Kesin kontrol: kaynak ağacınızda `grep -c prune_shared src/models/gemma4.cpp`. **0 çıkarsa budama yok**; bu dize commit'ten önceki sürümde 0 kez geçiyor (doğrulandı). Build etiketi olarak `b12095` ve sonrası içeriyor.
- **İkinci parça:** Commit `18486280` (#32342, 20.11.2026, `b12588`). Bundan önce budama yalnızca `n_seq_max == 1` iken (yani `-np 1`) açıktı. Bu commit çok yuvalı (multi-seq) durumda da açtı [10]. **Bizim `-np 1` üretim ayarı için ilk commit yeterli.** Kapasite testlerinde `-np 4` kullanılacaksa ikincisi de gerekli.
- **Uygulanabilirlik:** Mimariden bağımsız. Hesap işini azaltıyor ve Maxwell'de prefill hesap sınırlı olduğu için **doğrudan kazanç** bekleniyor. Commit başlığı "massive gains" diyor ama PR sayfasındaki sayılar okunamadı. Kendi ölçümümüz şart.

### 2.4. llama-server'da prefill'i etkileyen ayarlar

| Ayar | Durum ve öneri |
|---|---|
| `-ub` / `-b` | D6: `-ub 2048` en iyisiydi (+%9). İsteklerin ~2.000 yeni tokenı tek ubatch'e sığıyor. Budamayla birlikte de mantıklı. Yeni derlemede 1024/2048/4096 bir kez daha taranmalı (çıkarım). |
| `-fa` | Varsayılan artık `auto` (`common.h`: `LLAMA_FLASH_ATTN_TYPE_AUTO`) [11]. **`baslat.sh`'de açıkça `-fa off` olduğundan emin olun.** D6: FA prefill'i %5–7 yavaşlattı. Maxwell'de FA'nın tensor core'suz "tile/vec" kernelleri seçiliyor (`fattn.cu`, "no tensor cores → tile") [5]. 25.11'de FA veri yükleme kodu yeniden yazıldı (#32901). Yeni derlemede FA açık/kapalı **yeniden ölçülmeli**. |
| KV tipi (`-ctk/-ctv`) | f16 kalsın. Bağlam kısa (~3k), KV küçük. q8_0, GTX 970'te decode'u %24 yavaşlattı [22]. |
| `--cache-reuse N` | §2.5'e bakın. Gemma 4'te yalnızca `--swa-full` ile çalışır, çok kipli (mmproj yüklü) modda kapanır. |
| `--cache-ram` (varsayılan 8192 MiB) ve `--ctx-checkpoints` (varsayılan 32) | Sistem talimatı önbelleği zaten çalışıyor (D32). 23–24.11'de prompt önbelleği arama ve geri yükleme hataları düzeltildi (#28992, #32828, #30997). 05.11'de SWA checkpoint'lerinin derin kopyası yerine referans sayımı geldi (#30137) [15]. Bunlar ancak güncellemeyle gelir. Küçük ama bedava kazanç (çıkarım). |
| `-np` | Üretimde 1. Budama < b12588'de yalnızca 1 yuvada açık (§2.3). |
| `--no-mmproj` | `-hf` ile indirirken çok kipli projektörü yüklememek için. Hem VRAM'den hem `cache_reuse` kısıtından kurtarır (`arg.cpp`). |

**PLE tablosu nerede?** `per_layer_token_embd` bir "LAYER_INPUT / GET_ROWS" tensörü (`llama-arch.cpp` satır 1227), girdi katmanı da CPU'ya yerleştiriliyor (`llama-model.cpp` satır 1923) [8]. CUDA'nın op-offload kuralı GET_ROWS'u hiç GPU'ya taşımıyor (`get_op_batch_size` → 0) [2]. Yani 2,8B parametrelik tablo **CPU RAM'de** duruyor, istek başına yalnızca kullanılan satırlar GPU'ya kopyalanıyor (~2.000 token × 10752 × 4 B ≈ 86 MB, PCIe'de birkaç ms; çıkarım). Darboğaz değil. `--lazy-mode` varsayılanı `auto` ve yalnızca >4 GiB tensörleri diskten tembel okuyor, bizim tablo bu eşiğin altında.

### 2.5. Bağlamı kısaltma ve önceden hesaplanmış KV

**(a) Prompt tokenlarını azaltmak.** Elimizdeki en güvenilir kaldıraç bu. Dinamik k zaten uygulandı (D33/D34: ortalama 3,7 parça).

| Yöntem | Türkçe/çok dilli? | Gecikme maliyeti | Bizim için |
|---|---|---|---|
| **XProvence** [29][30] | bge-reranker-v2-m3 tabanlı (**bizim reranker'ın kendisi**). 16 dilde eğitildi. **Türkçe eğitimde yok**, MKQA'da "görülmemiş dil" olarak değerlendirildi | "Zero-cost": budama reranker'ın ileri geçişinde yapılıyor. Ölçülmüş gecikme yok | MKQA/TyDiQA'da **%40–60 sıkıştırma, tam bağlamla aynı başarı** (makale). Reranker puanını da veriyor, yani mevcut reranker'ın yerine geçebilir. **Engeller:** PyTorch ve `trust_remote_code` gerekiyor. Lisans **CC BY-NC-ND 4.0** (kart içinde tutarsız). PyTorch'un sm_52 desteği sürüme bağlı: CUDA 12.x tekerlekleri en son PyTorch 2.14'te var [43]. Sürücümüz CUDA 12.2. Kısacası kurulum riskli (çıkarım). |
| Provence (orijinal) | Yalnızca İngilizce (önceki taramamız, [9] orada) | Batch 1'de ~×1,2 | Uymaz |
| LLMLingua-2 [33] | XLM-RoBERTa-large / mBERT kodlayıcı. Eğitim verisinin dili özette belirtilmemiş | Kendisi de ek bir 560M model geçişi | "2–5× sıkıştırmada uçtan uca 1,6–2,9×" (özet). **Mevzuat metninde "değil", sayı veya süre düşürme riski** var (çıkarım). Önerilmez |
| **Önceden hesaplı cümle embedding'iyle süzme** (bizim fikir, çıkarım) | bge-m3 Türkçe'de zaten iyi | ~0 ms (cümle vektörleri indekslemede bir kez hesaplanır, sorgu vektörü zaten var) | Uzun parçalarda soruya en uzak cümle veya fıkraları atmak. **Risk:** koşul ve istisna cümleleri düşebilir, D28/D31'de en çok bundan puan kaybettik. Mutlaka kör puanlamayla ölçülmeli. Başlık ve madde numarası her zaman korunmalı |

**(b) Parça başına önceden hesaplanmış KV önbelleği.**

| Yöntem | Ne iddia ediyor | llama.cpp'de var mı? |
|---|---|---|
| TurboRAG | Parça KV'lerini önceden hesaplayıp birleştirerek TTFT'de ortalama ×8,6 (önceki taramamız [38]). **İnce ayar gerekiyor** | Yok |
| CacheBlend [31] | Parça KV'lerini yeniden kullanıp "küçük bir token alt kümesini" yeniden hesaplıyor. TTFT'de ×2,2–3,3, verimde ×2,8–5, "kaliteden ödün vermeden" (özet). LMCache üzerine kurulu | Yok |
| Block-Attention [32] | Blokları bağımsız kodluyor, **ince ayar gerekiyor**. 32K girdide TTFT −%98,7 (özet) | Yok |
| llama.cpp `--cache-reuse N` | Aynı yuvanın **önceki** prompt'unda geçen ≥N tokenluk parçaları KV kaydırmayla (RoPE shift) yeni konuma taşıyor. **Yeniden hesaplama yok.** Yani CacheBlend'in "hiç yeniden hesaplamayan" sürümü | Var, ama: (1) `llama_memory_can_shift` gerekiyor. Gemma 4'ün iSWA önbelleğinde bu ancak taban ve SWA önbellek boyutları eşitse true, yani **`--swa-full` zorunlu** (`llama-kv-cache-iswa.cpp` satır 251–255). (2) Çok kipli modda kapanıyor (`server-context.cpp` satır 1430–1449). (3) `-np 1`'de yalnızca **son** isteğin parçaları aday [13] |

**Değerlendirme (çıkarım).** Farklı sorular farklı parça kümeleri getiriyor. `--cache-reuse` ancak art arda gelen sorular aynı parçaları paylaşırsa işe yarar. Kayan parçanın KV'si eski bağlamla hesaplandığı için kalite de değişir. Gemma 4'ün paylaşılan KV'si ve MTP asistanının aynı KV'yi okuması işi daha da riskli kılıyor. **Öncelik düşük.** Denenirse ayrı bir test sunucusunda `--swa-full --cache-reuse 64` ile, gerçek sırada gelen sorularla hem süre hem kör puan ölçülmeli. Slot kaydetme/geri yükleme (`--slot-save-path`) bütün diziyi önek olarak kaydediyor. Parça düzeyinde birleştirme yapmıyor.

**(c) Önek önbelleği isabeti için parça sıralaması.** Prompt düzeni sistem (684 token, önbellekte) + parçalar + soru. İki istek ancak **ilk parçaları aynıysa** sistem talimatından öteye ortak önek paylaşır. Parçaları puan yerine sabit bir sırayla (ör. belge kimliğiyle) dizmek isabeti biraz artırabilir. Ama sıralama kaliteyi etkiler ("lost in the middle"; önceki tarama §2.2). Getirisi trafiğe bağlı. **Önce loglardan ölçün:** son N istekte ilk parçanın bir önceki istekle aynı olma oranı. Bu oran düşükse (muhtemelen öyle) uğraşmaya değmez (çıkarım).

---

## 3. Decode (cevap yazma)

### 3.1. Kod yolu ve bant genişliği kontrolü

- Decode (1 token) ve spekülatif doğrulama (≤ 8 token) **MMVQ + öykünülmüş dp4a** ile yapılıyor (§2.1). **Batch 9 ve üstünde** yol dequantize + cuBLAS FP32'ye geçiyor. Bu her adımda bütün ağırlıkları FP32'ye açmak demek. Dolayısıyla **`--spec-draft-n-max` ≤ 7 kalmalı** (doğrulama batch'i = n_max + 1 ≤ 8) [3]. Bu sınır koddan çıkarıldı. Aşılırsa büyük yavaşlama bekleniyor (çıkarım).
- Maxwell'de yerel 32 bit tamsayı çarpması yok. Titan X'te (cc 5.2) bir tamsayı çarpması ~4–5 XMAD komutuna açılıyor (NVIDIA forumu, kullanıcı ölçümü) [23]. Öykünülmüş dp4a bu yüzden pahalı.

**Bant genişliği tavanı, düzeltilmiş hesap (çıkarım).** Token başına GPU'dan okunan ağırlık 4–5 GB değil, **~3,0 GB**. Çünkü 2,8B parametrelik PLE tablosu CPU'da ve token başına yalnızca bir satırı okunuyor (§2.4). Hesap:
- 42 katman ≈ 4,0B parametre × ~4,9 bit (Q4_K_M karışımı) ≈ 2,45 GB.
- LM başı 671M × ~6,56 bit (Q6_K varsayımı) ≈ 0,55 GB.
- Bu tip dağılımı **varsayım**. Dosya boyutuyla tutarlı (≈ 5,35 GB tahmin, 5,49 GB gerçek), ama `gguf_dump.py` ile doğrulanmalı (§7.2).
- Tavan: 336,5 GB/s [19] / 3,0 GB ≈ **112 token/sn**. Bant genişliğinin %70–80'i gerçekçi kabul edilirse ~80–90 token/sn.

Bizim 29 token/sn bu tavanın **%26'sı**. Kıyaslar:
- Aynı yongalı M40'ta Llama 2 7B **Q4_0** tg128 = **38,04 token/sn** [20]. ~3,56 GiB × 38 / 288 GB/s ≈ bant genişliğinin **%50'si** (çıkarım).
- Titan X'in bant genişliğiyle aynı verimde bizim 3,0 GB'lık model ~50 token/sn yapmalıydı (çıkarım).
- Aradaki ~×1,7'lik fark, GTX 970'teki **Q4_0 / K-quant farkıyla** (×1,45–1,6) [21] aynı büyüklükte.

**Sonuç (çıkarım):** Decode'daki kaybın büyük kısmı **K-quant (Q4_K/Q6_K) açma maliyetinden** geliyor olabilir. Kalan kısım muhtemelen kernel başlatma yükü (CUDA graph kapalı, §3.5), 262k'lık sözlükte örnekleme ve Gemma 4'ün çok sayıda küçük işlemi. Bu hipotez §7.3'teki `test-backend-ops` ölçümüyle 5 dakikada sınanabilir.

### 3.2. Pascal ile Maxwell arasındaki fark

P40 ve 1080 Ti'de dp4a var. Bu kartlarda prefill için MMQ, decode için yerel dp4a'lı MMVQ çalışıyor. Örneğin P40 Llama 2 7B Q4_0 pp512 1007 token/sn, tg128 54,7 token/sn [20]. **Bu sonuçlar bize aktarılamaz.** Bizim için doğru vekil aynı GM200 yongalı **M40** ve aynı sm_52'li **GTX 970**.

### 3.3. Nicemleme formatı karşılaştırması (sm_52)

| Format | Decode (MMVQ, öykünülmüş dp4a) | Prefill (FP32'ye açma + SGEMM) | Kanıt ve not |
|---|---|---|---|
| **Q4_0** | **Muhtemelen en hızlı 4 bit** | ≈ aynı (açma maliyeti küçük) | GTX 970 + Gemma 4 E2B: QAT Q4_0 ortalama **47,6** token/sn. Q3_K_M 29,6, IQ3_M 30,7, Q2_K 32,8 [21]. Yazarın yorumu: kart "dequant-bound", en basit açma (Q4_0) kazanıyor. **Q4_K_M o testte yok**, ama Q3_K da K-quant ailesinden |
| Q4_K_M (şu an) | Daha yavaş (alt blok ölçekleri) | ≈ aynı | Bizim 29 token/sn |
| Q8_0 | Bayt başına iş benzer ama veri 2 kat → muhtemelen Q4_0'dan yavaş, Q4_K_M'ye yakın (çıkarım) | ≈ aynı | `test-backend-ops` ile bakmadan **8 GB indirmeyin** |
| Q5_K / Q6_K | K-quant, yavaş taraf | ≈ aynı | `mmvq.cu` Volta için q4_K, q5_K ve q6_K'yi küçük batch'lerde bile ayrı ayarlıyor. Maxwell için özel tablo yok [3] |
| IQ (IQ4_XS, IQ3, IQ2) | Yavaş | ≈ aynı | `mmvq.cu`'da "iq_slow_other" listesi (IQ4_XS dahil) Turing öncesinde yavaş kabul ediliyor [3]. GTX 970'te IQ3_M 30,7 [21] |
| F16 / BF16 | VRAM'e sığmaz (~15 GB) | — | — |

**Gemma 4'e özgü notlar:**
- ggml-org'un E4B deposunda Q4_0 **4,59 GB**, Q8_0 8,03 GB, BF16 15,1 GB. MTP dosyaları: Q4_0 59,7 MB, Q8_0 98,7 MB, BF16 172 MB. Sayfa kaynak model olarak `gemma-4-E4B-it-qat-q4_0-unquantized` gösteriyor [24].
- **Kalite uyarısı (Unsloth) [26]:** "QAT BF16'dan llama.cpp Q4_0'a dönüşüm kayıpsız değil" (F16 ve BF16 ölçek farkı). E4B için "naive Q4_0" (5,15 GB): ortalama KLD 0,03778, top-1 %90,94. Onların UD-Q4_K_XL'i (4,22 GB): KLD 0,00121, top-1 %98,54. Referansın tam tanımı sayfada belirsiz ("vs BF16"). UD-Q4_K_XL K-quant olduğu için Maxwell'de hız avantajı beklenmez (çıkarım).
- Google E2B için resmî QAT Q4_0 GGUF yayımlıyor (3,35 GB) [27]. E4B için aynı adlı resmî depo arama sonuçlarında doğrulanamadı.
- **Karar mantığı:** Q4_0 hızlıysa (test-backend-ops ve llama-bench) kalite kör puanlamayla ölçülür. Kayıp ±1,5 puanlık gürültü bandındaysa (D33) geçilir.

### 3.4. Speculative decoding ve MTP parametreleri

**Güncel bayrak adları** (`common/arg.cpp`, `docs/speculative.md`) [11][12]:

| Bayrak | Varsayılan | Not |
|---|---|---|
| `--spec-type draft-mtp` | `none` | Gemma 4 asistanı için |
| `--spec-draft-model` / `-md` | — | Asistan GGUF dosyası |
| `--spec-draft-n-max N` | **3** | Taslak uzunluğu. **Eski `--draft-max` / `--draft-n` / `--draft` kaldırıldı**, verilirse hata alırsınız ("use --spec-draft-n-max") |
| `--spec-draft-n-min N` | 0 | Bundan kısa taslak atılır. **Eski `--draft-min` kaldırıldı** |
| `--spec-draft-p-min P` (eski adı `--draft-p-min` de geçerli) | 0,0 | Taslak tokenının en yüksek olasılığı P'nin altına düşünce taslak kesilir (`speculative.cpp` satır ~2340). MTP taslak örnekleyicisi **top-k=10** ile çalışıyor, olasılıklar bu 10 aday üzerinden. Eşik deneysel ayarlanmalı |
| `--spec-draft-p-split` | 0,1 | — |
| `--spec-draft-sampling greedy\|probabilistic` | greedy | Sıcaklık 0 kullandığımız için greedy |
| `--spec-draft-backend-sampling` | açık | Taslak örneklemesi GPU'da |
| `--spec-draft-type-k/-v`, `--spec-draft-ngl`, `--spec-draft-n-ubatch` | — | Bizim için gereksiz |

Gemma 4 asistanı **hedefin KV önbelleğini paylaşıyor** (`is_mem_shared`). Bütün taslak tokenları aynı pozisyonla tek grafikte çalışıyor (HF'nin gemma4_assistant belgesine atıfla, `speculative.cpp` satır 2376) [11]. Asistan çıktısında 262k'lık tam sözlük LM başı kullanılıyor. `masked_embd_centroids` tensörleri "gerekli değil" diye yükleniyor ama hesapta kullanılmıyor (`gemma4-assistant.cpp`).

**Taslak uzunluğu ile kabul arasındaki ödünleşim: Maxwell'e özgü kaba model (çıkarım).** D14'te paralel 1/2/4/8 dizide adım süresi 29,0 / 30,9 / 50,3 / 92,0 ms çıkmıştı. Yani doğrulama maliyeti 2 tokene kadar neredeyse bedava, 4 tokende ×1,73, 8 tokende ×3,2. Bu, decode'un hesap sınırlı olduğunu gösteriyor: her ek sütun pahalı. D7/D10'daki ölçüm (n_max=3, kabul %71, 28,7 → 46,7 token/sn) ile kalibre edince:
- Konum başına koşullu kabul α ≈ 0,84 (çünkü (α+α²+α³)/3 = 0,71).
- Taslak maliyeti ≈ 2,3 ms/token.

Tahmini çıktı (token/sn):

| n_max | Adım başına token | Adım süresi (ms) | Tahmin |
|---|---|---|---|
| 1 | 1,84 | ~39 | ~47 |
| 2 | 2,55 | ~53 | **~48** |
| 3 (şu an) | 3,14 | ~67 | 46,7 (ölçülen, kalibrasyon noktası) |
| 4 | 3,64 | ~82 | ~44 |
| 5 | 4,05 | ~97 | ~42 |

**Yorum (çıkarım).**
- Eğri düz. Mevcut ayar optimuma yakın, n_max=2 belki +%2. `--spec-draft-p-min 0,5–0,75` düşük güvenli taslakları keserek pahalı doğrulama sütunlarından tasarruf edebilir.
- **Model Q4_0'a geçerse** MMVQ daha bant genişliği sınırlı hale gelir ve çok sütunlu doğrulama göreli olarak ucuzlar. Optimum o zaman n_max 3–5'e kayabilir. **Tarama model değişikliğinden sonra tekrarlanmalı.**
- n-gram'ın yavaşlatması (D9, kabul %11) da aynı nedenden: tutmayan her taslak tokenı Maxwell'de pahalı.

**Ayrı küçük taslak model mi? (çıkarım)** Gemma 4'te E2B'den küçük bir model yok. E2B'yi taslak olarak kullanmak her taslak tokenında E4B'nin yaklaşık yarısı kadar iş demek. Kabul ~%84 olsa bile kazanç kalmaz. EAGLE-3 ve DFlash/DSpark dokümanında Gemma 4 için yalnızca 31B ve 26B-A4B taslakları listeleniyor. DSpark için "Gemma4 backbone planned" yazıyor [12]. **MTP en iyi seçenek.**

**Güncellemeyle gelenler:**
- 09.11'deki `a8fad21e` ("mtp: read the target hidden states from a device buffer", #31927, `b12226`) hedefin gizli durumlarını cihaz arabelleğinden okuyor. Böylece host kopyaları azalıyor ve MTP taslak yükünü düşürmesi beklenir (çıkarım; sayı verilmemiş).
- 03.11'deki `0f35d6d7` (MTP gizli durum kaydetme ve geri yükleme) ile 04.11'deki `e853ec9a` (asistan bağlamı hedefin FA ayarını ve cihazlarını izliyor) doğruluk düzeltmeleri [15].

### 3.5. Decode için diğer fikirler

| Fikir | Durum | Beklenti (çıkarım) |
|---|---|---|
| **CUDA graph** | `ggml_cuda_graph_set_enabled()` içinde `cc < GGML_CUDA_CC_VOLTA` ise **"disabling CUDA graphs due to GPU architecture"** ile kapatılıyor (`ggml-cuda.cu` satır ~3396; v1.1.0'da satır 5605) [2]. Yani Maxwell'de hiçbir build seçeneği graph'ı açmıyor | Token başına yaklaşık 1.000 küçük kernel var. CPU başlatma yükü toplam sürenin %5–15'i olabilir. Yalnızca kaynak yamasıyla denenebilir (§7.6). Neden kapatıldığı bilinmiyor; doğruluk sıcaklık 0'da birebir çıktıyla kontrol edilmeli |
| `GGML_CUDA_GRAPH_OPT=1` | Q/K/V'yi eşzamanlı akışlarda çalıştırıyor, "CUDA graph'la ilgisi yok" [28] | Küçük. GB10'da bir kullanıcı yavaşlama raporladı [28]. A/B yapın |
| Kernel birleştirme (fusion) | Varsayılan açık. "Düşük bant genişliğinde getirisi az" [28]. Quantized matvec birleştirmesi Volta öncesinde zaten kapalı (#32239 sonrası `cc < VOLTA`; önceden `cc <= PASCAL` idi, Maxwell için değişen bir şey yok) [15] | `GGML_CUDA_DISABLE_FUSION=1` ile A/B. Muhtemelen ±%2 |
| `-bs` / `--backend-sampling` (deneysel) | Örneklemeyi GPU'da yapıyor. 262.144'lük logit vektörünün her token CPU'ya taşınmasını ve CPU'da işlenmesini önler | %0–5 (çıkarım). Sıcaklık 0'da çıktı birebir aynı olmalı |
| KV nicemleme | GTX 970, FA açıkken q8_0 KV: 42,5 → 32,3 token/sn (**−%24**) [22] | **Yapmayın** |
| FA (decode) | D6: +%1,6. GTX 970'te uzun bağlamda (7.719 token) FA +%75 [22], kısa bağlamda fark yok | Bizim ~2,7k bağlamda küçük. Prefill kaybıyla birlikte değerlendirildiğinde kapalı kalması mantıklı. Yeni derlemede yeniden ölçün |
| `-np` | D14: toplam verim 2 dizide ×1,9 → kapasite için `-np 2` + budama (≥ b12588) ilginç | Tek kullanıcı gecikmesine katkısı yok |
| mmap / `--no-mmap` / `--mlock` | PLE tablosu mmap ile CPU'da. Paylaşılan sunucuda bellek baskısı olursa ilk istekler sayfa hatası yaşayabilir. `--mlock` root olmayan kullanıcıda memlock limitine takılır (çıkarım) | Hız değil kararlılık meselesi. Düşük öncelik |
| **Gemma 4 E2B** | Efektif 2,3B, toplam 5,1B (PLE dahil) [21]. GTX 970'te QAT Q4_0 ~47 token/sn [21] | E4B'ye göre ~×1,7–2 hız (çıkarım). **Kalite kaybı Aşama A tarzı ölçümle** bakılmalı. Hız tek başına yeterli gerekçe değil |
| Cevap uzunluğu | Decode süresi = token sayısı / hız | D34'te kelime sınırı 110 denendi. Kaliteyle birlikte bakılıyor, kernel dışı bir kaldıraç |

### 3.6. Kasım başı derlemesinden v1.1.0'a güncelleme ne getirir? (özet)

| Tarih / build | Commit | Bize etkisi |
|---|---|---|
| 03.11, b12095 | #31356 Gemma 4 prefill budaması + MTP uyumu [9] | **Prefill, potansiyel olarak en büyük kazanç** (derlemede yoksa) |
| 03.11 | #30141 MTP gizli durum kaydetme/geri yükleme [15] | Doğruluk |
| 04.11 | #31635 asistan bağlamı hedefin FA ayarını ve cihazlarını izliyor [15] | Doğruluk ve tutarlılık |
| 05.11 | #30137 referans sayımlı checkpoint'ler [15] | SWA checkpoint kopyalama yükü azalır (küçük, çıkarım) |
| 06.11, b12167 | #31787 Maxwell derleme düzeltmesi [15] | Ara sürümlerde sm_52 derlemesi bozuk olabilir, v1.1.0 düzeltmeyi içeriyor |
| 09.11, b12226 | #31927 MTP gizli durumları cihaz arabelleğinden [15] | MTP taslak yükü azalabilir (çıkarım) |
| 17.11 | #32239 Pascal fusion kapatma [15] | Maxwell için değişiklik yok |
| 20.11, b12588 | #32342 çok yuvalı budama [10] | Yalnızca `-np > 1` için |
| 23–24.11 | #28992, #32828, #30997 prompt önbelleği düzeltmeleri [15] | Önbellek isabeti ve kararlılık |
| 25.11 | #32901 FA veri yükleme yeniden yazımı [15] | FA açık/kapalı yeniden ölçülmeli |

20.10–26.11 arasındaki commit başlıklarında Maxwell'e özel bir hızlandırma bulunamadı. CUDA tarafındaki yeni optimizasyonların neredeyse tamamı Volta+, Ampere+ ya da AMD için. Güncellemenin asıl değeri Gemma 4 grafiğinde (§2.3).

---

## 4. Reranker (bge-reranker-v2-m3, ~0,1 sn/aday)

**Maliyet hesabı (çıkarım).** XLM-R large'da 24 katman, hidden 1024, FFN 4096 var. Embedding dışı ≈ 302M parametre, yani token başına ≈ 0,6 GFLOP. Parça ≤ 200 kelime; çift başına ~300–400 token varsayımıyla (Türkçe XLM-R tokenizasyonu doğrulanmadı) 10 aday ≈ 3.500 token ≈ 2,1 TFLOP. 0,95 sn → ≈ 2,2 TFLOPS. Bu, prefill'deki gibi dequantize + FP32 SGEMM yolu.

| Seçenek | Not | Beklenti |
|---|---|---|
| **Toplu işleme** | Sunucuda `-np` verilmezse **otomatik 4 yuva** açılıyor (`server.cpp`: "n_parallel = 4 and kv_unified = true") [13]. 10 aday ~3 dalgada gidiyor. Gömme/rerank'te `n_batch = n_ubatch` zorlanıyor ve her dizinin tek ubatch'e sığması gerekiyor. `-np 16 -c 8192 -b 4096 -ub 4096` ile 10 çiftin tek ya da iki ubatch'te gitmesi sağlanabilir | Daha büyük GEMM'ler ve daha az ubatch başına açma maliyeti → %15–35 (çıkarım). VRAM `nvidia-smi` ile izlenmeli |
| GGUF nicemleme tipi (Q8_0 / Q4_K_M / F16) | Maxwell'de hepsi FP32'ye açılıp SGEMM'e gidiyor. Tip yalnızca VRAM'i ve küçük bir açma maliyetini değiştirir | ≈ 0 (çıkarım). **Değiştirmeye değmez** |
| **Aday sayısı** | D32: 10/15/20 aday aynı başarı. Önbellekteki puanlarla (`rerank_onbellek.jsonl`) 6/8 aday **GPU'suz** simüle edilebilir | 10 → 8: ~0,2 sn (çıkarım) |
| Parça kırpma | Reranker'a parçanın yalnızca ilk ~256 tokenını vermek | Uzun parçalarda kazanç. Hit@k'yı ölçün |
| Daha küçük model: **jina-reranker-v2-base-multilingual** [36] | 278M (XLM-R base boyutu). Kart: MKQA nDCG@10 54,83, bge-reranker-v2-m3 54,17 (kendi değerlendirmeleri). Lisans **CC-BY-NC-4.0**. GGUF "gpustack/llama-box ile deneysel" | Embedding dışı hesap ≈ 85M → **~×3,5 daha az FLOP** (çıkarım). Upstream llama.cpp'de çalışıp çalışmadığı **doğrulanmadı**. Türkçe mevzuatta Hit@k ile ölçülmeli |
| gte-multilingual-reranker-base [37] | 306M, Apache-2.0, "70+ dil" (Türkçe adı geçmiyor). GGUF yalnızca llama-box yamasıyla "deneysel" | Aynı ~×3,5 hesap avantajı. Upstream desteği belirsiz (çıkarım) |
| XProvence [29][30] | Aynı boyut (568M), ek olarak cümle budama. PyTorch gerekiyor | Reranker'ı hızlandırmaz, prefill'i kısaltır (§2.5) |
| Qwen3-Reranker-0.6B | 0,6B decoder | bge-m3 reranker'dan ucuz değil (çıkarım) |

---

## 5. Profil araçları (CUDA 12.2, Maxwell, root yok)

| Araç | Maxwell desteği | Root/izin | Kullanım |
|---|---|---|---|
| **Nsight Compute (ncu)** | **Yok**: tabloda "Maxwell: No, Pascal: No, Volta: No" [39] | — | Kullanılamaz |
| **Nsight Systems (nsys)** | Resmî gereksinim "Pascal ve sonrası" (2023.2 kurulum kılavuzu) [38] | GPU metrik örnekleme sayaç izni ister [41] | Maxwell'de çalışmayabilir. Denemek zararsız (`nsys profile -t cuda ...`) ama güvenmeyin |
| **nvprof** | "Volta, bu araçların tam desteklendiği son mimari" → Maxwell destekli [40]. CUDA 13.0'da kaldırıldı [42]. CUDA 12.2 araç takımında büyük ihtimalle var (`ls $CUDA_HOME/bin/nvprof`) | **Performans sayaçları** (metrik ve olaylar) R418.43+ Linux sürücülerinde varsayılan olarak yalnızca admin'e açık (`NVreg_RestrictProfilingToAdminUsers`) [41]. Pascal'da düz `nvprof ./uygulama` çalışmış, metrikler başarısız olmuş [42]. Kernel zaman çizelgesi ve özeti izin istemeyebilir (doğrulanmadı) | `nvprof --print-gpu-summary` ile kernel başına toplam süre. Örnek komut §7.7'de |
| **llama-bench** | — | Yok | `-p`, `-n`, `-ub`, `-fa`, **`-d` (bağlam derinliği)**, `-r`, `-o md` |
| **llama-batched-bench** | — | Yok | Çok sütunlu doğrulama maliyetinin vekili (D14) |
| **`test-backend-ops perf`** | — | Yok | **Tek tek op'ların süresi ve bant genişliği.** Hazır MUL_MAT perf vakaları: m=4096, k=14336, n ∈ {1,2,3,4,5,8,512}, tüm tipler [14]. Q4_0 / Q4_K / Q8_0 kararını model indirmeden verir |
| `GGML_SCHED_DEBUG=1/2` | — | Yok | Graf bölünmeleri, CPU'da kalan op'lar (PLE GET_ROWS'un CPU'da olduğunu doğrular) |
| Sunucu `timings` alanı | — | Yok | `prompt_ms`, `predicted_ms` ve taslak sayaçları zaten kullanılıyor (D32) |
| `nvidia-smi dmon -s pucm` | — | Yok | Saat, güç, sıcaklık. D5 tarzı ısı kontrolü için |

**Önerilen sıra:** önce `test-backend-ops perf`, sonra `llama-bench`. Ancak bunlar bir şey açıklamazsa `nvprof`.

---

## 6. Model formatı ve indirme önerileri (onay gerekir)

| Dosya | Kaynak | Boyut | Neden | Öncelik |
|---|---|---|---|---|
| Gemma 4 E4B **Q4_0** | `ggml-org/gemma-4-E4B-it-GGUF` [24] | **4,59 GB** | Decode hızı (§3.3) | **Yüksek**. Önce §7.3'teki mikro testle doğrulayın |
| E4B **MTP Q4_0** (isteğe bağlı) | aynı depo | 59,7 MB | Daha hafif taslak başı. Mevcut Ollama asistanı (~95 MB) da Q4_0 ana modelle çalışmalı. Bu dosya yalnızca A/B için | Düşük |
| E4B Q8_0 | aynı depo | 8,03 GB | Yalnızca `test-backend-ops`'ta q8_0 matvec, q4_K'den belirgin hızlı çıkarsa | Düşük |
| Gemma 4 **E2B QAT Q4_0** | `google/gemma-4-E2B-it-qat-q4_0-gguf` [27] | 3,35 GB | Hız ve kalite sınır deneyi | Orta–düşük |
| jina-reranker-v2-base-multilingual Q8_0 | `gpustack/jina-reranker-v2-base-multilingual-GGUF` [36] | 305 MB | Daha küçük reranker. Upstream uyumluluğu belirsiz, lisans NC | Düşük |
| XProvence | `naver/xprovence-reranker-bgem3-v2` [30] | ~2 GB (çıkarım, fp32 568M) | Reranker + bağlam budama. PyTorch kurulum riski | Düşük–orta |

**Not:** Mevcut Q4_K_M dosyasının tensör tiplerini bilmiyoruz (Ollama blob'u). §7.2'deki `gguf_dump.py` komutu hangi tensörün hangi tipte olduğunu gösterir.

---

## 7. Somut deney planı

> **Hepsi [Titan sunucusu]'nda, kendi kullanıcı dizininizde.** Sistem paketi, sürücü veya saat ayarı yok. Üretim derlemesine dokunulmuyor, yeni derleme ayrı dizinde. GPU paylaşımlı olduğu için ölçümleri üretim sunucusu (8080) boştayken ya da durdurulmuşken yapın. Kartı D5/D6'daki gibi önceden ısıtın. Yollar (`~/llama.cpp`, model dosyaları) sizin düzeninize göre uyarlanmalı.

### 7.1. Ön kontrol: mevcut derlemede budama var mı? (1 dk)

```bash
# [Titan sunucusu]
cd ~/llama.cpp                      # mevcut üretim kaynak dizininiz (yolu uyarlayın)
git log -1 --format='%h %cd'
grep -c prune_shared src/models/gemma4.cpp     # 0 → Gemma 4 prefill budaması YOK (§2.3)
grep -n -- '-fa\|flash' ~/<proje>/sunucu/baslat.sh   # FA'nın açıkça kapalı verildiğini kontrol edin
ls ${CUDA_HOME:-/usr/local/cuda}/bin/nvprof 2>/dev/null && echo "nvprof var"
```

Bakılacak: `grep -c` çıktısı (0 ya da >0) ve `nvprof var` satırı.

### 7.2. Yeni sürümü ayrı dizinde derle (~20–40 dk) ve model tensör tiplerine bak

```bash
# [Titan sunucusu]
mkdir -p ~/llama-yeni && cd ~/llama-yeni
git clone --filter=blob:none https://github.com/ggml-org/llama.cpp src
cd src && git checkout v1.1.0        # 26.11.2026 sürüm etiketi
cmake -S . -B build-sm52 -DGGML_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=52 \
      -DCMAKE_BUILD_TYPE=Release -DLLAMA_BUILD_TESTS=ON -DGGML_CUDA_NCCL=OFF
cmake --build build-sm52 -j 8 --target llama-server llama-bench llama-batched-bench test-backend-ops
./build-sm52/bin/llama-server --version
```

Bakılacak: son satırlarda `Built target test-backend-ops` ve `--version` çıktısı. `-j 8` paylaşılan sunucuya nezaket için.

```bash
# [Titan sunucusu] Model tensör tipleri (Python3 ve numpy gerekir; yoksa: pip install --user numpy)
cd ~/llama-yeni/src
python3 gguf-py/gguf/scripts/gguf_dump.py ~/modeller/<mevcut-e4b-Q4_K_M>.gguf \
  | grep -E 'token_embd|per_layer_token_embd|blk\.0\.|output' | head -40
```

Bakılacak: tip sütunu (Q4_K, Q6_K, …). Böylece §3.1'deki 3,0 GB hesabını doğrularsınız.

### 7.3. Kernel mikro testi: Q4_0 / Q4_K / Q6_K / Q8_0 (~5 dk, indirme yok)

```bash
# [Titan sunucusu]
cd ~/llama-yeni/src
./build-sm52/bin/test-backend-ops perf -b CUDA0 -o MUL_MAT \
  -p 'type_a=(f16|q4_0|q4_K|q5_K|q6_K|q8_0),type_b=f32,m=4096,n=(1|2|4|8|512),k=14336' \
  2>&1 | tee ~/llama-yeni/mulmat_perf.txt
```

Komut kendiliğinden biter. Her satırda `us/run` ve GB/s (ya da GFLOPS) var.

Karşılaştırma:
- **n=1 satırları:** q4_0'ın us/run değeri q4_K'nin ~%60–70'i kadarsa Q4_0 indirmeye değer.
- **n=4 / n=1 oranı:** spekülatif doğrulama maliyeti.
- **n=512:** prefill. Tipler arasında fark küçük olmalı.

### 7.4. Eski ve yeni derleme A/B (llama-bench, her biri ~3–5 dk)

```bash
# [Titan sunucusu]
M=~/modeller/<mevcut-e4b-Q4_K_M>.gguf
for B in ~/llama.cpp/build ~/llama-yeni/src/build-sm52; do
  $B/bin/llama-bench -m $M -ngl 99 -fa 0,1 -ub 1024,2048 -b 2048 -p 2048 -n 128 -r 3 -o md
done 2>&1 | tee ~/llama-yeni/bench_eski_yeni.txt
```

Bakılacak: her derlemenin tablosundaki `pp2048` ve `tg128` satırları ve tablonun altındaki `build:` satırı. Budama eksikse yeni derlemede pp2048'in belirgin artması beklenir. Gerçek decode koşulları için ayrıca `-p 0 -n 128 -d 2700` ile derinlikte tg ölçün.

### 7.5. MTP parametre taraması (yeni derleme, ~20 sn/soru × soru sayısı)

```bash
# [Titan sunucusu] — 8095 portunda test sunucusu; betik adı ve argümanlarını kendi düzeninize göre uyarlayın
BIN=~/llama-yeni/src/build-sm52/bin
M=~/modeller/<e4b-model>.gguf ; A=~/modeller/<gemma4-assistant>.gguf
mkdir -p ~/llama-yeni/spec
for N in 1 2 3 4; do for P in 0 0.5 0.75; do
  $BIN/llama-server -m $M -md $A --spec-type draft-mtp --spec-draft-n-max $N --spec-draft-p-min $P \
     -ngl 99 -np 1 -c 8192 -ub 2048 -fa off --no-mmproj --port 8095 \
     > ~/llama-yeni/spec/sunucu_N${N}_P${P}.log 2>&1 &
  SRV=$!
  until curl -sf localhost:8095/health >/dev/null; do sleep 2; done
  python3 src/spec_testi.py --url http://localhost:8095 > ~/llama-yeni/spec/sonuc_N${N}_P${P}.txt   # UYARLAYIN
  kill $SRV; wait $SRV 2>/dev/null
done; done; echo "TARAMA BİTTİ"
```

Bakılacak: en sonda `TARAMA BİTTİ`. Her sonuç dosyasında ortalama yazma hızı. Sunucu logunda `draft acceptance rate`. **n_max'ı 7'nin üstüne çıkarmayın** (§3.1).

### 7.6. Ucuz A/B'ler ve CUDA graph yaması

```bash
# [Titan sunucusu] Ortam değişkenleri ve bayraklar (her biri ~1 dk)
cd ~/llama-yeni/src
B=./build-sm52/bin ; M=~/modeller/<e4b-model>.gguf
$B/llama-bench -m $M -ngl 99 -fa 0 -p 0 -n 128 -r 5 -o md                                  # taban
GGML_CUDA_GRAPH_OPT=1      $B/llama-bench -m $M -ngl 99 -fa 0 -p 0 -n 128 -r 5 -o md
GGML_CUDA_DISABLE_FUSION=1 $B/llama-bench -m $M -ngl 99 -fa 0 -p 0 -n 128 -r 5 -o md
```

`-bs` (backend sampling) bir sunucu bayrağı. §7.5'teki gibi tek bir sunucu açıp kendi zaman betiğinizle ölçün ve sıcaklık 0'da cevapların birebir aynı olduğunu kontrol edin.

```bash
# [Titan sunucusu] CUDA graph yaması — AYRI kaynak kopyasında (git worktree), üretim etkilenmez
cd ~/llama-yeni/src
git worktree add ../src-graph v1.1.0 && cd ../src-graph
sed -i 's/if (ggml_cuda_info().devices\[cuda_ctx->device\].cc < GGML_CUDA_CC_VOLTA) {/if (false) { \/\/ MAXWELL-GRAPH-PATCH/' ggml/src/ggml-cuda/ggml-cuda.cu
grep -n "MAXWELL-GRAPH-PATCH" ggml/src/ggml-cuda/ggml-cuda.cu     # tam 1 satır çıkmalı
cmake -S . -B build-sm52 -DGGML_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=52 -DCMAKE_BUILD_TYPE=Release -DGGML_CUDA_NCCL=OFF
cmake --build build-sm52 -j 8 --target llama-bench llama-server
GGML_CUDA_GRAPH_DEBUG=1 ./build-sm52/bin/llama-bench -m ~/modeller/<e4b-model>.gguf -ngl 99 -fa 0 -p 0 -n 128 -r 5 -o md
```

Bakılacak: `tg128` değeri yamasız tabanla kıyaslanacak. Ardından aynı yamalı `llama-server` ile 10 soruluk sıcaklık 0 karşılaştırması yapın; cevaplar birebir aynı olmalı. Çökme ya da bozuk çıktı görülürse yamayı bırakın.

### 7.7. Profil (isteğe bağlı)

```bash
# [Titan sunucusu] nvprof varsa; kernel başına toplam süre (sayaç istemeyen özet)
nvprof --print-gpu-summary ~/llama-yeni/src/build-sm52/bin/llama-bench \
   -m ~/modeller/<e4b-model>.gguf -ngl 99 -fa 0 -p 0 -n 32 -r 1 2>&1 | tee ~/llama-yeni/nvprof_tg.txt
```

Bakılacak: "GPU activities" tablosunda `mul_mat_vec_q` kernellerinin payı. Toplam GPU süresi duvar saatinden çok kısaysa aradaki fark CPU/başlatma yüküdür ve CUDA graph yaması anlamlıdır (çıkarım). İzin hatası (`ERR_NVGPUCTRPERM`) yalnızca metrik istenince beklenir.

### 7.8. Q4_0 modeli (onaydan sonra)

```bash
# [Titan sunucusu] (huggingface_hub yoksa: pip install --user -U huggingface_hub)
huggingface-cli download ggml-org/gemma-4-E4B-it-GGUF --include "*Q4_0*" --local-dir ~/modeller/gemma4-e4b-q4_0
ls -la ~/modeller/gemma4-e4b-q4_0     # ~4,59 GB ana dosya + ~60 MB MTP dosyası beklenir
```

Sonra §7.4'teki `llama-bench`'i Q4_0 dosyasıyla tekrarlayın, §7.5 taramasını yeniden yapın ve geliştirme kümesinde **kör puanlama** koşun (Aşama A düzeni). Karar ölçütü: puan farkı ±1,5'lik gürültü bandında mı (D33)?

### 7.9. Reranker toplu işleme

Reranker sunucusunu (8082) mevcut bayraklarına ek olarak şunlarla yeniden başlatın:

```
--reranking -np 16 -c 8192 -b 4096 -ub 4096 -ngl 99
```

Sonra `05_indeks.py --degerlendir --reranker 10` ile süre ve Hit@k ölçün. Mevcut `-np` değerinizi önce `baslat.sh`'den kontrol edin; verilmemişse otomatik 4 yuva açılıyor. VRAM için `nvidia-smi --query-gpu=memory.used --format=csv` ile bakın.

---

## 8. Belirsizlikler ve doğrulanamayanlar

1. **Budamanın derlemenizde olup olmadığı** yalnızca §7.1'deki `grep` ile kesinleşir. "Muhtemelen yok" çıkarımı yalnızca tarih ve saate dayanıyor.
2. **#31356'nın gerçek hız kazancı.** PR sayfası açılamadı. "massive gains" yalnızca commit başlığında geçiyor. ×1,3–1,6 bizim kaba tahminimiz.
3. **Q4_0'ın Titan X'teki decode kazancı.** Kanıt GTX 970 + E2B'den [21] geliyor, Q4_K_M o testte yok. Q4_0 kalitesi için Unsloth'un KLD rakamları [26] var ama referansı belirsiz. İkisi de kendi ölçümümüzle doğrulanmalı.
4. **Q4_K_M dosyamızın tensör tipleri** varsayıldı (3,0 GB/token hesabı).
5. **CUDA graph'ın Maxwell'de neden kapatıldığı** bilinmiyor (git geçmişi sığ). Yamanın doğruluk ve kararlılık etkisi denenmeden bilinemez.
6. **MTP n_max modeli** D14'ün paralel dizi ölçümlerini tek dizide doğrulamaya vekil olarak kullanıyor. Kaba bir model.
7. **nvprof'un CUDA 12.2 araç takımında bulunup bulunmadığı** ve sayaçsız izlemenin root istemeden çalışıp çalışmadığı sunucuda denenmeli.
8. **jina/gte reranker GGUF'larının upstream llama.cpp ile çalışıp çalışmadığı** doğrulanmadı (kartlar llama-box yaması diyor).
9. **XProvence'in Türkçe performansı** yalnızca "görülmemiş dil" değerlendirmesine dayanıyor. Lisans metni kartta kendi içinde tutarsız.
10. **Yeni sürümde sunucu bayrakları.** v1.1.0'da `baslat.sh`'deki bazı bayraklar değişmiş olabilir. Başlatmadan önce `llama-server --help | grep -E 'spec|draft|cache|fa'` ile kontrol edin. Ayrıca 06.11'de bir "Maxwell derleme" düzeltmesi girdi (#31787, FA dequantize). O tarih civarındaki ara sürümler sm_52'de derlenmeyebilir, v1.1.0 düzeltmeyi içeriyor.

---

## 9. Kaynaklar

**llama.cpp kaynak kodu.** Commit `9fa7a33cbbba2400eeb773a475038bc49e4dbe16` (26.11.2026). Taban URL: `https://github.com/ggml-org/llama.cpp/blob/9fa7a33cbbba2400eeb773a475038bc49e4dbe16/`

1. `ggml/src/ggml-cuda/mmq.cu`: `ggml_cuda_should_use_mmq` (satır ~395, 438–460). https://github.com/ggml-org/llama.cpp/blob/9fa7a33cbbba2400eeb773a475038bc49e4dbe16/ggml/src/ggml-cuda/mmq.cu (okuma düzeyi: kod)
2. `ggml/src/ggml-cuda/ggml-cuda.cu`: `ggml_cuda_mul_mat_cublas` (~2122–2204), `ggml_cuda_mul_mat` (~2206–2276), CUDA graph mimari kapısı (~3391–3404), env değişkenleri, `get_op_batch_size` (~4558). https://github.com/ggml-org/llama.cpp/blob/9fa7a33cbbba2400eeb773a475038bc49e4dbe16/ggml/src/ggml-cuda/ggml-cuda.cu (kod)
3. `ggml/src/ggml-cuda/mmvq.cu`, `mmvq.cuh`, `mmq-few.cu`, `mmvf.cu`, `mmf.cu`: MMVQ_MAX_BATCH_SIZE=8, tip ve mimari kapıları. https://github.com/ggml-org/llama.cpp/blob/9fa7a33cbbba2400eeb773a475038bc49e4dbe16/ggml/src/ggml-cuda/mmvq.cu (kod)
4. `ggml/src/ggml-cuda/common.cuh`: `GGML_CUDA_CC_DP4A 610`, `ggml_cuda_dp4a` öykünmesi, `fast_fp16_hardware_available`. https://github.com/ggml-org/llama.cpp/blob/9fa7a33cbbba2400eeb773a475038bc49e4dbe16/ggml/src/ggml-cuda/common.cuh (kod)
5. `ggml/src/ggml-cuda/fattn.cu`: tensor core'suz GPU'da tile/vec seçimi. https://github.com/ggml-org/llama.cpp/blob/9fa7a33cbbba2400eeb773a475038bc49e4dbe16/ggml/src/ggml-cuda/fattn.cu (kod)
6. `ggml/CMakeLists.txt` (satır 199–214) ve kök `CMakeLists.txt` (satır 170–172). https://github.com/ggml-org/llama.cpp/blob/9fa7a33cbbba2400eeb773a475038bc49e4dbe16/ggml/CMakeLists.txt (kod)
7. `docs/build.md`: CUDA bölümü, "Performance Tuning" tablosu, çalışma anı env değişkenleri. https://github.com/ggml-org/llama.cpp/blob/9fa7a33cbbba2400eeb773a475038bc49e4dbe16/docs/build.md (tam metin, ilgili bölüm)
8. `src/models/gemma4.cpp` (satır 1–30, 56–67, 183–268), `src/llama-arch.cpp` (satır 1227), `src/llama-model.cpp` (satır 1923), `src/models/gemma4-assistant.cpp`. https://github.com/ggml-org/llama.cpp/blob/9fa7a33cbbba2400eeb773a475038bc49e4dbe16/src/models/gemma4.cpp (kod)
9. Commit `6cb3e672`, "gemma4: graph optimizations (massive gains on pp for E2B and E4B) (#31356)", 03.11.2026. https://github.com/ggml-org/llama.cpp/commit/6cb3e672e8d10fd4feab1a048bf2967c40623133 (commit mesajı + diff; PR sayfası okunamadı)
10. Commit `18486280`, "gemma4: Optimized prompt processing for multi-seq queries (#32342)", 20.11.2026. https://github.com/ggml-org/llama.cpp/commit/18486280 (diff)
11. `common/arg.cpp` (spekülatif bayraklar ~4205–4300, kaldırılan bayraklar ~4483–4496, `-bs` ~2290, `--cache-reuse` ~3639, `--swa-full` ~1673, `--lazy-mode` ~2685), `common/common.h` (satır 344–353, 479–480, 527, 658–664), `common/speculative.cpp` (MTP ~1930–2040, ~2320–2410). https://github.com/ggml-org/llama.cpp/blob/9fa7a33cbbba2400eeb773a475038bc49e4dbe16/common/speculative.cpp (kod)
12. `docs/speculative.md`. https://github.com/ggml-org/llama.cpp/blob/9fa7a33cbbba2400eeb773a475038bc49e4dbe16/docs/speculative.md (tam metin)
13. `tools/server/server-context.cpp` (cache_reuse koşulları ~1425–1449, ~4105–4116), `tools/server/server.cpp` (otomatik `-np` ~130), `src/llama-kv-cache-iswa.cpp` (satır 251–255). https://github.com/ggml-org/llama.cpp/blob/9fa7a33cbbba2400eeb773a475038bc49e4dbe16/tools/server/server-context.cpp (kod)
14. `tests/test-backend-ops.cpp`: perf modu, MUL_MAT perf vakaları (v1.1.0'da satır 15244–15247). https://github.com/ggml-org/llama.cpp/blob/9fa7a33cbbba2400eeb773a475038bc49e4dbe16/tests/test-backend-ops.cpp (kod)
15. Diğer commit'ler. Hepsi commit mesajı düzeyinde, sayı içermiyor:
    - `240d68fc` "CUDA: fix Maxwell build (#31787)" (06.11)
    - `a8fad21e` "mtp: read the target hidden states from a device buffer (#31927)" (09.11)
    - `0f35d6d7` "spec : save and restore MTP hidden state (#30141)" (03.11)
    - `e853ec9a` "follow ctx_other devices and flash attention in Gemma4 assistant (#31635)" (04.11)
    - `e152332a` "Use reference-counted checkpoints (#30137)" (05.11)
    - `10152bc4` "disable quantized matvec fusion on all Pascal GPUs (#32239)" (17.11; diff okundu)
    - `82dd9704` / `c212d25a` / `40fe9164` prompt önbelleği düzeltmeleri (23–24.11)
    - `94a1e4b7` "CUDA: refactor & deduplicate FA data loading (#32901)" (25.11)

    URL kalıbı: `https://github.com/ggml-org/llama.cpp/commit/<sha>`
16. "CUDA: remove DMMV, consolidate F16 mult mat vec (#10318)", ayna commit sayfası. https://cdn04132025.gitlink.org.cn/replica/llama.cpp/commit/c3ea58aca406911eb4d409cdbfc76683393442b6 (okuma düzeyi: snippet, yalnızca başlık; kaldırıldığı güncel kodda grep ile doğrulandı)

**Model ve donanım**

17. google/gemma-4-E4B-it `config.json`. https://huggingface.co/google/gemma-4-E4B-it/blob/main/config.json (tam metin, text_config değerleri)
18. S. Raschka, LLM Architecture Gallery: Gemma 4 E4B. https://sebastianraschka.com/llm-architecture-gallery/models/gemma-4-e4b/ (tam metin)
19. NVIDIA, GeForce GTX TITAN X specifications. https://www.nvidia.com/en-us/geforce/graphics-cards/geforce-gtx-titan-x/specifications (tam metin)

    24b. NVIDIA Tesla M40 datasheet. https://images.nvidia.com/content/tesla/pdf/nvidia-teslam40-datasheet.pdf (tam metin, özellik bölümü)
20. llama.cpp Discussion #15013, "Performance of llama.cpp on Nvidia CUDA" (Llama 2 7B Q4_0 skor tablosu). https://github.com/ggml-org/llama.cpp/discussions/15013 (tam metin, iki parça hâlinde okundu)
21. ai-muninn, "Gemma 4 on a GTX 970: quantization benchmark" (sm_52, build 42a0afd59, Haziran 2026). https://ai-muninn.com/en/blog/gtx-970-gemma4-e2b-quantization-benchmark (tam metin)
22. ai-muninn, "Gemma 4 on a GTX 970 · part 3: KV cache & flash attention". https://ai-muninn.com/en/blog/gtx-970-gemma4-e2b-kv-cache-flash-attention (tam metin)
23. NVIDIA Developer Forums, "Peak performance of integer operation" (Maxwell IMUL → XMAD). https://forums.developer.nvidia.com/t/peak-performance-of-integer-operation/34166 (tam metin)
24. ggml-org/gemma-4-E4B-it-GGUF (dosya ve boyut listesi). https://huggingface.co/ggml-org/gemma-4-e4b-it-GGUF (sayfa; dosya adları tam görünmedi)
25. unsloth/gemma-4-e4b-it-qat-GGUF. https://huggingface.co/unsloth/gemma-4-e4b-it-qat-GGUF (sayfa)
26. Unsloth Docs, Gemma 4 QAT. https://unsloth.ai/docs/models/gemma-4/qat (tam metin, ilgili bölümler)
27. google/gemma-4-E2B-it-qat-q4_0-gguf. https://huggingface.co/google/gemma-4-E2B-it-qat-q4_0-gguf (sayfa)
28. llama.cpp Discussion #17621, "Optimizing Token Generation in llama.cpp's CUDA Backend" (30.11.2025). https://github.com/ggml-org/llama.cpp/discussions/17621 (tam metin)

**Bağlam kısaltma ve KV yeniden kullanımı**

29. XProvence: Zero-Cost Multilingual Context Pruning for RAG, arXiv 2601.18886. https://arxiv.org/html/2601.18886v1 (tam metin, ilgili bölümler)
30. naver/xprovence-reranker-bgem3-v2 model kartı (ayna). https://hf-proxy-en5.pages.dev/naver/xprovence-reranker-bgem3-v2/blob/main/README.md?code=true (tam metin, ayna site)
31. Yao vd., CacheBlend, arXiv 2405.16444. https://arxiv.org/abs/2405.16444 (özet)
32. Block-Attention for Efficient Prefilling, arXiv 2409.15355v5. https://arxiv.org/abs/2409.15355v5 (özet)
33. Pan vd., LLMLingua-2, arXiv 2403.12968 (Findings of ACL 2024). https://arxiv.org/abs/2403.12968 (özet)
34. Provence (ICLR 2025) ve TurboRAG (EMNLP 2025): bu belgede yeniden okunmadı, bkz. `docs/literatur_taramasi.md` [9] ve [38] (orada tam metin / yöntem bölümü)

**Reranker**

36. gpustack/jina-reranker-v2-base-multilingual-GGUF. https://huggingface.co/gpustack/jina-reranker-v2-base-multilingual-GGUF (sayfa)
37. gpustack/gte-multilingual-reranker-base-GGUF. https://huggingface.co/gpustack/gte-multilingual-reranker-base-GGUF (sayfa)

**Profil araçları**

38. NVIDIA Nsight Systems 2023.2 Installation Guide. https://docs.nvidia.com/nsight-systems/2023.2/InstallationGuide/index.html (ilgili bölüm)
39. NVIDIA Nsight Compute Release Notes, GPU Support. https://docs.nvidia.com/nsight-compute/ReleaseNotes/topics/gpu-support.html (tam metin, tablo)
40. CUDA 12.8.1 Profiler User's Guide. https://docs.nvidia.com/cuda/archive/12.8.1/profiler-users-guide/index.html (kısmi, ilk ~100k karakter)
41. NVIDIA, ERR_NVGPUCTRPERM: Permission issue with Performance Counters. https://developer.nvidia.com/ERR_NVGPUCTRPERM (tam metin)
42. NVIDIA Developer Forums, "Can't track metrics with nvprof 12.9 on 1080TI". https://forums.developer.nvidia.com/t/cant-track-metrics-with-nvprof-12-9-on-1080ti/347025 (tam metin)
43. PyTorch dev-discuss, "Notice: CUDA 12.6 wheels will no longer be published from PyTorch 2.15" (04.09.2026). https://dev-discuss.pytorch.org/t/notice-cuda-12-6-wheels-will-no-longer-be-published-from-pytorch-2-15-drops-maxwell-pascal-volta/3432 (tam metin)

**Kendi ölçümlerimiz:** `deney_kaydi.md`: D3 (pp4096 731), D5 (sıcak: pp ~612, tg ~28,6, SM ~1,02 GHz), D6 (`-ub` ve FA taraması), D7/D10 (MTP ×1,61–1,63, kabul %70–71), D9 (n-gram ×0,92), D12–D14 (paralel dizi ölçümleri), D32 (zaman dökümü), D35 (kapasite).
