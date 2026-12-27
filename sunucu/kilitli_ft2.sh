#!/bin/bash
# F2 — KİLİTLİ KÜME, İKİNCİ VE SON KULLANIM (19.12): taban + k25 (canlı model), üretim akışı birebir (07_cevap, rag5).
#   Sonuç ne çıkarsa çıksın SONRASINDA HİÇBİR AYAR DEĞİŞTİRİLMEZ; yalnızca rapora yazılır.
#   Not: D41'deki kilitli.sh baslat.sh'nin üzerine eski sürümü kopyalıyordu; bu betik baslat.sh'ye DOKUNMAZ.
# Kullanım (🔴 TITAN, önce nvidia-smi):
#   setsid nohup bash ~/fbe-rag/proje/sunucu/kilitli_ft2.sh > ~/fbe-rag/kilitli_ft2.log 2>&1 < /dev/null &
# Bitince son satır: "KİLİTLİ FT2 BİTTİ (...)"
set -u
cd ~/fbe-rag/proje && source .venv/bin/activate
MODEL_K25=$HOME/fbe-rag/modeller/ft/gemma-4-E4B-qat-fbe-f2b-ep2-x25-q4_0.gguf
K25_SHA=553aa34dbd3e49db29b753bbe7e12a2f82cee16410457b7f2377d393e3d7aace
bitir() { echo "======================================================================"; echo "KİLİTLİ FT2 BİTTİ ($1, $(date '+%d.%m %H:%M'))"; echo "======================================================================"; }
hazir_bekle() { for i in $(seq 1 90); do curl -sf http://127.0.0.1:8080/health >/dev/null && curl -sf http://127.0.0.1:8081/health >/dev/null \
  && curl -sf http://127.0.0.1:8082/health >/dev/null && return 0; sleep 5; done; return 1; }
yuklu() { curl -s http://127.0.0.1:8080/props | python3 -c 'import json,sys; print(json.load(sys.stdin).get("model_path"))'; }
echo "Başlangıç $(date '+%d.%m %H:%M') | adaylar: taban k25 | kilitli küme (--final)"
[ -f "$MODEL_K25" ] || { echo "HATA: $MODEL_K25 yok"; bitir hata; exit 1; }
[ "$(sha256sum "$MODEL_K25" | cut -d' ' -f1)" = "$K25_SHA" ] || { echo "HATA: k25 sha256 tutmuyor"; bitir hata; exit 1; }
grep -q "gemma4-k25" ~/fbe-rag/llama/baslat.sh || { echo "HATA: baslat.sh'de gemma4-k25 seçeneği yok (canlı geri açılamaz)"; bitir hata; exit 1; }
bash sunucu/web/durdur.sh                       # BAKIM işareti: bekçi bu sırada sunuculara dokunmaz
for a in taban k25; do
  echo "===== $a ($(date '+%H:%M')) ====="
  case $a in taban) EK=""; ET=kilitli_taban; BEK="" ;; k25) EK="-m $MODEL_K25"; ET=kilitli_k25; BEK="$MODEL_K25" ;; esac
  ~/fbe-rag/llama/durdur.sh >/dev/null; sleep 3
  SOHBET_MODEL=gemma4-qat SOHBET_EK="$EK" ~/fbe-rag/llama/baslat.sh | grep -i sohbet
  if ! hazir_bekle; then echo "HATA: $a için sunucu açılmadı:"; tail -15 ~/fbe-rag/llama/sohbet.log; continue; fi
  Y=$(yuklu); echo "yüklenen model: $Y"
  if [ "$a" = k25 ] && [ "$Y" != "$BEK" ]; then echo "HATA: k25 dosyası açılmadı, atlandı"; continue; fi
  if [ "$a" = taban ] && [ "$Y" = "$MODEL_K25" ]; then echo "HATA: taban yerine k25 açıldı, atlandı"; continue; fi
  python src/07_cevap.py --duzen rag5 --kume kilitli --final --etiket "$ET" > ~/fbe-rag/kilitli_cevap_$a.log 2>&1 \
    || echo "!!! HATA: 07_cevap yarıda kaldı ($a) — ayrıntı: ~/fbe-rag/kilitli_cevap_$a.log"
  tail -2 ~/fbe-rag/kilitli_cevap_$a.log | cut -c1-220
done
~/fbe-rag/llama/durdur.sh >/dev/null; sleep 3
~/fbe-rag/llama/baslat.sh >/dev/null; hazir_bekle || echo "UYARI: üretim sunucuları geç açıldı"
bash sunucu/web/baslat.sh
echo "===== çıktılar ====="
for f in veri/degerlendirme/cevaplar/*kilitli_taban*.jsonl veri/degerlendirme/cevaplar/*kilitli_k25*.jsonl; do [ -f "$f" ] && echo "$f: $(wc -l < "$f") cevap"; done
echo "canlı model: $(yuklu)"
bitir tamam
