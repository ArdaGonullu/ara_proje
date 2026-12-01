#!/bin/bash
# D37 — HIZ PAKETİ B: llama.cpp v1.1.0 (26.11.2026) AYRI klasörde, eskisiyle karşılaştırma (~70-90 dk)
#   ⚠ İNDİRME (Arda onayladı, 27.11): GitHub'dan llama.cpp v1.1.0 KAYNAK KODU (sığ klon, ~50-150 MB). Model indirilmez.
#   Beklenti (D36/D36b sonrası): okuma budaması zaten bizde → büyük sıçrama YOK. Olası küçük kazançlar: flash attention
#   çekirdeklerinin yeniden yazımı (#32901; okumanın ~%12'si), MTP cihaz arabelleği (#31927), önbellek düzeltmeleri.
#   B0) CUDA graph gerçekten devreye girdi mi? (C3'te yamalı derleme hız değiştirmedi) — eski graf derlemesi, debug logu
#   B1) kaynak: ~/fbe-rag/llama-yeni/src (v1.1.0)   B2) derleme: kurulum_llamacpp.sh ayarlarıyla (statik, CUDA yolu)
#   B3) llama-bench, sırayla eski / yeni / eski / yeni (kart ısınınca ~%10 yavaşlıyor; sıra etkisini dengelemek için)
#       + yeni derlemede -ub 1024 / 2048 / 4096
#   B4) v1.1.0 + CUDA graph yaması (aynı klon, git worktree; ek indirme yok)
#   B5) uçtan uca 10_hiz.py, 30 soru: yeni_taban (+ graf derlemesi kurulduysa yeni_graf)
# Üretim derlemesine (~/fbe-rag/llama.cpp) DOKUNULMAZ. Sistem paketi kurulmaz.
# Kullanım (Titan'da, nvidia-smi ile GPU boşken; setsid: ssh kapanınca derleme ölmesin):
#   setsid nohup bash ~/fbe-rag/proje/sunucu/hiz_b.sh > ~/fbe-rag/hiz_b.log 2>&1 < /dev/null &
# Bitince logun son satırı: "HIZ B BİTTİ (...)"
set -u
cd ~/fbe-rag/proje && source .venv/bin/activate
cp ~/fbe-rag/proje/sunucu/llama/baslat.sh ~/fbe-rag/llama/baslat.sh
ESKI=~/fbe-rag/llama.cpp; EB=$ESKI/build/bin; M=~/fbe-rag/ollama/modeller; OUT=~/fbe-rag/hiz; mkdir -p "$OUT" ~/fbe-rag/llama-yeni
Y=~/fbe-rag/llama-yeni/src; YB=$Y/build-sm52/bin; YG=~/fbe-rag/llama-yeni/graf; YGB=$YG/build-sm52/bin
GRAF_ESKI=~/fbe-rag/llama-graf/build-sm52/bin
NVCC=$(grep "^CMAKE_CUDA_COMPILER:" "$ESKI/build/CMakeCache.txt" | cut -d= -f2)
CU=$(dirname "$(dirname "$NVCC")")
export CUDAToolkit_ROOT="$CU" PATH="$CU/bin:$PATH" LD_LIBRARY_PATH="$CU/lib64:${LD_LIBRARY_PATH:-}" LIBRARY_PATH="$CU/lib64:${LIBRARY_PATH:-}"
CMOPT=(-DGGML_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=52 -DCMAKE_CUDA_COMPILER="$NVCC" -DCUDAToolkit_ROOT="$CU"
       -DBUILD_SHARED_LIBS=OFF -DCMAKE_BUILD_TYPE=Release -DLLAMA_USE_PREBUILT_UI=OFF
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
bench() {   # bench <bin klasörü>: okuma pp2048, yazma tg128 ve tg128 @2700 derinlik (FA açık, üretim gibi)
  "$1/llama-bench" -m "$MP" -ngl 99 -fa 1 -b 2048 -ub 2048 -p 2048 -n 128 -r 3 -o md 2>&1 | grep -E "^\| gemma"
  "$1/llama-bench" -m "$MP" -ngl 99 -fa 1 -b 2048 -ub 2048 -p 0 -n 128 -d 2700 -r 3 -o md 2>&1 | grep -E "^\| gemma"
}
graf_kontrol() {   # graf_kontrol <bin klasörü>: CUDA graph debug satırları
  GGML_CUDA_GRAPH_DEBUG=1 "$1/llama-bench" -m "$MP" -ngl 99 -fa 1 -p 0 -n 16 -r 1 -v > "$OUT/graf_debug_$2.txt" 2>&1
  echo "    graph debug satırları ($2): $(grep -ci 'cuda graph' "$OUT/graf_debug_$2.txt")"
  grep -i "cuda graph" "$OUT/graf_debug_$2.txt" | sort | uniq -c | sort -rn | head -5 | sed 's/^/      /'
}
graf_yamala() {   # graf_yamala <kaynak klasörü>
  local f="$1/ggml/src/ggml-cuda/ggml-cuda.cu"
  grep -q "D36: Maxwell için CUDA graph açık" "$f" || \
  sed -i 's/if (ggml_cuda_info().devices\[cuda_ctx->device\].cc < GGML_CUDA_CC_VOLTA) {/if (false) { \/\/ D36: Maxwell için CUDA graph açık/' "$f"
  echo "yama satırı: $(grep -c 'D36: Maxwell için CUDA graph açık' "$f") (1 olmalı)"
}
echo "Başlangıç $(date '+%d.%m %H:%M')"

echo "===== B0: eski graf derlemesinde CUDA graph devreye giriyor mu? ($(date +%H:%M)) ====="
gpu_bos
if [ -x "$GRAF_ESKI/llama-bench" ]; then graf_kontrol "$GRAF_ESKI" eski_graf; graf_kontrol "$EB" eski; fi

echo "===== B1: kaynak kod (v1.1.0, sığ klon) ($(date +%H:%M)) ====="
if [ ! -d "$Y/.git" ]; then
  git clone -q --depth 1 --branch v1.1.0 https://github.com/ggml-org/llama.cpp "$Y" 2>&1 | tail -2
fi
git -C "$Y" log -1 --format='yeni: %h  %ci  %s' || { echo "HATA: kaynak alınamadı"; exit 1; }
du -sh "$Y" | sed 's/^/indirilen boyut: /'

echo "===== B2: derleme ($(date +%H:%M)) ====="
cmake -S "$Y" -B "$Y/build-sm52" "${CMOPT[@]}" > "$OUT/b2_cmake.txt" 2>&1 \
  && nice -n 10 cmake --build "$Y/build-sm52" -j 8 --target llama-server llama-bench > "$OUT/b2_build.txt" 2>&1 \
  || { echo "HATA: derleme başarısız"; grep -m5 -i -B2 "error" "$OUT/b2_build.txt" "$OUT/b2_cmake.txt" | cut -c1-250; exit 1; }
"$YB/llama-server" --version 2>&1 | tail -2

echo "===== B3: llama-bench eski / yeni / eski / yeni ($(date +%H:%M)) ====="
gpu_bos
"$EB/llama-bench" -m "$MP" -ngl 99 -fa 1 -p 2048 -n 256 -r 3 -ub 2048 >/dev/null 2>&1   # ısınma (ölçülmez)
for BIN in "$EB" "$YB" "$EB" "$YB"; do echo "--- $BIN"; bench "$BIN"; done | tee "$OUT/b3_bench.txt"
echo "--- yeni derleme, -ub 1024 / 2048 / 4096 (okuma)"
"$YB/llama-bench" -m "$MP" -ngl 99 -fa 1 -b 4096 -ub 1024,2048,4096 -p 2048 -n 0 -r 3 -o md 2>&1 | grep -E "^\| gemma" | tee -a "$OUT/b3_bench.txt"

echo "===== B4: v1.1.0 + CUDA graph yaması ($(date +%H:%M)) ====="
[ -d "$YG" ] || git -C "$Y" worktree add -q "$YG" HEAD
graf_yamala "$YG"
cmake -S "$YG" -B "$YG/build-sm52" "${CMOPT[@]}" > "$OUT/b4_cmake.txt" 2>&1 \
  && nice -n 10 cmake --build "$YG/build-sm52" -j 8 --target llama-server llama-bench > "$OUT/b4_build.txt" 2>&1 \
  || { echo "HATA: graf derlemesi başarısız"; grep -m5 -i "error" "$OUT/b4_build.txt" | cut -c1-250; }
if [ -x "$YGB/llama-bench" ]; then
  gpu_bos
  graf_kontrol "$YGB" yeni_graf
  for BIN in "$YB" "$YGB" "$YB" "$YGB"; do echo "--- $BIN"; bench "$BIN"; done | tee "$OUT/b4_bench.txt"
fi

echo "===== B5: uçtan uca, 30 soru ($(date +%H:%M)) ====="
kos yeni_taban SOHBET_BIN="$YB/llama-server"
grep -i "draft\|mtp\|error" ~/fbe-rag/llama/sohbet.log | tail -3 | cut -c1-200
[ -x "$YGB/llama-server" ] && kos yeni_graf SOHBET_BIN="$YGB/llama-server"

~/fbe-rag/llama/durdur.sh
echo "===== ÖZET ====="
for et in taban graf yeni_taban yeni_graf; do
  grep -h "HIZ ÖZETİ" "$OUT/$et.log" 2>/dev/null | sed 's/^.*HIZ ÖZETİ/HIZ ÖZETİ/'
done
echo "======================================================================"
echo "HIZ B BİTTİ ($(date '+%d.%m %H:%M')) — ayrıntı: ~/fbe-rag/hiz/ (b3_bench.txt, b4_bench.txt, graf_debug_*.txt)"
echo "======================================================================"
