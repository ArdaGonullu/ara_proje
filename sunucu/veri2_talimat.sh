#!/usr/bin/env bash
# VERİ v2 (22.12): canlıdaki k25'i proje_v2'nin yeni verisiyle, verilen talimat sürümüyle çalıştırır. Web bu sırada bakımda; bitince kendisi açılır.
# Kullanım (🔴 TITAN):  setsid nohup bash ~/fbe-rag/proje_v2/sunucu/veri2_talimat.sh v1ktg v2k25g > ~/fbe-rag/veri2_talimat.log 2>&1 < /dev/null &
#   1. talimat sürümü   2. çıktı etiketi   3. (isteğe bağlı) tumu = 225 sorunun tamamı; yazılmazsa 71 zor soru (~10 dk)
# İzleme: tail -5 ~/fbe-rag/veri2_talimat.log        Son satır: "TALİMAT DENEMESİ BİTTİ"
V2="$HOME/fbe-rag/proje_v2"; CANLI="$HOME/fbe-rag/proje"; DURUM=hata; TAL="${1:?talimat sürümü gerekli}"; ET="${2:?etiket gerekli}"
ID="--idler veri/degerlendirme/zor_idler.txt"; [ "${3:-}" = tumu ] && ID=""
kapat() { bash "$CANLI/sunucu/web/baslat.sh" 2>&1 | tail -2; echo "TALİMAT DENEMESİ BİTTİ ($DURUM, $(date '+%H:%M'))"; }
source "$CANLI/.venv/bin/activate"; cd "$V2" || { echo "HATA: $V2 yok"; exit 1; }
python -c "import sys; sys.path.insert(0,'src'); from importlib import import_module as m; print('talimat tamam:', len(m('06_sor').sistem_talimati('$TAL')), 'karakter')" || { echo "HATA: '$TAL' talimatı yok (06_sor.py gönderildi mi?)"; exit 1; }
M=$(curl -s -m 10 http://127.0.0.1:8080/props | python -c 'import json,sys; print(json.load(sys.stdin).get("model_path"))' 2>/dev/null)
case "$M" in *x25*) echo "canlı model: $(basename "$M")" ;; *) echo "HATA: 8080'de k25 yok (bulunan: $M)"; exit 1 ;; esac
trap kapat EXIT
bash "$CANLI/sunucu/web/durdur.sh"
echo "talimat $TAL, $([ -n "$ID" ] && echo "71 zor soru" || echo "225 soru") ($(date '+%H:%M'))"
python src/07_cevap.py --duzen rag5 --kume tumu --final $ID --ayar talimat_surumu=$TAL --etiket "$ET" > "veri2_t_$ET.log" 2>&1 || { tail -5 "veri2_t_$ET.log"; echo "HATA: koşu yarıda kaldı"; exit 1; }
wc -l veri/degerlendirme/cevaplar/*_"$ET".jsonl; DURUM=tamam
