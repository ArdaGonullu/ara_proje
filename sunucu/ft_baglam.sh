#!/bin/bash
# F1/F2 — fine-tuning soruları için bağlam üretimi (üretim düzeni: QAT + mevcut arama hattı; İNDİRME YOK, ~5-10 dk / 100 soru)
#   GIRDI=veri/ft/pilot_sorular.jsonl CIKTI=veri/ft/pilot_baglam.jsonl (varsayılanlar; değiştirilebilir)
# Kullanım (Titan'da, nvidia-smi ile GPU boşken):
#   setsid nohup bash ~/fbe-rag/proje/sunucu/ft_baglam.sh > ~/fbe-rag/ft_baglam.log 2>&1 < /dev/null &
# Bitince logun son satırı: "FT BAĞLAM BETİĞİ BİTTİ (...)"
set -u
cd ~/fbe-rag/proje && source .venv/bin/activate
GIRDI=${GIRDI:-veri/ft/pilot_sorular.jsonl}; CIKTI=${CIKTI:-veri/ft/pilot_baglam.jsonl}
echo "Başlangıç $(date '+%d.%m %H:%M') | $GIRDI → $CIKTI"
~/fbe-rag/llama/durdur.sh >/dev/null; sleep 3
SOHBET_MODEL=gemma4-qat ~/fbe-rag/llama/baslat.sh
for i in $(seq 1 90); do
  curl -sf http://127.0.0.1:8080/health >/dev/null && curl -sf http://127.0.0.1:8081/health >/dev/null \
    && curl -sf http://127.0.0.1:8082/health >/dev/null && break; sleep 5; done
python src/11_ft_baglam.py --girdi "$GIRDI" --cikti "$CIKTI" 2>&1 | grep -v "^\s*$" | tail -12
~/fbe-rag/llama/durdur.sh >/dev/null
echo "======================================================================"
echo "FT BAĞLAM BETİĞİ BİTTİ ($(date '+%d.%m %H:%M')) — $CIKTI ve veri/ft/sablon_kontrol.json"
echo "======================================================================"
