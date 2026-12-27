#!/usr/bin/env bash
# VERİ v2 (22.12): yenilenen belgelerle indeks kurar ve aramayı eski veriyle karşılaştırır. CANLIYA DOKUNMAZ:
# ~/fbe-rag/proje_v2 içinde çalışır; canlı klasörden yalnızca okur. Sohbet modelini kullanmaz, web açık kalabilir.
# Kullanım (🔴 TITAN):  bash ~/fbe-rag/proje_v2/sunucu/veri2.sh        Süre ~15 dk. Son satır: "VERİ2 BİTTİ"
V2="$(cd "$(dirname "$0")/.." && pwd)"; CANLI="${CANLI:-$HOME/fbe-rag/proje}"; ESKI="${V2}_eski"
[ "$(basename "$V2")" = "proje_v2" ] || { echo "HATA: bu betik proje_v2 klasöründen çalışmalı ($V2)"; exit 1; }
[ -f "$CANLI/.venv/bin/activate" ] && source "$CANLI/.venv/bin/activate"
for p in 8081 8082; do curl -sf -m 10 "http://127.0.0.1:$p/health" > /dev/null || { echo "HATA: $p cevap vermiyor (arama sunucuları kapalı)"; exit 1; }; done
mkdir -p "$V2/veri/degerlendirme" "$ESKI/veri/degerlendirme"
[ -f "$CANLI/config.yerel.yaml" ] && cp "$CANLI/config.yerel.yaml" "$V2/" && cp "$CANLI/config.yerel.yaml" "$ESKI/"   # Titan'ın sunucu adresleri
cp -r "$CANLI/src" "$CANLI/config.yaml" "$CANLI/test_seti" "$ESKI/" && cp -r "$CANLI/veri/indeks" "$CANLI/veri/islenmis" "$ESKI/veri/" || { echo "HATA: eski veri kopyalanamadı"; exit 1; }
cd "$V2" || exit 1
echo "1/4 yeni indeks kuruluyor…";            python src/05_indeks.py --yeniden > veri2_1.log 2>&1 || { tail -5 veri2_1.log; echo "HATA: indeks kurulamadı"; exit 1; }
echo "2/4 yeni veriyle arama ölçülüyor…";     python src/05_indeks.py --degerlendir > veri2_2.log 2>&1 || { tail -5 veri2_2.log; echo "HATA: ölçüm (yeni)"; exit 1; }
echo "3/4 eski veriyle arama ölçülüyor…";     (cd "$ESKI" && python src/05_indeks.py --degerlendir) > veri2_3.log 2>&1 || { tail -5 veri2_3.log; echo "HATA: ölçüm (eski)"; exit 1; }
echo "4/4 test sorularının yeni kaynakları çıkarılıyor…"; python src/25_api_baglam.py --tarih 2026-12-22 --cikti degerlendirme/api_baglam_v2.jsonl > veri2_4.log 2>&1 || { tail -5 veri2_4.log; echo "HATA: bağlam"; exit 1; }
cp "$ESKI/veri/degerlendirme/retrieval_detay_gelistirme.csv" veri/degerlendirme/retrieval_detay_eski.csv
echo "ESKİ: $(grep -h 'BİTTİ' veri2_3.log | tail -1 | sed 's/.*BİTTİ/BİTTİ/')"
echo "YENİ: $(grep -h 'BİTTİ' veri2_2.log | tail -1 | sed 's/.*BİTTİ/BİTTİ/')"
echo "VERİ2 BİTTİ"
