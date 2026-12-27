#!/bin/bash
# D40 — HIZ PAKETİ D + SON NOKTA + KİLİTLİ KÜME (İNDİRME YOK, ~90-100 dk)
#   Fikir Y13: Gemma 4'ün katman başı gömme tablosu (per_layer_token_embd, 2,2 GB) ve token_embd (0,5 GB) llama.cpp'de
#   "girdi katmanı" sayıldığı için CPU'da duruyor → her kelimede grafik 2 parçaya bölünüyor (splits = 2). -ot ile GPU'ya
#   taşınabilir (VRAM'de yer var). Aynı hesap, cevaplar aynı kalmalı.
#   D1) llama-bench QAT: varsayılan / -ot / varsayılan / -ot (okuma, yazma, derinlikte yazma)
#   D2) nvprof (QAT, yazma): GPU'nun meşgul olduğu süre ile gerçek süre arasındaki boşluk, -ot'lu ve -ot'suz
#   D3) uçtan uca N soru (varsayılan 157 = hepsi): qat_d (üretim) ve qat_ot (-ot token_embd=CUDA0) + VRAM ölçümü
#       (her soru için okuma/yazma ayrı süreleri ve token sayıları, sunucunun kendi zamanlamasıyla)
#   D4) SON NOKTA: geliştirme kümesinin tamamı gerçek akışla (07_cevap, akışlı ilk kelime süresi) → tam kör puanlama
#   D5) KİLİTLİ KÜME (--final, tek sefer): arama başarısı (sözlük 'rr' / 'yok') + cevaplar → fine-tuning öncesi taban
# Üretime dokunulmaz.
# Kullanım (Titan'da, nvidia-smi ile GPU boşken):
#   N=157 setsid nohup bash ~/fbe-rag/proje/sunucu/hiz_d.sh > ~/fbe-rag/hiz_d.log 2>&1 < /dev/null &
# Bitince logun son satırı: "HIZ D BİTTİ (...)"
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
N=${N:-157}
MQ="$(ls -S "$Q"/*.gguf | grep -v '/mtp-' | head -1)"
[ -f "$MQ" ] || { echo "HATA: QAT dosyası yok"; exit 1; }
CU=$(dirname "$(dirname "$(grep "^CMAKE_CUDA_COMPILER:" ~/fbe-rag/llama.cpp/build/CMakeCache.txt | cut -d= -f2)")")
OT="token_embd=CUDA0"   # regex: hem per_layer_token_embd hem token_embd
echo "QAT: $(basename "$MQ") | N=$N"

echo "===== D1: llama-bench varsayılan / -ot / varsayılan / -ot ($(date +%H:%M)) ====="
gpu_bos
"$EB/llama-bench" -m "$MQ" -ngl 99 -fa 1 -p 2048 -n 256 -r 3 -ub 2048 >/dev/null 2>&1   # ısınma
benchd() {
  "$EB/llama-bench" -m "$MQ" -ngl 99 -fa 1 -b 2048 -ub 2048 -p 2048 -n 128 -r 3 "$@" -o md 2>&1 | grep -E "^\| gemma"
  "$EB/llama-bench" -m "$MQ" -ngl 99 -fa 1 -b 2048 -ub 2048 -p 0 -n 128 -d 2700 -r 3 "$@" -o md 2>&1 | grep -E "^\| gemma"
}
for i in 1 2; do
  echo "--- varsayılan"; benchd
  echo "--- -ot $OT"; benchd -ot "$OT"
done | tee "$OUT/d1_bench.txt"
"$EB/llama-bench" -m "$MQ" -ngl 99 -fa 1 -p 0 -n 8 -r 1 -ot "$OT" -v 2>&1 | grep -E "model buffer size|splits" | sed 's/^/    [-ot] /'
"$EB/llama-bench" -m "$MQ" -ngl 99 -fa 1 -p 0 -n 8 -r 1 -v 2>&1 | grep -E "model buffer size|splits" | sed 's/^/    [varsayılan] /'

