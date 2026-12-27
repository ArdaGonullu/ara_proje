# veri

| Yol | İçerik |
|---|---|
| `islenmis/chunks.jsonl` | Sistemin aradığı 951 belge parçası. Her satırda metin, belge adı, bağlantı, tür ve tarih var |
| `ham/manifest.jsonl` | İndirilen sayfa ve dosyaların listesi, bağlantıları ve indirme zamanları |
| `sonuclar/*.csv` | Karşılaştırmalarda her sorunun aldığı puan |

`sonuclar/` dosyalarındaki kodlar: **D** doğru, **K** kısmen doğru, **Y** yanlış, **U** uydurma, **R** gereksiz ret. `kucuk_eksik` sütunu 1 ise cevap doğru ama küçük bir ayrıntısı eksiktir.

| Dosya | Neyi karşılaştırıyor? |
|---|---|
| `model_karsilastirma.csv` | Dört dil modeli, 157 soru |
| `ince_ayar_gelistirme.csv`, `ince_ayar_kilitli.csv` | İnce ayarlı ve ayarsız model, test setinde |
| `ince_ayar_gercek_sorular.csv` | Aynı karşılaştırma, gerçek öğrenci sorularında |
| `belge_yenileme.csv` | Belgeler güncellenmeden önce ve sonra |

Belgelerin sahibi enstitüdür. Ham PDF'ler depoda yoktur; `src/02_tarama.py` aynı listeyi yeniden indirir.
