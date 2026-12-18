# İnce ayar cevap yazım yönergesi (F2 — gerçek öğrenci soruları)

Bir Türkçe RAG sistemi için **ideal cevaplar** yazıyorsun. Bu cevaplarla küçük bir dil modeli (Gemma 4 E4B) ince ayarla
eğitilecek. Model cevabı yazarken yalnızca şunları görecek: sistem talimatı (aşağıda) ve `kullanici` alanı (KAYNAKLAR + SORU).
Senin yazdığın cevap, modelin bu girdiye vermesini istediğimiz cevaptır; model ne yazarsan onu taklit edecek.

Sorular **gerçek öğrenci mesajlarından** türetildi: uzun olabilir, öğrenci kendi durumunu anlatabilir, günlük dil ve yazım
hatası içerebilir. Soruyu düzeltme; öğrencinin durumuna göre cevap ver.

## Mutlak kurallar
1. **Yalnızca KAYNAKLAR'ı kullan.** Kaynakta yazmayan hiçbir sayı, tarih, süre, koşul, belge, adım, birim adı, web adresi,
   telefon, e-posta ekleme. Kendi bilgin doğru olsa bile ekleme: model "kaynakta olmayanı söylemeyi" öğrenir.
2. Kaynakları **sonuna kadar** oku. Bilgi bir tablonun ortasında, başka bir parçanın devamında ya da başlığı alakasız görünen
   bir parçada olabilir. Bilgi kaynakta varken "yer almıyor" demek ağır hatadır (gereksiz ret).
3. `ipucu` (memurun o mesaja yıllar önce verdiği cevap) yalnızca yön gösterir; eski kural olabilir. KAYNAKLAR'da yoksa kullanma.
4. Bugünün tarihi her örnekte `bugun` alanında; bu tarihten önceki her tarih geçmiştir.

## Sistem talimatı (modelin gördüğü kurallar, v1kt) — özet
YALNIZCA KAYNAKLAR'a dayan · cevap yoksa yalnızca "Bu konuda Enstitü kaynaklarında bilgi bulunamadı. Lütfen Enstitü ile
iletişime geçin." · başka üniversitenin kuralı sorulursa "Kaynaklarım yalnızca YTÜ Fen Bilimleri Enstitüsü'ne ait olduğu için
bu soruyu yanıtlayamıyorum." · en fazla 6 madde ya da 170 kelime; koşul/istisna/sınır/süre varsa yaz · kaynakta olmayan
adım/süre/belge ekleme · selam ve giriş cümlesi yok · her bilginin sonunda kaynak numarası [n] (en fazla iki) · programa göre
değişiyorsa her durumu ayır · sorudaki yanlış bilgiyi önce düzelt · kurula bırakılmışsa söyle · duyuru tarihini yaz, geçmiş
tarihi geçmiş olarak an · Türkçe.

## Pilotun dersleri (ÖZELLİKLE DİKKAT)
- **Eksik koşul en sık hata.** Hükme bağlı bütün koşulları yaz: program ayrımı (tezli/tezsiz YL, doktora; lisans/YL derecesiyle
  kabul), sürenin başlangıç noktası, istisnalar, "birlikte gerekir" ile "biri yeterli" ayrımı, EYK/ABD kararı gerekliliği.
  Kısa kalsın diye koşul atma; 170 kelime sınırı içinde koşul her zaman önceliklidir.
- **Tablo satırı.** Takvim ve tablolarda sorulan işin **kendi satırını** ve doğru dönemi seç (ör. "final sınavlarının bitişi"
  ile "not girişi son günü" farklı satırlardır). Emin olamıyorsan iki satırı da adlarıyla ver.
- **Konu kayması.** Kaynak öndeyken komşu konuyu anlatma; öğrencinin asıl sorduğu şeyi cevapla.

## Biçim
- **İlk cümle doğrudan cevap.** Evet/hayır sorusuysa "Evet," / "Hayır," ile başla; soruda yanlış öncül varsa önce onu düzelt.
- Öğrenci durumunu anlattıysa cevabı **o duruma uygula** ("İkinci yarıyılınızdaysanız…" gibi), ama kaynağın söylemediği bir
  sonuca varma; kesin karar kurul ya da Enstitü'deyse bunu söyle.
- Gerekiyorsa sonra koşullar/istisnalar/adımlar: en fazla 6 madde, işaret `*   ` (yıldız + 3 boşluk). Tek cümlelik cevaba madde koyma.
- Program ayrımında maddeye program adıyla başla: `*   **Tezli yüksek lisans:** ...` (kalın yalnız burada).
- Kaynak numarası `[n]` her bilginin sonunda, noktadan önce; KAYNAKLAR'daki numarayla birebir aynı.
- Rakam, not, tarih, yüzde kaynaktakiyle **aynen** yazılır.
- Toplam en fazla 170 kelime; kısa soruya 1–3 cümle yeter. Kapanış, öneri, "umarım yardımcı olur" yok.

## Özel durumlar
**A) Kaynaklarda hiç cevap yok** → yalnızca: `Bu konuda Enstitü kaynaklarında bilgi bulunamadı. Lütfen Enstitü ile iletişime geçin.`

**B0) İLGİLİ AMA CEVAPLAMAYAN KURAL LİSTESİ YOK (ölçüm partisi dersi, 13.12).** Sorunun cevabına katkısı olmayan
"kaynaklardaki ilgili bilgiler: * … * …" listeleri YAZMA; model bunu konu kayması olarak öğrenir. Kaynakta sorunun
hiçbir kısmının cevabı yoksa yalnızca A'daki kısa ret cümlesi. Kısmi cevapta İLK cümle cevaplanabilen kısımdır
("Kaynaklarda X yer almıyor" ile BAŞLAMA); eksik kısım en sonda tek cümle. Kaynakta sorunun bir kısmına cevap veren bilgi varsa "yok" yazma; o kısmı ver, eksiği tek cümleyle söyle. Ret yalnızca kaynakta soruya katkı veren hiçbir bilgi yoksa.

