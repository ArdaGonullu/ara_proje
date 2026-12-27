#!/bin/bash
# Mac'teki proje klasörünü Titan sunucusuna gönderir (sadece değişen dosyalar).
# Kullanım (Mac terminalinde, proje klasöründe):  ./sunucuya_gonder.sh
# Gönderilmeyenler: sanal ortam, ham veri (93 MB, RAG için gerekmez), indeks (sunucuda üretilir),
# sunucuda üretilen değerlendirme sonuçları, loglar, yedekler ve makineye özel ayar dosyası.
cd "$(dirname "$0")"
rsync -av \
  --exclude ".venv" --exclude "__pycache__" --exclude ".DS_Store" \
  --exclude "veri/ham" --exclude "veri/indeks" --exclude "veri/degerlendirme" --exclude "veri/degerlendirme_titan" --exclude "veri/web_disa_aktarim" --exclude "veri/web_kayitlari" \
  --exclude "loglar" --exclude "config.yerel.yaml" --exclude "yedek" \
  ./ titan:~/fbe-rag/proje/
