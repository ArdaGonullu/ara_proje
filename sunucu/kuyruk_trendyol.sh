#!/bin/bash
# Çalışan Aşama A bitince sıraya alınmış işleri çalıştırır (GPU aynı anda iki modeli kaldıramaz):
#   1) Qwen'in ilk 2 cevabını (S001, S002) siler — iki deneme birbirine karıştığı sırada yazılmışlardı —
#      ve Qwen'i yeniden çalıştırır (yalnızca eksik 2 soruyu cevaplar),
#   2) Trendyol-LLM-8B-T1'i 157 soruyla cevaplatır.
# Kullanım (Titan'da, proje klasöründe):
#   nohup bash sunucu/kuyruk_trendyol.sh > loglar/kuyruk.out 2>&1 &
cd ~/fbe-rag/proje
while pgrep -f "sunucu/asama_a.sh" >/dev/null; do sleep 60; done
echo "Önceki ölçüm bitti — $(date '+%d.%m %H:%M')"
Q=veri/degerlendirme/cevaplar/gelistirme_qwen3.5-9b_rag5.jsonl
if [ -f "$Q" ]; then
  .venv/bin/python - "$Q" <<'PY'
import json, sys
yol = sys.argv[1]
satirlar = [s for s in open(yol, encoding="utf-8") if s.strip()]
kalan = [s for s in satirlar if json.loads(s)["id"] not in ("S001", "S002")]
open(yol, "w", encoding="utf-8").writelines(kalan)
print(f"Qwen: {len(satirlar) - len(kalan)} satır silindi, {len(kalan)} kaldı")
PY
fi
bash sunucu/asama_a.sh trendyol-t1 qwen3.5-9b
