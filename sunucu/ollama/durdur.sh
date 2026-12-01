#!/bin/bash
cd ~/fbe-rag/ollama
if [ -f serve.pid ] && kill -0 "$(cat serve.pid)" 2>/dev/null; then
  kill "$(cat serve.pid)" && rm -f serve.pid && echo "Ollama durduruldu."
else
  echo "Çalışan Ollama bulunamadı."
fi
