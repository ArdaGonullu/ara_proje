# chat.hilab.yildiz.edu.tr — canlıya alma notu

**Kime:** Doç. Dr. Hamza Osman İlhan (ve kullanıyorsanız yapay zekâ asistanınız)
**Hazırlayan:** Arda Gönüllü — BLM3010, Fen Bilimleri Enstitüsü mevzuatı soru-cevap sistemi
**Durum:** 10.12.2026

> **Asistan için:** Bu dosya tek başına yeterli bağlamı verir. İş yalnızca **VPS** (ve gerekirse Tailscale yönetim
> paneli) üzerinde yapılır; **node2'de hiçbir şeyi değiştirmeyin, durdurmayın, yeniden başlatmayın** (bkz. §5).
> Her adımın sonunda "beklenen çıktı" ile karşılaştırın; tutmazsa §6'daki tabloya bakın, çözülmezse durup
> Arda'ya bildirin.

---

## 1. Kısaca

- Uygulama ve modeller **node2 (Titan)** üzerinde çalışıyor. Modeller GPU'da olduğu için orada kalması gerekiyor;
  **VPS'e kod taşınmayacak**.
- Site node2'de **Tailscale adresi üzerinden açık: `http://100.67.25.37:8000`**. Yalnızca lab'ın Tailscale
  ağından erişilebilir, internete açık değil.
- VPS'in görevi yalnızca **ön kapı** olmak: `chat.hilab.yildiz.edu.tr` için HTTPS sertifikası + isteği node2'ye
  iletmek.

```
Ziyaretçi ──https──▶ VPS: reverse proxy (sertifika + yönlendirme)
                       │  lab Tailscale ağı (şifreli)
                       ▼
              node2 100.67.25.37:8000   "kapı": giriş kodu, hız sınırı, kayıt, sayfalar
                       │  yalnızca 127.0.0.1
                       ▼
              motor :8090 → model sunucuları :8080–8082 (llama.cpp, GPU)
```

## 2. Siteyi denemek (VPS kurulmadan önce de olur)

1. Lab Tailscale ağındaki bir bilgisayardan tarayıcıda `http://100.67.25.37:8000` adresini açın.
2. Giriş kodunuz size **ayrıca** iletildi (bu dosyada yok). Kod kişiye özel; başkasıyla paylaşmayın, kayıtlarda
   hangi kodun ne sorduğu görülür.
3. Yönetici kodunda şunlar da görünür:
   - her cevabın üstünde model, süre ve uygunluk puanları;
   - **"Sahne arkası"** kutusu: arama sözlüğü, 10 aday parça, reranker puanları, eşik ve kesme kararları;
   - sağda **değerlendirme paneli** (D/K/Y/U/R) ve **"Test sorularını değerlendirin"** kartı (geliştirme
     kümesinden 157 soru).
4. Cevaptaki [1], [2] gibi numaralara basınca kaynak metinde dayanılan cümle işaretli olarak açılır.

## 3. Yapılacaklar (VPS tarafı)

### 3.1 VPS node2'ye ulaşabiliyor mu?

VPS'te:

```bash
tailscale status | grep -i node2          # node2 listede görünmeli
curl -s -m 5 -o /dev/null -w '%{http_code}\n' http://100.67.25.37:8000/giris
```

**Beklenen:** `200`.

