# Ara Proje — FBE Mevzuat Soru-Cevap Sistemi (deneme çalışma alanı)

BLM3010 Bilgisayar (Ara) Projesi: *Kuruma Özel Mevzuata Dayalı Hibrit (RAG + İnce Ayar) Türkçe Soru-Cevap Sistemi*

## Klasör yapısı

```
ara proje deneme/
├── config.yaml          # Tüm ayarlar ve tarama kapsamı (kapsam buradan değişir)
├── requirements.txt     # Gerekli Python kütüphaneleri
├── src/
│   ├── ortak.py         # Ortak yardımcılar (kibar HTTP oturumu, robots.txt, log)
│   ├── 01_kesif.py      # Adım 1: siteyi tanıma (toplu indirme yok)
│   ├── 02_tarama.py     # Adım 2: plan (kuru çalışma) + ham indirme
│   ├── 03_ayiklama.py   # Adım 3: ham dosyalardan temiz metin + metadata
│   ├── html_ayiklayici.py   # sayfa → metin (içerik bloğu, başlık, tarih, breadcrumb)
│   ├── belge_ayiklayici.py  # PDF/DOCX → metin (e-imza zarfı, üst/alt bilgi temizliği)
│   ├── 04_parcalama.py  # Adım 4: madde/paragraf bazlı parçalar (chunks.jsonl)
│   ├── 05_indeks.py     # Adım 5: embedding indeksi + arama değerlendirmesi
│   ├── 06_sor.py        # Adım 6: soru-cevap demosu (RAG)
│   └── rag_ortak.py     # OpenAI uyumlu model istemcisi + vektör indeksi
├── veri/
│   ├── kesif/           # Keşif çıktıları (rapor, örnek HTML'ler, link envanteri)
│   ├── ham/             # Ham indirilen sayfa ve belgeler (tarama adımında)
│   ├── islenmis/        # Temizlenmiş metin + metadata, parçalar
│   ├── indeks/          # Embedding vektörleri
│   └── degerlendirme/   # Arama ve model karşılaştırma raporları
├── test_seti/           # Değerlendirme soru seti
└── loglar/              # Çalışma kayıtları
```

## Kurulum (bir kez yapılır)

Terminal'i aç ve sırayla çalıştır:

```bash
cd ~/Downloads/"ara proje deneme"
python3 --version                  # 3.9 veya üstü olmalı
python3 -m venv .venv              # projeye özel sanal ortam oluştur
source .venv/bin/activate          # sanal ortamı aktif et (satır başında (.venv) görünür)
pip install -r requirements.txt    # kütüphaneleri kur
```

Sonraki her çalışmada sadece `cd ...` ve `source .venv/bin/activate` yeterli.

## Çalıştırma

| Adım | Komut | Ne yapar | Durum |
|---|---|---|---|
| 1. Keşif | `python src/01_kesif.py` | robots.txt, sitemap, örnek sayfalar, link envanteri, mevzuat belge boyutları, duyuru sayıları (~30-40 istek, ~1 dk) | hazır |
| 2a. Plan | `python src/02_tarama.py --plan` | Hiçbir içerik indirmeden indirilecekleri listeler → `veri/ham/plan_ozeti.md` | hazır |
| 2b. Deneme | `python src/02_tarama.py --indir --limit 10` | İlk 10 adresi indirir | hazır |
| 2c. Tarama | `python src/02_tarama.py --indir` | Plandaki her şeyi indirir; yarıda kalırsa aynı komut kaldığı yerden devam eder → `veri/ham/tarama_raporu.md` | hazır |
| 3. Ayıklama | `python src/03_ayiklama.py` | Siteye istek atmaz. HTML/PDF/DOCX'ten temiz metin + metadata → `veri/islenmis/documents.jsonl`, okunabilir metinler → `veri/islenmis/metinler/`, rapor → `veri/islenmis/ayiklama_raporu.md` | hazır |
| 4. Parçalama | `python src/04_parcalama.py` | Mevzuat madde madde, diğerleri ~250 kelimelik parçalar → `veri/islenmis/chunks.jsonl` | hazır |
| 5a. İndeks | `python src/05_indeks.py` | Parçaları bge-m3 ile vektöre çevirir (Ollama gerekir) | hazır |
| 5b. Değerlendirme | `python src/05_indeks.py --degerlendir` | Test seti v1'in **geliştirme** kümesiyle Hit@1/3/5/10, Kısmi@5, MRR ve benzerlik eşiği önerisi → `veri/degerlendirme/retrieval_raporu_gelistirme.md`. Kaynak kontrolü: `--kontrol`. Kilitli küme yalnızca final ölçümünde: `--kume kilitli --final`. Ayar karşılaştırma: `--guncellik yok,ceza:0.1`, `--arama yogun,rrf,agirlik:0.2` (seçilen ayarlar config'te: `rag.guncellik`, `rag.arama`; gerekçeler `deney_kaydi.md` D18–D20) | hazır |
| 6. Soru-cevap | `python src/06_sor.py` | Etkileşimli demo; `--soru "..."`, `--model ...`, `--karsilastir`, `--toplu N` | hazır |

## RAG demosu için ön koşul (Ollama)

1. ollama.com'dan Ollama'yı kurup açın (menü çubuğunda lama simgesi).
2. Modeller: `ollama pull bge-m3`, `ollama pull qwen3.5:9b`, `ollama pull gemma4:e4b`
3. Bağlam uzunluğu: `launchctl setenv OLLAMA_CONTEXT_LENGTH 8192`, ardından Ollama'yı kapatıp yeniden açın.

