#!/bin/bash
# Aşama 1b — llama.cpp ayar taraması (-ub ve flash attention)
# Kart önce ısıtılır ki bütün ayarlar aynı sıcaklıkta (gerçek kullanım koşulunda) ölçülsün.
B=~/fbe-rag/llama.cpp/build/bin/llama-bench
M=~/fbe-rag/ollama/modeller
MODEL=$(python3 -c "import json; m=json.load(open('$M/manifests/registry.ollama.ai/library/gemma4/e4b')); print('$M/blobs/'+[l['digest'] for l in m['layers'] if l['mediaType'].endswith('.model')][0].replace(':','-'))")
nvidia-smi --query-gpu=temperature.gpu,clocks.sm --format=csv,noheader | sed 's/^/Başlangıç (sıcaklık, saat): /'
echo "=== Isıtma (~60 sn)"
$B -m "$MODEL" -ngl 99 -p 4096 -n 0 -r 8 > /dev/null 2>&1
nvidia-smi --query-gpu=temperature.gpu,clocks.sm --format=csv,noheader | sed 's/^/Isıtma sonrası (sıcaklık, saat): /'
echo "=== Tarama: -ub x flash attention (her biri 3 tekrar)"
$B -m "$MODEL" -ngl 99 -p 4096 -n 128 -r 3 -b 4096 -ub 256,512,1024,2048,4096 -fa 0,1
nvidia-smi --query-gpu=temperature.gpu,clocks.sm --format=csv,noheader | sed 's/^/Bitiş (sıcaklık, saat): /'
echo "=== BİTTİ"
