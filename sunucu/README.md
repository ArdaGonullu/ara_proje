# sunucu: kurulum ve çalıştırma

Sistem, laboratuvardaki bir Linux sunucuda, NVIDIA GTX Titan X (12 GB, 2015) üzerinde çalışır. Betikler projenin `~/fbe-rag/proje` klasöründe durduğunu varsayar.

Üç model aynı ekran kartını paylaşır ve yalnızca sunucunun içinden erişilir:

| Kapı | Model | Görevi |
|---|---|---|
| 8080 | Gemma 4 E4B (ince ayarlı, 4 bit) | Cevabı yazar |
| 8081 | bge-m3 | Anlam araması |
| 8082 | bge-reranker-v2-m3 | Yeniden sıralama |

| Dosya | Ne yapar? |
|---|---|
| `kurulum_llamacpp.sh` | llama.cpp'yi bu ekran kartı için kaynak koddan derler. Yönetici yetkisi gerekmez |
| `llama/baslat.sh`, `llama/durdur.sh` | Üç model sunucusunu açar ve kapatır |
| `web/baslat.sh`, `web/kapi_baslat.sh` | Önce cevap motorunu, sonra siteyi açar |
| `web/bekci.sh`, `web/bekci_kur.sh` | Site düşerse beş dakika içinde kendiliğinden kaldırır |
| `veri_guncelle.sh` | Belgeler değiştiğinde yeni arama dizinini canlıya alır; model yeniden eğitilmez |

Hazır araçlar bu eski kartı verimli kullanamıyordu. llama.cpp'yi karta özel derlemek girdi okuma hızını saniyede 31 token'dan 643'e çıkardı.
