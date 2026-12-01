#!/bin/bash
# FBE RAG projesi — Ollama sunucusunu başlatır (Titan X, Vulkan)
cd ~/fbe-rag/ollama
export OLLAMA_MODELS=~/fbe-rag/ollama/modeller
export OLLAMA_HOST=127.0.0.1:11434   # yalnızca sunucu içinden erişim
export OLLAMA_VULKAN=1               # sürücü 535, CUDA için eski kaldığından Vulkan
export OLLAMA_CONTEXT_LENGTH=8192    # RAG girdisi ~4000 token tutuyor
export OLLAMA_KEEP_ALIVE=30m         # model 30 dk boyunca bellekte kalsın
if [ -f serve.pid ] && kill -0 "$(cat serve.pid)" 2>/dev/null; then
  echo "Ollama zaten çalışıyor (PID $(cat serve.pid))"; exit 0
fi
nohup ./bin/ollama serve >> serve.log 2>&1 &
echo $! > serve.pid
echo "Ollama başlatıldı (PID $!). Kayıtlar: ~/fbe-rag/ollama/serve.log"
