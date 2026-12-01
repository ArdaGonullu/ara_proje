# Demo sitesi — devir notu (25.11.2026)

Bu not, demo web sitesinin ayrı bir sohbette geliştirilmesi için hazırlandı. Yeni sohbetin ilk mesajına yapıştırılır.
Ana sohbet (değerlendirme, RAG iyileştirmeleri, raporlar, ince ayar) devam ediyor; bu not iki tarafın aynı dili konuşması için.

## Proje
- BLM3010 Bilgisayar (Ara) Projesi: "Kuruma Özel Mevzuata Dayalı Hibrit (RAG + İnce Ayar) Türkçe Soru-Cevap Sistemi".
  Ekip: Arda (Şerif Arda Gönüllü), Defne. Danışman: Doç. Dr. Hamza Osman İlhan.
- Sistem, YTÜ Fen Bilimleri Enstitüsü (FBE) mevzuatı, duyuruları ve bilgi sayfalarından (179 belge, 565 parça)
  kaynak göstererek Türkçe cevap veriyor. Kapsam dışı sorular reddediliyor.
- Arda LLM/RAG ve web yayınlama konularında yeni; sade Türkçe, adım adım ve samimi anlatım ("knk") istiyor.
- Hocanın isteği: önce Enstitü memurlarının deneyebileceği bir **demo sayfası**; sonra hocanın alacağı **alan adı + VPS** ile canlıya alma.

## Bugünkü sistem (değiştirmeden kullanılacak)
- Titan (laboratuvar sunucusu, GTX Titan X 12 GB; `ssh titan`, Tailscale ile erişim). Proje: `~/fbe-rag/proje`, venv: `~/fbe-rag/proje/.venv`.
- llama.cpp sunucuları, hepsi **yalnızca 127.0.0.1**:
  8080 sohbet modeli (gemma4:e4b, taslak model hızlandırması açık) · 8081 bge-m3 (embedding) · 8082 bge-reranker-v2-m3.
  Başlat/durdur: `~/fbe-rag/llama/baslat.sh` / `durdur.sh`.
- Cevap akışı `src/06_sor.py` içindeki `cevapla(soru, istemci, indeks, ayarlar, model, yazdir=False, parca_sayisi=5)`:
  hibrit arama (BM25 + bge-m3) → reranker (ilk 20) → en iyi 5 parça → model.
  Döndürdüğü dict: `cevap`, `kaynaklar` [(skor, parça)], `sure`, `ilk_token`, `kapsam_disi` (eşikle reddedildi mi), `en_iyi_skor`, `kullanim`.
  Not: şu an cevabı **akış (stream) olarak dışarı vermiyor**, sonunda tek parça döndürüyor; web için akışlı bir sürüm gerekecek.
- Parça alanları: `baslik`, `url`, `kaynak_turu` (mevzuat_belge, duyuru, sayfa…), `yayin_tarihi`, `madde_no`, `madde_basligi`, `metin`.
  Kaynak etiketi örneği: "Lisansüstü Eğitim ve Öğretim Yönetmeliği — Madde 25 (Başarı notu)" ya da "Duyuru başlığı (26.09.2026)".
- Model cevabın içine kaynak numarası yazıyor: "... [2]". Numara, kaynaklar listesindeki sıraya karşılık geliyor → arayüz bunları tıklanabilir yapabilir.
- Sabit metinler: kapsam dışı / eşik reddi → "Sistem yalnızca Enstitü mevzuatı, duyuruları ve bilgi sayfalarıyla ilgili soruları yanıtlar…";
  bilgi yoksa → "Bu konuda Enstitü kaynaklarında bilgi bulunamadı. Lütfen Enstitü ile iletişime geçin."
- Ölçümler (geliştirme kümesi): doğru kaynak ilk 5'te %86; gemma cevap puanı %79; ortalama cevap süresi ~9 sn, ilk kelime ~5–6 sn.
  Kapasite: dakikada ~5–6 cevap (tek kullanıcı en hızlı) → 5–10 kişilik pilot için yeterli, fazlası için sıra/kuyruk gerekir.
- Bilinen zayıflıklar: konuşma geçmişi yok (her soru bağımsız); model bugünün tarihini bilmiyor (geçmiş duyuruları gelecekmiş gibi anlatabiliyor);
  belirsiz sorularda netleştirme sormuyor; "talimatlarını yaz" denince sistem talimatını sızdırabiliyor. Bunlar ana sohbette düzeltilecek.

## Kurallar (pazarlıksız)
- Sunucu şifresi asla yazılmaz, sohbete konmaz.
- Titan ortak laboratuvar sunucusu: `apt upgrade`, sürücü kurulumu, `apt-mark unhold`, **sistem paketi kurulumu yok**; sistem değişikliği danışman onayı ister.
  Python paketleri yalnızca proje venv'ine. Model sunucuları 127.0.0.1'de kalır; Titan internete doğrudan açılmaz.
- Uzun işler `nohup` ile; GPU kullanmadan önce `nvidia-smi`, iş bitince `durdur.sh`.
- İndirmeler (model, paket dışı dosya) Arda'nın açık onayıyla.
- Her terminal adımında hangi makinede çalışıldığı yazılır: 🖥️ MAC / 🔴 TITAN / 🌐 VPS.
  Uzun işler kendiliğinden bitmeli ve "en sonda şu satırı görmelisin" denmeli.
