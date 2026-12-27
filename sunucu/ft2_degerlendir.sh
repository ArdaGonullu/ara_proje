#!/bin/bash
# F2 — ince ayarlı modeli geliştirme kümesinde (157 soru) cevaplatır; üretimdeki akış birebir (07_cevap, rag5).
# Adaylar (sırayla, argüman olarak):  taban | b  (ayrı LoRA, --lora) | a  (gömülü model, -m) | a20 | k25 (2.000'lik ×2,5, 19.12) | kb (2.000'lik ayrı LoRA, --lora)
#   ör.  bash ft2_degerlendir.sh taban b      (bugün)      bash ft2_degerlendir.sh a      (Yol A dosyası gelince)
# Üretim dosyalarına DOKUNMAZ. Kilitli kümeye DOKUNMAZ. Web bu sırada "bakımda"; bitince her şey kendiliğinden açılır.
# Kullanım (🔴 TITAN, önce nvidia-smi):
#   setsid nohup bash ~/fbe-rag/proje/sunucu/ft2_degerlendir.sh taban b > ~/fbe-rag/ft2_degerlendir.log 2>&1 < /dev/null &
# İlerleme: tail -2 ~/fbe-rag/proje/loglar/07_cevap.log      Bitince son satır: "FT2 DEĞERLENDİRME BİTTİ (...)"
set -u
cd ~/fbe-rag/proje && source .venv/bin/activate
LORA=${LORA:-$HOME/fbe-rag/modeller/lora/fbe_lora_f2_ep2_f16.gguf}
LORA_SHA=eb83ff66ba2352c360aa7c585c3e7b1171309b9470d8e474272615a2af5a2d59
MODEL_A=${MODEL_A:-$HOME/fbe-rag/modeller/ft/gemma-4-E4B-qat-fbe-f2ep2-q4_0.gguf}
MODEL_A20=$HOME/fbe-rag/modeller/ft/gemma-4-E4B-qat-fbe-f2ep2-x20-q4_0.gguf
MODEL_K25=$HOME/fbe-rag/modeller/ft/gemma-4-E4B-qat-fbe-f2b-ep2-x25-q4_0.gguf
LORA_KB=$HOME/fbe-rag/modeller/lora/fbe_lora_f2b.gguf
K25_SHA=553aa34dbd3e49db29b753bbe7e12a2f82cee16410457b7f2377d393e3d7aace
ADAYLAR=${*:-taban b}
echo "Başlangıç $(date '+%d.%m %H:%M') | adaylar: $ADAYLAR"
hazir_bekle() { for i in $(seq 1 90); do curl -sf http://127.0.0.1:8080/health >/dev/null && curl -sf http://127.0.0.1:8081/health >/dev/null \
  && curl -sf http://127.0.0.1:8082/health >/dev/null && return 0; sleep 5; done; return 1; }
for a in $ADAYLAR; do case $a in
  taban) ;;
  b) [ -f "$LORA" ] || { echo "HATA: LoRA yok: $LORA"; echo "FT2 DEĞERLENDİRME BİTTİ (hata)"; exit 1; }
     [ "$(sha256sum "$LORA" | cut -d' ' -f1)" = "$LORA_SHA" ] || { echo "HATA: LoRA sha256 tutmuyor (dosya bozuk/yanlış)"; echo "FT2 DEĞERLENDİRME BİTTİ (hata)"; exit 1; } ;;
  a20) [ -f "$MODEL_A20" ] || { echo "HATA: $MODEL_A20 yok"; echo "FT2 DEĞERLENDİRME BİTTİ (hata)"; exit 1; } ;;
  kb) [ -f "$LORA_KB" ] || { echo "HATA: $LORA_KB yok"; echo "FT2 DEĞERLENDİRME BİTTİ (hata)"; exit 1; } ;;
  k25) [ -f "$MODEL_K25" ] || { echo "HATA: $MODEL_K25 yok"; echo "FT2 DEĞERLENDİRME BİTTİ (hata)"; exit 1; }
     [ "$(sha256sum "$MODEL_K25" | cut -d' ' -f1)" = "$K25_SHA" ] || { echo "HATA: k25 sha256 tutmuyor"; echo "FT2 DEĞERLENDİRME BİTTİ (hata)"; exit 1; } ;;
  a) [ -f "$MODEL_A" ] || { echo "HATA: Yol A dosyası yok: $MODEL_A"; echo "FT2 DEĞERLENDİRME BİTTİ (hata)"; exit 1; } ;;
  *) echo "HATA: bilinmeyen aday $a"; echo "FT2 DEĞERLENDİRME BİTTİ (hata)"; exit 1 ;;
