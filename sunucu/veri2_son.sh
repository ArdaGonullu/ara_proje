#!/usr/bin/env bash
# 600 token sınırında kesilen 3 soruyu yeni ayarlarla (800 token, tekrar ve zaman kuralı) yeniden sorar. Web ~1-2 dk bakımda.
# Kullanım (🔴 TITAN):  bash ~/fbe-rag/proje_v2/sunucu/veri2_son.sh        Son satır: "VERİ2 SON BİTTİ"
V2="$HOME/fbe-rag/proje_v2"; CANLI="$HOME/fbe-rag/proje"; DURUM=hata
kapat() { bash "$CANLI/sunucu/web/baslat.sh" 2>&1 | tail -2; echo "VERİ2 SON BİTTİ ($DURUM)"; }
source "$CANLI/.venv/bin/activate"; cd "$V2" || exit 1
grep -q "en_fazla_cevap_token: 800" config.yaml && grep -q "def tekrari_temizle" src/06_sor.py || { echo "HATA: yeni config.yaml / src gönderilmemiş"; exit 1; }
printf 'S042\nS043\nS142\n' > veri/degerlendirme/uzun_idler.txt
trap kapat EXIT; bash "$CANLI/sunucu/web/durdur.sh"
python src/07_cevap.py --duzen rag5 --kume tumu --final --idler veri/degerlendirme/uzun_idler.txt --etiket v2k25u 2>&1 | tail -4 | cut -c1-200 && DURUM=tamam
wc -l veri/degerlendirme/cevaplar/*_v2k25u.jsonl
