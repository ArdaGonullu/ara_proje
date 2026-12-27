#!/usr/bin/env bash
# KÜÇÜK VERİ GÜNCELLEMESİ: yeni parçalarla indeksi proje_v2'de kurar, canlıya geçirir. Model, kod, web tasarımı ve ayarlar DEĞİŞMEZ.
#   bash ~/fbe-rag/proje_v2/sunucu/veri_guncelle.sh al     (~2-3 dk; web yalnızca geçişte, 1 dk'dan az kapalı)
#   bash ~/fbe-rag/proje_v2/sunucu/veri_guncelle.sh geri   → bir önceki veriye dön
# Son satır: "VERİ GÜNCELLEME BİTTİ" / "GERİ DÖNÜŞ BİTTİ" / "HATA: ..."
set -u
F="$HOME/fbe-rag"; C="$F/proje"; V="$F/proje_v2"; Y="$F/donmus/veri_onceki"
KOD="src/rag_ortak.py src/06_sor.py src/alan_notu.py config.yaml"   # 24.12: arama sınırı ve alan içi/dışı notu bu dosyalarda
degistir() {   # $1: indeks ve islenmis klasörlerini içeren dizin   $2: KOD dosyalarının alınacağı klasör (yoksa dokunulmaz)
  bash "$C/sunucu/web/durdur.sh"
  if [ -n "${2:-}" ]; then for d in $KOD; do [ -f "$2/$d" ] || continue; cp "$2/$d" "$C/$d" || return 1; done; fi
  rm -rf "$C/veri/indeks" "$C/veri/islenmis" && cp -r "$1/indeks" "$1/islenmis" "$C/veri/"; local s=$?
  bash "$C/sunucu/web/baslat.sh" 2>&1 | tail -2 | cut -c1-200; return $s
}
tam() { [ -s "$1/indeks/indeks_bilgisi.json" ] && [ -s "$1/islenmis/chunks.jsonl" ]; }
source "$C/.venv/bin/activate"
if [ "${1:-}" = geri ]; then tam "$Y" || { echo "HATA: önceki veri yok"; exit 1; }; K=""; [ -f "$Y/kod/config.yaml" ] && K="$Y/kod"; degistir "$Y" "$K" && echo "GERİ DÖNÜŞ BİTTİ" || echo "HATA: kopyalama"; exit; fi
[ "${1:-}" = al ] || { echo "Kullanım: veri_guncelle.sh al | geri"; exit 1; }
cmp -s "$V/veri/islenmis/chunks.jsonl" "$C/veri/islenmis/chunks.jsonl" && { echo "HATA: yeni veri canlıdakiyle aynı (veri/islenmis Mac'ten gönderildi mi?)"; exit 1; }
# Canlıdaki kod beklenen sürüm mü? (değilse üzerine yazmak başka bir değişikliği silerdi)
beklenen() { local s; s=$(sha256sum "$C/$1" | cut -d' ' -f1); [ "$s" = "$2" ] || cmp -s "$C/$1" "$V/$1"; }
beklenen src/rag_ortak.py a8f2c22a6cd80b059d0f766417c1a9c012c3cde7c92d40271e3e70108fbb6362 || { echo "HATA: canlıdaki src/rag_ortak.py beklenenden farklı, dokunulmadı"; exit 1; }
beklenen src/06_sor.py 83e10deb6c971bc94f53b6c5146541d640762c6ebae8602b1b025881ed8c4484 || { echo "HATA: canlıdaki src/06_sor.py beklenenden farklı, dokunulmadı"; exit 1; }
python - "$C/config.yaml" "$V/config.yaml" <<'P' || { echo "HATA: canlıdaki config.yaml'ın ayarları beklenenden farklı, dokunulmadı"; exit 1; }
import sys, yaml
a, b = (yaml.safe_load(open(x, encoding="utf-8")) for x in sys.argv[1:]); [x["rag"].pop(k, None) for x in (a, b) for k in ("en_fazla_program_parcasi", "en_fazla_ucret_parcasi", "alan_notu")]
fark = [k for k in set(a["rag"]) | set(b["rag"]) if a["rag"].get(k) != b["rag"].get(k)] + [k for k in set(a) | set(b) if k not in ("rag", "kapsam") and a.get(k) != b.get(k)]
print("  config farkı:", fark) if fark else None; sys.exit(bool(fark))
P
if [ "$V/veri/indeks/indeks_bilgisi.json" -nt "$V/veri/islenmis/chunks.jsonl" ] && [ "$(python -c "import json;print(json.load(open('$V/veri/indeks/indeks_bilgisi.json'))['parcalar_ozeti'])")" = "$(cd "$V" && python -c "import sys;sys.path.insert(0,'src');from rag_ortak import *;print(dosya_ozeti(PARCALAR))")" ]; then echo "1/3 indeks hazır (ölçümde kurulan)"; else
echo "1/3 indeks kuruluyor (web açık)"
(cd "$V" && python src/05_indeks.py --yeniden > veri_guncelle.log 2>&1) || { tail -5 "$V/veri_guncelle.log"; echo "HATA: indeks kurulamadı, canlıya dokunulmadı"; exit 1; }
fi
tam "$V/veri" || { echo "HATA: indeks eksik, canlıya dokunulmadı"; exit 1; }
echo "2/3 canlıdaki veri yedekleniyor, yenisi geçiyor"
[ -d "$Y" ] && [ ! -d "$F/donmus/veri_2312" ] && cp -r "$Y" "$F/donmus/veri_2312"      # 24.12 eklemelerinden ÖNCEKİ veri ayrıca saklanır
rm -rf "$Y"; mkdir -p "$Y" && cp -r "$C/veri/indeks" "$C/veri/islenmis" "$Y/" && mkdir -p "$Y/kod/src" && cp "$C/src/rag_ortak.py" "$C/src/06_sor.py" "$Y/kod/src/" && cp "$C/config.yaml" "$Y/kod/" && tam "$Y" || { echo "HATA: yedek alınamadı, canlıya dokunulmadı"; exit 1; }
degistir "$V/veri" "$V" || { degistir "$Y" "$Y/kod"; echo "HATA: geçiş olmadı, önceki veriye dönüldü"; exit 1; }
cp "$V/src/02_tarama.py" "$V/src/03b_tablo_duzelt.py" "$V/src/program_sayfalari.py" "$C/src/"
echo "3/3 deneme soruları (3 eski + 37 yeni konu, ~5 dk)"
python - "$V/test_seti/program_sorulari.jsonl" <<'P'
import json, re, sys, urllib.request
for soru, ilk in (("Doktora yeterlik yazılı sınavı en fazla kaç dakika sürer?", "180"), ("Doktora yeterlik sınavı kaç dakika?", "180"), ("Bahar dönemi lisansüstü başvuruları ne zamana kadar?", "10 Ocak 2027")):
    try:
        y = urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8090/api/sor", json.dumps({"soru": soru}).encode(), {"Content-Type": "application/json"}), timeout=120).read().decode()
        c = next((d["cevap"] for x in y.splitlines() if x.startswith("data: ") for d in [json.loads(x[6:])] if isinstance(d, dict) and d.get("cevap")), "")
        iyi = ilk in c and ("120 dakika" not in c or c.index(ilk) < c.index("120 dakika"))        # doğru süre ÖNCE söylenmeli
        print(f"  {'TAMAM    ' if iyi else 'BAKILMALI'} {soru}\n      → {c[:260].replace(chr(10), ' ')}")
    except Exception as e: print("  BAKILMALI", soru, type(e).__name__, str(e)[:100])
iyi = top = 0
for q in map(json.loads, open(sys.argv[1], encoding="utf-8")):
    if not q["duman"]: continue
    top += 1
    try:
        y = urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8090/api/sor", json.dumps({"soru": q["soru"]}).encode(), {"Content-Type": "application/json"}), timeout=120).read().decode()
        c = next((d["cevap"] for x in y.splitlines() if x.startswith("data: ") for d in [json.loads(x[6:])] if isinstance(d, dict) and d.get("cevap")), "")
        t = all(re.search(k, c, re.I) for k in q["cevap"]) and not any(re.search(k, c, re.I) for k in q["olmasin"]); iyi += t
        print(f"  {'TAMAM    ' if t else 'BAKILMALI'} {q['id']} {q['soru']}\n      → {c[:1800].replace(chr(10), ' ')}", flush=True)
    except Exception as e: print("  BAKILMALI", q["id"], q["soru"], type(e).__name__, str(e)[:100])
print(f"YENİ KONULAR: {top} sorunun {iyi} tanesinde beklenen bilgi cevapta var")
P
echo "VERİ GÜNCELLEME BİTTİ"
