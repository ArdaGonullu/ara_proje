#!/bin/bash
# F2 — 2.000 gerçek öğrenci sorusu için eğitim bağlamı (üretimdeki arama hattı birebir; İNDİRME YOK, ~1–3 saat)
# Web bu sırada "bakımda" görünür; iş bitince model sunucuları ve web kendiliğinden yeniden açılır.
# Kullanım (🔴 TITAN, nvidia-smi ile GPU'ya bakıp):
#   setsid nohup bash ~/fbe-rag/proje/sunucu/ft2_baglam.sh > ~/fbe-rag/ft2_baglam.log 2>&1 < /dev/null &
# İlerleme:  tail -3 ~/fbe-rag/proje/loglar/11_ft_baglam.log
# Bitince logun son satırı: "FT2 BAĞLAM BETİĞİ BİTTİ (...)"
set -u
cd ~/fbe-rag/proje && source .venv/bin/activate
GIRDI=veri/ft/f2/f2_sorular.jsonl; CIKTI=veri/ft/f2/f2_baglam.jsonl; EK=veri/ft/f2/gercek_degerlendirme.jsonl
echo "Başlangıç $(date '+%d.%m %H:%M') | $GIRDI → $CIKTI (ek sızıntı listesi: $EK)"
bash sunucu/web/durdur.sh                       # BAKIM işareti: bekçi bu sırada sunuculara dokunmaz
~/fbe-rag/llama/durdur.sh >/dev/null; sleep 3
SOHBET_MODEL=gemma4-qat ~/fbe-rag/llama/baslat.sh
for i in $(seq 1 90); do
  curl -sf http://127.0.0.1:8080/health >/dev/null && curl -sf http://127.0.0.1:8081/health >/dev/null \
    && curl -sf http://127.0.0.1:8082/health >/dev/null && break; sleep 5; done
python src/11_ft_baglam.py --girdi "$GIRDI" --cikti "$CIKTI" --ek-yasak "$EK" 2>&1 | grep -v "^\s*$" | tail -8
KOD=${PIPESTATUS[0]}
[ "$KOD" -ne 0 ] && echo "!!! HATA: 11_ft_baglam.py çıkış kodu $KOD — çıktı eksik, yukarıdaki hatayı Claude'a gönder"
~/fbe-rag/llama/durdur.sh >/dev/null; sleep 3
~/fbe-rag/llama/baslat.sh
for i in $(seq 1 90); do curl -sf http://127.0.0.1:8080/health >/dev/null && break; sleep 5; done
bash sunucu/web/baslat.sh
echo "======================================================================"
echo "FT2 BAĞLAM BETİĞİ BİTTİ ($(date '+%d.%m %H:%M')) — $CIKTI"
echo "======================================================================"
