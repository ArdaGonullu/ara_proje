#!/bin/bash
# D36 — HIZ PAKETİ A (İNDİRME YOK, ~85 dk). Mevcut llama.cpp derlemesiyle:
#   A0) bilgi: model dosyasındaki tensör tipleri, derlemenin tarihi, Gemma 4 prefill budaması (prune_shared) var mı, flash attention şu an açık mı,
#       nvprof / test-backend-ops var mı
#   A0b) reranker aday 6 / 8: Hit@k (önbellekteki puanlarla, GPU yükü az)
#   A1) llama-bench: okuma (pp2048) ve yazma (tg128, ayrıca ~2700 token derinlikte) × flash attention kapalı/açık; GGML_CUDA_GRAPH_OPT / DISABLE_FUSION ortam değişkenleri
#   A2) test-backend-ops: 4-bit/8-bit formatların matris çarpım hızı (Q4_0 indirmeye değer mi? — indirmeden önce)
#   A3) uçtan uca (10_hiz.py, 30 soru, üretim akışı): R0 = üretim düzeni (taban)
#                                                       R1 = sohbet -fa off  +  reranker toplu (-np 16 -ub 4096)
#                                                       R2 = -bs (örnekleme GPU'da)
#   A4) asistan kafası (MTP) taraması: n_max 1 / 2 / 4, p_min 0,5 / 0,75 (n_max 3), n_max 4 + p_min 0,5 — taban n_max 3
#   A5) nvprof (varsa): yazma ve okumada GPU zamanının hangi çekirdeklere gittiği
# Kod/config DEĞİŞMEZ; yalnızca sunucu bayrakları. Sonunda bütün sunucular durdurulur.
# Kullanım (Titan'da, önce nvidia-smi ile GPU'nun boş olduğuna bak):
#   nohup bash ~/fbe-rag/proje/sunucu/hiz_a.sh > ~/fbe-rag/hiz_a.log 2>&1 &
# Bitince logun son satırı: "HIZ A BİTTİ (...)"   Özet satırları: grep "HIZ ÖZETİ" ~/fbe-rag/hiz_a.log
set -u
cd ~/fbe-rag/proje && source .venv/bin/activate
cp ~/fbe-rag/proje/sunucu/llama/baslat.sh ~/fbe-rag/llama/baslat.sh   # SOHBET_EK/RERANKER_EK desteği (varsayılan aynı)
L=~/fbe-rag/llama.cpp; B=$L/build/bin; M=~/fbe-rag/ollama/modeller; OUT=~/fbe-rag/hiz; mkdir -p "$OUT"
blob() { python3 -c "import json; m=json.load(open('$M/manifests/registry.ollama.ai/library/$1')); print('$M/blobs/'+[l['digest'] for l in m['layers'] if l['mediaType'].endswith('.$2')][0].replace(':','-'))"; }
MP="$(blob gemma4/e4b model)"
hazir_bekle() {
  for i in $(seq 1 90); do
    if curl -sf http://127.0.0.1:8080/health >/dev/null && curl -sf http://127.0.0.1:8081/health >/dev/null \
       && curl -sf http://127.0.0.1:8082/health >/dev/null; then return 0; fi
    sleep 5
  done
  return 1
}
# kos <etiket> [ortam değişkenleri...]: sohbet+reranker'ı verilen ayarla yeniden başlatır, 10_hiz.py çalıştırır
kos() {
  local et=$1; shift
  ~/fbe-rag/llama/durdur.sh sohbet reranker >/dev/null
  env SOHBET_MODEL=gemma4 "$@" ~/fbe-rag/llama/baslat.sh
  if hazir_bekle; then
    grep -i "flash_attn\|draft\|n_max" ~/fbe-rag/llama/sohbet.log | tail -4 | sed "s/^/    [$et sunucu] /"
    python src/10_hiz.py --etiket "$et" > "$OUT/$et.log" 2>&1 || echo "HATA: $et yarıda kaldı (ayrıntı: $OUT/$et.log)"
    grep -E "HIZ ÖZETİ|token dökümü" "$OUT/$et.log" | sed 's/^.*\(HIZ ÖZETİ\|Girdi token\)/\1/' 
  else
    echo "HATA: $et için sunucular hazır olmadı (bayrak tanınmamış olabilir) — sohbet.log son satırlar:"
    tail -5 ~/fbe-rag/llama/sohbet.log
  fi
}
echo "Başlangıç $(date '+%d.%m %H:%M')"

