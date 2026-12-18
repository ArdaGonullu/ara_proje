# Web demosu — durum özeti (13.12.2026)

Web sohbetinde yapılanlar ve kalanlar. Ayrıntılar: `web/CALISTIRMA.md` (çalıştırma),
`web/ANA_SOHBET_NOTLARI.md` (ana sohbete taşınacak bulgular).

## ✅ Bitenler

| # | İş | Not |
|---|---|---|
| 1 | Garson API (`src/web/garson.py`) | `cevapla()`'yı değiştirmeden sarar; eşlik testi 25/25 birebir aynı |
| 2 | Kapı (`web/kapi.py`) | Kişiye özel davet kodları (öğrenci / uzman / yönetici), hız sınırı, CSP, oturum çerezi |
| 3 | Kayıt + maskeleme | Öğrenci kodunda soru/cevap metni kaydedilmez; uzman/yöneticide e-posta/telefon/TC/uzun sayı maskelenir |
| 4 | Memur (uzman) paneli | D/K/Y/U/R, kaynak işaretleme, "doğru parça", "doğrusu"; geliştirme kümesinden 157 test sorusu |
| 5 | Dışa aktarma + sızıntı | `disa_aktar.py` (ft adayları = `11_ft_baglam` girdi biçimi, sızıntı ≥ 0,85 elenir), `uyum.py` (memur ↔ Claude kappa, kör paket akışı) |
| 6 | Sahne arkası | Garson aramanın iç adımlarını izler (sözlük, 10 aday, reranker, eşik, dinamik kesme, aşama süreleri). Uzman ekranında karar adımları + puan şeridi + aday listesi. Eşlik testi bunu da doğruluyor |
| 7 | Atıf önizleme kartı | [n]'e basınca parçada dayanak cümle işaretli (`vurgu.py` v1, kelime örtüşmesi) |
| 8 | Canlıya alma | Kapı Titan'ın Tailscale adresinde (100.67.25.37:8000), yalnızca Tailscale ağından bağlantı kabul ediyor (`kapi_calistir.py`, `~/.fbe_kapi/yayin.env`). VPS'i hoca kurdu; **13.12'den beri https://chat.hilab.yildiz.edu.tr canlı** |
| 9 | Bekçi | Kullanıcı crontab'ı (sudo yok): açılışta her şeyi başlatır, 5 dk'da bir düşeni kaldırır. Kuruldu; canlı kapat-aç denemesi yapılmadı |
| 10 | Yazı tipleri | Google yerine sitenin kendisinden (KVKK); canlıda |
| 11 | Taslaklar | `MEMUR_KULLANIM_NOTU.md`, `KVKK_AYDINLATMA_TASLAK.md` (onay bekliyor) |

## ⚠️ İnce ayar çalışırken dikkat (ÖNEMLİ)

- **Ölçüm/deneyden önce mutlaka `bash sunucu/web/durdur.sh`**: BAKIM işareti koyar. Bekçi bu işaret yokken
  model sunucuları ≥ 5 dk kapalı kalırsa `llama/baslat.sh`'yi **kendisi çalıştırır** ve deneyin sunucusuyla
  çakışabilir. Bitince `bash sunucu/web/baslat.sh` (işareti kaldırır).
- Uzun süre her şeyi kapatmak gerekirse: `touch ~/.fbe_kapi/BEKCI_KAPALI` (geri: `rm …`).
- İnce ayarlı model `baslat.sh` ile 8080'de açılınca web onu **kendiliğinden** kullanır (model yolu web'de yazılı değil).
  Bekçi varsayılan modeli (`SOHBET_MODEL` verilmeden) başlatır → yeni model varsayılan yapılmalı.
- `06_sor.py` / `rag_ortak.py` değişirse: motor kapalıyken `python src/web/eslik_testi.py` → `SONUÇ: 25/25 … birebir aynı`.

## ⏳ Kalanlar

**A. VPS — ✅ tamamlandı (13.12)**
- Site https://chat.hilab.yildiz.edu.tr adresinde canlı (VPS: hilab-guzel-vps, Tailscale 100.69.130.112)
- VPS güvenilir aracı olarak tanımlandı → kayıtlarda ziyaretçinin gerçek IP'si görünüyor
- Eski Funnel adresi kapatıldı

**B. Küçük ama gerekli**
4. Bakım sayfasındaki "[Enstitü telefon / e-posta]" yer tutucusu → gerçek bilgi
5. Erişim kaydı döndürme (`web_kapi.log` süresiz büyüyor, IP içeriyor; KVKK metni 30 gün diyor)
6. Kod kimliğine göre kayıt silme komutu (KVKK silme talebi)
7. Giriş sayfasına aydınlatma metni bağlantısı (+ açık rıza seçilirse onay kutusu)
8. Memur kodlarının üretilip kullanım notuyla dağıtılması (kappa ve ince ayar verisi bunlardan gelecek)

**C. Ertelenen özellikler (isteğe bağlı)**
- Tarih rozeti, program düğmeleri (Tezli/Tezsiz/Doktora), içgörü panosu
- Vurgulamanın 30–40 gerçek cevapla elle kontrolü (eşik ayarı)
- Düşük güven notu (en iyi reranker puanı < 0 → yumuşak uyarı) — **karar bekliyor**
- .ics takvim, sesli soru

**D. Karar / onay bekleyenler (hoca, Enstitü)**
- KVKK taslağındaki yer tutucular (veri sorumlusu, hukuki sebep, saklama süreleri) + YTÜ KVKK birimi
- Memur notundaki iletişim satırı

## Ana sohbete taşınacaklar (özet; ayrıntı `ANA_SOHBET_NOTLARI.md`)
- Talimat sızdırma düzeltmesi (memur pilotundan önce)
- Arama kaçakları: "vizeye giremedim" (dayanak Usul ve Esaslar Md. 18 (3) ç), "kayıt dondurma" (Md. 42)
- Düşük reranker puanı ↔ yanlış cevap: < 0'da Y %26, ≥ 0'da %8 (D41a, 139 cevap)
- 600 token kesilmesi, "Ensstitü" kopyası, tarih (S104 türü)
- Memur kappası: canlı cevaplar D41a'dakilerle birebir aynı değil (talimattaki tarih) → kör paket yolu
- Sızıntı eşiği uyuşmazlığı: web 0,85 / `11_ft_baglam` 0,90
- Web'in beklediği: açılış sayfası için örnek sorular, D/K/Y/U/R tanımlarının son hâli
