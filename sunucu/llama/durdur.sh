#!/bin/bash
cd ~/fbe-rag/llama
# Kullanım: durdur.sh            -> hepsi
#           durdur.sh sohbet     -> yalnızca cevap modeli (model değiştirmek için)
for s in ${@:-sohbet embedding reranker}; do
  if [ -f "$s.pid" ] && kill -0 "$(cat "$s.pid")" 2>/dev/null; then kill "$(cat "$s.pid")"; rm -f "$s.pid" "$s.model"; echo "$s durduruldu"; fi
done
