#!/bin/bash
# D39 — QAT Q4_0 + llama.cpp v1.1.0 (İNDİRME YOK, ~45 dk; N=100 soru)
#   Soru: QAT modeliyle yeni llama.cpp sürümü bir fark getiriyor mu? (D37a'da Q4_K_M ile −0,17 sn bulunmuştu)
#   Y1) llama-bench QAT: eski derleme / yeni / eski / yeni (ısınma dengeli)
#   Y2) uçtan uca N soru (varsayılan 100): qat_eski (mevcut derleme) ve qat_yeni (v1.1.0), aynı oturumda
#       (Y3'ün 157 soruluk süreleri de D38'in 157 soruluk koşusuyla eşleştirilip karşılaştırılır)
#   Y3) kalite: geliştirme kümesi tamamı v1.1.0 + QAT ile (d39_yeniqat) → D38 QAT cevaplarıyla karşılaştırılıp
#       değişenler kör puanlanacak (Claude)
# Hiçbir şey indirilmez; v1.1.0 derlemesi D37'den hazır (~/fbe-rag/llama-yeni/src/build-sm52). Üretime dokunulmaz.
# Kullanım (Titan'da, nvidia-smi ile GPU boşken):
#   setsid nohup bash ~/fbe-rag/proje/sunucu/hiz_yeni_qat.sh > ~/fbe-rag/hiz_yeni_qat.log 2>&1 < /dev/null &
# Bitince logun son satırı: "HIZ YENİ-QAT BİTTİ (...)"
set -u
cd ~/fbe-rag/proje && source .venv/bin/activate
cp ~/fbe-rag/proje/sunucu/llama/baslat.sh ~/fbe-rag/llama/baslat.sh   # gemma4-qat seçeneği
EB=~/fbe-rag/llama.cpp/build/bin; M=~/fbe-rag/ollama/modeller; OUT=~/fbe-rag/hiz; mkdir -p "$OUT"
Q=~/fbe-rag/modeller/gemma4-e4b-qat
blob() { python3 -c "import json; m=json.load(open('$M/manifests/registry.ollama.ai/library/$1')); print('$M/blobs/'+[l['digest'] for l in m['layers'] if l['mediaType'].endswith('.$2')][0].replace(':','-'))"; }
MK="$(blob gemma4/e4b model)"
hazir_bekle() {
  for i in $(seq 1 90); do
    if curl -sf http://127.0.0.1:8080/health >/dev/null && curl -sf http://127.0.0.1:8081/health >/dev/null \
       && curl -sf http://127.0.0.1:8082/health >/dev/null; then return 0; fi
    sleep 5
  done
  return 1
}
kos() {   # kos <etiket> <ortam değişkenleri...> (SOHBET_MODEL dahil)
  local et=$1; shift
  ~/fbe-rag/llama/durdur.sh sohbet reranker >/dev/null
  env "$@" ~/fbe-rag/llama/baslat.sh | grep -i "sohbet"
  if hazir_bekle; then
    python src/10_hiz.py --etiket "$et" --n "$N" > "$OUT/$et.log" 2>&1 || echo "HATA: $et yarıda kaldı (ayrıntı: $OUT/$et.log)"
    grep -E "HIZ ÖZETİ" "$OUT/$et.log" | sed 's/^.*HIZ ÖZETİ/HIZ ÖZETİ/'
  else
    echo "HATA: $et için sunucular hazır olmadı — sohbet.log son satırlar:"; tail -8 ~/fbe-rag/llama/sohbet.log
  fi
}
gpu_bos() { ~/fbe-rag/llama/durdur.sh >/dev/null; sleep 5
  nvidia-smi --query-compute-apps=pid,process_name,used_memory --format=csv,noheader | sed 's/^/    GPU'"'"'da hâlâ: /'; }
bench() {
  "$EB/llama-bench" -m "$1" -ngl 99 -fa 1 -b 2048 -ub 2048 -p 2048 -n 128 -r 3 -o md 2>&1 | grep -E "^\| gemma"
  "$EB/llama-bench" -m "$1" -ngl 99 -fa 1 -b 2048 -ub 2048 -p 0 -n 128 -d 2700 -r 3 -o md 2>&1 | grep -E "^\| gemma"
}
echo "Başlangıç $(date '+%d.%m %H:%M')"

YB=~/fbe-rag/llama-yeni/src/build-sm52/bin
N=${N:-100}   # uçtan uca soru sayısı (geliştirme kümesinden, tohum 2026)
MQ="$(ls -S "$Q"/*.gguf | grep -v '/mtp-' | head -1)"
[ -x "$YB/llama-server" ] || { echo "HATA: v1.1.0 derlemesi yok ($YB)"; exit 1; }
[ -f "$MQ" ] || { echo "HATA: QAT dosyası yok"; exit 1; }
echo "QAT: $(basename "$MQ") | yeni derleme: $("$YB/llama-server" --version 2>&1 | head -1)"

echo "===== Y1: llama-bench QAT, eski / yeni / eski / yeni ($(date +%H:%M)) ====="
gpu_bos
"$EB/llama-bench" -m "$MQ" -ngl 99 -fa 1 -p 2048 -n 256 -r 3 -ub 2048 >/dev/null 2>&1   # ısınma
benchb() {
  "$1/llama-bench" -m "$MQ" -ngl 99 -fa 1 -b 2048 -ub 2048 -p 2048 -n 128 -r 3 -o md 2>&1 | grep -E "^\| gemma"
  "$1/llama-bench" -m "$MQ" -ngl 99 -fa 1 -b 2048 -ub 2048 -p 0 -n 128 -d 2700 -r 3 -o md 2>&1 | grep -E "^\| gemma"
}
for BIN in "$EB" "$YB" "$EB" "$YB"; do echo "--- $BIN"; benchb "$BIN"; done | tee "$OUT/y1_bench.txt"

echo "===== Y2: uçtan uca $N soru ($(date +%H:%M)) ====="
kos qat_eski  SOHBET_MODEL=gemma4-qat
kos qat_yeni  SOHBET_MODEL=gemma4-qat SOHBET_BIN="$YB/llama-server"

echo "===== Y3: kalite — geliştirme kümesi tamamı, v1.1.0 + QAT ($(date +%H:%M)) ====="
~/fbe-rag/llama/durdur.sh sohbet >/dev/null
SOHBET_MODEL=gemma4-qat SOHBET_BIN="$YB/llama-server" ~/fbe-rag/llama/baslat.sh | grep -i sohbet
if hazir_bekle; then
  python src/07_cevap.py --duzen rag5 --etiket d39_yeniqat > "$OUT/y3_cevap.log" 2>&1 || echo "HATA: Q5 yarıda kaldı (aynı komutla devam edilebilir)"
  tail -3 "$OUT/y3_cevap.log" | cut -c1-200
else echo "HATA: Q5 sunucu hazır olmadı"; fi

~/fbe-rag/llama/durdur.sh
echo "===== ÖZET ====="
for et in taban qat qat_eski qat_yeni; do
  grep -h "HIZ ÖZETİ" "$OUT/$et.log" 2>/dev/null | sed 's/^.*HIZ ÖZETİ/HIZ ÖZETİ/'
done
echo "======================================================================"
echo "HIZ YENİ-QAT BİTTİ ($(date '+%d.%m %H:%M')) — cevaplar: veri/degerlendirme/cevaplar/*d39_yeniqat*.jsonl ; ayrıntı: ~/fbe-rag/hiz/"
echo "======================================================================"
