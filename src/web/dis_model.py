"""
src/web/dis_model.py — ikinci bir cevap modeli için bağlantı noktası.

Sistem tek modelle çalışır: laboratuvardaki sunucuda duran ince ayarlı Gemma 4 E4B. Bu depoda başka bir model tanımlı
değildir (MODELLER boştur), dolayısıyla sorular sunucunun dışına çıkmaz. Aynı arama sonuçlarını başka bir modelle denemek
isteyen, modeli MODELLER sözlüğüne ekleyip sohbet() işlevini yazabilir; garson.py ve api.py'de değişiklik gerekmez.
"""
MODELLER = {}
EN_FAZLA_TOKEN = 4096


class DisModelHatasi(Exception):
    def __init__(self, tur, mesaj):
        super().__init__(mesaj)
        self.tur, self.mesaj = tur, mesaj


def anahtar_var():
    return False


def sohbet(model, mesajlar, bildir=None):
    raise DisModelHatasi("dis_yok", "Bu kurulumda ikinci bir model tanımlı değil.")