- `403` → node2 bu adresi kabul etmiyor (Arda'ya bildirin).
- `000` (zaman aşımı) → büyük olasılıkla Tailscale erişim kuralları 8000 portuna izin vermiyor; §3.2'ye geçin.

VPS Tailscale'de değilse: `curl -fsSL https://tailscale.com/install.sh | sh` ve ardından `sudo tailscale up`
(lab hesabıyla).

### 3.2 (Gerekirse) Tailscale erişim kuralı

Yalnızca §3.1 zaman aşımı verdiyse ve tailnet politikası varsayılan değilse (Admin console → Access controls),
VPS'ten node2'nin 8000 portuna izin veren bir kural ekleyin. Kendi bilgisayarınızdan denemek için kendi
cihazınızı da ekleyebilirsiniz. Örnek (grants söz dizimi; adları/etiketleri kendi politikanıza göre uyarlayın):

```json
{
  "src": ["<VPS'in Tailscale IP'si ya da etiketi>"],
  "dst": ["100.67.25.37"],
  "ip":  ["tcp:8000"]
}
```

### 3.3 Reverse proxy

Hangi aracı kullandığınız fark etmez. Şartlar:

1. `chat.hilab.yildiz.edu.tr` için **HTTPS** (Let's Encrypt).
2. İstek **`http://100.67.25.37:8000`**'e iletilir:
   - **`Host` başlığı değiştirilmeden** (değişirse giriş "izin yok" der: sahte siteye karşı koruma);
   - **`X-Forwarded-For` ve `X-Forwarded-Proto`** eklenerek.
3. **Tamponlama kapalı:** cevaplar kelime kelime akıyor (Server-Sent Events). Tamponlanırsa cevap tek seferde ve
   geç gelir.

**Seçenek A: Caddy** (en kısası; sertifikayı kendisi alır, başlıkları kendisi ekler)

```bash
sudo apt install -y debian-keyring debian-archive-keyring apt-transport-https curl
curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' | sudo gpg --dearmor -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt' | sudo tee /etc/apt/sources.list.d/caddy-stable.list
sudo chmod o+r /usr/share/keyrings/caddy-stable-archive-keyring.gpg /etc/apt/sources.list.d/caddy-stable.list
sudo apt update && sudo apt install -y caddy
```

`/etc/caddy/Caddyfile`:

```caddyfile
chat.hilab.yildiz.edu.tr {
	reverse_proxy 100.67.25.37:8000 {
		flush_interval -1
	}
	header {
		Strict-Transport-Security "max-age=31536000"
		X-Robots-Tag "noindex, nofollow"
		-Server
	}
}
```

```bash
sudo systemctl reload caddy
sudo journalctl -u caddy --no-pager -n 30 | grep -iE "certificate obtained|error"
```

**Beklenen:** `certificate obtained successfully`. 80 ve 443 portları dışarıya açık olmalı.

**Seçenek B: nginx** (VPS'te zaten varsa)

```nginx
server {
    listen 80;
    server_name chat.hilab.yildiz.edu.tr;
    location / {
        proxy_pass http://100.67.25.37:8000;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_buffering off;
        proxy_cache off;
        proxy_read_timeout 300s;
        add_header X-Robots-Tag "noindex, nofollow" always;
    }
}
```

```bash
sudo nginx -t && sudo systemctl reload nginx
sudo certbot --nginx -d chat.hilab.yildiz.edu.tr
```

### 3.4 Test

```bash
curl -sI https://chat.hilab.yildiz.edu.tr/giris | head -1      # beklenen: HTTP/2 200 (nginx'te HTTP/1.1 200)
```

Tarayıcıda `https://chat.hilab.yildiz.edu.tr` → giriş → kod → bir soru. Cevap **kelime kelime akmalı**.

### 3.5 Bitince Arda'ya bildirin

Arda node2'de VPS'in Tailscale adresini "güvenilir aracı" olarak ekleyecek. Böylece kayıtlara ve giriş hız
sınırına ziyaretçinin gerçek IP'si girer; aksi hâlde herkes VPS'in IP'si sayılır ve giriş sınırı (15 dakikada
10 deneme) bütün ziyaretçiler için ortak işler. Adresi Arda node2'den görebilir; ayrıca bir şey göndermeniz
gerekmez.

## 4. Geri alma

- Caddy: `sudo systemctl stop caddy`.
- nginx: siteyi `sites-enabled`'dan kaldırıp `sudo systemctl reload nginx`.

node2 bundan etkilenmez.

## 5. node2 ile ilgili kurallar (asistan için önemli)

- node2 ortak lab sunucusudur. **Bu iş için node2'de hiçbir değişiklik gerekmez.** Sistem paketi kurmayın,
  güncelleme yapmayın, güvenlik duvarı ya da Tailscale ayarına dokunmayın.
- node2'deki süreçler (model sunucuları, motor, kapı) Arda'nındır. Durdurmayın, yeniden başlatmayın.
- Model sunucuları bilerek yalnızca `127.0.0.1`'de çalışır. node2'de 8000 dışında port açılmaz.
- Tailscale Funnel ile açılmış eski bir deneme adresi Arda'nın kendi hesabında çalışıyor. Yeni adres
  çalışınca Arda kapatacak; ona dokunmayın.

## 6. Sorun giderme

| Belirti | Anlamı / çözüm |
|---|---|
| `curl` 000 / zaman aşımı (VPS → node2) | Tailscale erişim kuralı (§3.2) ya da VPS Tailscale'de değil |
| Düz "Erişim yok." (403) | node2 bu Tailscale adresini kabul etmiyor → Arda |
| `502 Bad Gateway` | node2'de kapı çalışmıyor ya da Tailscale bağlantısı yok → Arda |
| Sayfa "Bakımda" diyor | node2'de model ölçümü yapılıyor; ölçüm sırasında site bilerek kapatılır |
| Giriş "izin yok" | `Host` başlığı değiştiriliyor (nginx: `proxy_set_header Host $host`) |
| Cevap tek seferde geliyor | Tamponlama açık (Caddy: `flush_interval -1`, nginx: `proxy_buffering off`) |
| Sertifika alınamıyor | DNS bu VPS'i göstermiyor ya da 80/443 dışarıya kapalı |

## 7. Bilinen durumlar ve sıradakiler (Arda)

- **Site henüz 7/24 değil.** node2 yeniden başlarsa servisler elle açılıyor. Kalıcı servis (systemd) hazırlanacak;
  bunun için node2'de bir kez `sudo loginctl enable-linger hi-lab-titan` gerekiyor, sizin onayınızla yapılır.
- **Gerçek öğrencilere açmadan önce:** KVKK aydınlatma metni ve memur kullanım notu hazırlanacak. Şu an site
  yalnızca davet koduyla açılıyor ve öğrenci kodlarında soru metni kaydedilmiyor.
- Sistem ince ayar öncesi son ölçülen düzende çalışıyor: Gemma 4 E4B QAT + RAG. Geliştirme kümesinde kör
  puanlama: ~%83.
