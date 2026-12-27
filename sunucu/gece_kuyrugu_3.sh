#!/bin/bash
# D34 deney kuyruğu: taban = config varsayılanları (v1kt + reranker eşiği + 10 aday + dinamik k + sıcaklık 0; D34
# doğrulama koşusu `_d34`). Her koşu tabana TEK değişiklik ekler (~20 dk/koşu, toplam ~2 sa 20 dk):
#   d34_komsu  : A — bölünmüş mevzuat maddesinin kardeş parçaları eklenir (en fazla 2)
#   d34_tarih  : B — parçadaki tarihler kodla bulunup "GEÇMİŞ / HENÜZ GELMEDİ" diye etiketlenir (mevzuat hariç)
#   d34_eski   : C — eski dönem duyurularına reranker'dan SONRA da ceza (−3 puan)
#   d34_cekince: D — en iyi reranker puanı < −1 ise modele "kaynaklar kısmen ilgili olabilir" uyarısı
#   d34_sade   : E — sade talimat (9 olumlu kural)
#   d34_yyz    : F — en iyi reranker puanı < 0 ise soruyu yeniden yazıp iki sorguyla tekrar ara
#   d34_kisa   : I — kelime sınırı 170 → 110
# Kullanım (Titan'da):  nohup bash ~/fbe-rag/proje/sunucu/gece_kuyrugu_3.sh > ~/fbe-rag/gece3.log 2>&1 &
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
  kos() { echo "===== $1 ($(date +%H:%M)) ====="; local e=$1; shift; python src/07_cevap.py --duzen rag5 --etiket "$e" "$@" || echo "HATA: $e yarıda kaldı (aynı komutla devam edilebilir)"; }
  kos d34_komsu   --ayar komsu_parca=true
  kos d34_tarih   --ayar tarih_etiketi=true
  kos d34_eski    --ayar reranker.eski_ceza=3
  kos d34_cekince --ayar cekince_esigi=-1
  kos d34_sade    --talimat v1kt_sade
  kos d34_yyz     --ayar kosullu_yeniden_yazma=0
  kos d34_kisa    --talimat v1kt_kisa
else
  echo "HATA: sunucular 7,5 dakikada hazır olmadı (~/fbe-rag/llama/*.log)"
fi
~/fbe-rag/llama/durdur.sh
echo "======================================================================"
echo "KUYRUK BİTTİ ($(date '+%d.%m %H:%M')) — cevaplar: ~/fbe-rag/proje/veri/degerlendirme/cevaplar/"
echo "======================================================================"
