#!/bin/bash
# F1 — şablon kontrolü 2. tur: eğitim girdisindeki "<|think|>" işareti gerçek istekte var mı? (İNDİRME YOK, ~2 dk)
# Kullanım (Titan'da, nvidia-smi ile GPU boşken):
#   setsid nohup bash ~/fbe-rag/proje/sunucu/sablon_kontrol.sh > ~/fbe-rag/sablon_kontrol.log 2>&1 < /dev/null &
# Bitince logun son satırı: "ŞABLON KONTROL BETİĞİ BİTTİ (...)"
set -u
cd ~/fbe-rag/proje && source .venv/bin/activate
echo "Başlangıç $(date '+%d.%m %H:%M')"
~/fbe-rag/llama/durdur.sh >/dev/null; sleep 3
SOHBET_MODEL=gemma4-qat ~/fbe-rag/llama/baslat.sh
for i in $(seq 1 90); do
  curl -sf http://127.0.0.1:8080/health >/dev/null && curl -sf http://127.0.0.1:8081/health >/dev/null \
    && curl -sf http://127.0.0.1:8082/health >/dev/null && break; sleep 5; done
python src/12_sablon_kontrol.py 2>&1 | grep -v "^\s*$"
~/fbe-rag/llama/durdur.sh >/dev/null
echo "======================================================================"
echo "ŞABLON KONTROL BETİĞİ BİTTİ ($(date '+%d.%m %H:%M'))"
echo "======================================================================"
