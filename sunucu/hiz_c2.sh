#!/bin/bash
# D36 — HIZ PAKETİ C2 (İNDİRME YOK, ~45 dk): C'de derleme hatasıyla düşen C1–C4'ün tekrarı.
#   Düzeltme: kurulum_llamacpp.sh'deki ayarların aynısı (CUDA ortam değişkenleri, statik kütüphane, LLAMA_CURL=OFF)
#   + LLAMA_USE_PREBUILT_UI=OFF (sunucunun web arayüzü indirilmeye çalışılmasın; API'ye etkisi yok).
#   C5 (nvprof) C'de başarıyla bitti, tekrarlanmaz.
#
#   C1) test-backend-ops'u mevcut kaynaktan AYRI bir klasöre derle (~/fbe-rag/llama-test) → format çekirdek hızları
#       (Q4_0 / Q4_K / Q6_K / Q8_0 …): Q4_0 dosyasını indirmeye değer mi?
#   C2) CUDA graph yamalı kopya: aynı commit (6cb3e67), git worktree ile ~/fbe-rag/llama-graf; tek satır yama
#       (llama.cpp Volta öncesi kartlarda CUDA graph'ı kodda kapatıyor). Sadece llama-server + llama-bench derlenir.
#   C3) llama-bench: mevcut / graf / mevcut (sıra etkisini görmek için), FA açık (üretimdeki gibi)
#   C4) uçtan uca 30 soru: graf sunucusuyla (cevaplar tabanla aynı mı? yazma hızı?)
# Üretim derlemesine (~/fbe-rag/llama.cpp/build) ve kaynak dosyalarına DOKUNULMAZ (worktree yalnızca .git'e kayıt ekler).
# Kullanım (Titan'da, nvidia-smi ile GPU boşken):
#   nohup bash ~/fbe-rag/proje/sunucu/hiz_c2.sh > ~/fbe-rag/hiz_c2.log 2>&1 &
# Bitince logun son satırı: "HIZ C2 BİTTİ (...)"
set -u
cd ~/fbe-rag/proje && source .venv/bin/activate
cp ~/fbe-rag/proje/sunucu/llama/baslat.sh ~/fbe-rag/llama/baslat.sh
L=~/fbe-rag/llama.cpp; B=$L/build/bin; M=~/fbe-rag/ollama/modeller; OUT=~/fbe-rag/hiz; mkdir -p "$OUT"
T=~/fbe-rag/llama-test; G=~/fbe-rag/llama-graf; GB=$G/build-sm52/bin
NVCC=$(grep "^CMAKE_CUDA_COMPILER:" "$L/build/CMakeCache.txt" | cut -d= -f2)
CU=$(dirname "$(dirname "$NVCC")")
export CUDAToolkit_ROOT="$CU" PATH="$CU/bin:$PATH" LD_LIBRARY_PATH="$CU/lib64:${LD_LIBRARY_PATH:-}" LIBRARY_PATH="$CU/lib64:${LIBRARY_PATH:-}"
CMOPT=(-DGGML_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=52 -DCMAKE_CUDA_COMPILER="$NVCC" -DCUDAToolkit_ROOT="$CU"
       -DBUILD_SHARED_LIBS=OFF -DCMAKE_BUILD_TYPE=Release -DLLAMA_CURL=OFF -DLLAMA_USE_PREBUILT_UI=OFF
       "-DCMAKE_EXE_LINKER_FLAGS=-Wl,-rpath-link,$CU/lib64 -Wl,-rpath,$CU/lib64")
blob() { python3 -c "import json; m=json.load(open('$M/manifests/registry.ollama.ai/library/$1')); print('$M/blobs/'+[l['digest'] for l in m['layers'] if l['mediaType'].endswith('.$2')][0].replace(':','-'))"; }
MP="$(blob gemma4/e4b model)"
hazir_bekle() {
  for i in $(seq 1 90); do
    if curl -sf http://127.0.0.1:8080/health >/dev/null && curl -sf http://127.0.0.1:8081/health >/dev/null \
       && curl -sf http://127.0.0.1:8082/health >/dev/null; then return 0; fi
    sleep 5
  done
  return 1
}
kos() {
  local et=$1; shift
  ~/fbe-rag/llama/durdur.sh sohbet reranker >/dev/null
  env SOHBET_MODEL=gemma4 "$@" ~/fbe-rag/llama/baslat.sh
  if hazir_bekle; then
    python src/10_hiz.py --etiket "$et" > "$OUT/$et.log" 2>&1 || echo "HATA: $et yarıda kaldı (ayrıntı: $OUT/$et.log)"
    grep -E "HIZ ÖZETİ" "$OUT/$et.log" | sed 's/^.*HIZ ÖZETİ/HIZ ÖZETİ/'
  else
    echo "HATA: $et için sunucular hazır olmadı — sohbet.log son satırlar:"; tail -8 ~/fbe-rag/llama/sohbet.log
  fi
}
gpu_bos() { ~/fbe-rag/llama/durdur.sh >/dev/null; sleep 5
  nvidia-smi --query-compute-apps=pid,process_name,used_memory --format=csv,noheader | sed 's/^/    GPU'"'"'da hâlâ: /'; }
