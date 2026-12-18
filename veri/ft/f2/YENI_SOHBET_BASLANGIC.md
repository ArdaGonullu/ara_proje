# Yeni sohbet — başlangıç mesajı (bunu olduğu gibi yapıştır)

Merhaba. BLM3010 projemizin (Kuruma Özel Mevzuata Dayalı Hibrit (RAG + İnce Ayar) Türkçe Soru-Cevap Sistemi — YTÜ Fen
Bilimleri Enstitüsü) ince ayar verisi (F2) işine önceki uzun sohbetten devam ediyoruz. Bu sohbet bilgisayarıma bağlı;
proje klasörü `~/Downloads/ara proje deneme/`.

**Önce şunları oku (sırayla), başka bir şey yapmadan:**
1. `veri/ft/f2/DURUM.md` — ne yapıldı, kararlar, sıradaki adımlar
2. `veri/ft/f2/CEVAP_YONERGESI_F2.md` ve `veri/ft/f2/KONTROL_YONERGESI_F2.md`
3. `deney_kaydi.md` içinde yalnızca D41–D45 satırları; `docs/fine_tuning_plani.md`

**Görevin:** 2.000 örneklik ince ayar verisinin cevaplarını yazdırıp kontrol ettirmek ve eğitim dosyasını hazırlamak.
- Veri: `veri/ft/f2/f2_baglam.jsonl` (2.000 soru + üretimdeki arama hattının bağlamı). Atılacaklar: `esik_alti`,
  `yasak_en_yakin.kosinus >= 0,80` (89 soru). Eğitim TAM 2.000 örnekle olacak → eksikler yedek sorularla tamamlanır
  (`tum_sinif.json` dışındaki temsilcilerden Sonnet ile ek sınıflama → Titan'da `sunucu/ft2_baglam.sh` benzeri yedek bağlam).
- İlk iş: ölçüm partisini (`olcum20_paket.jsonl`) düzeltilmiş yönergeyle (B0 kuralı) yeniden yazdır, sonra kontrol ettir;
  sonucu ve maliyeti bana göster. Toplu yazıma ancak ben onaylayınca geç.
- Seçim: kismi+yok oranı ≤ ~%30; `en_iyi_rr ≥ 0` olanlara öncelik. Ret oranını parti parti izle.
- Yazım ve kontrol Sonnet alt ajanlarıyla (model: sonnet); sen (ana oturum) yalnızca düzenle, örneklem denetle, karar ver.
  Her ajana ~20 örnek; dosyayı tek seferde okusun, çıktıyı tek Write ile yazsın (araç çağrısı az = token az).
- Sonra: 1. aşama (asama=1, ~1.000) eğitim dosyası → Colab L4 eğitimi (`kaggle/fbe_ft_pilot.ipynb` temel alınır;
  her epoch kayıt) → 2. aşama (2.000) ikinci eğitim. Gerçek değerlendirme kümesinin (100 soru,
  `gercek_degerlendirme.jsonl`) beklenen cevaplarını sen yazacaksın (bütün belge havuzunda arayarak).

**Çalışma kurallarım (önemli):**
- Kullanım limitim kısıtlı: gereksiz dosya okuma ve uzun çıktı yok; büyük dosyalara özet istatistikle bak.
- Benimle samimi, sade Türkçe konuş ("knk"), terimleri ilk kullanışta açıkla; adım adım anlat.
- Terminal komutlarında makineyi yaz: 🖥️ MAC / 🔴 TITAN. Uzun işler kendiliğinden bitsin, sonda hangi satırı
  göreceğimi söyle; ayrı terminal için takip komutu ver. Titan'da `setsid nohup … < /dev/null &`.
- Titan ortak sunucu kuralları: sistem paketi/sürücü yok, model sunucuları yalnız 127.0.0.1, şifre asla yazılmaz.
  Ölçüm/deney öncesi `bash sunucu/web/durdur.sh` (web bakımda), sonra `bash sunucu/web/baslat.sh`.
- Test seti (geliştirme + kilitli) ve gerçek değerlendirme kümesi asla eğitim verisine girmez.
- Öğrenci yazışma verisi (`veri/gercek/`, Excel) asla GitHub'a/buluta yüklenmez; eğitim sorularında isim/numara olmaz.
- Bir şeyi yazmadan önce planı göster, onayımı al.
