#!/bin/bash
# 🖥️ MAC — canlı sitede ÖĞRENCİ sorularının ve cevaplarının METİN kaydını açar/kapatır (uzman kayıtları her zaman açıktır).
#   bash web/ogrenci_kaydi.sh durum | ac | kapat
# "ac" yalnızca aydınlatma metni yayındaysa çalışır: web/aydinlatma_bilgi.json doldurulup sunucuya gönderilmiş olmalı.
if [ "$(uname)" != "Darwin" ]; then echo "Bu betik 🖥️ MAC içindir; önce 'exit' ile Mac'e dön."; exit 1; fi
case "$1" in durum|ac|kapat) ;; *) echo "Kullanım: bash web/ogrenci_kaydi.sh durum | ac | kapat"; exit 1 ;; esac
ssh titan "I=$1 bash -s" <<'T'
F=~/.fbe_kapi/OGRENCI_KAYDI_ACIK
M=$(curl -s -m 5 -o /dev/null -w '%{http_code}' http://127.0.0.1:8000/aydinlatma)
[ "$M" = 200 ] && echo "Aydınlatma metni: yayında" || echo "Aydınlatma metni: henüz yayında değil"
if [ "$I" = ac ]; then
  [ "$M" = 200 ] || { echo "AÇILMADI: önce aydınlatma metninin bilgileri doldurulmalı."; exit 1; }
  touch $F
fi
[ "$I" = kapat ] && rm -f $F
[ -f $F ] && echo "ÖĞRENCİ KAYDI: AÇIK" || echo "ÖĞRENCİ KAYDI: KAPALI"
T
