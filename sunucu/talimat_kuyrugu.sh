#!/bin/bash
# Talimat sürümlerini sırayla dener: gemma4 rag5, geliştirme kümesinin tamamı (sürüm başına ~25-30 dk).
# Eşik: config (reranker). Ret cümlesi temizliği: config (açık).
# Kullanım (Titan'da):  TALIMAT="v1k v1kt" nohup bash ~/fbe-rag/proje/sunucu/talimat_kuyrugu.sh > ~/fbe-rag/talimat.log 2>&1 &
# Bitince logun son satırı: "KUYRUK BİTTİ (...)"
set -u
TALIMATLAR="${TALIMAT:-v1k v1kt}"
cd ~/fbe-rag/proje && source .venv/bin/activate
echo "Başlangıç $(date '+%d.%m %H:%M') | talimatlar: $TALIMATLAR"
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
  for T in $TALIMATLAR; do
    echo "===== talimat $T ($(date +%H:%M)) ====="
    python src/07_cevap.py --duzen rag5 --talimat "$T" --esik reranker --etiket "$T" \
      || echo "HATA: $T yarıda kaldı (aynı komutla devam edilebilir)"
  done
else
  echo "HATA: sunucular 7,5 dakikada hazır olmadı (~/fbe-rag/llama/*.log)"
fi
~/fbe-rag/llama/durdur.sh
echo "======================================================================"
echo "KUYRUK BİTTİ ($(date '+%d.%m %H:%M')) — cevaplar: ~/fbe-rag/proje/veri/degerlendirme/cevaplar/"
echo "======================================================================"
