#!/bin/bash
# Gerçek öğrenci mesajları (maskeli) → bge-m3 vektörleri + yakın-tekrar grupları + sızıntı (yalnız 8081 kullanılır; web açık kalabilir)
# Kullanım (Titan):  setsid nohup bash ~/fbe-rag/proje/sunucu/yazisma_gom.sh > ~/fbe-rag/yazisma_gom.log 2>&1 < /dev/null &
# Bitince logun son satırı: "YAZIŞMA GÖMME BETİĞİ BİTTİ (...)"
set -u
cd ~/fbe-rag/proje && source .venv/bin/activate
echo "Başlangıç $(date '+%d.%m %H:%M')"
if ! curl -sf http://127.0.0.1:8081/health >/dev/null; then echo "HATA: embedding sunucusu (8081) kapalı — önce ~/fbe-rag/llama/baslat.sh"; 
else python src/14_yazisma_gom.py 2>&1 | grep -v "^\s*$" | tail -30; fi
echo "======================================================================"
echo "YAZIŞMA GÖMME BETİĞİ BİTTİ ($(date '+%d.%m %H:%M')) — veri/gercek/aday_gomulu.jsonl"
echo "======================================================================"
