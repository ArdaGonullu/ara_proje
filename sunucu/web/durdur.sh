#!/bin/bash
# FBE web — MOTOR API'yi durdurur (🔴 TITAN):  bash ~/fbe-rag/proje/sunucu/web/durdur.sh
cd ~/fbe-rag/proje || exit 1
PID=loglar/web_motor.pid
if [ -f "$PID" ] && kill -0 "$(cat "$PID")" 2>/dev/null; then
  kill "$(cat "$PID")"
  for i in $(seq 1 10); do kill -0 "$(cat "$PID")" 2>/dev/null || break; sleep 1; done
  rm -f "$PID"; echo "Motor API durduruldu"
else
  rm -f "$PID"; echo "Motor API zaten kapalı"
fi
