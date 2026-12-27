#!/bin/bash
# FBE web — MOTOR API'yi durdurur (🔴 TITAN):  bash ~/fbe-rag/proje/sunucu/web/durdur.sh
# Ayrıca BAKIM işareti koyar: bekçi (bekci.sh) motora ve model sunucularına dokunmaz → ölçüm/deney güvenle yapılır.
# Ziyaretçi bu sırada "bakımda" sayfasını görür. İşareti baslat.sh kaldırır.
cd ~/fbe-rag/proje || exit 1
touch "${KAPI_VERI_DIZINI:-$HOME/.fbe_kapi}/BAKIM"
PID=loglar/web_motor.pid
if [ -f "$PID" ] && kill -0 "$(cat "$PID")" 2>/dev/null; then
  kill "$(cat "$PID")"
  for i in $(seq 1 10); do kill -0 "$(cat "$PID")" 2>/dev/null || break; sleep 1; done
  # Açık kalan akışlı bağlantılar kapanmayı geciktirirse (10 sn) zorla kapat; yoksa port dolu kalır
  kill -0 "$(cat "$PID")" 2>/dev/null && { kill -9 "$(cat "$PID")"; sleep 1; echo "(zorla kapatıldı)"; }
  rm -f "$PID"; echo "Motor API durduruldu"
else
  rm -f "$PID"; echo "Motor API zaten kapalı"
fi
