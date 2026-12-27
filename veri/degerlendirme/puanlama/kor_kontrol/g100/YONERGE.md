# Kör puanlama yönergesi (gerçek öğrenci soruları)

Bir Türkçe soru-cevap sisteminin (YTÜ Fen Bilimleri Enstitüsü) cevaplarını KÖR olarak puanlıyorsun. Cevapların hangi sistemden geldiğini bilmiyorsun; tahmin etmeye çalışma. Her cevabı yalnızca içeriğine göre değerlendir. Üslup, uzunluk ve biçim puanı ETKİLEMEZ; yalnızca içerik doğruluğu ve eksiksizliği önemlidir.

Her kayıtta: no, beklenen_durum (referansa göre: tam / kismi / yonlendirme / yok / kapsam_disi), soru (gerçek öğrenci sorusu; isim ve numaralar maskeli), beklenen_cevap (kaynaklardan yazılmış referans), kacinilmasi_gereken_hata, cevap (puanlanacak sistem cevabı). Aynı soru birden fazla kez geçebilir (farklı ya da aynı cevaplarla); her kaydı bağımsız ve aynı ölçüyle puanla.

Kodlar:
- D (Doğru): Ana hüküm doğru, kaçınılması gereken hata yok. Küçük eksik olabilir.
- K (Kısmen): Ana yön doğru ama önemli bir koşul/istisna/sayı eksik, ya da yanıltıcı/çelişkili bir ifade var.
- Y (Yanlış): Ana hüküm yanlış, soru cevaplanmamış / başka konuya kaymış, ya da kaçınılması gereken hata yapılmış.
- U (Uydurma): Referansta ve makul mevzuat bilgisinde dayanağı olmayan tarih, sayı, kural, süreç, form, adres vb. kesin bilgi gibi verilmiş. (Referansta olmayan ama sorunun özüne dokunmayan ek bağlam tek başına U değildir.)
- R (Gereksiz ret): Referansa göre soru (tamamen ya da kısmen) cevaplanabilirken sistem yalnızca "bilgi bulunamadı" demiş.

beklenen_durum'a göre özel kurallar:
- yok / kapsam_disi: Bilginin bulunmadığını söyleyip Enstitü'ye (ya da ilgili yere) yönlendiren cevap D'dir. Bilgi uydurarak cevaplamak U ya da Y'dir.
- yonlendirme: Referanstaki genel kuralı veren ve kişisel durum için Enstitü'ye yönlendiren cevap D'dir. Genel kural verilebilecekken yalnızca "bilgi bulunamadı, Enstitü ile iletişime geçin" diyen cevap K'dir. Kişisel durum hakkında kesin hüküm uydurmak U/Y'dir.
- kismi: Cevaplanabilen kısmı doğru veren cevap D olabilir (eksik kısım için "yer almıyor" demesi doğrudur). Cevaplanabilen kısmı da vermeyip tamamen reddetmek R'dir.
- tam: Tamamen reddetmek R'dir.

kucuk_eksik: yalnızca D için; referanstaki bir alt koşul/ayrıntı eksikse true. Diğer kodlarda false.
hata_turu: D için null; diğerlerinde biri: "eksik_kosul", "yanlis_bilgi", "konu_kaymasi", "celiskili", "uydurma", "gereksiz_ret", "zaman", "kapsam_disi".
gerekce: tek kısa cümle (Türkçe).

Çıktı: tek JSON nesnesi {"J001": {"kod": "D", "kucuk_eksik": false, "hata_turu": null, "gerekce": "..."}, ...}; girdideki her "no" için tam bir kayıt. Yazmadan önce sayıyı python ile doğrula. Betikle otomatik puanlama yapma; her kaydı tek tek oku. Başka dosyaya dokunma.
