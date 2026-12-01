#!/bin/bash
# D41 — KİLİTLİ KÜME + SON NOKTA HIZ AYRINTISI (İNDİRME YOK, ~45-55 dk)
#   Üretim düzeni (D39 kararı): Google QAT Q4_0 + Unsloth QAT MTP başı + mevcut llama.cpp, FA auto. -ot YOK (D40: kazanç
#   ~%1, üstelik cevapları değiştiriyor → alınmadı).
#   K1) KİLİTLİ KÜME arama başarısı (--final; sözlük genişletmesi 'yok' / 'rr')
#   K2) KİLİTLİ KÜME cevapları (--final, tek sefer; sonucuna göre AYAR YAPILMAZ) → fine-tuning öncesi taban
#   K3) geliştirme kümesinin 157 sorusu 10_hiz.py ile: her soruda okuma/yazma süresi ve token sayısı (sunucu zamanlaması)
# Kullanım (Titan'da, nvidia-smi ile GPU boşken):
#   setsid nohup bash ~/fbe-rag/proje/sunucu/kilitli.sh > ~/fbe-rag/kilitli.log 2>&1 < /dev/null &
# Bitince logun son satırı: "KİLİTLİ BİTTİ (...)"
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
N=157
~/fbe-rag/llama/durdur.sh >/dev/null
SOHBET_MODEL=gemma4-qat ~/fbe-rag/llama/baslat.sh
hazir_bekle || { echo "HATA: sunucular hazır olmadı"; tail -5 ~/fbe-rag/llama/sohbet.log; exit 1; }
cat ~/fbe-rag/llama/sohbet.model

echo "===== K1: kilitli küme arama başarısı ($(date +%H:%M)) ====="
python src/05_indeks.py --degerlendir --kume kilitli --final --reranker 10 --genisletme yok,rr > "$OUT/k1_arama.log" 2>&1 || echo "HATA: K1"
grep -E "Hit@" "$OUT/k1_arama.log" | sed 's/^.*\[/    [/' | cut -c1-200

echo "===== K2: kilitli küme cevapları ($(date +%H:%M)) ====="
python src/07_cevap.py --duzen rag5 --kume kilitli --final --etiket d41_kilitli > "$OUT/k2_cevap.log" 2>&1 \
  || echo "HATA: K2 yarıda kaldı (aynı komutla devam edilebilir)"
tail -2 "$OUT/k2_cevap.log" | cut -c1-200

echo "===== K3: geliştirme kümesi 157 soru, okuma/yazma ayrıntısı ($(date +%H:%M)) ====="
python src/10_hiz.py --etiket son_157 --n 157 > "$OUT/son_157.log" 2>&1 || echo "HATA: K3 (ayrıntı: $OUT/son_157.log)"
grep -E "HIZ ÖZETİ|token dökümü" "$OUT/son_157.log" | sed 's/^.*\(HIZ ÖZETİ\|Girdi token\)/\1/'

~/fbe-rag/llama/durdur.sh
echo "======================================================================"
echo "KİLİTLİ BİTTİ ($(date '+%d.%m %H:%M')) — cevaplar: veri/degerlendirme/cevaplar/*d41_kilitli*.jsonl ; hiz_son_157.jsonl"
echo "======================================================================"