esac; done
bash sunucu/web/durdur.sh                       # BAKIM işareti: bekçi bu sırada sunuculara dokunmaz
for a in $ADAYLAR; do
  echo "===== $a ($(date '+%H:%M')) ====="
  case $a in taban) EK=""; ET=ft2taban ;; b) EK="--lora $LORA"; ET=ft2b2 ;; a) EK="-m $MODEL_A"; ET=ft2a2 ;; a20) EK="-m $MODEL_A20"; ET=ft2a20 ;; k25) EK="-m $MODEL_K25"; ET=ft2k25 ;; kb) EK="--lora $LORA_KB"; ET=ft2kb ;; esac
  ~/fbe-rag/llama/durdur.sh >/dev/null; sleep 3
  SOHBET_MODEL=gemma4-qat SOHBET_EK="$EK" ~/fbe-rag/llama/baslat.sh | grep -i sohbet
  if ! hazir_bekle; then echo "HATA: $a için sunucu açılmadı:"; tail -15 ~/fbe-rag/llama/sohbet.log; continue; fi
  YUKLU=$(curl -s http://127.0.0.1:8080/props | python3 -c 'import json,sys; print(json.load(sys.stdin).get("model_path"))')
  echo "yüklenen model: $YUKLU"
  [ "$a" = a ] && [ "$YUKLU" != "$MODEL_A" ] && { echo "HATA: Yol A dosyası açılmadı, atlandı"; continue; }
  [ "$a" = k25 ] && [ "$YUKLU" != "$MODEL_K25" ] && { echo "HATA: k25 dosyası açılmadı, atlandı"; continue; }
  [ "$a" = a20 ] && [ "$YUKLU" != "$MODEL_A20" ] && { echo "HATA: A20 dosyası açılmadı, atlandı"; continue; }
  if [ "$a" = kb ]; then
    LA=$(curl -s http://127.0.0.1:8080/lora-adapters); echo "yüklü LoRA: $LA" | cut -c1-200
    echo "$LA" | grep -q "fbe_lora_f2b" || { echo "HATA: sunucu kb LoRA'sını yüklememiş, atlandı"; continue; }
    [ "$YUKLU" = "$HOME/fbe-rag/modeller/ft/gemma-4-E4B-qat-fbe-f2b-ep2-x25-q4_0.gguf" ] && { echo "HATA: kb tabanın değil k25'in üstüne açıldı, atlandı"; continue; }
  fi
  if [ "$a" = b ]; then   # sunucunun kendisine sor: yüklü LoRA listesi (/lora-adapters)
    LA=$(curl -s http://127.0.0.1:8080/lora-adapters); echo "yüklü LoRA: $LA" | cut -c1-200
    echo "$LA" | grep -q "fbe_lora_f2_ep2" || { echo "HATA: sunucu LoRA'yı yüklememiş, atlandı"; grep -iE "lora|adapter" ~/fbe-rag/llama/sohbet.log | tail -5; continue; }
  fi
  python src/07_cevap.py --duzen rag5 --etiket "$ET" > ~/fbe-rag/ft2_cevap_$a.log 2>&1 || echo "!!! HATA: 07_cevap yarıda kaldı ($a) — aynı komutla devam edilebilir: ~/fbe-rag/ft2_cevap_$a.log"
  tail -2 ~/fbe-rag/ft2_cevap_$a.log | cut -c1-220
done
~/fbe-rag/llama/durdur.sh >/dev/null; sleep 3
~/fbe-rag/llama/baslat.sh >/dev/null; hazir_bekle || echo "UYARI: üretim sunucuları geç açıldı"
bash sunucu/web/baslat.sh
echo "===== karşılaştırma ====="
python src/17_ft2_karsilastir.py ft2taban ft2b2 ft2a2 ft2a20 ft2k25 ft2kb
echo "======================================================================"
echo "FT2 DEĞERLENDİRME BİTTİ ($(date '+%d.%m %H:%M'))"
echo "======================================================================"
