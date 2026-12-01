#!/bin/bash
# Speculative denemeleri için ikinci sohbet sunucusu (B, port 8090).
#   spec_b.sh baslat "<seçenekler>"   (TASLAK yazılan yere asistan kafasının yolu konur)
#   spec_b.sh durdur
cd ~/fbe-rag/llama
BIN=~/fbe-rag/llama.cpp/build/bin/llama-server
M=~/fbe-rag/ollama/modeller
blob() { python3 -c "import json; m=json.load(open('$M/manifests/registry.ollama.ai/library/gemma4/e4b')); print('$M/blobs/'+[l['digest'] for l in m['layers'] if l['mediaType'].endswith('.$1')][0].replace(':','-'))"; }
if [ -f spec_b.pid ]; then kill "$(cat spec_b.pid)" 2>/dev/null; rm -f spec_b.pid; sleep 2; fi
[ "$1" = "durdur" ] && { echo "B durduruldu"; exit 0; }
SPEC="${2//TASLAK/$(blob draft)}"
nohup "$BIN" -m "$(blob model)" --alias gemma4:e4b -ngl 99 -c 8192 -np 1 -b 2048 -ub 2048 \
      --host 127.0.0.1 --port 8090 --jinja $SPEC > spec_b.log 2>&1 &
echo $! > spec_b.pid; echo "B başlatıldı: $2"
