#!/bin/bash
# Aşama A (aday model karşılaştırması): modelleri sırayla geliştirme kümesiyle cevaplatır.
# Kullanım (Titan'da):
#   bash ~/fbe-rag/proje/sunucu/asama_a.sh                      -> 4 model, RAG 5 parça
#   bash ~/fbe-rag/proje/sunucu/asama_a.sh cosmos-t1 gemma4     -> yalnızca bu modeller
#   DUZEN=rag5,rag3,ragsiz bash ~/fbe-rag/proje/sunucu/asama_a.sh gemma4   -> Aşama B (üç düzen)
#   SINIR=2 bash ~/fbe-rag/proje/sunucu/asama_a.sh                 -> hızlı deneme: her modelle 2+2 soru
#   DUSUNME_BUTCE=-1 EK07="--dusunme ..." bash ...asama_a.sh qwen3.5-9b -> düşünme açık (A2 adalet kontrolü)
# Dosyası olmayan model atlanır. Yarıda kalırsa aynı komut kaldığı yerden devam eder (cevaplanmışlar atlanır).
set -u
cd ~/fbe-rag/proje && source .venv/bin/activate
MODELLER="${*:-gemma4 qwen3.5-9b cosmos-t1 trendyol-t1}"
DUZEN="${DUZEN:-rag5}"
EK="${EK07:-}"; [ -n "${SINIR:-}" ] && EK="$EK --sinir $SINIR"
echo "Başlangıç $(date '+%d.%m %H:%M') | modeller: $MODELLER | düzen: $DUZEN"
for m in $MODELLER; do
  echo "===== $m ($(date +%H:%M)) ====="
  ~/fbe-rag/llama/durdur.sh sohbet
  if ! SOHBET_MODEL=$m DUSUNME_BUTCE="${DUSUNME_BUTCE:-0}" ~/fbe-rag/llama/baslat.sh; then echo "ATLANDI: $m (model dosyası yok ya da başlatılamadı)"; continue; fi
  hazir=0
  for i in $(seq 1 90); do
    if curl -sf http://127.0.0.1:8080/health >/dev/null && curl -sf http://127.0.0.1:8081/health >/dev/null \
       && curl -sf http://127.0.0.1:8082/health >/dev/null; then hazir=1; break; fi
    sleep 5
  done
  if [ $hazir -ne 1 ]; then echo "ATLANDI: $m (sunucu 7,5 dakikada hazır olmadı; ~/fbe-rag/llama/sohbet.log'a bakın)"; continue; fi
  echo "GPU (kullanılan bellek, toplam, sıcaklık): $(nvidia-smi --query-gpu=memory.used,memory.total,temperature.gpu --format=csv,noheader)"
  python src/07_cevap.py --duzen "$DUZEN" $EK || echo "HATA: $m için cevaplama yarıda kaldı (aynı komutla devam edilebilir)"
done
~/fbe-rag/llama/durdur.sh
echo "======================================================================"
echo "AŞAMA BİTTİ ($(date '+%d.%m %H:%M')) — cevaplar: ~/fbe-rag/proje/veri/degerlendirme/cevaplar/"
echo "======================================================================"
