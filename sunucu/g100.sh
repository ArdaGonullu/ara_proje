#!/bin/bash
# GERÇEK 100 — (1) beklenen cevap yazımı için GENİŞ bağlam (ilk 10 parça, dinamik kesme yok)
#              (2) taban, Yol B (ayrı LoRA), Yol A (gömülü) ile 100 gerçek öğrenci sorusunu üretim akışıyla cevaplatır.
# Üretim dosyalarına DOKUNMAZ. Web bu sırada "bakımda"; bitince her şey kendiliğinden açılır. Süre ~50 dk.
# Kullanım (🔴 TITAN, önce nvidia-smi):
#   setsid nohup bash ~/fbe-rag/proje/sunucu/g100.sh > ~/fbe-rag/g100.log 2>&1 < /dev/null &
# İlerleme: tail -2 ~/fbe-rag/proje/loglar/07_cevap.log      Bitince son satır: "GERÇEK 100 BİTTİ (...)"
set -u
cd ~/fbe-rag/proje && source .venv/bin/activate
LORA=$HOME/fbe-rag/modeller/lora/fbe_lora_f2_ep2_f16.gguf
MODEL_A=$HOME/fbe-rag/modeller/ft/gemma-4-E4B-qat-fbe-f2ep2-q4_0.gguf
TEST=veri/ft/f2/gercek_100_test.xlsx
MF=$HOME/fbe-rag/modeller/ft
ADAYLAR=${*:-taban b a}      # ör.  bash g100.sh a15 a20
echo "Başlangıç $(date '+%d.%m %H:%M') | adaylar: $ADAYLAR"
for f in "$TEST" veri/ft/f2/gercek_100_girdi.jsonl; do [ -f "$f" ] || { echo "HATA: dosya yok: $f"; echo "GERÇEK 100 BİTTİ (hata)"; exit 1; }; done
hazir_bekle() { for i in $(seq 1 90); do curl -sf http://127.0.0.1:8080/health >/dev/null && curl -sf http://127.0.0.1:8081/health >/dev/null \
  && curl -sf http://127.0.0.1:8082/health >/dev/null && return 0; sleep 5; done; return 1; }
bash sunucu/web/durdur.sh
for a in $ADAYLAR; do
  echo "===== $a ($(date '+%H:%M')) ====="
  case $a in taban) EK=""; ET=g100taban ;; b) EK="--lora $LORA"; ET=g100b2 ;; a) MODEL_A=$MF/gemma-4-E4B-qat-fbe-f2ep2-q4_0.gguf; EK="-m $MODEL_A"; ET=g100a2 ;;
    a15) MODEL_A=$MF/gemma-4-E4B-qat-fbe-f2ep2-x15-q4_0.gguf; EK="-m $MODEL_A"; ET=g100a15 ;;
    a20) MODEL_A=$MF/gemma-4-E4B-qat-fbe-f2ep2-x20-q4_0.gguf; EK="-m $MODEL_A"; ET=g100a20 ;;
    kb) LORA=$HOME/fbe-rag/modeller/lora/fbe_lora_f2b.gguf; EK="--lora $LORA"; ET=g100kb ;;
    k20|k25) MODEL_A=$(ls $MF/gemma-4-E4B-qat-fbe-f2b-ep*-x${a#k}-q4_0.gguf 2>/dev/null | head -1); EK="-m $MODEL_A"; ET=g100$a ;;
    *) echo "HATA: bilinmeyen aday $a"; continue ;; esac
  case $a in a|a15|a20|k20|k25) [ -f "$MODEL_A" ] || { echo "HATA: model dosyası yok: $MODEL_A, atlandı"; continue; } ;; b|kb) [ -f "$LORA" ] || { echo "HATA: LoRA yok"; continue; } ;; esac
  ~/fbe-rag/llama/durdur.sh >/dev/null; sleep 3
  SOHBET_MODEL=gemma4-qat SOHBET_EK="$EK" ~/fbe-rag/llama/baslat.sh | grep -i sohbet
  if ! hazir_bekle; then echo "HATA: $a için sunucu açılmadı"; tail -15 ~/fbe-rag/llama/sohbet.log; continue; fi
  YUKLU=$(curl -s http://127.0.0.1:8080/props | python3 -c 'import json,sys; print(json.load(sys.stdin).get("model_path"))'); echo "yüklenen model: $YUKLU"
  case $a in a|a15|a20|k20|k25) [ "$YUKLU" != "$MODEL_A" ] && { echo "HATA: $a dosyası açılmadı, atlandı"; continue; } ;; esac
  if [ "$a" = b ] || [ "$a" = kb ]; then LA=$(curl -s http://127.0.0.1:8080/lora-adapters); echo "yüklü LoRA: $LA" | cut -c1-160
    echo "$LA" | grep -q "fbe_lora_f2" || { echo "HATA: LoRA yüklenmemiş, atlandı"; continue; }; fi
  if [ "$a" = taban ] && [ ! -s veri/ft/f2/gercek_100_baglam.jsonl ]; then
    echo "--- geniş bağlam (beklenen cevaplar için) ---"
    python src/11_ft_baglam.py --genis 10 --girdi veri/ft/f2/gercek_100_girdi.jsonl --cikti veri/ft/f2/gercek_100_baglam.jsonl 2>&1 | grep -v "^\s*$" | tail -3
    [ "${PIPESTATUS[0]}" -ne 0 ] && echo "!!! HATA: geniş bağlam üretilemedi"
  fi
  python src/07_cevap.py --duzen rag5 --test-seti "$TEST" --etiket "$ET" > ~/fbe-rag/g100_cevap_$a.log 2>&1 || echo "!!! HATA: 07_cevap yarıda kaldı ($a): ~/fbe-rag/g100_cevap_$a.log"
  tail -2 ~/fbe-rag/g100_cevap_$a.log | cut -c1-220
done
~/fbe-rag/llama/durdur.sh >/dev/null; sleep 3
~/fbe-rag/llama/baslat.sh >/dev/null; hazir_bekle || echo "UYARI: üretim sunucuları geç açıldı"
bash sunucu/web/baslat.sh
echo "===== karşılaştırma ====="
python src/17_ft2_karsilastir.py g100taban g100b2 g100a2 g100a15 g100a20 g100kb g100k20 g100k25
echo "======================================================================"
echo "GERÇEK 100 BİTTİ ($(date '+%d.%m %H:%M'))"
echo "======================================================================"
