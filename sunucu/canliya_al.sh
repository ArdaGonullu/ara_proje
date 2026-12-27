#!/usr/bin/env bash
# YENİ VERİYİ CANLIYA AL (22.12): proje_v2'deki yeni belgeler, indeks ve cevap kuralları canlı klasöre geçer. Model (k25) DEĞİŞMEZ.
#   bash ~/fbe-rag/proje_v2/sunucu/canliya_al.sh al      → yedekle, geçir, sına, aç   (~3-4 dk; web bu sırada bakımda)
#   bash ~/fbe-rag/proje_v2/sunucu/canliya_al.sh geri    → eski hâline dön            (~1 dk)
# Güvenlik: canlıdaki dosyalar beklenenden farklıysa hiçbir şeye dokunmadan durur; sınama başarısızsa kendisi geri döner.
# Son satır: "CANLIYA GEÇİŞ BİTTİ" / "GERİ DÖNÜŞ BİTTİ" / "HATA: ..."
set -u
F="$HOME/fbe-rag"; C="$F/proje"; V="$F/proje_v2"; Y="$F/donmus/veri_v1/yedek.tar.gz"
# eski özet | yeni özet | dosya
LISTE="72b6a6574828280e645acd30c7eef28053eb446fb950d27f5653775a83f7f88f 2183d37938bfc3946d771ed7cbe5f9e89dfdcb5c91b417a7e3c6c50796a22c88 src/04_parcalama.py
834887ee1b8516e765fb89d35e93718d0de27a41b21dc3a8efd4e5261643f84a bc80fc2a0fe09b20acc02e8593102b8c63a4da309d37719b91c13b6c84c4e3a9 src/05_indeks.py
a2e94d0f40a53e7abc2d2fe9abae64d9a6ba31463f404123ee2d4ef84b0e0649 83e10deb6c971bc94f53b6c5146541d640762c6ebae8602b1b025881ed8c4484 src/06_sor.py
b26317c30961afe2cafd636b9757a4c966ebb9e7fe9f357b00a5521035f6bd90 a8f2c22a6cd80b059d0f766417c1a9c012c3cde7c92d40271e3e70108fbb6362 src/rag_ortak.py
449bfdf4ea3f73fdcf7067c42a521a9abbb8c99a059d071cdfce0f81a9a8bf00 7ec6c58dd0df4826a8437e2ec317dfd3b06171d1532502b09344b830f0fdeff2 config.yaml"
ozet() { sha256sum "$1" 2>/dev/null | cut -d' ' -f1; }
web_ac() { bash "$C/sunucu/web/baslat.sh" 2>&1 | tail -2 | cut -c1-260; }
geri_koy() { rm -rf "$C/veri/indeks" "$C/veri/islenmis" && tar xzf "$Y" -C "$C"; }
[ -d "$C" ] && [ -d "$V" ] || { echo "HATA: $C ya da $V yok"; exit 1; }

if [ "${1:-}" = geri ]; then
  [ -f "$Y" ] || { echo "HATA: yedek yok ($Y)"; exit 1; }
  bash "$C/sunucu/web/durdur.sh"; geri_koy || { echo "HATA: yedek açılamadı, web kapalı bırakıldı"; exit 1; }
  web_ac; echo "GERİ DÖNÜŞ BİTTİ"; exit 0
fi
[ "${1:-}" = al ] || { echo "Kullanım: canliya_al.sh al | geri"; exit 1; }

echo "1/5 dosyalar denetleniyor"
kotu=0; zaten=0
while read -r eski yeni f; do
  [ "$(ozet "$V/$f")" = "$yeni" ] || { echo "  proje_v2/$f güncel değil → Mac'ten yeniden rsync"; kotu=1; }
  o=$(ozet "$C/$f")
  if [ "$o" = "$yeni" ]; then zaten=$((zaten+1)); elif [ "$o" != "$eski" ]; then echo "  canlıdaki $f beklenenden FARKLI (Titan'da elle değişmiş olabilir)"; diff <(cat "$V/$f") "$C/$f" | head -12; kotu=1; fi
done <<< "$LISTE"
[ $kotu = 0 ] || { echo "HATA: dosyalar uyuşmuyor, hiçbir şey değiştirilmedi"; exit 1; }
[ $zaten = 5 ] && { echo "Yeni sürüm zaten canlıda."; echo "CANLIYA GEÇİŞ BİTTİ"; exit 0; }
[ -f "$V/veri/indeks/indeks_bilgisi.json" ] && [ -f "$V/veri/islenmis/chunks.jsonl" ] || { echo "HATA: proje_v2'de indeks yok"; exit 1; }

echo "2/5 yedek alınıyor"
mkdir -p "$(dirname "$Y")"
if [ -f "$Y" ]; then echo "  yedek zaten var, üzerine yazılmadı"; else
  tar czf "$Y.tmp" -C "$C" src sunucu config.yaml test_seti veri/indeks veri/islenmis && tar tzf "$Y.tmp" > /dev/null && mv "$Y.tmp" "$Y" || { echo "HATA: yedek alınamadı, hiçbir şey değiştirilmedi"; exit 1; }
fi
ls -la "$Y" | awk '{printf "  yedek: %.1f MB\n", $5/1048576}'

echo "3/5 web kapatılıyor, yeni dosyalar yerleştiriliyor"
bash "$C/sunucu/web/durdur.sh"
dondur() { echo "$1 → eski sürüme dönülüyor"; geri_koy; web_ac; echo "HATA: geçiş yapılamadı, ESKİ sürüm yeniden yayında"; exit 1; }
while read -r _ _ f; do cp "$V/$f" "$C/$f" || dondur "$f kopyalanamadı"; done <<< "$LISTE"
cp "$V/src/03b_tablo_duzelt.py" "$C/src/" ; cp "$V"/test_seti/*.xlsx "$C/test_seti/"
rm -rf "$C/veri/indeks" "$C/veri/islenmis"; cp -r "$V/veri/indeks" "$V/veri/islenmis" "$C/veri/" || dondur "indeks kopyalanamadı"

echo "4/5 güvence testi (~1 dk)"
cd "$C" && source .venv/bin/activate
S=$(python src/web/eslik_testi.py 2>&1 | tee loglar/eslik_v2.log | grep "^SONUÇ" | tail -1); echo "  $S"
case "$S" in *"birebir aynı"*) ;; *) tail -5 loglar/eslik_v2.log; dondur "güvence testi geçmedi" ;; esac

echo "5/5 web açılıyor, üç soruyla deneniyor"
web_ac
python - <<'P'
import json, urllib.request
for soru, beklenen in (("Bahar dönemi lisansüstü başvuruları ne zamana kadar?", "10 Ocak 2027"), ("GRE puanım 160, ALES karşılığı kaç?", "90"), ("Doktora yeterlik yazılı sınavı en fazla kaç dakika sürer?", "180")):
    try:
        y = urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8090/api/sor", json.dumps({"soru": soru}).encode(), {"Content-Type": "application/json"}), timeout=120).read().decode()
        c = next((d["cevap"] for x in y.splitlines() if x.startswith("data: ") for d in [json.loads(x[6:])] if isinstance(d, dict) and d.get("cevap")), "")
        print(f"  {'TAMAM ' if beklenen in c else 'BAKILMALI'} {soru}\n      → {c[:170].replace(chr(10), ' ')}")
    except Exception as e: print("  BAKILMALI", soru, type(e).__name__, str(e)[:100])
P
echo "CANLIYA GEÇİŞ BİTTİ"
