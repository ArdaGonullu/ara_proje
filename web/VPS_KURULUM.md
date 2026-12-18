# chat.hilab.yildiz.edu.tr — VPS kurulum notu

**Kısaca:** VPS'e kod taşınmaz. Uygulama (web arayüzü, kayıtlar) ve modeller **node2 (Titan)** üzerinde çalışır,
çünkü modeller GPU'da. Site node2'de Tailscale üzerinden **http://100.67.25.37:8000** adresinde açık (lab'ın
Tailscale ağındaki cihazlardan doğrudan denenebilir). VPS yalnızca **ön kapıdır** ve üç şey yapması yeter:

1. `chat.hilab.yildiz.edu.tr` için **HTTPS sertifikası**,
2. gelen isteği **http://100.67.25.37:8000**'e iletmek (`Host` başlığı değiştirilmeden; `X-Forwarded-For` ve
   `X-Forwarded-Proto` eklenerek),
3. **tamponlamayı kapatmak**: cevaplar kelime kelime akarak geliyor (SSE).

Bunu hangi araçla yaptığınız fark etmez (nginx, Caddy, mevcut bir kurulum…). Aşağıda örnek olarak Caddy
(en kısa yol: sertifikayı kendisi alır) ve nginx ayarı var.

```
Ziyaretçi ──https──▶ VPS: Caddy (sertifika + yönlendirme)
                       │  lab Tailscale ağı (şifreli)
                       ▼
              node2 100.67.25.37:8000  kapı (giriş kodu, hız sınırı, kayıt)
                       │  127.0.0.1
                       ▼
              motor :8090 → model sunucuları :8080–8082 (GPU, yalnızca 127.0.0.1)
```

Güvenlik: node2 internete hiçbir port açmaz; kapı yalnızca Tailscale ağından gelen bağlantıyı kabul eder. Site
davet koduyla açılır; arama motorlarına kapalıdır (noindex).

---

## 0. Ön kontroller (VPS'te)

```bash
# a) Alan adı bu VPS'i gösteriyor mu? İki satır aynı IP olmalı.
getent hosts chat.hilab.yildiz.edu.tr
curl -4 -s https://ifconfig.me; echo

# b) VPS lab'ın Tailscale ağında mı? node2 listede görünmeli.
tailscale status | grep -i node2

# c) 80/443 boş mu? Çıktı boşsa boş. (nginx/apache varsa aşağıdaki nginx bölümüne bakın.)
sudo ss -ltnp '( sport = :80 or sport = :443 )'
```

VPS Tailscale'de değilse: `curl -fsSL https://tailscale.com/install.sh | sh` → `sudo tailscale up` (lab hesabıyla).

## 1. VPS'ten node2'ye erişim testi

```bash
curl -s -o /dev/null -w '%{http_code}\n' http://100.67.25.37:8000/giris
```

- `200` → hazır.
- `403` → VPS'in adresi node2'de izinli değil (Arda).
- Zaman aşımı → Tailscale bağlantısı ya da node2'de kapı kapalı.

## 2. Caddy kurulumu (Debian/Ubuntu; resmî depo)

```bash
sudo apt install -y debian-keyring debian-archive-keyring apt-transport-https curl
curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' | sudo gpg --dearmor -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt' | sudo tee /etc/apt/sources.list.d/caddy-stable.list
sudo chmod o+r /usr/share/keyrings/caddy-stable-archive-keyring.gpg
sudo chmod o+r /etc/apt/sources.list.d/caddy-stable.list
sudo apt update && sudo apt install -y caddy
```

Paket Caddy'yi systemd servisi olarak kurar ve başlatır.

## 3. Ayar

`/etc/caddy/Caddyfile` dosyasının içeriğini bununla değiştirin:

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

- `flush_interval -1`: cevaplar kelime kelime aktığı için (SSE) tamponlamayı kapatır.
- `Host`, `X-Forwarded-For` ve `X-Forwarded-Proto` başlıklarını Caddy kendiliğinden iletir. Node2 bunlara
  yalnızca VPS'ten geldiklerinde güvenir (gerçek ziyaretçi IP'si ve "Secure" çerez için).

Sonra:

```bash
sudo systemctl reload caddy
sudo journalctl -u caddy --no-pager -n 30 | grep -iE "certificate obtained|error"
```

İlk açılışta Let's Encrypt sertifikası alınır. `certificate obtained successfully` görülmeli. Bunun için 80
ve 443 portları dışarıya açık olmalı (bulut güvenlik grubu / `ufw`).

## 4. Test

```bash
curl -sI https://chat.hilab.yildiz.edu.tr/giris | head -1     # HTTP/2 200
```

Tarayıcıda https://chat.hilab.yildiz.edu.tr → giriş sayfası → davet kodu → bir soru sorun. Cevap kelime
kelime akmalı, tek seferde gelmemeli.

## Sorun giderme

| Belirti | Anlamı / çözüm |
|---|---|
| `502 Bad Gateway` | node2'ye ulaşılamıyor: Tailscale bağlantısı ya da node2'de kapı kapalı (Arda) |
| Düz "Erişim yok." yazısı (403) | VPS'in adresi node2'de izinli değil (Arda) |
| Sayfa "Bakımda" diyor | node2'de model ölçümü yapılıyor; ölçüm sırasında site bilerek kapatılıyor |
| Sertifika alınamıyor | DNS bu VPS'i göstermiyor ya da 80/443 dışarıya kapalı |
| Cevap tek seferde geliyor | `flush_interval -1` satırı eksik (nginx'te `proxy_buffering off`) |
| Giriş "izin yok" diyor | `Host` başlığı değiştiriliyor (Caddy'de varsayılan doğru; nginx'te `proxy_set_header Host $host`) |

Geri almak için: `sudo systemctl stop caddy` (node2 etkilenmez).

---

## VPS'te nginx zaten varsa (Caddy yerine)

`/etc/nginx/sites-available/chat.hilab.yildiz.edu.tr`:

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
        proxy_buffering off;          # SSE: cevap akarak gelsin
        proxy_cache off;
        proxy_read_timeout 300s;
        add_header X-Robots-Tag "noindex, nofollow" always;
    }
}
```

```bash
sudo ln -s /etc/nginx/sites-available/chat.hilab.yildiz.edu.tr /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
sudo certbot --nginx -d chat.hilab.yildiz.edu.tr      # HTTPS + 80→443 yönlendirmesi
```

---

## node2 tarafı (Arda yapar; bilgi için)

`~/.fbe_kapi/yayin.env`:

```bash
KAPI_TAILNET_ADRESI=100.67.25.37      # node2'nin Tailscale adresi: kapı bunu da dinler
KAPI_IZINLI=100.64.0.0/10             # yalnızca Tailscale ağından bağlantı (internet değil)
KAPI_GUVENILIR=<VPS'in Tailscale IPv4'ü>  # ziyaretçi IP'si / https başlıklarına yalnızca VPS'ten güvenilir
```

Sonra `bash sunucu/web/kapi_durdur.sh && bash sunucu/web/kapi_baslat.sh`. Ayrıntılar: `web/CALISTIRMA.md`.
