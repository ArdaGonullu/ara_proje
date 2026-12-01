#!/bin/bash
# FBE RAG — CUDA 12.2 araç seti + llama.cpp (Titan X, sm_52) kurulumu
# Her şey ~/fbe-rag altına kurulur; sudo kullanılmaz, sisteme dokunulmaz.
set -euo pipefail
export PATH=$HOME/.local/bin:$PATH
CUDA_DIR=$HOME/fbe-rag/cuda-12.2
RUNFILE=cuda_12.2.2_535.104.05_linux.run
URL=https://developer.download.nvidia.com/compute/cuda/12.2.2/local_installers/$RUNFILE

echo "=== [1/4] CUDA kurulum dosyası — $(date '+%H:%M')"
cd ~/fbe-rag/indirilenler
if [ ! -x "$CUDA_DIR/bin/nvcc" ]; then
  curl -sS -L -C - -O "$URL" || echo "(curl uyarısı: dosya zaten tamamlanmış olabilir)"
fi

echo "=== [2/4] CUDA 12.2 araç seti (sürücüye dokunulmaz) — $(date '+%H:%M')"
if [ ! -x "$CUDA_DIR/bin/nvcc" ]; then
  sh "$RUNFILE" --silent --toolkit --toolkitpath="$CUDA_DIR" \
     --tmpdir="$HOME/fbe-rag/tmp" --no-man-page --no-drm --override
fi
"$CUDA_DIR/bin/nvcc" --version | tail -1

echo "=== [3/4] llama.cpp — $(date '+%H:%M')"
cd ~/fbe-rag
[ -d llama.cpp ] || git clone --depth 1 https://github.com/ggml-org/llama.cpp
cd llama.cpp && git log -1 --format="sürüm: %h (%cd)"

echo "=== [4/4] Derleniyor: CUDA, Titan X mimarisi sm_52 — $(date '+%H:%M')"
# CUDA standart konumda (/usr/local/cuda) değil; derleyiciye ve bağlayıcıya yerini açıkça bildiriyoruz
export CUDAToolkit_ROOT="$CUDA_DIR"
export PATH="$CUDA_DIR/bin:$PATH"
export LD_LIBRARY_PATH="$CUDA_DIR/lib64:${LD_LIBRARY_PATH:-}"
export LIBRARY_PATH="$CUDA_DIR/lib64:${LIBRARY_PATH:-}"
rm -rf build
cmake -B build -DGGML_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=52 \
      -DCMAKE_CUDA_COMPILER="$CUDA_DIR/bin/nvcc" -DCUDAToolkit_ROOT="$CUDA_DIR" \
      -DBUILD_SHARED_LIBS=OFF -DCMAKE_BUILD_TYPE=Release -DLLAMA_CURL=OFF \
      -DCMAKE_EXE_LINKER_FLAGS="-Wl,-rpath-link,$CUDA_DIR/lib64 -Wl,-rpath,$CUDA_DIR/lib64"
cmake --build build -j 8 --target llama-server llama-bench
ls -lh build/bin/llama-server build/bin/llama-bench
echo "--- CUDA kütüphane bağlantıları:"
ldd build/bin/llama-server | grep -E "cudart|cublas" || echo "(statik bağlı)"
echo "=== BİTTİ — $(date '+%H:%M')"
