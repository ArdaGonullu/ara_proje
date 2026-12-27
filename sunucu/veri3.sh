#!/usr/bin/env bash
# BELGE EKLEMESİ (24.12): 140 program sayfası + 8 belge ile indeks kurar, aramayı canlıdaki veriyle karşılaştırır.
# CANLIYA DOKUNMAZ, sohbet modelini kullanmaz; web açık kalır. proje_v2 içinde çalışır, canlıdan yalnızca okur.
# Kullanım (🔴 TITAN):  bash ~/fbe-rag/proje_v2/sunucu/veri3.sh        Son satır: "VERİ3 BİTTİ" ya da "HATA: ..."
V2="$HOME/fbe-rag/proje_v2"; CANLI="$HOME/fbe-rag/proje"
source "$CANLI/.venv/bin/activate"; cd "$V2" || { echo "HATA: $V2 yok"; exit 1; }
[ -f src/28_program_testi.py ] && [ -f test_seti/program_sorulari.jsonl ] && [ "$(wc -l < veri/islenmis/chunks.jsonl)" -eq 951 ] || { echo "HATA: yeni dosyalar gelmemiş, önce Mac'teki rsync komutları çalışmalı"; exit 1; }
for p in 8081 8082; do curl -sf -m 10 "http://127.0.0.1:$p/health" > /dev/null || { echo "HATA: $p cevap vermiyor (arama sunucuları kapalı)"; exit 1; }; done
[ -f "$CANLI/config.yerel.yaml" ] && cp "$CANLI/config.yerel.yaml" "$V2/"
mkdir -p veri/degerlendirme
echo "1/2 yeni indeks kuruluyor ($(date '+%H:%M'))";    python src/05_indeks.py --yeniden --kontrol > veri3_1.log 2>&1 || { tail -5 veri3_1.log; echo "HATA: indeks kurulamadı"; exit 1; }
grep "Kontrol:" veri3_1.log | tail -1
echo "2/2 arama karşılaştırılıyor ($(date '+%H:%M')), ayrıntı: tail -2 $V2/veri3_2.log"
python src/28_program_testi.py --eski "$CANLI/veri/indeks" > veri3_2.log 2>&1 || { tail -5 veri3_2.log; cat veri/degerlendirme/program_testi.txt; echo "HATA: ölçüm"; exit 1; }
cat veri/degerlendirme/program_testi.txt
echo "VERİ3 BİTTİ"
