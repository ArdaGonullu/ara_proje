#!/bin/bash
# D35-5: eş anlamlı sözlüğü reranker sorgusuna da ver ("vize" → "+ ara sınav ..."), ~30 dk:
#   (1) arama başarısı: genişletme yok / var (yalnız BM25) / rr (BM25 + reranker)  — gemma kullanılmaz
#   (2) gemma koşusu: config varsayılanları + genisletme=rr  (`_d35_gen`)
# Kullanım (Titan'da, olcum_2 BİTTİKTEN sonra):  nohup bash ~/fbe-rag/proje/sunucu/olcum_3.sh > ~/fbe-rag/olcum_3.log 2>&1 &
# Bitince logun son satırı: "ÖLÇÜM 3 BİTTİ (...)"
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
  echo "===== 1/2: genişletme yok/var/rr ($(date +%H:%M)) ====="
  python src/05_indeks.py --degerlendir --reranker 10 --genisletme yok,var,rr || echo "HATA: 1/2 yarıda kaldı"
  echo "===== 2/2: gemma, genisletme=rr ($(date +%H:%M)) ====="
  python src/07_cevap.py --duzen rag5 --etiket d35_gen --ayar genisletme=rr || echo "HATA: 2/2 yarıda kaldı"
else
  echo "HATA: sunucular hazır olmadı"
fi
~/fbe-rag/llama/durdur.sh
echo "======================================================================"
echo "ÖLÇÜM 3 BİTTİ ($(date '+%d.%m %H:%M')) — sonuçlar: ~/fbe-rag/proje/veri/degerlendirme/"
echo "======================================================================"
