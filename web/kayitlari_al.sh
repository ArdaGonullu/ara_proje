#!/bin/bash
# 🖥️ MAC — sitedeki bütün soruların, cevapların ve değerlendirmelerin kopyasını Mac'e alır ve Excel yapar.
#   bash web/kayitlari_al.sh          → canlı sitenin kayıtları
#   bash web/kayitlari_al.sh demo     → demo adresinin kayıtları            (son satır: EXCEL HAZIR)
# Sunucudaki asıl kayıtlara dokunmaz, yalnızca okur; site çalışırken güvenle çalıştırılır. Çıktı: veri/web_kayitlari/ (GitHub'a girmez)
if [ "$(uname)" != "Darwin" ]; then echo "Bu betik 🖥️ MAC içindir; önce 'exit' ile Mac'e dön."; exit 1; fi
cd "$(dirname "$0")/.." || exit 1
hata() { echo "HATA: $*"; exit 1; }
V=.fbe_kapi; B=fbe-rag/proje/web/gunluk_bakim.py; AD=canli
[ "$1" = "demo" ] && { V=.fbe_kapi_demo; B=fbe-rag/web_demo/kapi/gunluk_bakim.py; AD=demo; }
K=veri/web_kayitlari; mkdir -p $K && chmod 700 $K; Z=$(date +%Y-%m-%d_%H%M)
echo "1/3 sunucuda kopya alınıyor"
ssh titan "KAPI_VERI_DIZINI=\$HOME/$V python3 \$HOME/$B --simdi" | tail -n +2 | sed 's/^/   /'
[ "${PIPESTATUS[0]}" = 0 ] || hata "kopya alınamadı (Tailscale açık mı?)"
echo "2/3 Mac'e indiriliyor"
rsync -a titan:$V/yedek/son_kopya.sqlite3 "$K/kayitlar_${AD}_$Z.sqlite3" || hata "indirilemedi"
chmod 600 "$K/kayitlar_${AD}_$Z.sqlite3"
echo "3/3 Excel hazırlanıyor"
source .venv/bin/activate 2>/dev/null
python web/kayit_excel.py "$K/kayitlar_${AD}_$Z.sqlite3" "$K/FBE_kayitlar_${AD}_$Z.xlsx" | sed 's/^/   /'
[ "${PIPESTATUS[0]}" = 0 ] || hata "Excel yapılamadı"
chmod 600 "$K/FBE_kayitlar_${AD}_$Z.xlsx"; open "$K/FBE_kayitlar_${AD}_$Z.xlsx"
echo "EXCEL HAZIR: $K/FBE_kayitlar_${AD}_$Z.xlsx"