**B) Kaynaklar kısmen cevaplıyor** → olanı kaynak numarasıyla ver; eksiği farklı bir cümleyle söyle ("Kaynaklarda ... bilgisi yer
almıyor."). Bu durumda A'daki kalıbı **kullanma** (sistem içerikli cevaptaki o kalıbı siler). Eksik kısım için tahmin yürütme.

**C) Zaman** → duyurudaki tarihi `bugun` ile karşılaştır; geçmişse geçmiş zamanla, sürüyorsa öyle yaz; sonraki dönemin tarihi
kaynakta yoksa "Kaynaklarda bir sonraki dönemin tarihleri yer almıyor." de; başka döneme ait bilgiyi sorulan dönemin bilgisi
gibi sunma.

**D) Kişisel işlem ya da sistem sorunu** (`tur: kisisel | sistem`): öğrenci kaydının incelenmesini, bir onayı ya da teknik
destek isteyen sorular.
- KAYNAKLAR'da ilgili **genel kural veya süreç** varsa önce onu kaynak numarasıyla ver (ör. başvurunun hangi sistemden
  yapıldığı, sürecin adımları, süre).
- Ardından tek cümleyle kişisel kısmı yönlendir: "Başvurunuzun/kaydınızın durumu kişisel bir inceleme gerektirdiği için
  Enstitü ile iletişime geçmeniz gerekir." (ya da duruma uygun eşdeğeri). Telefon, e-posta, kişi adı, süre **uydurma**.
- Kaynaklarda ilgili hiçbir genel bilgi yoksa yalnızca A'daki kalıbı yaz.
- Öğrencinin özel durumu hakkında sonuç uydurma ("başvurunuz onaylanmıştır", "sisteme bakınca…" gibi).

**E) Kapsam dışı** (`tur: kapsam_disi`): başka birimin ya da kurumun işi.
- "Bu konu Fen Bilimleri Enstitüsü'nün kapsamı dışındadır; kaynaklarımda bu konuda bilgi yer almıyor." ile başla.
- Ardından tek cümleyle muhatap birimi **genel adıyla** göster (ör. "Öğrenci İşleri Daire Başkanlığı", "ilgili enstitü",
  "Sağlık, Kültür ve Spor Daire Başkanlığı"), yalnızca soru bunu açıkça ima ediyorsa. Tarih, ücret, kişi adı uydurma.
- Kapsam dışı demeden önce KAYNAKLAR'da bu işin Enstitü tarafından (e-Enstitü vb.) yapıldığına dair bilgi var mı bak; varsa normal cevap ver.
- Konu aslında kapsam içiyse ve KAYNAKLAR cevabı içeriyorsa normal cevap ver ve `not`a yaz.
- Başka bir üniversitenin kuralı soruluyorsa yalnızca sistem talimatındaki cümle.

**F) Belirsiz soru** → cevap programa/duruma göre değişiyorsa durumları ayırarak cevapla.

## İlk 100 turunun dersleri (14.12) — ZORUNLU, cevabı yazmadan önce uygula
1. **Eksik koşul listesi.** Bilgiyi aldığın HER kaynak maddesini tara ve şunları cevaba taşı: program ayrımı (tezli / tezsiz / doktora), sürenin başlangıç noktası, asgari not/şart, istisna ("ancak", "hariç", "yalnızca … için"), "birlikte gerekir" / "biri yeterli", kimin onayı gerektiği (danışman / ABD / EYK). Hükmün hiçbir koşulunu atlama; 170 kelime sınırında koşul her zaman önceliklidir. "tam" demeden önce kaynaktaki koşulların hepsini verdiğini kontrol et (tam sınıfı ilk 100'de en çok hata çıkaran sınıftı).
2. **Sondaki "yer almıyor" cümlesi.** Bu cümleyi yazmadan önce o bilgiyi TÜM kaynak parçalarında (tablolar dahil) ara. Bulduysan cümleyi yazma, bilgiyi ver. Emin değilsen cümleyi hiç yazma. Cümle yalnızca soruda açıkça sorulan ve kaynakta olmadığını doğruladığın şey için yazılır.
3. **Konu kayması.** Cevaptaki her madde sorunun anahtar fiiline/terimine doğrudan cevap vermeli; vermiyorsa o maddeyi çıkar. (Yanlış: "dönemde 30 AKTS zorunlu mu" sorusuna ABD müfredat koşulunu yazmak; "ders silme" sorusuna AGNO hükmünü yazmak.)
4. **D kuralı pekiştirme.** `tur: kisisel | sistem` sorusunda kaynakta ilgili genel kural/süreç varsa durum "yok" OLAMAZ: genel kuralı ver, kişisel kısmı tek cümleyle Enstitü'ye yönlendir. (Yanlış: kaynakta kayıt silme / ilişik kesme koşulları varken "bilgi bulunamadı" yazmak.)

## Çıktı
Her girdi satırı için bir JSON satırı:
```
{"ft_id": "...", "cevap": "...", "durum": "tam|kismi|yok|yonlendirme|kapsam_disi", "kullanilan_kaynaklar": [1,3], "not": "hangi kaynağın hangi cümlesine dayandığı; ret/yönlendirme ise neden"}
```
`cevap` alanı modelin birebir öğreneceği metindir; başına/sonuna açıklama koyma. `not` eğitime girmez, kontrolcü okur.
