#!/bin/bash
# 🔴 TITAN — Arda'nın KENDİ Tailscale hesabına ikinci bir bağlantı açar (kullanıcı alanı, root yok) ve kapıyı
# (127.0.0.1:8000) Funnel ile https://<ad>.<ağ>.ts.net adresinden internete açar.
# Laboratuvarın Tailscale bağlantısı olduğu gibi kalır.
# Kullanım:  bash sunucu/web/funnel_baslat.sh        durdurmak: bash sunucu/web/funnel_durdur.sh
# İlk seferde iki kez tarayıcı onayı ister: (1) hesabına giriş, (2) Funnel'ı açma. Adresler ekrana yazılır.
DIZIN=$HOME/fbe-rag/tailscale2
SOKET=$DIZIN/ts.sock
PORT=${KAPI_PORT:-8000}
AD=${FUNNEL_AD:-fbe-demo}
ts() { "$DIZIN/tailscale" --socket="$SOKET" "$@"; }
durum() { ts status --json 2>/dev/null | python3 -c 'import json,sys; print(json.load(sys.stdin).get("BackendState",""))' 2>/dev/null; }

[ -x "$DIZIN/tailscaled" ] || { echo "Önce bir kez: bash sunucu/web/funnel_kur.sh"; exit 1; }
curl -s -o /dev/null "http://127.0.0.1:$PORT/giris" || { echo "Kapı çalışmıyor. Önce: bash sunucu/web/kapi_baslat.sh"; exit 1; }

# 1) Kullanıcı alanında tailscaled (zaten çalışıyorsa dokunma)
if [ -f "$DIZIN/tailscaled.pid" ] && kill -0 "$(cat "$DIZIN/tailscaled.pid")" 2>/dev/null; then
  echo "İkinci Tailscale bağlantısı zaten çalışıyor"
else
  nohup "$DIZIN/tailscaled" --tun=userspace-networking --socket="$SOKET" --statedir="$DIZIN/durum" --port=0 \
    >> "$DIZIN/tailscaled.log" 2>&1 &
  echo $! > "$DIZIN/tailscaled.pid"
  for i in $(seq 1 15); do [ -S "$SOKET" ] && break; sleep 1; done
  [ -S "$SOKET" ] || { echo "tailscaled başlamadı; kayıt: $DIZIN/tailscaled.log"; tail -15 "$DIZIN/tailscaled.log"; exit 1; }
  echo "İkinci Tailscale bağlantısı başlatıldı"
fi

# 2) Hesaba giriş (yalnızca ilk sefer). 'tailscale up' giriş adresini yazar ve onay gelene kadar bekler.
if [ "$(durum)" != "Running" ]; then
  echo "Aşağıdaki adresi Mac'inde aç ve KENDİ Tailscale hesabınla giriş yap (laboratuvarınkiyle değil):"
  ts up --hostname="$AD" --timeout=10m || { echo "Giriş tamamlanmadı (10 dk)."; exit 1; }
fi
echo "Hesap bağlı: $(durum)"

# 3) Funnel: kapıyı internete aç (yapılandırma kalıcıdır; yeniden başlatınca kendiliğinden geri gelir)
ts funnel --bg "$PORT" || {
  echo "Funnel açılamadı. Yukarıda bir onay adresi yazıyorsa onu açıp Funnel'a/HTTPS'e izin ver, sonra bu betiği tekrar çalıştır."; exit 1; }

ADRES=$(ts status --json | python3 -c 'import json,sys; print(json.load(sys.stdin)["Self"]["DNSName"].rstrip("."))')
echo
echo "YAYINDA: https://$ADRES"
echo "(Telefonun mobil verisinden açıp dene. İlk açılışta sertifika hazırlanırken birkaç saniye beklenebilir.)"
