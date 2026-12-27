#!/bin/bash
# 🔴 TITAN — BİR KEZ: Tailscale programlarını (resmî, statik) ~/fbe-rag/tailscale2/ içine indirir ve doğrular.
# Sistem paketi DEĞİL, sudo gerekmez; laboratuvarın Tailscale bağlantısına dokunmaz.
# Kullanım:  bash sunucu/web/funnel_kur.sh
SURUM=${TS_SURUM:-1.106.4}
DIZIN=$HOME/fbe-rag/tailscale2
DOSYA=tailscale_${SURUM}_amd64.tgz
[ "$(uname -m)" = "x86_64" ] || { echo "Bu betik x86_64 içindir (bu makine: $(uname -m))."; exit 1; }
mkdir -p "$DIZIN/indir" && chmod 700 "$DIZIN" && cd "$DIZIN/indir" || exit 1
echo "İndiriliyor: https://pkgs.tailscale.com/stable/$DOSYA"
curl -fsSL -o "$DOSYA" "https://pkgs.tailscale.com/stable/$DOSYA" || { echo "İndirme başarısız."; exit 1; }
curl -fsSL -o "$DOSYA.sha256" "https://pkgs.tailscale.com/stable/$DOSYA.sha256" || { echo "Özet dosyası indirilemedi."; exit 1; }
BEKLENEN=$(awk '{print $1}' "$DOSYA.sha256")
GERCEK=$(sha256sum "$DOSYA" | awk '{print $1}')
if [ "$BEKLENEN" != "$GERCEK" ]; then
  echo "SHA256 UYUŞMUYOR — dosya bozuk ya da değiştirilmiş. Kurulum durduruldu, hiçbir şey çalıştırılmadı."; exit 1
fi
tar xzf "$DOSYA" && cp "tailscale_${SURUM}_amd64/tailscale" "tailscale_${SURUM}_amd64/tailscaled" "$DIZIN/" || exit 1
echo "SHA256 doğrulandı: $GERCEK"
echo "Kurulum tamam: $("$DIZIN/tailscale" version | head -1) → $DIZIN"
