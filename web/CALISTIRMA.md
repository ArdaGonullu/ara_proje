# Demo sitesi — çalıştırma rehberi

Canlı adres: **https://fbe-demo.tail1d5a23.ts.net** (erişim koduyla girilir).
Her şey Titan'da çalışır; Mac yalnızca kod göndermek ve geliştirme için gerekir.
Komutların hangi makinede çalıştığı yazılıdır: **🖥️ MAC** (`ardagonullu@…`) · **🔴 TITAN** (`hi-lab-titan@node2`).

## Nasıl çalışıyor?

```
Ziyaretçi ──HTTPS──▶ https://chat.hilab.yildiz.edu.tr → VPS (Caddy) ──lab Tailscale──▶ Titan 100.67.25.37:8000
          (yedek) ─▶ Tailscale Funnel (Arda'nın kendi hesabı, kullanıcı alanında ikinci bağlantı) ──▶ 127.0.0.1:8000
                       ▼
                     Kapı      :8000            web/kapi.py — giriş kodu, hız sınırı, sayfalar, süzgeç
                                                (web/kapi_calistir.py ile başlar: izinli adresler, güvenilir aracılar)
                       ▼
                     Motor     127.0.0.1:8090   src/web/api.py + garson.py — kuyruk, akışlı cevap
                       ▼
                     cevapla() ──▶ 8080 sohbet · 8081 embedding · 8082 reranker  (~/fbe-rag/llama/baslat.sh)
```

- Dışarıya açık olan tek şey kapıdır; motor ve model sunucuları yalnızca Titan'ın içinden erişilebilir.
- Kapı Titan'ın Tailscale adresini de dinler; yalnızca Tailscale ağından bağlantı kabul eder, ziyaretçi IP'si
  başlıklarına yalnızca VPS'ten güvenir. Ayar `~/.fbe_kapi/yayin.env` dosyasında; VPS tarafı: `web/VPS_KURULUM.md`.
