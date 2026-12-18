#!/bin/bash
# FBE web — MOTOR API (Titan). Yalnızca 127.0.0.1:8090'da dinler (dışarıya açık değildir).
# Kullanım (🔴 TITAN):  bash ~/fbe-rag/proje/sunucu/web/baslat.sh      durdurmak: bash .../durdur.sh
# Önce model sunucuları: ~/fbe-rag/llama/baslat.sh
# KURAL: ölçüm ve test sırasında web KAPALI olmalı (deney_kaydi).
cd ~/fbe-rag/proje || exit 1
rm -f "${KAPI_VERI_DIZINI:-$HOME/.fbe_kapi}/BAKIM"     # bakım bitti: bekçi yeniden her şeyi ayakta tutar
PORT=${MOTOR_PORT:-8090}
PID=loglar/web_motor.pid
KAYIT=loglar/web_motor.log
mkdir -p loglar
if [ -f "$PID" ] && kill -0 "$(cat "$PID")" 2>/dev/null; then
  echo "Motor API zaten çalışıyor (pid $(cat "$PID"), port $PORT)"; exit 0
fi
source .venv/bin/activate
python -c "import fastapi, uvicorn" 2>/dev/null || { echo "fastapi/uvicorn kurulu değil. Önce: pip install -r requirements-web.txt"; exit 1; }
# --workers 1: kuyruk bu sürecin belleğinde, tek işçi şart
nohup python -m uvicorn api:app --app-dir src/web --host 127.0.0.1 --port "$PORT" --workers 1 >> "$KAYIT" 2>&1 &
echo $! > "$PID"
for i in $(seq 1 60); do
  if curl -s -o /dev/null "http://127.0.0.1:$PORT/api/saglik"; then
    echo "Motor API başlatıldı: http://127.0.0.1:$PORT (pid $(cat "$PID")); kayıt: $KAYIT"
    echo "Sağlık: $(curl -s "http://127.0.0.1:$PORT/api/saglik")"
    exit 0
  fi
  if ! kill -0 "$(cat "$PID")" 2>/dev/null; then
    echo "Motor API başlarken kapandı. Kaydın son satırları:"; tail -20 "$KAYIT"; rm -f "$PID"; exit 1
  fi
  sleep 1
done
echo "Motor API 60 sn içinde cevap vermedi; kayıt: $KAYIT"; exit 1