Modellere OpenAI uyumlu API ile bağlanılır (`config.yaml` → `rag.api_adresi`). GPU sunucusuna (vLLM) geçişte yalnızca bu adres ve model adları değişir.

## Tasarım ilkeleri

- **Kibar tarama:** robots.txt'ye uyulur, istekler arasında en az 1,5 sn beklenir, kendimizi tanıtan bir User-Agent kullanılır.
- **Ham ve işlenmiş veri ayrı:** Temizleme kuralları değişince siteyi yeniden taramak gerekmez.
- **Kapsam ayar dosyasında:** Genişletme/daraltma kod değiştirmeden yapılır.
- **Kişisel veri koruması:** Excel/CSV ekleri (öğrenci listeleri) hiçbir koşulda indirilmez. Bilgi sayfaları ve duyurularda, dosya adı/bağlantı metni öğrenci listesi, kayıt açma, asil/yedek, EYK kararı gibi ifadeler içeren belgeler de indirilmez; `veri/ham/atlanan_kisisel_veri_riskli.csv` dosyasına yazılır (elle gözden geçirilmeli).
- **Bilgi havuzuna uygunluk:** Her belge `rag_uygun` alanıyla işaretlenir (kopya, boş, gezinme menüsü, ekran görüntüsü ağırlıklı, şablon, İngilizce, mevzuat kılıf sayfası vb. uygun değil). Uygun olmayanlar silinmez, sadece işaretlenir.
- **Site erişilemezse:** Art arda 5 bağlantı hatasında tarama durur; aynı komutla sonra devam edilir.
- **Arşiv ayrımı:** Yürürlükten kalkmış mevzuat ayrı etiketlenir, varsayılan olarak cevaplarda kullanılmaz.

---

## Titan sunucusu kılavuzu

Model sunucuları ve RAG sistemi laboratuvardaki `node2` makinesinde, **NVIDIA GeForce GTX TITAN X (12 GB)** üzerinde çalışır.

### Bağlantı

1. Tailscale'i aç ve bağlı olduğundan emin ol (menü çubuğunda "Connected").
2. `~/.ssh/config` dosyasına bir kez şunu ekle:
   ```
   Host titan
       HostName 100.67.25.37
       User hi-lab-titan
       ServerAliveInterval 30
       ServerAliveCountMax 6
       ConnectTimeout 15
   ```
3. Bağlan: `ssh titan` (şifreyi Arda'dan al; şifreyi hiçbir dosyaya veya sohbete yazma).

Bağlanamıyorsan: Tailscale'de `node2` "Not Connected" görünüyorsa laboratuvarda elektrik/ağ kesintisi vardır; bir süre bekle, düzelmezse laboratuvara sor.

### Sunucudaki klasörler (`~/fbe-rag`)

| Klasör | İçerik |
|---|---|
| `proje/` | Bu proje (Mac'ten `sunucuya_gonder.sh` ile gelir) + sunucuya özel `config.yerel.yaml` |
| `llama/` | Model sunucularının `baslat.sh` / `durdur.sh` betikleri ve logları |
| `llama.cpp/` | CUDA 12.2 ile Titan X (sm_52) için derlenmiş llama.cpp |
| `cuda-12.2/` | CUDA araç seti (yalnızca bu klasöre kurulu; sisteme kurulmadı) |
| `ollama/` | İlk Vulkan denemesi; model dosyaları (`modeller/`) buradan kullanılıyor |

### Günlük kullanım

```bash
ssh titan
~/fbe-rag/llama/baslat.sh          # model sunucularını başlat (8080: gemma4:e4b, 8081: bge-m3)
cd ~/fbe-rag/proje && source .venv/bin/activate
python src/06_sor.py               # soru-cevap demosu
~/fbe-rag/llama/durdur.sh          # iş bitince GPU'yu boşalt
```

### Çalışma düzeni

1. Kodu **Mac'te** düzenle (ana kopya Mac'teki klasör).
2. Mac'te `./sunucuya_gonder.sh` ile sunucuya gönder.
3. Sunucuda çalıştır.
4. Mac'te `./sunucudan_al.sh` ile sonuçları `veri/degerlendirme_titan/` altına çek.
5. Her denemeyi `deney_kaydi.md` dosyasına yaz.

### Dikkat edilecekler

- **Ortak hesap:** `hi-lab-titan` hesabını başkaları da kullanabilir. Her şeyimiz `~/fbe-rag` altında; başka klasörlere dokunma.
- **Sistem ayarları:** Sunucu, GPU sürücüsünün çalıştığı **6.8.0-110** çekirdeğiyle açılacak şekilde ayarlandı ve çekirdek ile NVIDIA 535 paketleri sabitlendi (`apt-mark hold`). `apt upgrade`, sürücü kurulumu veya `apt-mark unhold` **yapma**. Paket kaynaklarında Ubuntu 24.04 (noble) deposu ekli olduğu için apt şu an paket kuramıyor; bu sistem yöneticisinin işi.
- **Uzun işler:** Bağlantı koparsa terminalde çalışan komut da durur. Uzun işleri `nohup komut > log 2>&1 &` ile arka planda başlat, `tail -f log` ile izle.
- **Sıcaklık:** Kart yük altında 80°C'yi geçebiliyor. Uzun testlerde `nvidia-smi --query-gpu=temperature.gpu --format=csv -l 5` ile izle.
- **Güvenlik:** Model sunucuları yalnızca `127.0.0.1`'e açık; ağdan erişilemez. Bu ayarı değiştirme.
- **GPU görünmüyorsa:** `uname -r` çıktısı `6.8.0-110-generic` olmalı. Değilse sunucu yanlış çekirdekle açılmıştır; Arda'ya haber ver.
