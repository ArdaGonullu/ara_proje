# web: kullanıcının gördüğü taraf

Site iki parçadan oluşur. **Kapı** (`kapi.py`) tarayıcıyla konuşur: girişi, hız sınırını ve kayıtları yönetir. **Motor** (`../src/web/`) soruyu cevaplar ve yalnızca kapıdan istek alır. Böylece modellere dışarıdan doğrudan ulaşılamaz.

| Dosya | Ne yapar? |
|---|---|
| `kapi.py`, `kapi_calistir.py` | Sayfaları sunar, istekleri motora iletir |
| `erisim.py`, `kod_yonet.py` | Kişiye özel erişim kodları ve yetkiler |
| `vurgu.py` | Cevaptaki cümlenin belgede nereye dayandığını bulur ve işaretler |
| `kayit.py`, `gunluk_bakim.py` | Soru ve değerlendirme kayıtları; kişisel bilgi maskeleme, eski kayıtların silinmesi |
| `kayit_excel.py` | Kayıtları Excel'e döker |
| `test_sorulari_al.py` | Uzman paneline test sorularını yükler |
| `statik/` | Sayfa tasarımı (HTML, CSS, JavaScript) ve KVKK aydınlatma metni |
| `MEMUR_KULLANIM_NOTU.md` | Enstitü personeli için kısa kullanım kılavuzu |

Sitede üç rol vardır: öğrenci soru sorar, uzman ayrıca cevapları değerlendirir, yönetici kodları yönetir. Site henüz öğrencilere açılmadı; önce enstitünün onayı gerekiyor.
