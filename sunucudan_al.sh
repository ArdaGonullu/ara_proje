#!/bin/bash
# Sunucuda üretilen değerlendirme sonuçlarını ve sunucu betiklerini Mac'e çeker.
# Kullanım (Mac terminalinde, proje klasöründe):  ./sunucudan_al.sh
#   veri/degerlendirme_titan/  <- sunucudaki değerlendirme ve test sonuçları
#   sunucu/                    <- sunucudaki başlatma/kurulum betikleri (belge olarak saklanır)
cd "$(dirname "$0")"
mkdir -p veri/degerlendirme_titan sunucu
echo "== Değerlendirme sonuçları"
rsync -av titan:fbe-rag/proje/veri/degerlendirme/ veri/degerlendirme_titan/
echo "== Sunucu betikleri"
# Tek SSH bağlantısıyla: sunucuda betikleri paketle, Mac'te aç
ssh titan 'cd ~/fbe-rag && tar cf - llama/*.sh ollama/*.sh kurulum_llamacpp.sh 2>/dev/null' | tar xvf - -C sunucu/
