#!/bin/bash
# D29 + D30: (1) yeni eşikle kararı değişen 12 soru, talimat v1 (~2 dk)
#            (2) yeni eşik + talimat v2, geliştirme kümesinin tamamı (~25-30 dk)   — model: gemma4, rag5
# Kullanım (Titan'da):  nohup bash ~/fbe-rag/proje/sunucu/esik_v2_kuyrugu.sh > ~/fbe-rag/esik_v2.log 2>&1 &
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
  echo "===== 1/2: yeni eşik, talimat v1, 12 soru ($(date +%H:%M)) ====="
  python src/07_cevap.py --duzen rag5 --talimat v1 --esik reranker --idler sunucu/esik_degisen.txt --etiket esik2 \
    || echo "HATA: 1/2 yarıda kaldı (aynı komutla devam edilebilir)"
  echo "===== 2/2: yeni eşik, talimat v2, tüm geliştirme kümesi ($(date +%H:%M)) ====="
  python src/07_cevap.py --duzen rag5 --talimat v2 --esik reranker --etiket v2 \
    || echo "HATA: 2/2 yarıda kaldı (aynı komutla devam edilebilir)"
else
  echo "HATA: sunucular 7,5 dakikada hazır olmadı (~/fbe-rag/llama/*.log)"
fi
~/fbe-rag/llama/durdur.sh
echo "======================================================================"
echo "KUYRUK BİTTİ ($(date '+%d.%m %H:%M')) — cevaplar: ~/fbe-rag/proje/veri/degerlendirme/cevaplar/"
echo "======================================================================"
