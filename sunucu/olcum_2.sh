#!/bin/bash
# D35 ölçümleri (~20-25 dk):
#   G) BM25 ağırlığı, reranker (10 aday) AÇIKKEN: agirlik 0.1/0.2/0.3/0.5 ve rrf → arama başarısı (gemma kullanılmaz)
#   J) Kapasite (yük) testi, üretim ayarlarıyla: aynı anda 1/2/4/8 kullanıcı, önce 1 yuva (-np 1), sonra 4 yuva (-np 4)
# Kullanım (Titan'da):  nohup bash ~/fbe-rag/proje/sunucu/olcum_2.sh > ~/fbe-rag/olcum_2.log 2>&1 &
# Bitince logun son satırı: "ÖLÇÜM 2 BİTTİ (...)"
set -u
cd ~/fbe-rag/proje && source .venv/bin/activate
hazir_bekle() {
  for i in $(seq 1 90); do
    if curl -sf http://127.0.0.1:8080/health >/dev/null && curl -sf http://127.0.0.1:8081/health >/dev/null \
       && curl -sf http://127.0.0.1:8082/health >/dev/null; then return 0; fi
    sleep 5
  done
  return 1
}
echo "Başlangıç $(date '+%d.%m %H:%M')"
~/fbe-rag/llama/durdur.sh sohbet
SOHBET_MODEL=gemma4 ~/fbe-rag/llama/baslat.sh
if hazir_bekle; then
  echo "===== G: BM25 ağırlığı ($(date +%H:%M)) ====="
  python src/05_indeks.py --degerlendir --reranker 10 --arama agirlik:0.1,agirlik:0.2,agirlik:0.3,agirlik:0.5,rrf \
    || echo "HATA: G yarıda kaldı"
  echo "===== J1: yük testi, 1 yuva ($(date +%H:%M)) ====="
  python src/yuk_testi.py --etiket d35-np1 --kademeler 1,2,4,8 || echo "HATA: J1 yarıda kaldı"
else
  echo "HATA: sunucular hazır olmadı"
fi
~/fbe-rag/llama/durdur.sh sohbet
SOHBET_MODEL=gemma4 SOHBET_NP=4 ~/fbe-rag/llama/baslat.sh
if hazir_bekle; then
  echo "===== J2: yük testi, 4 yuva ($(date +%H:%M)) ====="
  python src/yuk_testi.py --etiket d35-np4 --kademeler 1,2,4,8 || echo "HATA: J2 yarıda kaldı"
else
  echo "HATA: 4 yuvalı sunucu hazır olmadı"
fi
~/fbe-rag/llama/durdur.sh
echo "======================================================================"
echo "ÖLÇÜM 2 BİTTİ ($(date '+%d.%m %H:%M')) — sonuçlar: ~/fbe-rag/proje/veri/degerlendirme/"
echo "======================================================================"
