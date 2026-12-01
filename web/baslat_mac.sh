#!/bin/bash
# 🖥️ MAC — geliştirme: Titan'a SSH tüneli + kapı (http://localhost:8000).
# Kullanım (proje klasöründe):  bash web/baslat_mac.sh
# Durdurmak:  bash web/durdur_mac.sh          (yalnızca tüneli kapatmak: bash web/durdur_mac.sh tunel)
# Önce Titan'da: ~/fbe-rag/llama/baslat.sh  ve  bash ~/fbe-rag/proje/sunucu/web/baslat.sh
if [ "$(uname)" != "Darwin" ]; then
  echo "Bu betik 🖥️ MAC içindir; şu an '$(hostname)' üzerindesin. Önce 'exit' ile Mac'e dön."; exit 1
fi
cd "$(dirname "$0")/.." || exit 1
PORT=${KAPI_PORT:-8000}
mkdir -p loglar

dinleyen() { lsof -nP -iTCP:"$1" -sTCP:LISTEN 2>/dev/null | awk 'NR>1 {print $1" (pid "$2")"}' | sort -u | tr '\n' ' '; }

# 1) Tünel: Mac localhost:8090 → Titan 127.0.0.1:8090
#    Bağlantı paylaşımı (ControlMaster) KAPALI: tünel kendi sürecinde açılır, böylece kapatılabilir.
if [ -n "$(dinleyen 8090)" ]; then
  echo "Tünel zaten açık (8090'ı dinleyen: $(dinleyen 8090))"
else
  ssh -f -N -o ControlMaster=no -o ControlPath=none -o ExitOnForwardFailure=yes -o ServerAliveInterval=30 \
      -L 8090:127.0.0.1:8090 titan \
    || { echo "Tünel açılamadı. Tailscale bağlı mı? 'ssh titan' çalışıyor mu?"; exit 1; }
  echo "Tünel açıldı: localhost:8090 → Titan 127.0.0.1:8090"
fi

# 2) Kapı
if [ -f loglar/kapi.pid ] && kill -0 "$(cat loglar/kapi.pid)" 2>/dev/null; then
  echo "Kapı zaten çalışıyor: http://localhost:$PORT"
  echo "Motor durumu: $(curl -s "http://127.0.0.1:$PORT/api/saglik")"
  exit 0
fi
source .venv/bin/activate
python -c "import fastapi, uvicorn, httpx" 2>/dev/null \
  || { echo "Paketler eksik. Önce: source .venv/bin/activate && pip install -r web/requirements-kapi.txt"; exit 1; }
MOTOR_URL=http://127.0.0.1:8090 nohup python -m uvicorn kapi:app --app-dir web --host 127.0.0.1 --port "$PORT" >> loglar/kapi.log 2>&1 &
echo $! > loglar/kapi.pid
for i in $(seq 1 20); do
  if curl -s -o /dev/null "http://127.0.0.1:$PORT/"; then
    echo "Kapı hazır: http://localhost:$PORT"
    echo "Motor durumu: $(curl -s "http://127.0.0.1:$PORT/api/saglik")"
    exit 0
  fi
  if ! kill -0 "$(cat loglar/kapi.pid)" 2>/dev/null; then
    echo "Kapı başlarken kapandı. Kaydın son satırları:"; tail -20 loglar/kapi.log; rm -f loglar/kapi.pid; exit 1
  fi
  sleep 1
done
echo "Kapı 20 sn içinde açılmadı; kayıt: loglar/kapi.log"; exit 1
