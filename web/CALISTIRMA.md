# Demo sitesi — çalıştırma rehberi

Öğrenci arayüzünü sıfırdan açıp kapatma adımları. Her komutun hangi makinede çalıştığı yazılıdır:
**🖥️ MAC** (komut satırı `ardagonullu@…`) · **🔴 TITAN** (komut satırı `hi-lab-titan@node2`).

## Nasıl çalışıyor?

```
Tarayıcı ──▶ Kapı (🖥️ Mac, http://localhost:8000)          web/kapi.py + web/statik/
               │  SSH tüneli (Mac localhost:8090 → Titan 127.0.0.1:8090)
               ▼
             Motor API (🔴 Titan, yalnızca 127.0.0.1:8090)   src/web/api.py + src/web/garson.py
               ▼
             cevapla()  ──▶  8080 sohbet · 8081 embedding · 8082 reranker   (~/fbe-rag/llama/baslat.sh)
```

- Titan'da dışarıya açık hiçbir kapı yok; Mac motora yalnızca şifreli SSH tüneliyle ulaşır.
- Motor, ölçümlerde kullanılan `cevapla()`'yı değiştirmeden çalıştırır (`src/web/eslik_testi.py` bunu doğrular).
- **Kural:** Ölçüm ve test sırasında web kapalı olmalı (önce aşağıdaki "Kapatma" adımları).

## Başlatma

**1) 🖥️ MAC** — kodda değişiklik yaptıysan önce Titan'a gönder (yoksa ilk satırı atla), sonra bağlan:
```bash
cd ~/Downloads/"ara proje deneme" && ./sunucuya_gonder.sh
ssh titan
```

**2) 🔴 TITAN** — model sunucuları ve motor:
```bash
cd ~/fbe-rag/proje && source .venv/bin/activate
nvidia-smi
~/fbe-rag/llama/baslat.sh
bash sunucu/web/baslat.sh
exit
```
- `nvidia-smi`: Processes kısmında Xorg ve gnome-shell dışında bir şey varsa GPU başkası tarafından kullanılıyor → **dur**.
- `baslat.sh` → "Sohbet / Embedding / Reranker sunucusu başlatıldı" (ya da "zaten çalışıyor").
- `sunucu/web/baslat.sh` → `Motor API başlatıldı: http://127.0.0.1:8090 …`
- `exit` sonrası komut satırı `ardagonullu@…` olmalı (Mac'e döndün).

**3) 🖥️ MAC** — tünel ve kapı:
```bash
cd ~/Downloads/"ara proje deneme" && bash web/baslat_mac.sh
```
Görmen gereken:
```
Tünel açıldı: localhost:8090 → Titan 127.0.0.1:8090
Kapı hazır: http://localhost:8000
Motor durumu: {"hazir":true,...}
```
`"hazir":false` ise modeller hâlâ yükleniyordur; ~30 sn bekle.

**4)** Tarayıcıda **http://localhost:8000**

## Kapatma (ters sıra)

**🖥️ MAC**
```bash
cd ~/Downloads/"ara proje deneme" && bash web/durdur_mac.sh
ssh titan
```
→ `Kapı durduruldu` ve `Tünel kapalı (8090'ı dinleyen yok)`

**🔴 TITAN**
```bash
cd ~/fbe-rag/proje && bash sunucu/web/durdur.sh && ~/fbe-rag/llama/durdur.sh
exit
```
→ `Motor API durduruldu` ve üç "durduruldu" satırı

## Bakım ekranını denemek (Titan'da motor açıkken)

**🖥️ MAC**
```bash
bash web/durdur_mac.sh tunel     # yalnızca tüneli kapatır → sayfayı yenile: bakım ekranı
bash web/baslat_mac.sh           # tüneli geri açar ("Kapı zaten çalışıyor") → "Şimdi yeniden dene"
```

## Elektrik kesintisinden sonra

Titan kapanınca her şey kapanır. Titan açılınca "Başlatma" adımlarını aynen tekrarla.

## Sorun giderme

| Gördüğün | Sebep / yapılacak |
|---|---|
| `Tünel açılamadı` | Mac'te misin? Tailscale açık mı? `ssh titan` çalışıyor mu? |
| `Bu betik 🖥️ MAC içindir` | Mac betiğini Titan'da çalıştırdın → `exit` ile Mac'e dön |
| Sayfa hep bakım ekranında | Titan'da 2. adım yapılmamış; motor ya da model sunucuları kapalı |
| `fastapi/uvicorn kurulu değil` (Titan) | `source .venv/bin/activate && pip install -r requirements-web.txt` |
| `Paketler eksik` (Mac) | `source .venv/bin/activate && pip install -r web/requirements-kapi.txt` |
| `Kapı başlarken kapandı` | Altında kaydın son satırları yazar; ayrıntı `loglar/kapi.log` |
| Motor sorunları | 🔴 Titan'da `tail -30 ~/fbe-rag/proje/loglar/web_motor.log` |

## Doğrulama testi (kod değiştiyse)

Ana sohbette `06_sor.py` ya da `rag_ortak.py` değiştiyse garsonun hâlâ birebir aynı çalıştığını doğrula
(🔴 TITAN, sunucular açık, web kapalı):
```bash
cd ~/fbe-rag/proje && source .venv/bin/activate
python src/web/eslik_testi.py
```
~1 dk sürer; en sonda `SONUÇ: 25/25 soru birebir aynı — garson cevapla()'yı değiştirmiyor.` görülmeli.
