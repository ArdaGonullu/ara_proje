#!/bin/bash
# F1 — Pilot modelin (Yol A, LoRA gömülü) KALİTE ölçümü için geliştirme kümesinin tamamını cevaplatır (İNDİRME YOK, ~20 dk).
# Üretimdeki gerçek akış (07_cevap, rag5: eşik + ret temizliği dahil) → sonuçlar son noktanın (D40, d40_son) cevaplarıyla
# kör puanlamada karşılaştırılacak. Üretim dosyalarına DOKUNMAZ (model SOHBET_EK="-m ..." ile yüklenir, /props ile doğrulanır).
# Kilitli kümeye DOKUNMAZ.
# Kullanım (Titan'da, nvidia-smi ile GPU boşken):
#   setsid nohup bash ~/fbe-rag/proje/sunucu/ft_a_kalite.sh > ~/fbe-rag/ft_a_kalite.log 2>&1 < /dev/null &
# Bitince logun son satırı: "FT YOL A KALİTE BİTTİ (...)"
set -u
cd ~/fbe-rag/proje && source .venv/bin/activate
MODEL=${MODEL:-$HOME/fbe-rag/modeller/ft/gemma-4-E4B-qat-fbe-pilot-q4_0.gguf}
echo "Başlangıç $(date '+%d.%m %H:%M')"
[ -f "$MODEL" ] || { echo "HATA: model dosyası yok: $MODEL"; echo "FT YOL A KALİTE BİTTİ (hata)"; exit 1; }
~/fbe-rag/llama/durdur.sh >/dev/null; sleep 3
SOHBET_MODEL=gemma4-qat SOHBET_EK="-m $MODEL" ~/fbe-rag/llama/baslat.sh | grep -i sohbet
for i in $(seq 1 90); do
  curl -sf http://127.0.0.1:8080/health >/dev/null && curl -sf http://127.0.0.1:8081/health >/dev/null \
    && curl -sf http://127.0.0.1:8082/health >/dev/null && break; sleep 5; done
YUKLU=$(curl -s http://127.0.0.1:8080/props | python3 -c 'import json,sys; print(json.load(sys.stdin).get("model_path"))')
echo "yüklenen model: $YUKLU"
if [ "$YUKLU" != "$MODEL" ]; then
  echo "HATA: sunucu beklenen dosyayı açmadı"; ~/fbe-rag/llama/durdur.sh >/dev/null; echo "FT YOL A KALİTE BİTTİ (hata)"; exit 1
fi
python src/07_cevap.py --duzen rag5 --etiket fta_pilot > ~/fbe-rag/ft_a_kalite_cevap.log 2>&1 \
  || echo "HATA: 07_cevap yarıda kaldı (aynı komutla devam edilebilir; ayrıntı: ~/fbe-rag/ft_a_kalite_cevap.log)"
tail -3 ~/fbe-rag/ft_a_kalite_cevap.log | cut -c1-250
~/fbe-rag/llama/durdur.sh >/dev/null
F=$(ls -t veri/degerlendirme/cevaplar/gelistirme_*_rag5_fta-pilot.jsonl 2>/dev/null | head -1)
[ -n "$F" ] && echo "cevap dosyası: $F ($(wc -l < "$F") satır)" || echo "HATA: cevap dosyası bulunamadı"
echo "======================================================================"
echo "FT YOL A KALİTE BİTTİ ($(date '+%d.%m %H:%M'))"
echo "======================================================================"
