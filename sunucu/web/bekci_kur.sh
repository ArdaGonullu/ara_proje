#!/bin/bash
# Bekçiyi kullanıcı crontab'ına ekler / çıkarır (🔴 TITAN; sudo gerekmez, sistem ayarına dokunmaz).
#   bash sunucu/web/bekci_kur.sh          → her 5 dakikada bir + Titan açılışında (60 sn sonra)
#   bash sunucu/web/bekci_kur.sh kaldir   → bekçi satırlarını siler (crontab'daki diğer satırlara dokunmaz)
B="$HOME/fbe-rag/proje/sunucu/web/bekci.sh"
mevcut=$(crontab -l 2>/dev/null | grep -v '# fbe-bekci')
if [ "${1:-}" = "kaldir" ]; then
  if [ -n "$mevcut" ]; then printf '%s\n' "$mevcut" | crontab -; else crontab -r 2>/dev/null; fi
  echo "Bekçi crontab'dan kaldırıldı."; exit 0
fi
command -v flock >/dev/null || { echo "flock bulunamadı"; exit 1; }
pgrep -x cron >/dev/null || pgrep -x crond >/dev/null || echo "UYARI: cron servisi çalışmıyor görünüyor (pgrep cron boş)."
{ [ -n "$mevcut" ] && printf '%s\n' "$mevcut"
  echo "@reboot sleep 60 && bash $B --acilis  # fbe-bekci"
  echo "*/5 * * * * bash $B  # fbe-bekci"; } | crontab -
echo "crontab'daki bekçi satırları:"; crontab -l | grep fbe-bekci
echo "BEKÇİ KURULDU: her 5 dakikada bir + Titan açılışında. Günlük: ~/fbe-rag/proje/loglar/bekci.log"
