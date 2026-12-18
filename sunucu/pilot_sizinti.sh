#!/bin/bash
# Pilot 58 adayın sızıntı kontrolü (bge-m3) — yazım yok, arama hattı yok; yalnız gömme sunucusu. ~birkaç dakika.
# Web bu sırada "bakımda" görünür; iş bitince web kendiliğinden yeniden açılır.
# ÖNCE (🖥️ MAC → 🔴 TITAN): şu 3 dosyayı Titan'daki ~/fbe-rag/proje/ altında aynı yollarla bulundur:
#   src/15_pilot_sizinti.py   sunucu/pilot_sizinti.sh   veri/ft/f2/pilot_aday58.jsonl
#   (gercek_degerlendirme.jsonl ve f2_sorular.jsonl daha önce gitti; yoksa onları da gönder)
# Kullanım (🔴 TITAN):
#   setsid nohup bash ~/fbe-rag/proje/sunucu/pilot_sizinti.sh > ~/fbe-rag/pilot_sizinti.log 2>&1 < /dev/null &
# İlerleme/bitiş (🔴 TITAN, ayrı terminal):  tail -5 ~/fbe-rag/pilot_sizinti.log
# Bitince logun son satırı: "PİLOT SIZINTI BİTTİ (...)"; hemen üstünde "ÖZET: {...}" satırı. Sonucu Claude'a gönder.
set -u
cd ~/fbe-rag/proje && source .venv/bin/activate
echo "Başlangıç $(date '+%d.%m %H:%M')"
bash sunucu/web/durdur.sh                       # BAKIM işareti
saglikli() { curl -sf http://127.0.0.1:8080/health >/dev/null && curl -sf http://127.0.0.1:8081/health >/dev/null && curl -sf http://127.0.0.1:8082/health >/dev/null; }
if ! saglikli; then ~/fbe-rag/llama/baslat.sh; fi
for i in $(seq 1 90); do saglikli && break; sleep 5; done
python src/15_pilot_sizinti.py 2>&1 | grep -v "^\s*$" | tail -6
KOD=${PIPESTATUS[0]}
[ "$KOD" -ne 0 ] && echo "!!! HATA: 15_pilot_sizinti.py çıkış kodu $KOD — yukarıdaki hatayı Claude'a gönder"
bash sunucu/web/baslat.sh
echo "======================================================================"
echo "PİLOT SIZINTI BİTTİ ($(date '+%d.%m %H:%M')) — veri/ft/f2/pilot_sizinti.jsonl"
echo "======================================================================"
