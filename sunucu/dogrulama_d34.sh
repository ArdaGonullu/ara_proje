#!/bin/bash
# D34: yeni varsayılan ayarların birleşik doğrulaması (config'ten): talimat v1kt + reranker eşiği + 10 aday
#      + dinamik parça sayısı + sıcaklık 0. gemma4 rag5, geliştirme kümesi (~20 dk).
# Kullanım (Titan'da):  nohup bash ~/fbe-rag/proje/sunucu/dogrulama_d34.sh > ~/fbe-rag/d34.log 2>&1 &
# Bitince logun son satırı: "KUYRUK BİTTİ (...)"
set -u
cd ~/fbe-rag/proje && source .venv/bin/activate
echo "Başlangıç $(date '+%d.%m %H:%M')"
~/fbe-rag/llama/durdur.sh sohbet
SOHBET_MODEL=gemma4 ~/fbe-rag/llama/baslat.sh
hazir=0
for i in $(seq 1 90); do
  if curl -sf http://127.0.0.1:8080/health >/dev/null && curl -sf http://127.0.0.1:8081/health >/dev/null \
     && curl -sf http://127.0.0.1:8082/health >/dev/null; then hazir=1; break; fi
  sleep 5
done
if [ $hazir -eq 1 ]; then
  echo "GPU (kullanılan bellek, toplam, sıcaklık): $(nvidia-smi --query-gpu=memory.used,memory.total,temperature.gpu --format=csv,noheader)"
  python src/07_cevap.py --duzen rag5 --etiket d34 || echo "HATA: yarıda kaldı (aynı komutla devam edilebilir)"
else
  echo "HATA: sunucular 7,5 dakikada hazır olmadı (~/fbe-rag/llama/*.log)"
fi
~/fbe-rag/llama/durdur.sh
echo "======================================================================"
echo "KUYRUK BİTTİ ($(date '+%d.%m %H:%M')) — cevaplar: ~/fbe-rag/proje/veri/degerlendirme/cevaplar/"
echo "======================================================================"