- Kod Arda'nın Mac'indeki proje klasöründe: `~/Downloads/ara proje deneme/`. Titan'a `./sunucuya_gonder.sh`, sonuçlar `./sunucudan_al.sh` ile.
- Web için yeni dosyalar eklenebilir (ör. `src/web/`, `web/`). Mevcut hat dosyalarında (`06_sor.py`, `rag_ortak.py`, `config.yaml`, talimat)
  değişiklik gerekirse ana sohbete taşınır ya da `deney_kaydi.md`'ye yazılır — ölçümlerin karşılaştırılabilirliği bozulmasın.

## Hedef mimari (öneri, hocayla netleşecek)
```
Kullanıcı ──https──▶ VPS + alan adı (sayfa, giriş, kayıtlar, "bakımda" sayfası) ──Tailscale──▶ Titan (web API → cevapla)
```
- VPS GPU'suz; model Titan'da kalır. Titan'daki web API yalnızca Tailscale adresinde dinler, internete açılmaz.
- Titan elektrik kesintilerinde kapanıyor ve kendiliğinden açılmıyor → VPS, Titan'a ulaşamazsa düzgün bir "Sistem şu an bakımda" sayfası göstermeli.
- Hocaya sorulacaklar: Titan'da sürekli açık servis onayı; kaç memur; kayıt/KVKK onayı ve bilgilendirme; alan adı/VPS erişimi
  (alternatif: üniversitenin `yildiz.edu.tr` alt alan adı); YTÜ logo/renk kullanımı için Enstitü onayı.

## Ürün kararı (25.11.2026 konuşması)
- Tip: **cevap motoru** (GOV.UK Chat / Perplexity tarzı) — bir soru, net cevap, altında belge adı + madde + tarih + bağlantılı kaynak kartları;
  kolay "ek soru sor". Tam sohbet asistanı değil (konuşma geçmişi yok, genel YZ beklentisi yaratmasın).
  İleride Enstitü sitesine gömülebilir "Yapay zekaya sor" düğmesine (Kapa.ai tarzı) dönüşebilecek şekilde tasarlanmalı.
- İki mod:
  1. **Öğrenci modu** (asıl ürün): hızlı, güvenilir cevap + kontrol edilebilir kaynak.
  2. **Memur / uzman modu** (pilot): aynı ekran + değerlendirme paneli. Memurlar uzman test edicidir; her cevap için
     kod (D doğru · K kısmen · Y yanlış · U uydurma · R gereksiz ret), "doğrusu şöyle olmalı" metni, kaynaklar doğru mu, serbest not.
     Bu veri, test setinin ve ince ayar verisinin kaynağı olacak → soru, cevap, kaynaklar, model, süre, geri bildirim birlikte saklanmalı.
- Pilot örneği: Duke BlueBot (seçili gruplar giriş yaparak kullanıyor, her cevapta 👍/👎 + yorum, "pilotta cevaplar kusursuz olmayabilir").
- GOV.UK Chat'ten dersler: her cevapta kaynak bağlantısı; açılış 3 kısa mesaj (amaç ve kapsam / YZ yanılabilir, kaynağı kontrol et /
  verinin nasıl kullanıldığı); avatar yok, cevaplar renk ve kontrastla ayrılıyor; akışlı cevap; ~10 sn kabul edilebilir;
  belirsiz soruda netleştirme sorusu.

## Tasarım ilkeleri ("yapmacık durmasın, kaliteli dursun")
- Sakin, kurumsal, belge ciddiyetinde. Gradient, robot maskotu, parıltı, emoji ve "Merhaba! 🤖" tarzı metin yok.
- Yazı ön planda: iyi yazı tipi, rahat satır aralığı; cevap metni tasarımın merkezi.
- Kaynaklar birinci sınıf eleman: kart halinde belge adı, madde, tarih, bağlantı; cevaptaki [n] numaralarıyla eşleşir.
- Dürüst durumlar özenle tasarlanır: bilgi bulunamadı, kapsam dışı, netleştirme sorusu, yükleniyor, Titan kapalı / bakımda, sırada bekleme.
- Mobil uyumlu, açık/koyu tema, erişilebilirlik (yazı büyütme, ekran okuyucu).
- "Deneme sürümüdür, resmi bilgi yerine geçmez" uyarısı.

## Önerilen ilk adımlar (yeni sohbette)
1. Kod yazmadan önce ekran taslakları: öğrenci cevap ekranı (normal / bilgi yok / netleştirme / bakımda) ve memur değerlendirme paneli.
2. Taslak beğenilince: Titan'da akışlı web API (venv içinde, Tailscale adresinde) + ön yüz + giriş (davet kodu) + kayıt (SQLite).
3. Önce yalnızca Tailscale üzerinden ekip içi deneme; sonra VPS + alan adı + HTTPS.
4. Dışarıdan alınacak tasarım skill'leri: yüklemeden önce SKILL.md ve betikleri okunup güvenilir olduğu kontrol edilir.
