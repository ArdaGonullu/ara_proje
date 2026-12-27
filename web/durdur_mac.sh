#!/bin/bash
# 🖥️ MAC — kapıyı ve tüneli kapatır:   bash web/durdur_mac.sh
#          yalnızca tüneli kapatır:     bash web/durdur_mac.sh tunel   (bakım ekranını denemek için)
if [ "$(uname)" != "Darwin" ]; then
  echo "Bu betik 🖥️ MAC içindir; şu an '$(hostname)' üzerindesin. Önce 'exit' ile Mac'e dön."; exit 1
fi
cd "$(dirname "$0")/.." || exit 1
dinleyen() { lsof -nP -iTCP:"$1" -sTCP:LISTEN 2>/dev/null | awk 'NR>1 {print $1" (pid "$2")"}' | sort -u | tr '\n' ' '; }

if [ "$1" != "tunel" ]; then
  if [ -f loglar/kapi.pid ] && kill -0 "$(cat loglar/kapi.pid)" 2>/dev/null; then
    kill "$(cat loglar/kapi.pid)"; echo "Kapı durduruldu"
  else
    echo "Kapı zaten kapalı"
  fi
  rm -f loglar/kapi.pid
fi

# Tünel: (1) kendi sürecinde açılmış tünel  (2) eski sürümün bağlantı paylaşımı içinde açtığı tünel
pkill -f "8090:127.0.0.1:8090" 2>/dev/null
ssh -O cancel -L 8090:127.0.0.1:8090 titan 2>/dev/null
sleep 1
kalan="$(dinleyen 8090)"
if [ -z "$kalan" ]; then
  echo "Tünel kapalı (8090'ı dinleyen yok)"
else
  echo "UYARI: 8090 hâlâ dinleniyor: $kalan"
  echo "Bunu kapatmak için: kill <pid>   (pid yukarıda yazıyor)"
  exit 1
fi
