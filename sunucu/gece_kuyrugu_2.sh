#!/bin/bash
# D33 gece kuyruğu: gemma4 rag5, talimat v1kt, reranker eşiği; her koşu TEK değişiklik (~27 dk/koşu, toplam ~2 sa 15 dk)
#   rr10     : reranker aday 20 → 10 (yeni taban; arama başarısı aynı, ~1 sn daha hızlı)
#   rr10_dk  : + dinamik parça sayısı (en iyiden 3 puandan fazla geride kalan parçalar atılır, en az 2)
#   rr10_tn  : + tarih notu (tarihli parçalara "kaç ay önce yayımlandı")
#   rr10_fs  : + örnekli talimat (2 örnek cevap)
#   rr10_t0  : + sıcaklık 0
# Kullanım (Titan'da):  nohup bash ~/fbe-rag/proje/sunucu/gece_kuyrugu_2.sh > ~/fbe-rag/gece2.log 2>&1 &
# Bitince logun son satırı: "KUYRUK BİTTİ (...)". Yarıda kalırsa aynı komut kaldığı yerden devam eder.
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
  ORTAK="--duzen rag5 --talimat v1kt --esik reranker --reranker-aday 10"
  kos() { echo "===== $1 ($(date +%H:%M)) ====="; shift; python src/07_cevap.py $ORTAK "$@" || echo "HATA: yarıda kaldı (aynı komutla devam edilebilir)"; }
  kos rr10     --etiket rr10
  kos rr10_dk  --etiket rr10_dk --dinamik-k goreli:3
  kos rr10_tn  --etiket rr10_tn --tarih-notu
  kos rr10_fs  --etiket rr10_fs --ornekli
  kos rr10_t0  --etiket rr10_t0 --sicaklik 0
else
  echo "HATA: sunucular 7,5 dakikada hazır olmadı (~/fbe-rag/llama/*.log)"
fi
~/fbe-rag/llama/durdur.sh
echo "======================================================================"
echo "KUYRUK BİTTİ ($(date '+%d.%m %H:%M')) — cevaplar: ~/fbe-rag/proje/veri/degerlendirme/cevaplar/"
echo "======================================================================"