echo "Başlangıç $(date '+%d.%m %H:%M') | derleyici: $NVCC"

echo "===== C1: test-backend-ops derle + format çekirdek hızı ($(date +%H:%M)) ====="
rm -rf "$T"   # C'deki yarım derleme (paylaşımlı kütüphane ayarıyla) temizlenir
cmake -S "$L" -B "$T" "${CMOPT[@]}" -DLLAMA_BUILD_TESTS=ON > "$OUT/c1_cmake.txt" 2>&1 \
  && nice -n 10 cmake --build "$T" -j 8 --target test-backend-ops > "$OUT/c1_build.txt" 2>&1 \
  || { echo "HATA: test-backend-ops derlenemedi"; grep -m5 -i error "$OUT/c1_build.txt" "$OUT/c1_cmake.txt"; }
if [ -x "$T/bin/test-backend-ops" ]; then
  gpu_bos
  timeout 1200 "$T/bin/test-backend-ops" perf -b CUDA0 -o MUL_MAT -p 'type_a=(f16|q4_0|q4_1|q4_K|q5_K|q6_K|q8_0),type_b=f32' \
    > "$OUT/c1_mulmat.txt" 2>&1
  echo "(n=1: yazma, n=4: MTP doğrulaması, n=512: okuma — 'us/run' küçük = hızlı)"
  grep -E "MUL_MAT.*(n=1,|n=4,|n=512,)" "$OUT/c1_mulmat.txt" | sed -E 's/MUL_MAT\(type_a=([a-z0-9_A-Z]+),type_b=f32,m=([0-9]+),n=([0-9]+),k=([0-9]+)[^)]*\)/\1 m=\2 n=\3 k=\4/' \
    | awk '{$1=$1; print}' | cut -c1-140 | head -40
  echo "(tam çıktı: $OUT/c1_mulmat.txt)"
fi

echo "===== C2: CUDA graph yamalı derleme ($(date +%H:%M)) ====="
[ -d "$G" ] || git -C "$L" worktree add -q "$G" HEAD
git -C "$G" log -1 --format='graf kopyası: %h %s'
grep -q "D36: Maxwell için CUDA graph açık" "$G/ggml/src/ggml-cuda/ggml-cuda.cu" || \
sed -i 's/if (ggml_cuda_info().devices\[cuda_ctx->device\].cc < GGML_CUDA_CC_VOLTA) {/if (false) { \/\/ D36: Maxwell için CUDA graph açık/' \
    "$G/ggml/src/ggml-cuda/ggml-cuda.cu"
echo "yama satırı: $(grep -c 'D36: Maxwell için CUDA graph açık' "$G/ggml/src/ggml-cuda/ggml-cuda.cu") (1 olmalı)"
rm -rf "$G/build-sm52"
cmake -S "$G" -B "$G/build-sm52" "${CMOPT[@]}" > "$OUT/c2_cmake.txt" 2>&1 \
  && nice -n 10 cmake --build "$G/build-sm52" -j 8 --target llama-server llama-bench > "$OUT/c2_build.txt" 2>&1 \
  || { echo "HATA: graf derlemesi başarısız"; grep -m5 -i error "$OUT/c2_build.txt" "$OUT/c2_cmake.txt"; }

echo "===== C3: llama-bench mevcut / graf / mevcut, FA açık ($(date +%H:%M)) ====="
if [ -x "$GB/llama-bench" ]; then
  gpu_bos
  "$B/llama-bench" -m "$MP" -ngl 99 -fa 1 -p 2048 -n 256 -r 3 -ub 2048 >/dev/null 2>&1   # ısınma
  for BIN in "$B" "$GB" "$B"; do
    echo "--- $BIN"
    "$BIN/llama-bench" -m "$MP" -ngl 99 -fa 1 -b 2048 -ub 2048 -p 2048 -n 128 -r 3 -o md 2>&1 | grep -E "^\| gemma"
    "$BIN/llama-bench" -m "$MP" -ngl 99 -fa 1 -b 2048 -ub 2048 -p 0 -n 128 -d 2700 -r 3 -o md 2>&1 | grep -E "^\| gemma"
  done | tee "$OUT/c3_bench.txt"
  echo "===== C4: uçtan uca 30 soru, graf sunucusu ($(date +%H:%M)) ====="
  kos graf SOHBET_BIN="$GB/llama-server"
  grep -i "cuda graph\|error\|fail" ~/fbe-rag/llama/sohbet.log | tail -3
else echo "atlandı: graf derlemesi yok"; fi

~/fbe-rag/llama/durdur.sh
echo "======================================================================"
echo "HIZ C2 BİTTİ ($(date '+%d.%m %H:%M')) — ayrıntı: ~/fbe-rag/hiz/ (c1_mulmat.txt, c3_bench.txt, graf.log)"
echo "======================================================================"
