#!/bin/bash
# Trendyol-LLM-8B-T1'i llama.cpp biçimine (GGUF, 4 bit Q4_K_M) dönüştürür — hazır GGUF yayımlanmadığı için.
# Kullanım (Titan'da):
#   nohup bash ~/fbe-rag/proje/sunucu/trendyol_donustur.sh > ~/fbe-rag/llama/trendyol_donusum.log 2>&1 &
# Sisteme bir şey kurmaz: indirmeler ve ara dosyalar ~/fbe-rag altında, Python paketleri ayrı bir klasörde
# (~/fbe-rag/donusum-paketler). Kaynak: https://huggingface.co/Trendyol/Trendyol-LLM-8B-T1 (Apache-2.0)
set -euo pipefail
K=~/fbe-rag; HAM=$K/indirilenler/Trendyol-LLM-8B-T1; F16=$K/indirilenler/trendyol-t1-f16.gguf
OUT=$K/modeller/Trendyol-LLM-8B-T1-Q4_K_M.gguf
mkdir -p "$HAM" "$K/modeller"
echo "[1/4] Python paketleri — $(date +%H:%M)"
# Sunucuda python3-venv (ensurepip) yok ve sisteme paket kurmuyoruz. Bu yüzden yeni sanal ortam kurmak yerine
# projenin mevcut sanal ortamındaki Python/pip kullanılır; dönüştürme paketleri ise o ortamı kirletmemek için
# ayrı bir klasöre (~/fbe-rag/donusum-paketler) kurulur ve yalnızca bu betik çalışırken kullanılır.
PY=$K/proje/.venv/bin/python
PAKET=$K/donusum-paketler
[ -x "$PY" ] || { echo "Proje sanal ortamı bulunamadı: $PY"; exit 1; }
if [ ! -f "$PAKET/.kuruldu" ]; then
  "$PY" -m pip install -q --target "$PAKET" -r "$K/llama.cpp/requirements/requirements-convert_hf_to_gguf.txt" huggingface_hub
  touch "$PAKET/.kuruldu"
fi
export PYTHONPATH="$PAKET"
echo "[2/4] Model indiriliyor (~16 GB) — $(date +%H:%M)"
"$PY" -c "from huggingface_hub import snapshot_download; snapshot_download('Trendyol/Trendyol-LLM-8B-T1', local_dir='$HAM')"
echo "[3/4] GGUF'a dönüştürülüyor (16 bit) — $(date +%H:%M)"
[ -f "$F16" ] || "$PY" "$K/llama.cpp/convert_hf_to_gguf.py" "$HAM" --outtype f16 --outfile "$F16"
echo "[4/4] 4 bit'e sıkıştırılıyor (Q4_K_M) — $(date +%H:%M)"
Q=$K/llama.cpp/build/bin/llama-quantize
if [ ! -x "$Q" ]; then
  (cd "$K/llama.cpp" && export PATH="$K/cuda-12.2/bin:$PATH" LD_LIBRARY_PATH="$K/cuda-12.2/lib64:${LD_LIBRARY_PATH:-}" \
   && cmake --build build -j 8 --target llama-quantize)
fi
"$Q" "$F16" "$OUT" Q4_K_M
ls -lh "$OUT"
echo "======================================================================"
echo "TRENDYOL DÖNÜŞÜMÜ BİTTİ — $(date +%H:%M). Ara dosyalar (yer kaplıyor, silinebilir):"
echo "  $HAM  ,  $F16  ve  $PAKET"
echo "======================================================================"
