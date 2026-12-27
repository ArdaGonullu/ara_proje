# KVKK aydınlatma metni — TASLAK

> **23.12.2026:** Bu eski taslaktır (öğrenci metni kaydedilmiyordu). Güncel metin: `web/statik_yeni/aydinlatma.html`; boş bilgiler
> `web/aydinlatma_bilgi.json` dosyasına yazılınca sayfa kendiliğinden yayına girer.

> **Durum:** Taslak, onaylanmadı. Metin sitenin **bugün gerçekte** neyi kaydettiğine göre yazıldı (10.12.2026,
> `web/kayit.py`, `web/kapi.py`). `[köşeli parantez]` içindeki yerler danışman / Enstitü / YTÜ KVKK birimi
> tarafından karar verilecek. Hazırlayan hukukçu değildir; yayımlamadan önce YTÜ'nün KVKK birimine
> gösterilmelidir. Onaylanınca sitede ayrı bir sayfa olarak yayımlanır ve giriş sayfasından bağlantı verilir.

---

## FBE Mevzuat Asistanı (deneme sürümü) — Kişisel Verilerin İşlenmesine İlişkin Aydınlatma Metni

**Veri sorumlusu:** [Yıldız Teknik Üniversitesi — birim adı / adres]
**Başvuru:** [e-posta adresi]

### 1. Hizmet hakkında

FBE Mevzuat Asistanı, Yıldız Teknik Üniversitesi Fen Bilimleri Enstitüsü'nün yayımladığı mevzuat ve duyurulara
dayanarak soruları yanıtlamaya çalışan **deneme sürümünde** bir yapay zekâ uygulamasıdır. [BLM3010 projesi
kapsamında, danışman: Doç. Dr. Hamza Osman İlhan.] Hizmete yalnızca kişiye özel davet koduyla girilebilir.

Sorularınız **Üniversitenin kendi sunucusunda çalışan bir modelle** yanıtlanır. Sorular ve cevaplar herhangi bir
dış yapay zekâ hizmetine (yurt içi ya da yurt dışı) gönderilmez. Sitede reklam, analiz ya da izleme çerezi ve
üçüncü taraf hizmeti (ör. dış yazı tipi sunucusu) kullanılmaz.

### 2. Hangi veriler işlenir?

**Tüm kullanıcılar için:**

- **Davet kodu kimliği** (ör. "o01") ve kodun kime verildiğini gösteren liste (ad-soyad ya da birim). Kodun
  kendisi düz metin olarak saklanmaz; yalnızca doğrulama için tek yönlü özeti tutulur.
- **IP adresi:** sunucu erişim kayıtlarında (istek zamanı, IP adresi, açılan sayfa; soru metni değil) ve giriş
  denemesi kayıtlarında. Kötüye kullanımı önlemek için kısa süreli olarak bellekte (hız sınırı) de tutulur.
- **Oturum çerezi:** giriş yaptığınızı hatırlamak için; [30 gün] geçerlidir. Hizmetin çalışması için zorunludur.
  Tema ve yazı boyutu gibi tercihler yalnızca tarayıcınızda tutulur, sunucuya gönderilmez.
- **Her soruya ait teknik kayıt:** zaman, kod kimliği, rol, yanıt süreleri, cevapta kullanılan kaynak parçaların
  kimlikleri ve uygunluk puanları, sistem sürümü, cevabın kapsam dışı / kısaltılmış olup olmadığı; varsa 👍/👎 oyu.

**Öğrenci kodlarında:** sorunuzun metni, cevabın metni ve yorumunuz **kaydedilmez**. Yalnızca yukarıdaki teknik
kayıt tutulur.

**Enstitü personeli ve proje ekibi kodlarında (uzman / yönetici):** ayrıca soru ve cevap metinleri, cevaplara
verdiğiniz değerlendirmeler (değerlendirme kodu, "doğrusu şöyle olmalı" açıklaması, notlar) ve yorumlar
kaydedilir. Bu metinlerdeki e-posta adresleri, telefon numaraları, T.C. kimlik numaraları ve uzun sayı dizileri
kayıttan önce **otomatik olarak maskelenir**. Kişisel bilgi yazmamanız rica edilir.