echo "===== A0: bilgi ====="
git -C "$L" log -1 --format='llama.cpp derlemesi: %h  %ci  %s' 2>/dev/null || echo "llama.cpp git bilgisi yok"
if [ -f "$L/src/models/gemma4.cpp" ]; then
  echo "prune_shared (Gemma 4 prefill budaması) satır sayısı: $(grep -c prune_shared "$L/src/models/gemma4.cpp")   (0 = YOK)"
else echo "src/models/gemma4.cpp bulunamadı"; fi
echo "Üretim sunucusunda flash attention (son başlatma):"; grep -i "flash_attn" ~/fbe-rag/llama/sohbet.log | tail -2
[ -x "$B/test-backend-ops" ] && echo "test-backend-ops: VAR" || echo "test-backend-ops: yok"
NVPROF=$(command -v nvprof || ls /usr/local/cuda*/bin/nvprof 2>/dev/null | head -1)
echo "nvprof: ${NVPROF:-yok}"
grep -E "CMAKE_CUDA_COMPILER:|CMAKE_CUDA_ARCHITECTURES:|CMAKE_BUILD_TYPE:" "$L/build/CMakeCache.txt" 2>/dev/null
echo "Model dosyasındaki tensör tipleri (Q4_K_M karışımı; adet ve tip):"
PYTHONPATH="$L/gguf-py" timeout 300 python "$L/gguf-py/gguf/scripts/gguf_dump.py" "$MP" > "$OUT/a0_gguf.txt" 2>&1
grep -E "^ *[0-9]+: " "$OUT/a0_gguf.txt" | awk -F'|' '{gsub(/ /,"",$3); print $3}' | sort | uniq -c | sort -rn | sed 's/^/    /'
grep -E "token_embd|per_layer_token_embd|output.weight" "$OUT/a0_gguf.txt" | head -4 | sed 's/^/    /'

echo "===== A0b: reranker aday sayısı 6 / 8 (puanlar önbellekten, Hit@k) ($(date +%H:%M)) ====="
~/fbe-rag/llama/durdur.sh >/dev/null; SOHBET_MODEL=gemma4 ~/fbe-rag/llama/baslat.sh >/dev/null
if hazir_bekle; then
  for n in 6 8; do
    python src/05_indeks.py --degerlendir --reranker $n > "$OUT/a0_rr$n.log" 2>&1 || echo "HATA: reranker $n"
    echo "--- reranker aday $n:"; grep -i -E "hit@|mrr" "$OUT/a0_rr$n.log" | tail -4
  done
else echo "HATA: sunucular hazır olmadı, A0b atlandı"; fi

echo "===== A1: llama-bench, flash attention kapalı/açık ($(date +%H:%M)) ====="
~/fbe-rag/llama/durdur.sh
nvidia-smi --query-compute-apps=pid,process_name,used_memory --format=csv,noheader | sed 's/^/    GPU süreci: /'
nvidia-smi dmon -s pc -d 5 > "$OUT/a1_dmon.txt" 2>&1 &   # saat/güç/sıcaklık kaydı (yalnızca okuma)
DMON=$!
# ısınma (~60 sn, D6 gibi): ölçüme katılmaz
"$B/llama-bench" -m "$MP" -ngl 99 -p 2048 -n 256 -r 3 -ub 2048 >/dev/null 2>&1
"$B/llama-bench" -m "$MP" -ngl 99 -fa 0,1 -b 2048 -ub 2048 -p 2048 -n 128 -r 3 -o md 2>&1 | grep -E "^\||build" | tee "$OUT/a1_bench.txt"
"$B/llama-bench" -m "$MP" -ngl 99 -fa 0,1 -b 2048 -ub 2048 -p 0 -n 128 -d 2700 -r 3 -o md 2>&1 | grep -E "^\||build" | tee -a "$OUT/a1_bench.txt"
for EV in GGML_CUDA_GRAPH_OPT=1 GGML_CUDA_DISABLE_FUSION=1; do   # ucuz ortam değişkeni A/B'leri (fa 0)
  echo "--- $EV"
  env $EV "$B/llama-bench" -m "$MP" -ngl 99 -fa 0 -b 2048 -ub 2048 -p 2048 -n 128 -r 3 -o md 2>&1 | grep -E "^\|" | tee -a "$OUT/a1_bench.txt"
