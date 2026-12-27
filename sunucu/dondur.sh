#!/bin/bash
# D41 DONDURMA — fine-tuning öncesi üretim sisteminin "geri dönüş noktası" (İNDİRME YOK)
#   bash dondur.sh kaydet   → parmak izleri (sha256) + küçük dosyaların yedeği + 30 soruluk referans cevaplar
#   bash dondur.sh kontrol  → aynı parmak izleri hâlâ tutuyor mu + aynı 30 soruya birebir aynı cevap geliyor mu
# Neyi kapsar (bugünkü sistemi oluşturan her şey):
#   cevap modeli (QAT Q4_0) + QAT MTP başı, bge-m3 ve bge-reranker model dosyaları, llama.cpp ikilisi (6cb3e67),
#   sunucu betikleri (~/fbe-rag/llama/*.sh), proje kodu/config/sunucu betikleri, indeks ve işlenmiş parçalar.
# Büyük model dosyaları kopyalanmaz (zaten yerinde), yalnızca parmak izi alınır ve yazmaya karşı kilitlenir (chmod a-w).
# Küçük dosyalar (kod, config, betikler, indeks, parçalar) ~/fbe-rag/donmus/d41/yedek.tar.gz içine kopyalanır.
# Kullanım (Titan'da, nvidia-smi ile GPU boşken):
#   setsid nohup bash ~/fbe-rag/proje/sunucu/dondur.sh kaydet > ~/fbe-rag/dondur.log 2>&1 < /dev/null &
# Bitince logun son satırı: "DONDURMA KAYDET BİTTİ (...)"  /  kontrol modunda "DONDURMA KONTROL BİTTİ (...)"
set -u
MOD=${1:-kaydet}
cd ~/fbe-rag/proje && source .venv/bin/activate
F=~/fbe-rag; D=$F/donmus/d41; mkdir -p "$D"
M=$F/ollama/modeller
blob() { python3 -c "import json; m=json.load(open('$M/manifests/registry.ollama.ai/library/$1')); print('$M/blobs/'+[l['digest'] for l in m['layers'] if l['mediaType'].endswith('.$2')][0].replace(':','-'))"; }
BUYUK=( "$F"/modeller/gemma4-e4b-qat/*.gguf "$F/modeller/bge-reranker-v2-m3-Q8_0.gguf" "$(blob bge-m3/latest model)"
        "$F/llama.cpp/build/bin/llama-server" )
liste() {   # parmak izi alınacak her dosya, sabit sırada
  printf '%s\n' "${BUYUK[@]}"
  ls "$F"/llama/*.sh
  find "$F/proje/src" "$F/proje/sunucu" -type f \( -name '*.py' -o -name '*.sh' -o -name '*.txt' \) | sort
  ls "$F/proje/config.yaml" "$F/proje/config.yerel.yaml" 2>/dev/null
  find "$F/proje/veri/indeks" "$F/proje/veri/islenmis" -type f | sort
}
echo "Başlangıç $(date '+%d.%m %H:%M') | mod: $MOD"

if [ "$MOD" = "kaydet" ]; then
  echo "===== 1) parmak izleri ====="
  git -C "$F/llama.cpp" log -1 --format='llama.cpp: %h %ci' | tee "$D/surum.txt"
  liste | xargs -d '\n' sha256sum > "$D/parmak_izleri.sha256"
  echo "$(wc -l < "$D/parmak_izleri.sha256") dosyanın parmak izi alındı → $D/parmak_izleri.sha256"
  echo "===== 2) küçük dosyaların yedeği ====="
  tar czf "$D/yedek.tar.gz" -C "$F" llama/baslat.sh llama/durdur.sh \
      proje/src proje/sunucu proje/config.yaml $(cd "$F" && ls proje/config.yerel.yaml 2>/dev/null) \
      proje/veri/indeks proje/veri/islenmis 2>&1 | grep -v "Removing leading" || true
  ls -la "$D/yedek.tar.gz" | awk '{printf "yedek: %.1f MB\n", $5/1048576}'
  echo "===== 3) büyük dosyaları yazmaya karşı kilitle ====="
  chmod a-w "${BUYUK[@]}" && echo "kilitlendi: ${#BUYUK[@]} dosya (geri açmak: chmod u+w <dosya>)"
fi

if [ "$MOD" = "kontrol" ]; then
  echo "===== 1) parmak izleri karşılaştırması ====="
  if sha256sum --quiet -c "$D/parmak_izleri.sha256" > "$D/kontrol_farklar.txt" 2>&1; then
    echo "TÜM DOSYALAR AYNI ($(wc -l < "$D/parmak_izleri.sha256") dosya)"
  else
    echo "FARKLI ya da EKSİK dosyalar:"; cat "$D/kontrol_farklar.txt"
  fi
fi

echo "===== cevap tekrar üretilebilirliği (30 soru, üretim düzeni) ====="
~/fbe-rag/llama/durdur.sh >/dev/null; sleep 3
SOHBET_MODEL=gemma4-qat ~/fbe-rag/llama/baslat.sh
for i in $(seq 1 90); do
  curl -sf http://127.0.0.1:8080/health >/dev/null && curl -sf http://127.0.0.1:8081/health >/dev/null \
    && curl -sf http://127.0.0.1:8082/health >/dev/null && break; sleep 5; done
python src/10_hiz.py --etiket "dondur_$MOD" --n 30 > "$D/cevaplar_$MOD.log" 2>&1 || echo "HATA: 10_hiz (ayrıntı: $D/cevaplar_$MOD.log)"
grep -h "HIZ ÖZETİ" "$D/cevaplar_$MOD.log" | sed 's/^.*HIZ ÖZETİ/HIZ ÖZETİ/'
cp veri/degerlendirme/hiz_dondur_$MOD.jsonl "$D/" 2>/dev/null
python3 - "$D" "$MOD" <<'PY'
import json, sys, os
d, mod = sys.argv[1], sys.argv[2]
L = lambda f: {r["id"]: r.get("cevap") for r in map(json.loads, open(f)) if not r.get("kapsam_disi")}
yeni = L(f"{d}/hiz_dondur_{mod}.jsonl")
ref = f"{d}/hiz_dondur_kaydet.jsonl" if mod == "kontrol" else os.path.expanduser("~/fbe-rag/proje/veri/degerlendirme/hiz_qat_eski.jsonl")
if os.path.exists(ref):
    eski = L(ref); ort = [i for i in yeni if i in eski]
    ayni = sum(yeni[i] == eski[i] for i in ort)
    print(f"referansla ({os.path.basename(ref)}) birebir aynı cevap: {ayni}/{len(ort)}")
else:
    print("referans dosyası yok:", ref)
PY
~/fbe-rag/llama/durdur.sh >/dev/null
echo "======================================================================"
[ "$MOD" = "kaydet" ] && echo "DONDURMA KAYDET BİTTİ ($(date '+%d.%m %H:%M')) — $D" || echo "DONDURMA KONTROL BİTTİ ($(date '+%d.%m %H:%M')) — $D"
echo "======================================================================"
