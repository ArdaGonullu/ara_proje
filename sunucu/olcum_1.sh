#!/bin/bash
# Aşama 1 ölçümleri (D32, ~15-20 dk): (1) reranker aday sayısı 10/15/20 → arama başarısı (önbellekli, hızlı)
#                                     (2) zaman dökümü: 30 soru, aşama aşama süre (gemma dahil)
# Kullanım (Titan'da):  nohup bash ~/fbe-rag/proje/sunucu/olcum_1.sh > ~/fbe-rag/olcum_1.log 2>&1 &
# Bitince logun son satırı: "ÖLÇÜM 1 BİTTİ (...)"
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
  echo "===== 1/2: reranker aday sayısı 10/15/20 ($(date +%H:%M)) ====="
  python src/05_indeks.py --degerlendir --reranker 10,15,20 || echo "HATA: 1/2 yarıda kaldı"
  echo "===== 2/2: zaman dökümü ($(date +%H:%M)) ====="
  python src/09_zaman.py || echo "HATA: 2/2 yarıda kaldı"
else
  echo "HATA: sunucular 7,5 dakikada hazır olmadı (~/fbe-rag/llama/*.log)"
fi
~/fbe-rag/llama/durdur.sh
echo "======================================================================"
echo "ÖLÇÜM 1 BİTTİ ($(date '+%d.%m %H:%M')) — sonuçlar: ~/fbe-rag/proje/veri/degerlendirme/"
echo "======================================================================"