echo "===== D2: nvprof, QAT yazma ($(date +%H:%M)) ====="
NVPROF="$CU/bin/nvprof"
if [ -x "$NVPROF" ]; then
  gpu_bos
  export LD_LIBRARY_PATH="$CU/extras/CUPTI/lib64:$CU/lib64:${LD_LIBRARY_PATH:-}"
  timeout 600 "$NVPROF" --print-gpu-summary "$EB/llama-bench" -m "$MQ" -ngl 99 -fa 1 -p 0 -n 64 -r 1 > "$OUT/d2_nvprof_qat.txt" 2>&1
  timeout 600 "$NVPROF" --print-gpu-summary "$EB/llama-bench" -m "$MQ" -ngl 99 -fa 1 -p 0 -n 64 -r 1 -ot "$OT" > "$OUT/d2_nvprof_qat_ot.txt" 2>&1
  for f in qat qat_ot; do echo "--- $f"; grep -A10 "GPU activities" "$OUT/d2_nvprof_$f.txt" | cut -c1-170; done
else echo "nvprof yok"; fi

echo "===== D3: uçtan uca $N soru ($(date +%H:%M)) ====="
kos qat_d   SOHBET_MODEL=gemma4-qat
kos qat_ot  SOHBET_MODEL=gemma4-qat SOHBET_EK="-ot $OT"
nvidia-smi --query-gpu=memory.used,memory.total --format=csv,noheader | sed 's/^/    VRAM (qat_ot + embedding + reranker açıkken): /'

echo "===== D4: SON NOKTA — geliştirme kümesinin tamamı, gerçek akış (07_cevap), QAT + -ot ($(date +%H:%M)) ====="
# -ot cevabı değiştirmez (aynı hesap, yalnızca tablonun durduğu yer); D38'in QAT cevaplarıyla birebir karşılaştırılacak.
# Bu dosya fine-tuning öncesi son hâlin kalite (tam kör puanlama) ve gerçek ilk-kelime süresi ölçümüdür.
~/fbe-rag/llama/durdur.sh sohbet >/dev/null
SOHBET_MODEL=gemma4-qat SOHBET_EK="-ot $OT" ~/fbe-rag/llama/baslat.sh | grep -i sohbet
if hazir_bekle; then
  python src/07_cevap.py --duzen rag5 --etiket d40_son > "$OUT/d4_cevap.log" 2>&1 || echo "HATA: D4 yarıda kaldı (aynı komutla devam edilebilir)"
  tail -2 "$OUT/d4_cevap.log" | cut -c1-200
else echo "HATA: D4 sunucu hazır olmadı"; fi

echo "===== D5: KİLİTLİ KÜME — fine-tuning öncesi taban (tek sefer; sonuca göre AYAR YAPILMAZ) ($(date +%H:%M)) ====="
# Aynı sunucu, aynı ayarlar (QAT + -ot). Önce arama başarısı (sözlük genişletmesi 'rr' ile 'yok' karşılaştırması da
# burada doğrulanır: D35'teki sözlük girdileri geliştirme kümesine bakılarak eklenmişti), sonra cevaplar.
if hazir_bekle; then
  python src/05_indeks.py --degerlendir --kume kilitli --final --reranker 10 --genisletme yok,rr > "$OUT/d5_arama.log" 2>&1 \
    || echo "HATA: D5 arama ölçümü"
  grep -E "Hit@" "$OUT/d5_arama.log" | sed 's/^.*\[/    [/' | cut -c1-200
  python src/07_cevap.py --duzen rag5 --kume kilitli --final --etiket d40_kilitli > "$OUT/d5_cevap.log" 2>&1 \
    || echo "HATA: D5 yarıda kaldı (aynı komutla devam edilebilir)"
  tail -2 "$OUT/d5_cevap.log" | cut -c1-200
else echo "HATA: D5 sunucu hazır değil"; fi

~/fbe-rag/llama/durdur.sh
echo "===== ÖZET ====="
for et in qat_d qat_ot; do grep -h "HIZ ÖZETİ" "$OUT/$et.log" 2>/dev/null | sed 's/^.*HIZ ÖZETİ/HIZ ÖZETİ/'; done
echo "======================================================================"
echo "HIZ D BİTTİ ($(date '+%d.%m %H:%M')) — cevaplar: veri/degerlendirme/cevaplar/*d40_son*.jsonl ve *d40_kilitli*.jsonl ; ayrıntı: ~/fbe-rag/hiz/"
echo "======================================================================"
