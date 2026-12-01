#!/bin/bash
# D38 — GOOGLE RESMÎ QAT Q4_0 DENEYİ (~70-90 dk)
#   ⚠ İNDİRME (Arda'nın onayıyla): google/gemma-4-E4B-it-qat-q4_0-gguf (Q4_0, ~5,15 GB)
#     + unsloth/gemma-4-e4b-it-qat-GGUF içinden yalnızca mtp-gemma-4-E4B-it.gguf (QAT MTP başı, ~60 MB)
#     → ~/fbe-rag/modeller/gemma4-e4b-qat/
#   Gerekçe (D37b/D37c): ggml-org Q4_0 yazmada +%25-30 hızlı ama kalite −2,2 puan/100 (p≈0,3); dosya meta verisi
#   QAT değil düz gemma-4-E4B-it'ten dönüştürüldüğünü gösteriyor. Google'ın QAT modeli Q4_0'a göre eğitildi →
#   aynı hızda daha az kalite kaybı beklenir (ölçülecek).
#   Q1) indirme  Q2) tensör tipleri  Q3) llama-bench ggml-Q4_0 / QAT / ggml-Q4_0 / QAT
#   Q4) uçtan uca 30 soru: qat (QAT MTP başı), qat_ggmlmtp   Q5) kalite: geliştirme kümesi tamamı (d38_qat)
# Üretim düzenine dokunulmaz (SOHBET_MODEL=gemma4-qat ile açılır).
# Kullanım (Titan'da, nvidia-smi ile GPU boşken):
#   setsid nohup bash ~/fbe-rag/proje/sunucu/hiz_qat.sh > ~/fbe-rag/hiz_qat.log 2>&1 < /dev/null &
# Bitince logun son satırı: "HIZ QAT BİTTİ (...)"
set -u
cd ~/fbe-rag/proje && source .venv/bin/activate
cp ~/fbe-rag/proje/sunucu/llama/baslat.sh ~/fbe-rag/llama/baslat.sh   # gemma4-qat seçeneği
EB=~/fbe-rag/llama.cpp/build/bin; M=~/fbe-rag/ollama/modeller; OUT=~/fbe-rag/hiz; mkdir -p "$OUT"
Q=~/fbe-rag/modeller/gemma4-e4b-qat; mkdir -p "$Q"
MQ0="$(ls -S ~/fbe-rag/modeller/gemma4-e4b-q4_0/*.gguf | head -1)"   # D37 ggml-org Q4_0 (karşılaştırma)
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
    python src/10_hiz.py --etiket "$et" > "$OUT/$et.log" 2>&1 || echo "HATA: $et yarıda kaldı (ayrıntı: $OUT/$et.log)"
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

echo "===== Q1: indirme ($(date +%H:%M)) ====="
df -h ~ | tail -1 | awk '{print "boş disk: "$4}'
python -c "import huggingface_hub" 2>/dev/null || pip install -q -U huggingface_hub
python - "$Q" <<'PY' || { echo "HATA: indirme başarısız (depo erişim onayı isteniyor olabilir)"; exit 1; }
import sys
from huggingface_hub import snapshot_download
d = sys.argv[1]
snapshot_download("google/gemma-4-E4B-it-qat-q4_0-gguf", allow_patterns=["*.gguf"], ignore_patterns=["*mmproj*"], local_dir=d)
try:
    snapshot_download("unsloth/gemma-4-e4b-it-qat-GGUF", allow_patterns=["mtp-gemma-4-E4B-it.gguf"], local_dir=d)
except Exception as e:
    print("UYARI: QAT MTP başı indirilemedi, ggml-org MTP başı kullanılacak:", e)
print("indirildi:", d)
PY
ls -laS "$Q"/*.gguf | awk '{printf "    %8.1f MB  %s\n", $5/1048576, $NF}'
MQ="$(ls -S "$Q"/*.gguf | grep -v '/mtp-' | head -1)"
echo "model: $(basename "$MQ") | MTP: $(ls "$Q"/mtp-*.gguf 2>/dev/null | xargs -r -n1 basename)"

echo "===== Q2: tensör tipleri ($(date +%H:%M)) ====="
PYTHONPATH=~/fbe-rag/llama.cpp/gguf-py timeout 300 python ~/fbe-rag/llama.cpp/gguf-py/gguf/scripts/gguf_dump.py "$MQ" > "$OUT/qat_gguf.txt" 2>&1
grep -E "^ *[0-9]+: +[0-9]+ \|" "$OUT/qat_gguf.txt" | awk -F'|' '{gsub(/ /,"",$3); print $3}' | sort | uniq -c | sort -rn | sed 's/^/    /'
grep -E "token_embd|output.weight" "$OUT/qat_gguf.txt" | head -3 | sed 's/^/    /'

echo "===== Q3: llama-bench ggml-Q4_0 / QAT / ggml-Q4_0 / QAT ($(date +%H:%M)) ====="
gpu_bos
"$EB/llama-bench" -m "$MQ0" -ngl 99 -fa 1 -p 2048 -n 256 -r 3 -ub 2048 >/dev/null 2>&1   # ısınma
for F in "$MQ0" "$MQ" "$MQ0" "$MQ"; do echo "--- $(basename "$F")"; bench "$F"; done | tee "$OUT/qat_bench.txt"

echo "===== Q4: uçtan uca 30 soru ($(date +%H:%M)) ====="
kos qat          SOHBET_MODEL=gemma4-qat
kos qat_ggmlmtp  SOHBET_MODEL=gemma4-qat SOHBET_DRAFT=ggml

echo "===== Q5: kalite — geliştirme kümesi tamamı, üretim ayarları, QAT ($(date +%H:%M)) ====="
~/fbe-rag/llama/durdur.sh sohbet >/dev/null
SOHBET_MODEL=gemma4-qat ~/fbe-rag/llama/baslat.sh | grep -i sohbet
if hazir_bekle; then
  python src/07_cevap.py --duzen rag5 --etiket d38_qat > "$OUT/qat_cevap.log" 2>&1 || echo "HATA: Q5 yarıda kaldı (aynı komutla devam edilebilir)"
  tail -3 "$OUT/qat_cevap.log" | cut -c1-200
else echo "HATA: Q5 sunucu hazır olmadı"; fi

~/fbe-rag/llama/durdur.sh
echo "===== ÖZET ====="
for et in taban q40_ggmlmtp qat qat_ggmlmtp; do
  grep -h "HIZ ÖZETİ" "$OUT/$et.log" 2>/dev/null | sed 's/^.*HIZ ÖZETİ/HIZ ÖZETİ/'
done
echo "======================================================================"
echo "HIZ QAT BİTTİ ($(date '+%d.%m %H:%M')) — cevaplar: veri/degerlendirme/cevaplar/*d38_qat*.jsonl ; ayrıntı: ~/fbe-rag/hiz/"
echo "======================================================================"
