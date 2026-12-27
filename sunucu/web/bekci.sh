#!/bin/bash
# FBE web — BEKÇİ: site düşerse kendiliğinden kaldırır (🔴 TITAN, crontab'dan çalışır; sudo gerekmez).
# Kurulum/kaldırma: bash sunucu/web/bekci_kur.sh [kaldir]      Ne yaptığı: tail ~/fbe-rag/proje/loglar/bekci.log
#
#   Her 5 dakikada bir:  kapı kapalıysa → açar
#                        (BAKIM işareti yoksa) model sunucuları 2 tur üst üste cevap vermiyorsa → llama/baslat.sh
#                        (BAKIM işareti yoksa) motor kapalıysa → açar
#   Titan açılışında (--acilis): GPU hazır olana kadar bekler, kalmış BAKIM işaretini siler, hepsini açar.
#
#   ~/.fbe_kapi/BAKIM         web/durdur.sh koyar, web/baslat.sh kaldırır → bekçi yalnızca kapıyı ayakta tutar
#                              (ziyaretçi "bakımda" görür); motora/model sunucularına dokunmaz = ölçüm kuralı korunur.
#   ~/.fbe_kapi/BEKCI_KAPALI  varsa bekçi hiçbir şey yapmaz (siteyi tamamen kapatmak için).
#   Model sunucuları için "2 tur" kuralı: deney betiklerinin sunucuları kısa süre kapatıp açmasına karışmamak için.
set -u
PROJE=~/fbe-rag/proje
VERI=${KAPI_VERI_DIZINI:-$HOME/.fbe_kapi}
LOG=$PROJE/loglar/bekci.log
mkdir -p "$PROJE/loglar"
exec 9>"$VERI/.bekci.kilit"; flock -n 9 || exit 0          # aynı anda iki bekçi çalışmasın
# (başlatılan süreçlere kilit aktarılmaz: 9>&-; yoksa arka planda kalan süreç kilidi sonsuza dek tutar)
yaz() { echo "$(date '+%F %T') $*" >> "$LOG"; }
if [ -f "$LOG" ] && [ "$(stat -c %s "$LOG")" -gt 1000000 ]; then tail -500 "$LOG" > "$LOG.tmp" && mv "$LOG.tmp" "$LOG"; fi
[ -f "$VERI/BEKCI_KAPALI" ] && exit 0
cd "$PROJE" || exit 1

ACILIS=0; [ "${1:-}" = "--acilis" ] && ACILIS=1
if [ $ACILIS = 1 ]; then
  rm -f "$VERI/BAKIM" "$VERI/.modeller_dustu"            # açılışta süren bir ölçüm olamaz
  yaz "açılış: Titan yeniden başladı, GPU bekleniyor"
  for i in $(seq 1 30); do nvidia-smi >/dev/null 2>&1 && break; sleep 10; done
fi
calisiyor() { [ -f "$1" ] && kill -0 "$(cat "$1")" 2>/dev/null; }
saglikli() { [ "$(curl -s -m 3 -o /dev/null -w '%{http_code}' "http://127.0.0.1:$1/health")" = "200" ]; }

# 1) Kapı: her zaman (bakımdayken "bakımda" sayfasını o gösterir)
if ! calisiyor loglar/web_kapi.pid; then
  yaz "kapı kapalıydı → başlatılıyor"; bash sunucu/web/kapi_baslat.sh 9>&- >> "$LOG" 2>&1
fi
# Günde bir: kayıtların yedeği + 30 günden eski erişim kayıtlarının (IP satırları) temizliği. Soru/cevap/değerlendirme SİLİNMEZ.
if [ ! -f "$VERI/yedek/kayitlar-$(date +%Y%m%d).sqlite3" ]; then
  timeout 300 python3 web/gunluk_bakim.py 9>&- >> "$LOG" 2>&1 || yaz "KAYIT UYARISI: günlük bakım başarısız"
fi
[ -f "$VERI/BAKIM" ] && exit 0

# 2) Model sunucuları (8080 sohbet, 8081 embedding, 8082 reranker)
if saglikli 8080 && saglikli 8081 && saglikli 8082; then
  rm -f "$VERI/.modeller_dustu"
elif [ $ACILIS = 1 ] || [ -f "$VERI/.modeller_dustu" ]; then
  if nvidia-smi >/dev/null 2>&1; then
    yaz "model sunucularından biri kapalı → ~/fbe-rag/llama/baslat.sh"; ~/fbe-rag/llama/baslat.sh 9>&- >> "$LOG" 2>&1
    rm -f "$VERI/.modeller_dustu"
  else
    yaz "GPU hazır değil (nvidia-smi çalışmadı) → model sunucuları başlatılmadı"
  fi
else
  touch "$VERI/.modeller_dustu"; yaz "model sunucularından biri cevap vermiyor; 5 dk sonra hâlâ öyleyse başlatılacak"
fi

# 3) Motor
if ! calisiyor loglar/web_motor.pid; then
  yaz "motor kapalıydı → başlatılıyor"; bash sunucu/web/baslat.sh 9>&- >> "$LOG" 2>&1
fi
exit 0
