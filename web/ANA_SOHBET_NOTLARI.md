# Web sohbetinden ana sohbete taşınacaklar

Web demosu çalışılırken ortaya çıkan ve **hat dosyalarını** (`06_sor.py`, `rag_ortak.py`, `config.yaml`, talimat),
ölçümü ya da ince ayar verisini ilgilendiren konular. Web tarafı bunlara dokunmaz; karar ve ölçüm ana sohbette.
Her madde: ne gözlendi → kanıt → olası seçenekler. En yeni en üstte. Son güncelleme: 05.12.2026.

---

## A. Kalite bulguları (canlı sistemde gözlenen)

### A1. Arama kaçağı: "vizeye giremedim ne yapmalıyım" (05.12)
- **Gözlem:** Cevap Usul ve Esaslar **Madde 42**'deki dönem iznini (izinli sayılma) anlattı. Soru ise yıl içi
  sınava mazeretle girememe. Doğru dayanak indekste VAR: **Usul ve Esaslar Madde 18 (3) ç** (`58650fe24e8a-028`):
  "Yıl içi değerlendirmelerin herhangi birine mazereti nedeniyle katılamayan öğrenciler için 'YTÜ Mazeretlerinin
  Kabulü ve Mazeret Sınavlarının Yapılış Esasları' uygulanır… dilekçe ABD Başkanlığına…".
- **Sahne arkası:** sözlük çalıştı (vize → ara sınav…, giremedim → mazeret sınavı katılamama) ama Madde 18 ilk 10
  adayda yok; en iyi reranker puanı −3,50 (uygunluk 0,03), eşik −5,5 olduğu için cevap verildi.
