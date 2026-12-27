#!/bin/bash
# Kapsam dışı eşiği ölçümü (D29): embedding + reranker skorlarını kaydeder, sohbet modeline soru sormaz.
# Kullanım (Titan'da):  nohup bash ~/fbe-rag/proje/sunucu/esik_olc.sh > ~/fbe-rag/esik_olc.log 2>&1 &
# Bitince logun son satırı: "EŞİK ÖLÇÜMÜ BİTTİ ..." ve ardından "SUNUCULAR DURDURULDU"
set -u
cd ~/fbe-rag/proje && source .venv/bin/activate
echo "Başlangıç $(date '+%d.%m %H:%M')"
~/fbe-rag/llama/baslat.sh
hazir=0
for i in $(seq 1 90); do
  if curl -sf http://127.0.0.1:8081/health >/dev/null && curl -sf http://127.0.0.1:8082/health >/dev/null; then hazir=1; break; fi
  sleep 5
done
if [ $hazir -eq 1 ]; then
  python src/08_esik.py || echo "HATA: ölçüm yarıda kaldı (aynı komutla baştan çalıştırılabilir; reranker önbelleği korunur)"
else
  echo "HATA: embedding/reranker sunucusu 7,5 dakikada hazır olmadı (~/fbe-rag/llama/*.log)"
fi
~/fbe-rag/llama/durdur.sh
echo "SUNUCULAR DURDURULDU ($(date '+%d.%m %H:%M'))"
