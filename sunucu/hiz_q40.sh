#!/bin/bash
# D37 — Q4_0 FORMAT DENEYİ (~80-100 dk; indirme süresi bağlantıya bağlı)
#   ⚠ İNDİRME (Arda'nın onayıyla): Hugging Face ggml-org/gemma-4-E4B-it-GGUF → *Q4_0* dosyaları
#     (ana model ~4,59 GB + MTP başı ~60 MB) → ~/fbe-rag/modeller/gemma4-e4b-q4_0/
#     huggingface_hub proje sanal ortamında yoksa oraya kurulur (sistem paketi DEĞİL).
#   Gerekçe (D36b/D36c): yazmada matvec %80; çekirdek testinde q4_0 yazmada Q4_K'den ×1,28, Q6_K'den ×1,57 hızlı.
#   Q1) indirme   Q2) dosyadaki tensör tipleri (çıktı katmanı hangi formatta?)
#   Q3) llama-bench Q4_K_M / Q4_0 / Q4_K_M / Q4_0 (ısınma etkisi dengelenir), FA açık
#   Q4) uçtan uca 10_hiz.py 30 soru: q40 (Ollama MTP başı), q40_ggmlmtp (ggml-org MTP başı), + MTP mini tarama
#   Q5) KALİTE: geliştirme kümesinin tamamı 07_cevap.py ile (üretim ayarları) → sonra kör puanlama (Claude)
# Üretim düzenine dokunulmaz: Q4_K_M dosyası ve config aynen kalır; Q4_0 yalnızca SOHBET_MODEL=gemma4-q40 ile açılır.
# Kullanım (Titan'da, nvidia-smi ile GPU boşken):
#   setsid nohup bash ~/fbe-rag/proje/sunucu/hiz_q40.sh > ~/fbe-rag/hiz_q40.log 2>&1 < /dev/null &
# Bitince logun son satırı: "HIZ Q40 BİTTİ (...)"
set -u
cd ~/fbe-rag/proje && source .venv/bin/activate
cp ~/fbe-rag/proje/sunucu/llama/baslat.sh ~/fbe-rag/llama/baslat.sh   # gemma4-q40 seçeneği
EB=~/fbe-rag/llama.cpp/build/bin; M=~/fbe-rag/ollama/modeller; OUT=~/fbe-rag/hiz; mkdir -p "$OUT"
Q=~/fbe-rag/modeller/gemma4-e4b-q4_0; mkdir -p "$Q"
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
python - "$Q" <<'PY' || { echo "HATA: indirme başarısız"; exit 1; }
import sys
from huggingface_hub import snapshot_download
yol = snapshot_download("ggml-org/gemma-4-E4B-it-GGUF", allow_patterns=["*Q4_0*", "*q4_0*"], local_dir=sys.argv[1])
print("indirildi:", yol)
PY
ls -laS "$Q"/*.gguf | awk '{printf "    %8.1f MB  %s\n", $5/1048576, $NF}'
MQ="$(ls -S "$Q"/*.gguf | head -1)"; DQ="$(ls -S "$Q"/*.gguf | tail -1)"
echo "model: $(basename "$MQ") | MTP başı: $(basename "$DQ")"
[ "$MQ" = "$DQ" ] && echo "UYARI: tek dosya indi; MTP başı ayrı dosya değil"

echo "===== Q2: tensör tipleri ($(date +%H:%M)) ====="
PYTHONPATH=~/fbe-rag/llama.cpp/gguf-py timeout 300 python ~/fbe-rag/llama.cpp/gguf-py/gguf/scripts/gguf_dump.py "$MQ" > "$OUT/q2_gguf.txt" 2>&1
grep -E "^ *[0-9]+: +[0-9]+ \|" "$OUT/q2_gguf.txt" | awk -F'|' '{gsub(/ /,"",$3); print $3}' | sort | uniq -c | sort -rn | sed 's/^/    /'
grep -E "token_embd|output.weight" "$OUT/q2_gguf.txt" | head -3 | sed 's/^/    /'

echo "===== Q3: llama-bench Q4_K_M / Q4_0 / Q4_K_M / Q4_0 ($(date +%H:%M)) ====="
gpu_bos
"$EB/llama-bench" -m "$MK" -ngl 99 -fa 1 -p 2048 -n 256 -r 3 -ub 2048 >/dev/null 2>&1   # ısınma
for F in "$MK" "$MQ" "$MK" "$MQ"; do echo "--- $(basename "$F")"; bench "$F"; done | tee "$OUT/q3_bench.txt"

echo "===== Q4: uçtan uca 30 soru ($(date +%H:%M)) ====="
kos q40          SOHBET_MODEL=gemma4-q40
kos q40_ggmlmtp  SOHBET_MODEL=gemma4-q40 SOHBET_DRAFT=ggml
kos q40_p75      SOHBET_MODEL=gemma4-q40 SOHBET_EK="--spec-draft-p-min 0.75"
kos q40_n4p5     SOHBET_MODEL=gemma4-q40 SOHBET_EK="--spec-draft-n-max 4 --spec-draft-p-min 0.5"
kos q40_n5p75    SOHBET_MODEL=gemma4-q40 SOHBET_EK="--spec-draft-n-max 5 --spec-draft-p-min 0.75"

echo "===== Q5: kalite — geliştirme kümesi tamamı, üretim ayarları, Q4_0 ($(date +%H:%M)) ====="
~/fbe-rag/llama/durdur.sh sohbet >/dev/null
SOHBET_MODEL=gemma4-q40 ~/fbe-rag/llama/baslat.sh | grep -i sohbet
if hazir_bekle; then
  python src/07_cevap.py --duzen rag5 --etiket d37_q40 > "$OUT/q5_cevap.log" 2>&1 || echo "HATA: Q5 yarıda kaldı (aynı komutla devam edilebilir)"
  tail -3 "$OUT/q5_cevap.log" | cut -c1-200
else echo "HATA: Q5 sunucu hazır olmadı"; fi

~/fbe-rag/llama/durdur.sh
echo "===== ÖZET ====="
for et in taban q40 q40_ggmlmtp q40_p75 q40_n4p5 q40_n5p75; do
  grep -h "HIZ ÖZETİ" "$OUT/$et.log" 2>/dev/null | sed 's/^.*HIZ ÖZETİ/HIZ ÖZETİ/'
done
echo "======================================================================"
echo "HIZ Q40 BİTTİ ($(date '+%d.%m %H:%M')) — cevaplar: veri/degerlendirme/cevaplar/*d37_q40*.jsonl ; ayrıntı: ~/fbe-rag/hiz/"
echo "======================================================================"
