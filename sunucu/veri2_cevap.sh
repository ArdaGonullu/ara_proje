#!/usr/bin/env bash
# VERİ v2 (22.12): CANLIDAKİ model (k25) yeni veriyle cevap versin. Model değişmez, yalnızca kaynaklar yenidir.
#   1) 71 zor soru (yeni veri)                   → tumu_..._v2k25.jsonl
#   2) 71 zor soru, tarih etiketi açık           → tumu_..._v2k25tarih.jsonl
# Bu sırada web BAKIMDA görünür; betik biterken (hata olsa bile) web'i kendisi geri açar.
# Kullanım (🔴 TITAN):  setsid nohup bash ~/fbe-rag/proje_v2/sunucu/veri2_cevap.sh > ~/fbe-rag/veri2_cevap.log 2>&1 < /dev/null &
# İzleme: tail -5 ~/fbe-rag/veri2_cevap.log        Son satır: "VERİ2 CEVAP BİTTİ"        Süre ~15 dk
# Canlıya geçmeden önce kalan 154 soru: aynı komutta betik adından sonra "tumu" yaz (yapılmış olanları atlar, ~15 dk)
V2="$HOME/fbe-rag/proje_v2"; CANLI="$HOME/fbe-rag/proje"; DURUM=hata; ID="--idler veri/degerlendirme/zor_idler.txt"; [ "${1:-}" = tumu ] && ID=""
kapat() { bash "$CANLI/sunucu/web/baslat.sh" 2>&1 | tail -2; echo "VERİ2 CEVAP BİTTİ ($DURUM, $(date '+%H:%M'))"; }
source "$CANLI/.venv/bin/activate"; cd "$V2" || { echo "HATA: $V2 yok"; exit 1; }
[ -f veri/indeks/indeks_bilgisi.json ] && [ -f veri/degerlendirme/zor_idler.txt ] || { echo "HATA: önce veri2.sh çalışmalı ve zor_idler.txt gönderilmeli"; exit 1; }
M=$(curl -s -m 10 http://127.0.0.1:8080/props | python -c 'import json,sys; print(json.load(sys.stdin).get("model_path"))' 2>/dev/null)
case "$M" in *x25*) echo "canlı model: $(basename "$M")" ;; *) echo "HATA: 8080'de k25 yok (bulunan: $M)"; exit 1 ;; esac
trap kapat EXIT
bash "$CANLI/sunucu/web/durdur.sh"
echo "1/2 $([ -n "$ID" ] && echo "71 zor soru" || echo "225 soru"), yeni veri ($(date '+%H:%M'))"
python src/07_cevap.py --duzen rag5 --kume tumu --final $ID --etiket v2k25 > veri2_c1.log 2>&1 || { tail -5 veri2_c1.log; echo "HATA: 1. koşu yarıda kaldı"; exit 1; }
echo "2/2 71 zor soru, tarih etiketi ($(date '+%H:%M'))"
python src/07_cevap.py --duzen rag5 --kume tumu --final --idler veri/degerlendirme/zor_idler.txt --ayar tarih_etiketi=true --etiket v2k25tarih > veri2_c2.log 2>&1 || { tail -5 veri2_c2.log; echo "HATA: 2. koşu yarıda kaldı"; exit 1; }
wc -l veri/degerlendirme/cevaplar/*v2k25*.jsonl | head -2; DURUM=tamam
