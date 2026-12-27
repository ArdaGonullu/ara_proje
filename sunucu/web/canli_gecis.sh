#!/bin/bash
# 🔴 TITAN — canlı geçişin sunucu tarafı; web/canliya_al.sh (🖥️ MAC) çalıştırır:  canli_gecis.sh al | geri
Y=~/fbe-rag/web_yeni; P=~/fbe-rag/proje; V=~/.fbe_kapi; S=~/fbe-rag/yedek_canli
cd $P || exit 1
source .venv/bin/activate || exit 1
trap 'rm -f $V/BEKCI_KAPALI' EXIT
kapat() { touch $V/BEKCI_KAPALI; bash sunucu/web/kapi_durdur.sh; bash sunucu/web/durdur.sh; }        # geçiş sürerken bekçi karışmasın
ac() { bash sunucu/web/baslat.sh > $Y/ac.log 2>&1 && bash sunucu/web/kapi_baslat.sh >> $Y/ac.log 2>&1 < /dev/null || { tail -15 $Y/ac.log; return 1; }; }
eskiye_don() {
  E=$(cat $S/SON 2>/dev/null); [ -d "$E" ] || { echo "Geri dönülecek yedek yok"; return 1; }
  kapat; cp -a $E/src_web/. src/web/; cp -a $E/web/. web/; cp -a $E/sunucu_web/. sunucu/web/
  if [ -f $E/yayin.env ]; then cp -a $E/yayin.env $V/yayin.env; else rm -f $V/yayin.env; fi
  ac && echo "Eski sürüm çalışıyor ($(basename $E)). Kayıtlara dokunulmadı."
}
if [ "$1" = geri ]; then eskiye_don; exit; fi
[ "$1" = al ] || exit 1

echo "2/6 eşlik testi (~1 dk; site açık kalır)"
rm -rf src/web_yeni && cp -a $Y/src_web src/web_yeni
python src/web_yeni/eslik_testi.py > $Y/eslik.log 2>&1 < /dev/null; K=$?
rm -rf src/web_yeni
grep -E '^(Not|SONUÇ):' $Y/eslik.log | sed 's/^/   /'
[ $K = 0 ] || { tail -15 $Y/eslik.log; echo "Eşlik testi geçmedi: CANLI SİTEYE DOKUNULMADI."; exit 1; }

echo "3/6 kayıtların ve eski sürümün yedeği alınıyor"
Z=$(date +%Y%m%d-%H%M%S); E=$S/$Z; mkdir -p $E $V/yedek; chmod 700 $S $V/yedek
if [ -f $V/kayitlar.sqlite3 ]; then
  python $Y/web/gunluk_bakim.py --simdi < /dev/null | tail -n +2 | sed 's/^/   /'; [ "${PIPESTATUS[0]}" = 0 ] || { echo "Kayıt yedeği alınamadı: CANLI SİTEYE DOKUNULMADI."; exit 1; }
  cp -a $V/yedek/son_kopya.sqlite3 $V/yedek/gecis_oncesi-$Z.sqlite3
fi
cp -a src/web $E/src_web && cp -a web $E/web && cp -a sunucu/web $E/sunucu_web && { [ ! -f $V/yayin.env ] || cp -a $V/yayin.env $E/; } || { echo "Yedek alınamadı: CANLI SİTEYE DOKUNULMADI."; exit 1; }
echo $E > $S/SON

echo "4/6 yeni sürüme geçiliyor (site kısa süre bakımda)"
kapat | sed 's/^/   /'
cp -a $Y/src_web/. src/web/ && cp -a $Y/web/. web/ && cp -a $Y/sunucu_web/. sunucu/web/ || { eskiye_don; exit 1; }
touch $V/yayin.env; chmod 600 $V/yayin.env
{ grep -v '^KAPI_STATIK=' $V/yayin.env; echo KAPI_STATIK=statik_yeni; } > $V/yayin.env.yeni && mv $V/yayin.env.yeni $V/yayin.env && chmod 600 $V/yayin.env
ac || { echo "Yeni sürüm açılmadı, ESKİ SÜRÜME DÖNÜLÜYOR"; eskiye_don; exit 1; }

echo "5/6 canlıda gerçek deneme"
python web/canli_dene.py < /dev/null || { echo "Deneme geçmedi, ESKİ SÜRÜME DÖNÜLÜYOR"; eskiye_don; exit 1; }
exit 0