### 3. Hangi amaçlarla?

- Hizmetin sunulması ve güvenliği (giriş, kötüye kullanımın ve aşırı yüklenmenin önlenmesi),
- cevap kalitesinin ölçülmesi ve sistemin geliştirilmesi,
- Enstitü personelinin değerlendirmeleri kullanılarak modelin iyileştirilmesi (ince ayar). Bu amaçla yalnızca
  maskelenmiş ve kod kimliğinden ayrılmış metinler kullanılır,
- projenin bilimsel raporlanması (yalnızca toplu / anonim sonuçlar).

### 4. Hukuki sebep

[YTÜ KVKK birimi belirleyecek. Seçenekler: açık rıza (giriş sayfasında onay kutusu); KVKK m. 5/2 kapsamında
meşru menfaat ya da hizmetin sunulması; KVKK m. 28 kapsamında anonimleştirilmiş verilerle bilimsel araştırma.]

### 5. Nerede tutulur, kimlere aktarılır?

Veriler Yıldız Teknik Üniversitesi'nin [HiLab] sunucularında tutulur: uygulama ve kayıtlar laboratuvar
sunucusunda, `chat.hilab.yildiz.edu.tr` adresinin ön sunucusunda (VPS) yalnızca erişim kayıtları. Sunucular
arasındaki bağlantı şifrelidir. Veriler üçüncü kişilerle paylaşılmaz, satılmaz.
[Hukuki inceleme notu: sunucular arası şifreli bağlantı Tailscale ile kurulur; doğrudan bağlantı kurulamadığında
şifreli trafik Tailscale'in aktarma sunucularından geçebilir. İçerik uçtan uca şifreli olsa da yurt dışı aktarım
açısından değerlendirilmesi önerilir.]

### 6. Ne kadar süre saklanır?

- Sunucu erişim kayıtları (IP adresleri): [30 gün]
- Soru kayıtları ve değerlendirmeler: [proje sonuna kadar, en geç GG.AA.YYYY]; sonra silinir ya da
  anonimleştirilir.
- Davet kodu listesi: kod iptal edildiğinde ya da proje bitince silinir.

### 7. Haklarınız

KVKK m. 11 uyarınca; verilerinizin işlenip işlenmediğini öğrenme, bilgi talep etme, düzeltilmesini ya da
silinmesini isteme, itiraz etme ve diğer haklarınızı [e-posta adresi] üzerinden kullanabilirsiniz. Davet kodu
kimliğinizi belirtirseniz kayıtlarınız bulunup silinebilir.

---

## Ekip için: metnin doğru kalması için yapılacaklar (teknik)

Metin yayımlanmadan önce şunların tamamlanması gerekiyor:

1. **Erişim kaydı saklama süresi:** `loglar/web_kapi.log` şu an süresiz büyüyor (her istekte IP). Metinde yazılan
   süre kadar (ör. 30 gün) tutacak bir döndürme (bekçiye eklenebilir) gerekli. VPS'teki Caddy/nginx kayıtları için
   de aynı süre (hoca).
2. **Silme aracı:** kod kimliğine göre bir kişinin kayıtlarını silen komut
   (`kod_yonet.py` için bir `kayit-sil` alt komutu).
3. **Giriş sayfası:** aydınlatma metnine bağlantı. Hukuki sebep açık rıza olursa giriş sayfasına onay kutusu.
4. **Bakım sayfası:** "[Enstitü telefon / e-posta]" yer tutucusu hâlâ sitede; gerçek iletişim bilgisiyle
   doldurulmalı.
5. **Eski Funnel adresi** (Arda'nın Tailscale hesabı) gerçek kullanıcılara açılmadan önce kapatılmalı; metin
   yalnızca YTÜ sunucularını anlatıyor.
6. Gerçek öğrencilere açılmadan önce bu metin onaylanmış olmalı. Şu an site yalnızca davetle ve deneme
   amacıyla kullanılıyor.