done

kill $DMON 2>/dev/null
echo "A1 sırasında GPU saati (MHz) ve sıcaklık (°C): $(awk '$1 ~ /^[0-9]+$/ {n++; s+=$NF; t+=$3} END {if(n) printf "ort. saat %d MHz, ort. sıcaklık %d °C (%d örnek)", s/n, t/n, n}' "$OUT/a1_dmon.txt")"
echo "===== A2: format çekirdek hızı (test-backend-ops) ($(date +%H:%M)) ====="
if [ -x "$B/test-backend-ops" ]; then
  timeout 900 "$B/test-backend-ops" perf -b CUDA0 -o MUL_MAT -p 'type_a=(f16|q4_0|q4_K|q5_K|q6_K|q8_0),type_b=f32' \
    > "$OUT/a2_mulmat.txt" 2>&1
  grep -E "MUL_MAT.*(n=1,|n=4,|n=512,)" "$OUT/a2_mulmat.txt" | head -40
  echo "(tam çıktı: $OUT/a2_mulmat.txt)"
else echo "atlandı: test-backend-ops derlenmemiş"; fi

echo "===== A3: uçtan uca, 30 soru ($(date +%H:%M)) ====="
kos taban
kos faoff_rrtoplu SOHBET_EK="-fa off" RERANKER_EK="-np 16 -c 32768 -b 4096 -ub 4096"
kos bs SOHBET_EK="-bs"   # örneklemeyi GPU'da yap (deneysel); sıcaklık 0'da cevaplar aynı kalmalı

echo "===== A4: asistan kafası taraması ($(date +%H:%M)) ====="
kos mtp_n1    SOHBET_EK="--spec-draft-n-max 1"
kos mtp_n2    SOHBET_EK="--spec-draft-n-max 2"
kos mtp_n4    SOHBET_EK="--spec-draft-n-max 4"
kos mtp_n3p5  SOHBET_EK="--spec-draft-p-min 0.5"
kos mtp_n3p75 SOHBET_EK="--spec-draft-p-min 0.75"
kos mtp_n4p5  SOHBET_EK="--spec-draft-n-max 4 --spec-draft-p-min 0.5"

echo "===== A5: nvprof ($(date +%H:%M)) ====="
~/fbe-rag/llama/durdur.sh
if [ -n "${NVPROF:-}" ]; then
  timeout 600 "$NVPROF" --print-gpu-summary "$B/llama-bench" -m "$MP" -ngl 99 -fa 0 -p 0 -n 64 -r 1 > "$OUT/a5_nvprof_yazma.txt" 2>&1
  timeout 600 "$NVPROF" --print-gpu-summary "$B/llama-bench" -m "$MP" -ngl 99 -fa 0 -ub 2048 -p 2048 -n 0 -r 1 > "$OUT/a5_nvprof_okuma.txt" 2>&1
  for f in yazma okuma; do echo "--- $f: en çok zaman alan 8 çekirdek"; grep -A9 "GPU activities" "$OUT/a5_nvprof_$f.txt" | cut -c1-160; done
  grep -h -i "error\|not supported" "$OUT"/a5_nvprof_*.txt | head -3
else echo "atlandı: nvprof yok"; fi

~/fbe-rag/llama/durdur.sh
echo "===== ÖZET ====="
for et in taban faoff_rrtoplu bs mtp_n1 mtp_n2 mtp_n4 mtp_n3p5 mtp_n3p75 mtp_n4p5; do
  grep -h "HIZ ÖZETİ" "$OUT/$et.log" 2>/dev/null | sed 's/^.*HIZ ÖZETİ/HIZ ÖZETİ/'
done
echo "======================================================================"
echo "HIZ A BİTTİ ($(date '+%d.%m %H:%M')) — ayrıntı: ~/fbe-rag/hiz/ ve veri/degerlendirme/hiz_*.jsonl"
echo "======================================================================"