- Laboratuvarın Tailscale bağlantısına dokunulmaz; Funnel ayrı bir bağlantıdır (`~/fbe-rag/tailscale2/`).
- Motor, ölçümlerde kullanılan `cevapla()`'yı değiştirmeden çalıştırır (`src/web/eslik_testi.py` doğrular).
- Erişim kodları proje klasörünün DIŞINDA, `~/.fbe_kapi/` içindedir (git'e ve eşitlemeye girmez).

## Başlatma (sıfırdan, ör. elektrik kesintisinden sonra)

**🖥️ MAC** — kod değiştiyse gönder (yoksa ilk satırı atla), sonra bağlan:
```bash
cd ~/Downloads/"ara proje deneme" && ./sunucuya_gonder.sh
ssh titan
```

**🔴 TITAN**
```bash
cd ~/fbe-rag/proje && source .venv/bin/activate
nvidia-smi
~/fbe-rag/llama/baslat.sh             # model sunucuları
bash sunucu/web/baslat.sh             # motor        → "Motor API başlatıldı"
bash sunucu/web/kapi_baslat.sh        # kapı         → "Kapı başlatıldı"
bash sunucu/web/funnel_baslat.sh      # internet     → "YAYINDA: https://fbe-demo.tail1d5a23.ts.net"
```
Hepsi zaten açıksa "zaten çalışıyor" der; tekrar çalıştırmak zararsızdır.

## Alan adıyla yayın (chat.hilab.yildiz.edu.tr)

VPS ön kapıdır (Caddy: sertifika + yönlendirme); kurulumu `web/VPS_KURULUM.md`. Titan tarafı tek dosya:

**🔴 TITAN** `~/.fbe_kapi/yayin.env`:
```bash
KAPI_TAILNET_ADRESI=100.67.25.37      # kapı bu Tailscale adresini de dinler (internete açık değil)
KAPI_IZINLI=100.64.0.0/10             # bağlantı kabul edilen ağ (tüm Tailscale ağı) ya da tek tek adresler
KAPI_GUVENILIR=<VPS'in Tailscale IPv4'ü>  # X-Forwarded-* yalnızca buradan (boşsa yalnızca 127.0.0.1/Funnel)
```
Sonra `bash sunucu/web/kapi_durdur.sh && bash sunucu/web/kapi_baslat.sh` → `Kapı başlatıldı: 127.0.0.1:8000,
100.67.25.37:8000 …`. Dosya yoksa kapı eskisi gibi yalnızca 127.0.0.1'i dinler (Funnel yine çalışır).
VPS'in adresi Titan'da `tailscale status` listesinde görünür.

## Ölçüm / test yaparken (kural: ölçüm sırasında web cevap vermemeli)

**🔴 TITAN** — motoru kapat; kapı açık kalır, ziyaretçiler "Sistem şu an bakımda" ekranını görür:
```bash
cd ~/fbe-rag/proje && bash sunucu/web/durdur.sh
```
`durdur.sh` ayrıca **BAKIM işareti** (`~/.fbe_kapi/BAKIM`) koyar: bekçi bu sırada motora ve model sunucularına
dokunmaz, deney betikleri model sunucularını istediği gibi kapatıp açabilir. İşareti `baslat.sh` kaldırır.
Ölçüm bitince:
```bash
~/fbe-rag/llama/baslat.sh && bash sunucu/web/baslat.sh
```

## Tamamen kapatma

**🔴 TITAN** — önce bekçiyi durdur, yoksa 5 dakika içinde her şeyi yeniden açar:
```bash
cd ~/fbe-rag/proje
touch ~/.fbe_kapi/BEKCI_KAPALI        # bekçi dursun (geri açmak: rm ~/.fbe_kapi/BEKCI_KAPALI)
bash sunucu/web/funnel_durdur.sh      # site internetten kalkar
bash sunucu/web/kapi_durdur.sh
bash sunucu/web/durdur.sh
~/fbe-rag/llama/durdur.sh
```

## Bekçi (site düşerse kendiliğinden kalkar)

Kullanıcı crontab'ından çalışır; sudo ve sistem ayarı gerekmez. Kurulum (bir kez) ve kaldırma:
```bash
bash sunucu/web/bekci_kur.sh          # → "BEKÇİ KURULDU: …"
bash sunucu/web/bekci_kur.sh kaldir
```
- **Titan açılınca** (60 sn sonra): GPU hazır olana kadar bekler, model sunucularını, motoru ve kapıyı açar.
- **Her 5 dakikada bir:** kapı ya da motor düşmüşse açar. Model sunucuları iki tur üst üste (≥5 dk) cevap
  vermiyorsa `~/fbe-rag/llama/baslat.sh` çalıştırır (deneylerin kısa kapat-aç'ına karışmamak için).
- **BAKIM işareti varken** (bkz. ölçüm) yalnızca kapıyı ayakta tutar. **BEKCI_KAPALI varken** hiçbir şey yapmaz.
- Ne yaptığı: `tail ~/fbe-rag/proje/loglar/bekci.log` (yalnızca bir şey yaptığında yazar).
- Funnel'a dokunmaz (alan adı VPS üzerinden çalışır).

## Kod değişikliğini canlıya almak

**🖥️ MAC** `./sunucuya_gonder.sh` → **🔴 TITAN** yalnızca değişen parçayı yeniden başlat:
- `web/` değiştiyse: `bash sunucu/web/kapi_durdur.sh && bash sunucu/web/kapi_baslat.sh` (birkaç saniyelik kesinti)
- `src/web/` değiştiyse: `bash sunucu/web/durdur.sh && bash sunucu/web/baslat.sh` (bu sırada ziyaretçi "bakımda" görür)

## Erişim kodları (🔴 TITAN, proje klasöründe, venv açık)

```bash
python web/kod_yonet.py ekle --ad "Ayşe Yılmaz" --rol uzman      # memur (kişiye özel)
python web/kod_yonet.py ekle --ad "Jüri" --rol uzman
python web/kod_yonet.py ekle --ad "Demo (öğrenci)" --rol ogrenci
python web/kod_yonet.py listele
python web/kod_yonet.py iptal m03                                # oturumu da hemen düşer
```
Kod yalnızca üretildiği an bir kez gösterilir; kaybolursa iptal edip yenisini üret. Kodları sohbetlere yazma.

**Uzman (memur) modu:** uzman/yönetici koduyla girince sağda değerlendirme paneli (D/K/Y/U/R, küçük eksik, kaynaklar
doğru mu, doğru bilgi hangi parçada, doğrusu, not), cevabın üstünde model/süre/puan şeridi ve kaynaklarda parça metni
görünür. Açılışta "Sıradaki test sorusu" düğmesi test setinden soru getirir.

Test sorularını yüklemek / test seti değişince güncellemek (🔴 TITAN, proje klasöründe, venv açık):
```bash
python web/test_sorulari_al.py      # → "157 test sorusu yazıldı (140 kapsam içi + 17 kapsam dışı)"
```
Yalnızca **geliştirme** kümesi alınır; kilitli küme memurlara gösterilmez. Kapı dosyayı kendiliğinden yeniden okur.

Hız sınırları: öğrenci dakikada 5 / günde 150 soru · uzman 10 / 600 · yönetici 20 / 2000; giriş denemesi IP başına
15 dakikada 10.

## Kayıtlar

| Ne | Nerede (🔴 TITAN) |
|---|---|
| Kapı (girişler, soru süreleri — soru metni YOK) | `~/fbe-rag/proje/loglar/web_kapi.log` |
| Motor (süre, kapsam dışı, hata — soru metni YOK) | `~/fbe-rag/proje/loglar/web_motor.log` |
| Funnel | `~/fbe-rag/tailscale2/tailscaled.log` |
| **Soru / geri bildirim / değerlendirme kayıtları** | `~/.fbe_kapi/kayitlar.sqlite3` (yalnızca sahibi okur) |

Kayıt kuralı (aydınlatma metni onaylanana kadar): **öğrenci** kodlarında soru, cevap ve yorum METNİ yazılmaz (yalnızca
süre, kapsam dışı vb. sayılar ve kaynak kimlikleri); **uzman/yönetici** kodlarında her şey yazılır, önce kimlik no,
e-posta, telefon ve 8+ haneli sayılar maskelenir.

Yedek almak (🔴 TITAN; site açıkken de güvenli):
```bash
mkdir -p ~/fbe-rag/yedek_web && sqlite3 ~/.fbe_kapi/kayitlar.sqlite3 ".backup '$HOME/fbe-rag/yedek_web/kayitlar_$(date +%F).sqlite3'"
```
(`sqlite3` komutu yoksa: `python3 -c "import sqlite3,os; s=sqlite3.connect(os.path.expanduser('~/.fbe_kapi/kayitlar.sqlite3')); s.backup(sqlite3.connect(os.path.expanduser('~/fbe-rag/yedek_web/kayitlar.sqlite3')))"`)

## Dışa aktarma, sızıntı kontrolü ve puanlayıcı uyumu

Site açıkken yapılır; hiçbir şeyi durdurmaya ya da başlatmaya gerek yok (veritabanı salt okunur açılır, sızıntı
kontrolü sitenin zaten kullandığı bge-m3'ü birkaç saniye kullanır; ölçüm değildir).

1. 🔴 **TITAN** (proje klasörü, venv açık):
   ```bash
   python web/disa_aktar.py --sizinti            # ekip denemelerini çıkarmak için: --haric y01,y02
   ```
   Sonda: `BİTTİ: … soru, … değerlendirme (… test, … serbest), … ince ayar adayı, … eksik, … elenen`
   Çıktı `~/.fbe_kapi/disa_aktarim/<yyyymmdd-hhmm>/` (proje klasörünün ve GitHub'ın dışında).
2. 🖥️ **MAC** (proje klasörü): `bash web/disa_aktarim_al.sh` → sonda `ALINDI: …`
   (`veri/web_disa_aktarim/` içine; .gitignore'da, `sunucuya_gonder.sh` geri göndermez)
3. 🖥️ **MAC**: `python3 web/uyum.py` → sonda `SONUÇ: … çift, 3 sınıf κ=…`; rapor `uyum_raporu.md`.

| Dosya | Ne işe yarar | Kime |
|---|---|---|
| `ozet.md` | kullanım, oranlar, 👍/👎, memur ilerlemesi, sürümler, adaylar, sızıntı listesi | Arda / rapor |
| `degerlendirmeler.csv` / `.jsonl` | her değerlendirme (Excel'de doğrudan açılır: `;` ayraç, Türkçe karakter) | Arda / ana sohbet |
| `uyum_raporu.md` | memur ↔ Claude kör puanı (D41a) kappa, karışıklık tablosu, **anlaşmazlıklar** | ana sohbet |
| `ft_adaylari.jsonl` | `src/11_ft_baglam.py --girdi` biçiminde ince ayar adayları (yalnızca serbest sorular) | ana sohbet (F2) |
| `ft_eksik.jsonl` / `ft_elenenler.jsonl` | "doğrusu" boş kalanlar / sızıntı ya da tekrar nedeniyle elenenler | kontrol |

Kurallar: test soruları (geliştirme kümesi) **asla** ince ayar adayı olmaz. Memurun "doğrusu" eğitime doğrudan girmez,
cevap yazarına `not` alanında kılavuz olur. Sızıntı: geliştirme + kilitli kümenin bütün ifadeleriyle bge-m3 kosinüsü
≥ 0,85 elenir, 0,80–0,85 "sınırda" (gözle bakılır); kilitli kümeyle eşleşmede metin yazılmaz.

Uyum yalnızca **aynı cevap metnini** puanlayan çiftlerde hesaplanır. Canlı cevap D41a'dakinden farklıysa (talimattaki
"bugünün tarihi" değiştiği için olabilir): `python3 web/uyum.py --kor-paket` → `kor_paket/` klasörü ana sohbete gider,
kör puanlayıcılar aynı ölçütle `puan*.json` yazar → `python3 web/uyum.py --kor-puan <o klasör>`.

## Sorun giderme

| Gördüğün | Sebep / yapılacak |
|---|---|
| Site hiç açılmıyor | Funnel ya da kapı kapalı → `funnel_baslat.sh`, `kapi_baslat.sh` |
| Giriş sayfası açılıyor ama "bakımda" | Motor ya da model sunucuları kapalı → `llama/baslat.sh`, `sunucu/web/baslat.sh` |
| "Kod geçersiz" | Kod yanlış ya da iptal edilmiş → `kod_yonet.py listele` |
| "Çok fazla deneme" | O IP'den 15 dk'da 10 yanlış giriş; bekleyince açılır (kapıyı yeniden başlatmak da sıfırlar) |
| Funnel bir süre sonra düştü | Tailscale panelinde `fbe-demo` için "Disable key expiry" yapıldı mı? |
| `Kapı başlarken kapandı` | Altında kaydın son satırları yazar; ayrıntı `loglar/web_kapi.log` |

## Atıf önizleme kartı

Cevap bitince [n]'e basmak, parça metnini cevaptaki cümlenin dayandığı yer **sarıyla işaretli** olarak açar
(masaüstünde atıfın altında, telefonda alttan). Eşleşmeyi kapı hesaplar (`web/vurgu.py`, v1): atıfın kapsadığı
cevap cümleleri, YALNIZCA o parçanın cümleleriyle, aramanın kelime ayıklayıcısı (`rag_ortak.tokenler`) üzerinden
karşılaştırılır; örtüşme zayıfsa işaret konmaz ve kart "birebir karşılığı işaretlenemedi" der. Uzman kodunda
eşleşme puanı da yazar. Parça metni artık öğrenciye de gider (Enstitü'nün kamuya açık metni). Gerçek cevaplarda
30–40 örnekle elle kontrol edilip eşik (`GUCLU_SKOR`) ayarlanacak.

## Sahne arkası verisi

Motor her soru için aramanın iç adımlarını da gönderir (`sahne` olayı): sözlükle genişletilen ifadeler, reranker
öncesi/sonrası 10 aday ve puanları (eski duyuru cezası dahil), her adayın akıbeti (modele gitti / dinamik kesmeyle
atıldı / ilk 5'in dışında kaldı / eşik altı), eşik ve kesme sınırı, aşama süreleri (embedding, arama, reranker,
okuma, yazma). Yalnızca uzman/yönetici koduna gider; öğrenciye gitmez. Kayıtlara (`sorular.sahne`) **metinsiz**
özeti herkes için yazılır (öğrencide sözlük eşleşmeleri yalnızca sayı olarak). Süre dökümü `ozet.md`'de.

Ekranda: uzman/yönetici koduyla cevabın altındaki **"Sahne arkası"** kutusu (açık/kapalı tercihi tarayıcıda
hatırlanır): süre çubuğu, sözlük eşleşmeleri, 10 adaylık tablo (reranker sırası, arama sırasından değişim, puan
şeridinde kapsam eşiği ve kesme sınırı, her adayın akıbeti, "Metni gör").

Elle bakmak (🔴 TITAN, motor kapalıyken — 8080 tek yuvalı): `python src/web/garson.py "vizeye giremedim"` → cevabın
altında aday tablosu ve süreler.

## Doğrulama testi (ana sohbet `06_sor.py` / `rag_ortak.py`'yi değiştirdiyse)

**🔴 TITAN** — sunucular açık, motor kapalı (`bash sunucu/web/durdur.sh`):
```bash
cd ~/fbe-rag/proje && source .venv/bin/activate && python src/web/eslik_testi.py
```
~1 dk; sonda `SONUÇ: 25/25 soru birebir aynı — garson cevapla()'yı değiştirmiyor.`

## Mac'te geliştirme (isteğe bağlı)

Canlı siteye dokunmadan Mac'te denemek için: **🖥️ MAC** `bash web/baslat_mac.sh` → http://localhost:8000
(tünelle Titan'daki motoru kullanır) · kapatmak: `bash web/durdur_mac.sh`
Mac'teki kodlar Titan'dakilerden ayrıdır; Mac'te bir kez: `source .venv/bin/activate && python web/kod_yonet.py ekle --ad "Arda (Mac)" --rol yonetici`
