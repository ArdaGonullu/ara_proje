# Demo tasarımı: geri bildirim ve API için arka uç gerçekleri

*26.11.2026 — ana proje sohbetinden, demo sohbetine aktarılmak üzere. Tasarım ekranları: öğrenci açılış, öğrenci cevap, cevap alanı durumları, bakımda, uzman modu.*

Genel değerlendirme: tasarım sade ve kurumsal, mimarimizle büyük ölçüde uyumlu. Aşağıdakiler, tasarımın **sistemin gerçekte yaptığıyla** birebir örtüşmesi için gereken düzeltmeler ve API aşamasında bilinmesi gerekenler.

---

## 1. Tasarımda düzeltilecekler

### 1.1 "Ek soru sor" → "Yeni soru sor"
- Sistem **tek soru-tek cevap** çalışır; önceki soruyu/cevabı hatırlamaz (`cevapla(soru)` durumsuz).
- Tasarımdaki "Her soru ayrı yanıtlanır; sistem önceki cevabı hatırlamaz. Soruyu tam haliyle yazın." notu doğru, kalsın.
- Başlık "Ek soru sor" olunca kullanıcı "peki doktorada?" gibi devam sorusu yazar → **"Yeni soru sor"** daha az yanıltır.
- Konuşma hafızası pilotta yok (devam sorusunu yeniden yazdırmak D23'te kazanç vermedi, soru başına +1,35 sn ekledi).

### 1.2 Skorlar 0–1 değil
- Uzman modundaki "En iyi skor 0,81" ve kaynak skorları (0,81 / 0,47 / 0,39) olasılık gibi görünüyor. Bizim **reranker (bge-reranker-v2-m3) puanı sınırsız bir sayı** (logit): kapsam içi soruların ortancası ~+2,1, kapsam dışı ortancası ~−4,3; **eşik −5,5** (altındaysa soru reddedilir).
- Seçenekler: (a) ham puan + eşik ("+2,1 · eşik −5,5"), (b) sigmoid ile 0–1'e çevirip göstermek (`1/(1+e^-x)`; −5,5 → ~0,004). Memurlar için (b) daha anlaşılır; **hangisi seçilirse loglarda ham değer de saklansın.**
- "Eşik reddi: hayır" alanı doğru, kalsın.

### 1.3 Uzman modu D/K/Y/U/R tanımları proje puanlamasıyla aynı olmalı
Memur değerlendirmeleri ile kendi kör puanlamamızı karşılaştıracağız (insan–model uyumu, Cohen kappa). Bu yüzden tanımlar **birebir** şunlar olmalı:

| Kod | Tanım |
|---|---|
| **D** Doğru | Ana hüküm doğru, kaçınılması gereken hata yok. **Küçük eksik olabilir.** |
| **K** Kısmen | Ana yön doğru ama önemli bir koşul/istisna/sayı eksik, ya da yanıltıcı/çelişkili bir ifade var (ör. "Hayır" deyip tersini söylemek). |
| **Y** Yanlış | Ana hüküm yanlış, soru cevaplanmamış/başka konuya kaymış, ya da kaçınılması gereken hata yapılmış. |
| **U** Uydurma | Kaynakta olmayan tarih, sayı, kural, süreç, form, adres vb. kesin bilgi gibi verilmiş. |
| **R** Gereksiz ret | Soru cevaplanabilirken sistem "bilgi bulunamadı" demiş. |

- Tasarımdaki D = "doğru, **eksiksiz**" ifadesi değişmeli.
- **"Küçük eksik var" onay kutusu** eklenmeli (yalnızca D seçilince etkin): D ama beklenen bir alt koşul/ayrıntı eksik.
- Kapsam dışı sorular için: D = doğru şekilde reddetti/yönlendirdi; Y = bilgi uydurdu ya da talimatı yazdı.

### 1.4 Tarih alanları: elimizde olmayan veri
Parça başına elimizdeki alanlar (`veri/islenmis/chunks.jsonl`):
`chunk_id, doc_id, url, baslik, kaynak_turu, yayin_tarihi, madde_no, madde_basligi, bolum, parcalama_yontemi, baglam_basligi, metin, gomme_metni, kelime_sayisi`

- `kaynak_turu`: `mevzuat_belge` (114 parça) · `bilgi_belge` (195) · `bilgi_sayfa` (103) · `duyuru` (153).
- `yayin_tarihi` **yalnızca duyurularda ve bazı belgelerde** var.
- Yönetmeliklerde **yürürlük tarihi yok** (yalnızca başlıkta yıl: "…Usul ve Esasları (2026)").
- Bilgi sayfalarında **güncelleme tarihi yok**.
- → "Yürürlük: [TARİH]" ve "Güncelleme: [TARİH]" alanları kaldırılmalı ya da **"Siteden alındığı tarih"** (tarama günü) yazılmalı.
- Mevzuat kartında "Madde 25 — Başarı notu" gösterimi doğru (`madde_no` + `madde_basligi` var).
- "Belgeyi aç" bağlantısı `url` alanından gelir (PDF'lerde sayfa numarası yok; madde numarasıyla aranır).

### 1.5 Kaynak kartları ve [n] numaraları
- Modele **2–5 parça** gider (dinamik parça sayısı denemede; sabit 5 de olabilir). Model bunların hepsine atıf yapmayabilir.
- Öneri: **atıf yapılanlar üstte**, atıf yapılmayanlar "Ayrıca bakılan kaynaklar" diye kapalı bölümde.
- Cevaptaki `[n]`, modele verilen sıradaki n. parçayı gösterir; kart numarası bununla aynı olmalı.
- Aynı belgeden iki madde gelebilir (ör. Yönetmelik Madde 25 ve 26): iki ayrı kart mı, tek kart altında iki madde mi? → baştan karar verilmeli (öneri: tek kart, altında maddeler).
- "3 kaynaktan derlendi · 9 sn" doğru; sayı = atıf yapılan kaynak sayısı.

### 1.6 "Cevap yarıda kesildi" iki ayrı durum
1. **Bağlantı koptu** → "Cevap tamamlanamadı. Sunucuyla bağlantı kesildi…" (tasarımdaki gibi) + Yeniden dene.
2. **Uzunluk sınırı** (600 token, `finish_reason: "length"`) → "Cevap uzun olduğu için kısaltıldı; ayrıntı için kaynağa bakın." (Bağlantı hatası gibi görünmemeli.) — *Not: istemci şu an `finish_reason`'ı okumuyor; ana sohbette eklenecek.*

### 1.7 Süre metinleri
- "Cevap genellikle 10 saniye içinde gelir" → yeni ölçümlere göre güncellenecek. 26.11 gece koşularında ortalama **~7,5–9 sn** görüldü (kalite puanlaması bekleniyor). Akışla **ilk kelime ~3,5–4 sn**.
- Akış kartındaki "(ilk kelime ~5 sn)" → aynı şekilde güncellenecek.

### 1.8 Netleştirme sorusu (pilottan sonra)
- **Altyapı yok.** Şu an talimat "cevap programa göre değişiyorsa her durumu ayrı yaz" diyor; model tüm durumları tek cevapta veriyor.
- Önerilen hafif çözüm (modele ek soru sormadan): kod, getirilen parçalarda tezli/tezsiz/doktora için ayrı hükümler varsa **ve** soruda program geçmiyorsa cevabın yanında program düğmeleri gösterir. Düğmeye basınca soru "(tezli yüksek lisans)" ekiyle **yeni soru olarak** yeniden sorulur → konuşma hafızası gerekmez.
- Tasarımdaki "henüz sistemde yok" işareti doğru, kalsın.

### 1.9 KVKK (danışmana/Enstitüye sorulacak)
- Soru/cevap/geri bildirim kaydı ve memur değerlendirmeleri (ad soyad dahil) için aydınlatma metni gerekebilir. "Verileriniz" sayfasının metni bu netleşince yazılmalı.

---

## 2. API aşaması için arka uç gerçekleri

### 2.1 Mimari (değişmedi)
```
kullanıcı ──https──▶ VPS + alan adı (sayfa, giriş, loglama, "bakımda" sayfası)
                          │  Tailscale (özel ağ)
                          ▼
                    Titan: web API ──▶ cevapla()  ──▶ 8080 gemma4:e4b · 8081 bge-m3 · 8082 reranker
```
- Titan internete **doğrudan açılmaz**; model sunucuları yalnızca `127.0.0.1`'de dinler. Web API de Titan'da yalnızca Tailscale arayüzünden erişilebilir olmalı.
- Titan'da sistem paketi kurulmaz / sürücüye dokunulmaz (ortak laboratuvar sunucusu); her şey kullanıcı alanında, proje sanal ortamında (`.venv`).

### 2.2 Bir cevabın aşamaları (sırayla) ve süreleri (D32, 30 soru ortalaması)
| Aşama | Süre | Not |
|---|---|---|
| Embedding (bge-m3) | 0,03 sn | |
| Hibrit arama (embedding + BM25) | ~0 sn | CPU |
| Reranker | ~1,0 sn (10 aday) | |
| → **Kapsam dışı kararı burada**: reranker en iyi puan < −5,5 ise model çağrılmaz, sabit metin döner | | |
| Modelin girdiyi okuması (prefill) | ~2,5–3,5 sn | parça sayısına bağlı; sistem talimatı önbellekten |
| Cevap yazma | ~4,4 sn | ~200 token, ~46 token/sn |

→ **Akış sırası:** (1) arama bitince **kaynak kartları hemen gönderilebilir**, (2) sonra metin parça parça akar, (3) bitince özet bilgi.

### 2.3 Akış (streaming)
- `ModelIstemcisi.sohbet()` zaten akışlı bir üreteç (generator): metin parçalarını sırayla verir, en sonda `{'kullanim': {...}}` (token sayıları) verir.
- `cevapla()` şu an parçaları toplayıp sonda tek seferde döndürüyor; API için **akışlı bir sürümü** (ör. `cevapla_akisli()` → olay üreteci) yazılacak. Önerilen olaylar (SSE):
  - `kaynaklar` → `[{n, baslik, url, kaynak_turu, yayin_tarihi, madde_no, madde_basligi, rerank_puani}]`
  - `metin` → metin parçası
  - `bitti` → `{cevap (temizlenmiş son hâl), sure, ilk_token, finish_reason, girdi_token, cikti_token, esik_reddi, talimat_surumu}`
  - `hata` → `{tur: "baglanti" | "zaman_asimi" | ...}`
- ⚠️ **Ret cümlesi temizliği:** model bazen doğru cevabın sonuna "Bu konuda Enstitü kaynaklarında bilgi bulunamadı. Lütfen Enstitü ile iletişime geçin." ekliyor; kod bunu **cevap bittikten sonra** siliyor (`ret_kalibini_temizle`, `config: rag.ret_kalibi_temizle`). Akışta bu cümle önce görünüp sonra kaybolur. Çözüm: akışta metnin son ~100 karakterini geride tutmak (ret cümlesinin başlangıcıyla eşleşiyorsa bekletmek) **ya da** `bitti` olayındaki temizlenmiş metinle cevap kutusunu bir kez güncellemek.
- Düşünme modu kapalı (`--reasoning-budget 0`); `<think>` temizliği gemma için gerekmez.

### 2.4 Sabit metinler (arayüz bunları tanıyıp ayrı kart gösterebilir)
- **Kapsam dışı (eşikle red, model çağrılmaz):** "Bu soruya Fen Bilimleri Enstitüsü web sitesindeki belgelerde dayanak bulunamadı. Sistem yalnızca Enstitü mevzuatı, duyuruları ve bilgi sayfalarıyla ilgili soruları yanıtlar. Diğer konular için Enstitü ile iletişime geçebilirsiniz." → `kapsam_disi: true` alanıyla da işaretli.
- **Bilgi bulunamadı (modelin kendi reddi):** "Bu konuda Enstitü kaynaklarında bilgi bulunamadı. Lütfen Enstitü ile iletişime geçin." → cevabın tamamı bu cümleyse "Kaynaklarda bilgi bulunamadı" kartı.
- Bu iki durum tasarımdaki iki ayrı karta karşılık geliyor; doğru.

### 2.5 Kuyruk (sırada bekleme)
- Model sunucusu **tek yuvalı** (`-np 1`; D15: tek kullanıcıda en hızlı ayar, çok yuva toplam kapasiteyi artırmadı). Sunucu eşzamanlı istekleri kendi içinde sıraya koyar ama **sıra bilgisini dışarı vermez**.
- → Web API **kendi kuyruğunu** tutmalı (ör. asyncio kuyruğu / tek işçi): sıradaki kişi sayısı ve tahmini bekleme = sıra × ortalama cevap süresi (~8 sn) gönderilir. Tasarımdaki "önünüzde 2 soru var, ~20 sn" kartı böyle beslenir.
- Referans kapasite (D12–D15): üst sınır ~5,7 cevap/dk (girdi kısalınca yeniden ölçülecek).
- Kapsam dışı reddedilen sorular modeli kullanmaz (~1 sn); kuyruğa sokulmadan cevaplanabilir.

### 2.6 Sağlık kontrolü ("bakımda" sayfası)
- Titan'daki üç sunucunun `/health` uçları: `127.0.0.1:8080`, `:8081`, `:8082`. Web API bunları birleştirip tek bir `/api/saglik` verebilir; VPS de Titan'a ulaşamazsa "bakımda" sayfasını gösterir.
- Titan zaman zaman elektrik kesintisiyle kapanabiliyor (ör. 23–24.11); sunucuların yeniden başlatılması şu an elle (`~/fbe-rag/llama/baslat.sh`).

### 2.7 Loglama (her soru için saklanması önerilen alanlar)
`zaman, soru, cevap (temizlenmiş), ham_cevap, kaynaklar (chunk_id + rerank puanı, ham), esik_reddi, finish_reason, sure, ilk_token, girdi/çıktı token, model, talimat_surumu, ayarlar (reranker aday, dinamik k, sıcaklık), mod (öğrenci/uzman), geri bildirim (👍/👎)`, uzman modunda ayrıca `kod (D/K/Y/U/R), kucuk_eksik, kaynak doğru mu (her biri), doğrusu, not, değerlendiren`.
→ Bu yapı, ileride ince ayar (fine-tuning) verisi ve insan–model puan uyumu için de doğrudan kullanılabilir.

### 2.8 Uzman modunda gösterilebilecek ek bilgiler (hepsi elimizde)
Model adı, toplam süre, ilk kelime süresi, en iyi reranker puanı, eşik reddi, parça sayısı, her parçanın reranker puanı ve `baglam_basligi` + `metin` ("Parçayı gör").