- **Neden (tahmin):** bilgi "Derslerin Açılması ve Ders Sorumlulukları" başlıklı, çok konulu uzun bir maddenin
  bendinde gömülü (D34'teki "çok konulu uzun madde" sınıfı) + günlük dil.
- **Zarar:** model "bilmiyorum" demiyor; başka bir kuralı kendinden emin anlatıyor (öğrenci "dönem izni almalıyım"
  sanabilir).
- **Seçenekler:** (1) parçalama: uzun maddeleri bent bazında (a, b, c, ç…) bölmek / bent başına madde başlığı —
  yapısal çözüm, yeniden indeks + Hit@k ölçümü; (2) koşullu yeniden yazma (hazır, kapalı; en iyi puan < 0'da
  devreye girer, bu soruda girerdi; D34'te hedef sorularda +4/−1, ~+0,8 sn); (3) sözlük: "giremedim" karşılığına
  metindeki ifadeler ("katılamayan", "yıl içi değerlendirme") — tek soruya ayar riski, kilitli kümede doğrulanmalı;
  (4) reranker aday 10 → 20 (ortalamada fark yoktu, D33; bu türde işe yarayabilir). İnce ayar bunu çözmez.

### A2. Düşük reranker puanı ↔ yanlış cevap (05.12, D41a verisinden)
- Kapsam içi 139 cevap (d38-qat, D41a kör puanları): en iyi puan **< 0** → 23 cevap, D %61, **Y %26**;
  **≥ 0** → 116 cevap, D %83, Y %8. Puan 0'ın altında yanlış oranı ~3 kat (örneklem küçük).
- < 0 olanlar: S185, S084, S176(Y), S177, S144(Y), S025(Y), S137(Y), S175(K), S188, S091(Y), S093(R), S114,
  S141, S080, S180, S179, S172, S192(K), S040, S199, S136, S160(Y), S110.
- Web tarafında bekleyen karar (Arda): en iyi puan < 0 iken cevabın altında yumuşak "düşük güven" notu
  (cevabı ve ölçümü değiştirmez). Ana sohbet isterse eşiği/ifadeyi belirleyebilir.

### A3. Önceki gözlemler (garson/eşlik testi aşaması)
- **"Kayıt dondurma"** sorusunda arama kaçağı: beklenen Usul ve Esaslar Madde 42 (terim farkı: "dondurma" ↔
  "izinli sayılma").
- **600 token sınırı** "Danışman değişikliği" sorusunda doldu (cevap kesildi; uzunluk kuralı ihlali).
- Kaynaktaki **"Ensstitü"** yazım hatası cevaba aynen kopyalandı.
- İstenmeyen ek madde işareti; "üç (üç)" tekrarı.
- **Talimat sızdırma** düzeltmesi memur pilotundan ÖNCE bitmeli.
- **Tarih bilgisi** (S104 türü) ve uzunluk kuralı açık konular.

---

## B. Ölçüm ve değerlendirme

### B1. Memur ↔ Claude uyumu (kappa) için kör paket yolu (05.12)
- Canlı cevaplar D41a'daki (d38-qat) cevaplarla çoğu zaman **harfi harfine aynı değil**: talimattaki "bugünün
  tarihi" değişince girdi birkaç token değişiyor (ör. S156: anlam aynı, ~%88 benzer). Bu yüzden memur puanları
  D41a puanlarıyla doğrudan eşlenemiyor.
- Akış hazır: `python3 web/uyum.py --kor-paket` → `kor_paket/` (D41a ile aynı biçim: parti*.json + anahtar.json +
  OKU.md). Ana sohbetteki kör puanlayıcılar aynı ölçütle `puanN.json` yazar → `python3 web/uyum.py --kor-puan <klasör>`.
- Rapor: 5 sınıf / 3 sınıf (D27) / katı kappa, karışıklık tablosu, anlaşmazlıklar (memur notu + Claude gerekçesi).
  Memurların puanları "kör puanlayıcılar da Claude" sınırlamasını (D27/D28) kapatır.

### B2. Reranker belirlenimsizliği
- Aynı girdide GPU reranker puanı ~0,003 oynayabiliyor (eşlik testinde S096). Eşiğe çok yakın sorularda karar
  değişebilir.

### B3. Kural: ölçüm ve test sırasında web kapalı
- `bash sunucu/web/durdur.sh` (ziyaretçi "bakımda" görür) → ölçüm → `~/fbe-rag/llama/baslat.sh && bash sunucu/web/baslat.sh`.

---

## C. İnce ayar verisi

### C1. Memur verisinden ince ayar adayları (05.12)
- `web/disa_aktar.py` → `ft_adaylari.jsonl`, **`src/11_ft_baglam.py --girdi` biçiminde** (`ft_id` "W…", `soru`,
  `tur`, `stil` memur|ekip, `altin` [chunk_id], `tarih` = sorulduğu gün, `not` = memurun "doğrusu" + notu) + ek
  alanlar `web` (kod, model cevabı, sürüm) ve `sizinti`.
- YALNIZCA serbest sorular; test (geliştirme) soruları asla aday olmaz. Memurun "doğrusu" doğrudan eğitime girmez;
  cevap yazarına kılavuzdur. `web.altin_bulunacak: true` → memur "doğru bilgi gösterilen parçalarda yok" dedi;
  doğru parçayı ana sohbet bulmalı (aynı zamanda arama kaçağı örneği).
- **Sızıntı eşiği uyumu:** web 0,85'te eliyor, 0,80–0,85 "sınırda" (5 Aralık kararı); `11_ft_baglam.py` sayaçta
  0,90 kullanıyor ve pilotta P001 0,833 ile girmişti. Tek eşik seçilmeli.

---

## D. Web ↔ hat sözleşmesi (hat dosyaları değişirse)

`src/web/garson.py`, `cevapla()`'yı değiştirmeden sarar ve şunlara dayanır:
- `cevapla(soru, istemci, indeks, ayarlar, model, yazdir=False)` imzası; cevap çağrısında kullanıcı mesajının
  **"KAYNAKLAR:"** ile başlaması; `istemci.sohbet()` ve `istemci.gom()` üzerinden çağrı.
- `sor.baglam_olustur(sonuclar, …)` modele giden son parça listesiyle çağrılır.
- `indeks.ara(...)`, `indeks._ara(...)`, `indeks.reranker(sorgu, belgeler)` ve `indeks.son_rerank_puanlari`
  (sahne arkası bunları örnek özniteliği olarak dinler); `sor.dinamik_kes(sonuclar, rr, ayar)`;
  `rag_ortak.sorgu_genislet`, `rag_ortak.tokenler` (atıf vurgusu da bunu kullanır).
- Model adı/yolu web'de yazılmaz; 8080'de `baslat.sh` ne açtıysa o kullanılır (ince ayar sonrası da).
- Bu dosyalardan biri değişirse: `python src/web/eslik_testi.py` (motor kapalıyken) → `SONUÇ: 25/25 … birebir aynı`.
  Kapalı özellikler için: `--ayar kosullu_yeniden_yazma=0 --ayar komsu_parca=true`.

---

## E. Ana sohbetten beklenenler (web için)
- Açılış sayfasındaki **örnek sorular**: D41a'da "D" almış, kısa ve tipik 3–5 soru.
- Bir sayfalık **memur kullanım notu** için D/K/Y/U/R tanımlarının son hâli (panelde proje tablosuyla birebir).
