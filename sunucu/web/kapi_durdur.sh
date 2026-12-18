#!/bin/bash
# FBE web — KAPI'yı durdurur (🔴 TITAN):  bash ~/fbe-rag/proje/sunucu/web/kapi_durdur.sh
cd ~/fbe-rag/proje || exit 1
PID=loglar/web_kapi.pid
if [ -f "$PID" ] && kill -0 "$(cat "$PID")" 2>/dev/null; then
  kill "$(cat "$PID")"
  for i in $(seq 1 10); do kill -0 "$(cat "$PID")" 2>/dev/null || break; sleep 1; done
  # Açık kalan akışlı bağlantılar kapanmayı geciktirirse (10 sn) zorla kapat; yoksa port dolu kalır
  kill -0 "$(cat "$PID")" 2>/dev/null && { kill -9 "$(cat "$PID")"; sleep 1; echo "(zorla kapatıldı)"; }
  rm -f "$PID"; echo "Kapı durduruldu"
else
  rm -f "$PID"; echo "Kapı zaten kapalı"
fi
