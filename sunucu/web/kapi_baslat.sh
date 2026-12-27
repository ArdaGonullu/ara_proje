#!/bin/bash
# FBE web — KAPI (Titan). Yalnızca 127.0.0.1:8000'de dinler; dışarıya Funnel üzerinden açılır.
# Kullanım (🔴 TITAN):  bash ~/fbe-rag/proje/sunucu/web/kapi_baslat.sh      durdurmak: bash .../kapi_durdur.sh
# Önce: ~/fbe-rag/llama/baslat.sh  ve  bash ~/fbe-rag/proje/sunucu/web/baslat.sh (motor)
# Kodlar: ~/.fbe_kapi (proje klasörünün DIŞINDA; kod_yonet.py ile aynı yer) — yönetim: python web/kod_yonet.py ...
cd ~/fbe-rag/proje || exit 1
PORT=${KAPI_PORT:-8000}
PID=loglar/web_kapi.pid
KAYIT=loglar/web_kapi.log
mkdir -p loglar
if [ -f "$PID" ] && kill -0 "$(cat "$PID")" 2>/dev/null; then
  echo "Kapı zaten çalışıyor (pid $(cat "$PID"), 127.0.0.1:$PORT)"; exit 0
fi
source .venv/bin/activate
python -c "import fastapi, uvicorn, httpx" 2>/dev/null || { echo "Paketler eksik. Önce: pip install -r web/requirements-kapi.txt"; exit 1; }
# --proxy-headers: Funnel'ın (yerel tailscaled) bildirdiği HTTPS ve istemci IP'sine güven — yalnızca 127.0.0.1'den
# Yayın ayarları (Tailscale adresi, VPS'in adresi): ~/.fbe_kapi/yayin.env — yoksa yalnızca 127.0.0.1
YAYIN="${KAPI_VERI_DIZINI:-$HOME/.fbe_kapi}/yayin.env"
[ -f "$YAYIN" ] && { set -a; . "$YAYIN"; set +a; }
MOTOR_URL=http://127.0.0.1:8090 KAPI_PORT="$PORT" nohup python web/kapi_calistir.py >> "$KAYIT" 2>&1 &
echo $! > "$PID"
for i in $(seq 1 20); do
  if curl -s -o /dev/null "http://127.0.0.1:$PORT/giris"; then
    echo "Kapı başlatıldı: $(grep 'Kapı dinliyor' "$KAYIT" | tail -1 | sed 's/^Kapı dinliyor: //') (pid $(cat "$PID")); kayıt: $KAYIT"
    echo "Motor durumu: $(curl -s "http://127.0.0.1:$PORT/api/saglik")"
    python web/kod_yonet.py listele | head -1 | grep -q "Henüz kod yok" && echo "Not: henüz erişim kodu yok → python web/kod_yonet.py ekle --ad \"…\" --rol uzman"
    exit 0
  fi
  if ! kill -0 "$(cat "$PID")" 2>/dev/null; then
    echo "Kapı başlarken kapandı. Kaydın son satırları:"; tail -20 "$KAYIT"; rm -f "$PID"; exit 1
  fi
  sleep 1
done
echo "Kapı 20 sn içinde cevap vermedi; kayıt: $KAYIT"; exit 1
