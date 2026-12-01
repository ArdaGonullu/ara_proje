#!/bin/bash
# Gece kuyruğu (23.11.2026) — iki iş art arda çalışır, bitince her şeyi kapatır:
#   1) Aşama B (D25): gemma4 ve qwen3.5-9b, düzenler rag3 + ragsiz (rag5 Aşama A'dan var)
#   2) A2 adalet kontrolü (D26): cosmos-t1, trendyol-t1, qwen3.5-9b düşünme AÇIK, en fazla 2500 token,
#      yalnızca sunucu/a2_sorular.txt'teki 63 soru
# Kullanım (Titan'da):  nohup bash ~/fbe-rag/proje/sunucu/gece_kuyrugu.sh > ~/fbe-rag/gece_kuyrugu.log 2>&1 &
# Durum:  tail -n 3 ~/fbe-rag/gece_kuyrugu.log   → en sonda "KUYRUK BİTTİ" yazıyorsa bitmiştir.
# Yarıda kalırsa aynı komut kaldığı yerden devam eder (cevaplanmış sorular atlanır).
set -u
P=~/fbe-rag/proje/sunucu
cp "$P/llama/baslat.sh" "$P/llama/durdur.sh" ~/fbe-rag/llama/     # sunucu betiklerinin güncel hali (DUSUNME_BUTCE)
echo "######## Kuyruk başladı $(date '+%d.%m %H:%M')"
echo "######## 1/2 Aşama B: rag3 + ragsiz"
DUZEN=rag3,ragsiz bash "$P/asama_a.sh" gemma4 qwen3.5-9b
echo "######## 2/2 A2 adalet kontrolü: düşünme açık"
DUSUNME_BUTCE=-1 EK07="--idler sunucu/a2_sorular.txt --en-fazla-token 2500 --dusunme --etiket dusunme" \
  bash "$P/asama_a.sh" cosmos-t1 trendyol-t1 qwen3.5-9b
~/fbe-rag/llama/durdur.sh
echo "######################################################################"
echo "KUYRUK BİTTİ ($(date '+%d.%m %H:%M')) — sonra Mac'te: ./sunucudan_al.sh"
echo "######################################################################"
