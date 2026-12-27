#!/bin/bash
# 🖥️ MAC — demo adresinde denenen sürümü CANLI SİTEYE (chat.hilab.yildiz.edu.tr) alır.
#   bash web/canliya_al.sh          → canlıya alır                 (son satır: CANLIYA ALINDI)
#   bash web/canliya_al.sh geri     → önceki sürüme döner          (son satır: ESKİ SÜRÜME DÖNÜLDÜ)
# Sıra: ayrı klasöre kopyala → eşlik testi (geçmezse canlıya dokunulmaz) → kayıtların ve eski sürümün yedeği → değiştir (site ~1 dk
# bakımda) → canlıda gerçek deneme (olmazsa kendiliğinden eski sürüme döner). Hat dosyalarına ve modele dokunmaz. ÖLÇÜM sürerken çalıştırma.
if [ "$(uname)" != "Darwin" ]; then echo "Bu betik 🖥️ MAC içindir; önce 'exit' ile Mac'e dön."; exit 1; fi
cd "$(dirname "$0")/.." || exit 1
SITE=https://chat.hilab.yildiz.edu.tr
hata() { echo "HATA: $*"; exit 1; }
if [ "$1" = "geri" ]; then
  ssh titan 'bash ~/fbe-rag/web_yeni/sunucu_web/canli_gecis.sh geri' || hata "geri dönülemedi; yukarıdaki satırları bana yapıştır"
  echo "ESKİ SÜRÜME DÖNÜLDÜ: $SITE"; exit 0
fi
echo "1/6 yeni sürüm Titan'da ayrı bir klasöre kopyalanıyor"
ssh titan 'mkdir -p ~/fbe-rag/web_yeni/src_web ~/fbe-rag/web_yeni/web ~/fbe-rag/web_yeni/sunucu_web' || hata "Titan'a bağlanılamadı. Tailscale açık mı?"
rsync -a src/web/*.py titan:fbe-rag/web_yeni/src_web/ && rsync -a sunucu/web/*.sh titan:fbe-rag/web_yeni/sunucu_web/ &&
rsync -a web/*.py web/*.json web/*.sh web/*.md web/statik web/statik_yeni titan:fbe-rag/web_yeni/web/ || hata "kopyalanamadı; canlı siteye dokunulmadı"
ssh titan 'bash ~/fbe-rag/web_yeni/sunucu_web/canli_gecis.sh al' || hata "canlıya alınamadı; yukarıdaki satırları bana yapıştır"
echo "6/6 site dışarıdan sınanıyor"
for i in $(seq 1 12); do K=$(curl -s -m 15 "$SITE/uygulama.js" | cksum); [ "$K" = "$(cksum < web/statik_yeni/uygulama.js)" ] && break; sleep 5; done
[ "$K" = "$(cksum < web/statik_yeni/uygulama.js)" ] || hata "Titan'da yeni sürüm çalışıyor ama $SITE yeni sayfayı göstermiyor. Bu satırı bana yapıştır."
echo "CANLIYA ALINDI: $SITE   (geri almak için: bash web/canliya_al.sh geri)"
