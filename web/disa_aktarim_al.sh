#!/bin/bash
# 🖥️ MAC: Titan'daki web dışa aktarımlarını (web/disa_aktar.py çıktıları) Mac'e çeker.
# Kullanım (proje klasöründe):  bash web/disa_aktarim_al.sh
#   titan:~/.fbe_kapi/disa_aktarim/<zaman>/  →  veri/web_disa_aktarim/<zaman>/
# Bu klasör .gitignore'da (maskelenmiş de olsa memur metinleri var) ve sunucuya_gonder.sh ile geri gönderilmez.
set -e
if [ "$(uname)" != "Darwin" ]; then
  echo "Bu betik Mac içindir (🖥️ MAC terminalinde çalıştırın). Titan'da: python web/disa_aktar.py"; exit 1
fi
cd "$(dirname "$0")/.."
mkdir -p veri/web_disa_aktarim && chmod 700 veri/web_disa_aktarim
# macOS'un kendi rsync'i eski (--chmod yok): izinler aktarımdan sonra veriliyor
rsync -a titan:.fbe_kapi/disa_aktarim/ veri/web_disa_aktarim/
find veri/web_disa_aktarim -type d -exec chmod 700 {} + && find veri/web_disa_aktarim -type f -exec chmod 600 {} +
SON=$(ls -1d veri/web_disa_aktarim/*/ 2>/dev/null | sort | tail -1)
[ -z "$SON" ] && { echo "Titan'da henüz dışa aktarım yok. Önce 🔴 TITAN'da: python web/disa_aktar.py --sizinti"; exit 1; }
echo "En yeni: $SON"
ls -1 "$SON"
echo "ALINDI: $(ls -1d veri/web_disa_aktarim/*/ | wc -l | tr -d ' ') dışa aktarım, en yenisi $(basename "$SON")"
