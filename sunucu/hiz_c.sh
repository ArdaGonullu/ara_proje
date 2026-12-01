#!/bin/bash
# D36 — HIZ PAKETİ C (İNDİRME YOK, ~60 dk). A paketinde atlananlar + CUDA graph yaması, MEVCUT kaynak kodla:
#   C1) test-backend-ops'u mevcut kaynaktan AYRI bir klasöre derle (~/fbe-rag/llama-test) → format çekirdek hızları
#       (Q4_0 / Q4_K / Q6_K / Q8_0 …): Q4_0 dosyasını indirmeye değer mi?
#   C2) CUDA graph yamalı kopya: aynı commit (6cb3e67), git worktree ile ~/fbe-rag/llama-graf; tek satır yama
#       (llama.cpp Volta öncesi kartlarda CUDA graph'ı kodda kapatıyor). Sadece llama-server + llama-bench derlenir.
#   C3) llama-bench: mevcut / graf / mevcut (sıra etkisini görmek için), FA açık (üretimdeki gibi)
#   C4) uçtan uca 30 soru: graf sunucusuyla (cevaplar tabanla aynı mı? yazma hızı?)
#   C5) nvprof (~/fbe-rag/cuda-12.2 içinde varsa): okuma ve yazmada en çok zaman alan çekirdekler
# Üretim derlemesine (~/fbe-rag/llama.cpp/build) ve kaynak dosyalarına DOKUNULMAZ (worktree yalnızca .git'e kayıt ekler).
# Kullanım (Titan'da, nvidia-smi ile GPU boşken):
#   nohup bash ~/fbe-rag/proje/sunucu/hiz_c.sh > ~/fbe-rag/hiz_c.log 2>&1 &
# Bitince logun son satırı: "HIZ C BİTTİ (...)"
set -u
cd ~/fbe-rag/proje && source .venv/bin/activate
cp ~/fbe-rag/proje/sunucu/llama/baslat.sh ~/fbe-rag/llama/baslat.sh
L=~/fbe-rag/llama.cpp; B=$L/build/bin; M=~/fbe-rag/ollama/modeller; OUT=~/fbe-rag/hiz; mkdir -p "$OUT"
T=~/fbe-rag/llama-test; G=~/fbe-rag/llama-graf; GB=$G/build-sm52/bin
NVCC=$(grep "^CMAKE_CUDA_COMPILER:" "$L/build/CMakeCache.txt" | cut -d= -f2)
CU=$(dirname "$(dirname "$NVCC")")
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
cmake -S "$L" -B "$T" -DGGML_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=52 -DCMAKE_BUILD_TYPE=Release -DGGML_CUDA_NCCL=OFF \
      -DLLAMA_BUILD_TESTS=ON -DCMAKE_CUDA_COMPILER="$NVCC" > "$OUT/c1_cmake.txt" 2>&1 \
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
sed -i 's/if (ggml_cuda_info().devices\[cuda_ctx->device\].cc < GGML_CUDA_CC_VOLTA) {/if (false) { \/\/ D36: Maxwell için CUDA graph açık/' \
    "$G/ggml/src/ggml-cuda/ggml-cuda.cu"
echo "yama satırı: $(grep -c 'D36: Maxwell için CUDA graph açık' "$G/ggml/src/ggml-cuda/ggml-cuda.cu") (1 olmalı)"
cmake -S "$G" -B "$G/build-sm52" -DGGML_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=52 -DCMAKE_BUILD_TYPE=Release \
      -DGGML_CUDA_NCCL=OFF -DCMAKE_CUDA_COMPILER="$NVCC" > "$OUT/c2_cmake.txt" 2>&1 \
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

echo "===== C5: nvprof ($(date +%H:%M)) ====="
NVPROF=$(ls "$CU/bin/nvprof" 2>/dev/null || command -v nvprof)
echo "nvprof: ${NVPROF:-yok} | nsys: $(ls "$CU/bin/nsys" 2>/dev/null || command -v nsys || echo yok)"
if [ -n "${NVPROF:-}" ]; then
  gpu_bos
  export LD_LIBRARY_PATH="$CU/extras/CUPTI/lib64:$CU/lib64:${LD_LIBRARY_PATH:-}"
  timeout 600 "$NVPROF" --print-gpu-summary "$B/llama-bench" -m "$MP" -ngl 99 -fa 1 -p 0 -n 64 -r 1 > "$OUT/c5_nvprof_yazma.txt" 2>&1
  timeout 600 "$NVPROF" --print-gpu-summary "$B/llama-bench" -m "$MP" -ngl 99 -fa 1 -ub 2048 -p 2048 -n 0 -r 1 > "$OUT/c5_nvprof_okuma.txt" 2>&1
  for f in yazma okuma; do echo "--- $f: en çok zaman alan çekirdekler"
    grep -A12 "GPU activities" "$OUT/c5_nvprof_$f.txt" | cut -c1-170; done
  grep -h -i "error\|not supported\|permission" "$OUT"/c5_nvprof_*.txt | head -3
fi

~/fbe-rag/llama/durdur.sh
echo "======================================================================"
echo "HIZ C BİTTİ ($(date '+%d.%m %H:%M')) — ayrıntı: ~/fbe-rag/hiz/ (c1_mulmat.txt, c3_bench.txt, c5_nvprof_*.txt)"
echo "======================================================================"
