# src: sistemin kendisi

Dosyalar numara sırasıyla çalışır; her betiğin başında ne yaptığı ve nasıl çalıştırıldığı yazar.

**Belgeleri hazırlama**

| Dosya | Ne yapar? |
|---|---|
| `01_kesif.py` | Siteyi tanır: hangi sayfalar ve belgeler var |
| `02_tarama.py` | Sayfaları ve PDF'leri indirir. Önce `--plan` ile neyin ineceğini listeler, sonra `--indir` |
| `03_ayiklama.py` | İndirilenlerden temiz metin çıkarır |
| `03b_tablo_duzelt.py` | Tabloları okunabilir cümlelere çevirir |
| `04_parcalama.py` | Metinleri madde ve paragraf sınırlarından parçalara böler |
| `05_indeks.py` | Arama dizinini kurar; `--degerlendir` ile arama başarısını ölçer |

**Cevap verme**

| Dosya | Ne yapar? |
|---|---|
| `06_sor.py` | Soruyu alır, arar, cevabı yazdırır. Sistem talimatı ve cevap düzeltme kuralları burada |
| `rag_ortak.py` | Arama, yeniden sıralama ve model bağlantısı |
| `alan_notu.py` | "Mezun olduğum bölüm alan içi mi?" sorusunun kararını listeden verir |
| `web/` | Aynı cevap akışını web sitesine bağlar |

**İnce ayar verisi**

| Dosya | Ne yapar? |
|---|---|
| `13_yazisma_ayikla.py` | Öğrenci yazışmalarını maskeler ve ayıklar |
| `14_yazisma_gom.py` | Benzer mesajları kümeler, test sorularına benzeyenleri bulur |
| `11_ft_baglam.py` | Her soru için sistemin gerçekten bulduğu belge parçalarını hazırlar |
| `16_ft2_egitim.py` | Hepsini eğitim dosyasına dönüştürür |

**Değerlendirme**

| Dosya | Ne yapar? |
|---|---|
| `07_cevap.py` | Test setini toplu cevaplatır |
| `22_kor_paketle.py`, `23_kor_analiz.py` | Cevapları sistem adını gizleyerek puanlamaya hazırlar, puanları çözer |
| `24_metin_metrikleri.py` | BLEU, chrF, ROUGE-L hesaplar |
| `28_program_testi.py` | Program ve ücret sorularında aramayı sınar |
| `yuk_testi.py` | Aynı anda birden çok kullanıcıyla kapasite ölçer |
| `sonuc_tablosu.py` | Rapordaki karşılaştırma sayılarını `veri/sonuclar/` dosyalarından yeniden hesaplar |

Yazışma ve web kayıtlarıyla çalışan betikler, depoda bulunmayan verileri bekler. Neyin neden olmadığı ana README'de yazar.
