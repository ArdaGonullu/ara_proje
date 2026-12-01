"""
src/web/eslik_testi.py — GÜVENCE TESTİ: garson, cevapla()'nın davranışını değiştiriyor mu?

Her soru iki kez cevaplanır:
  A) çıplak cevapla()                 (ölçümlerde kullanılan yol)
  B) garson üzerinden (Mutfak.servis) (web'in kullanacağı yol)
ve şunlar karşılaştırılır:
  • modele giden mesajlar (sistem talimatı + KAYNAKLAR + SORU) karakteri karakterine aynı mı
  • kapsam dışı kararı, modele giden parçaların listesi ve sırası, son temiz cevap aynı mı
  • olay sırası doğru mu (kaynaklar metinden önce; kapsam dışında kaynak/metin yok)
  • ret cümlesi akışta hiç görünmüyor mu, 'bilgi_yok' / temizlik bayrakları doğru mu
  • gösterilen reranker puanı cevapla()'nın kullandığıyla aynı mı

Cevap modeli (8080) KULLANILMAZ: model yerine üç sabit senaryodan birini yazan bir "kayıt cihazı" konur
(normal cevap / sonuna ret cümlesi eklenmiş cevap / yalnızca ret cümlesi). Böylece sonuç modelin
rastgeleliğinden bağımsızdır. Embedding (8081) ve reranker (8082) GERÇEKTİR, açık olmaları gerekir.
Sorular yalnızca GELİŞTİRME kümesinden alınır (kilitli kümeye dokunulmaz).

Çalıştırma (🔴 TITAN, proje klasöründe, venv açık, ölçüm sürmüyorken):
  python src/web/eslik_testi.py                     -> 20 soru + 5 kapsam dışı (~1 dk)
  python src/web/eslik_testi.py --hepsi             -> geliştirme kümesinin tamamı
  python src/web/eslik_testi.py --ayar komsu_parca=true --ayar kosullu_yeniden_yazma=0
                                                    -> kapalı özellikleri yalnızca BU testte açıp dener
                                                       (config.yaml değişmez)
Son satır her zaman "SONUÇ: ..." ile başlar.
"""
import argparse
import json
import random
import sys
import time
from importlib import import_module
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))          # src/web
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))   # src

import yaml                                   # noqa: E402

import garson                                 # noqa: E402
from rag_ortak import Indeks, indeks_ayarla   # noqa: E402

sor = garson.sor
RET = "Bu konuda Enstitü kaynaklarında bilgi bulunamadı. Lütfen Enstitü ile iletişime geçin."
SENARYOLAR = {
    "normal": "Yüksek lisans öğrencisinin başarılı sayılması için gereken not kaynakta yazar [1]. "
              "Koşul ve istisnalar da ayrıca belirtilir [2].",
    "sonda_ret": "Başvuru Enstitüye yapılır ve süre kaynaktaki gibidir [1]. " + RET,
    "sadece_ret": RET,
}
SIRA = list(SENARYOLAR)


class KayitCihazi:
    """Gerçek istemcinin gom() ve yeniden_sirala()'sını kullanır; sohbet()'i modele gitmeden taklit eder
    ve kendisine gönderilen mesajları kaydeder."""

    def __init__(self, gercek):
        self._g = gercek
        self.senaryo = "normal"
        self.cagrilar = []

    def __getattr__(self, ad):
        return getattr(self._g, ad)

    def modeller(self):
        return ["eslik-testi"]

    def sohbet(self, model, mesajlar, sicaklik=0.1, en_fazla_token=None):
        self.cagrilar.append(json.dumps(mesajlar, ensure_ascii=False))
        cevap_cagrisi = any(m["role"] == "user" and m["content"].startswith("KAYNAKLAR:") for m in mesajlar)
        metin = SENARYOLAR[self.senaryo] if cevap_cagrisi else "yeniden yazılmış soru metni"
        for i in range(0, len(metin), 7):            # 7'şer karakter: ret cümlesi parçalara bölünerek gelir
            yield metin[i:i + 7]
        yield {"kullanim": {"prompt_tokens": 1000, "completion_tokens": 40}}


def deger(metin):
    return yaml.safe_load(metin)


def main():
    ap = argparse.ArgumentParser(description="Garson ↔ cevapla() eşlik testi")
    ap.add_argument("--n", type=int, default=20, help="geliştirme kümesinden soru sayısı (varsayılan 20)")
    ap.add_argument("--kd", type=int, default=5, help="kapsam dışı soru sayısı (varsayılan 5)")
    ap.add_argument("--hepsi", action="store_true", help="geliştirme kümesinin tamamı")
    ap.add_argument("--ayar", action="append", default=[], metavar="ANAHTAR=DEĞER",
                    help="rag ayarını yalnızca bu test için değiştir (config.yaml'a yazılmaz)")
    arg = ap.parse_args()

    print("Mutfak hazırlanıyor (indeks, ayarlar)…")
    from ortak import ayarlari_yukle
    from rag_ortak import ModelIstemcisi
    ayarlar = ayarlari_yukle()
    cihaz = KayitCihazi(ModelIstemcisi(ayarlar))
    mutfak = garson.Mutfak(istemci=cihaz)
    for a in arg.ayar:                                # A ve B aynı ayar sözlüğünü kullanır
        k, _, v = a.partition("=")
        mutfak.ayarlar["rag"][k.strip()] = deger(v)
        print(f"  test ayarı: rag.{k.strip()} = {deger(v)!r}")
    ay = mutfak.ayarlar
    if not mutfak.hazir_bekle(gerekenler=("embedding", "reranker")):    # bu test 8080'i kullanmaz
        print("SONUÇ: ÇALIŞTIRILAMADI — embedding/reranker sunucusu hazır değil.")
        sys.exit(1)
    duz_indeks = indeks_ayarla(Indeks.yukle(), ay, cihaz)        # A için ayrı, sarılmamış indeks
    print(f"  talimat {ay['rag'].get('talimat_surumu')}, reranker aday {mutfak.indeks.reranker_aday}, "
          f"dinamik_k {ay['rag'].get('dinamik_k')}, eşik {mutfak.esik}, parmak izi {mutfak.parmak_izi}")

    deg = import_module("05_indeks")
    sorular, kapsam_disi, _ = deg.test_setini_oku(deg.TEST_SETI, "gelistirme")
    rnd = random.Random(7)
    if not arg.hepsi:
        sorular = rnd.sample(sorular, min(arg.n, len(sorular)))
        kapsam_disi = rnd.sample(kapsam_disi, min(arg.kd, len(kapsam_disi)))
    gorevler = [(str(s.get("ID") or f"S{i + 1}"), str(s["Ana Soru"])) for i, s in enumerate(sorular)] + \
               [(str(s.get("ID") or f"KD-{i + 1}"), str(s["Soru"])) for i, s in enumerate(kapsam_disi)]
    print(f"{len(gorevler)} soru ({len(sorular)} geliştirme + {len(kapsam_disi)} kapsam dışı)\n")

    def ciplak(soru):
        cihaz.cagrilar = []
        c = sor.cevapla(soru, cihaz, duz_indeks, ay, "eslik-testi", yazdir=False)
        return c, list(cihaz.cagrilar)

    sorunlu, kararsiz, t_bas = [], [], time.time()
    for no, (sid, soru) in enumerate(gorevler, 1):
        cihaz.senaryo = SIRA[(no - 1) % len(SIRA)]
        a, a_cagri = ciplak(soru)

        cihaz.cagrilar = []
        olaylar = list(mutfak.servis(soru))
        b_cagri = list(cihaz.cagrilar)
        turler = [o["tur"] for o in olaylar]
        son = olaylar[-1]
        hatalar, bilgi_notlari = [], []
        if son["tur"] != "bitti":
            hatalar.append(f"garson hata verdi: {son['veri']}")
        else:
            b = son["veri"]
            kaynak_ol = next((o["veri"] for o in olaylar if o["tur"] == "kaynaklar"), [])
            akan = "".join(o["veri"] for o in olaylar if o["tur"] == "metin")
            a_ids = [p["chunk_id"] for _, p in a["kaynaklar"]]
            b_ids = [k["chunk_id"] for k in kaynak_ol]
            if a_cagri != b_cagri:
                hatalar.append("modele giden mesajlar FARKLI")
            if a_ids != b_ids:
                hatalar.append(f"parça listesi farklı: {a_ids} ≠ {b_ids}")
            if bool(a["kapsam_disi"]) != b["kapsam_disi"]:
                hatalar.append("kapsam dışı kararı farklı")
            if a["cevap"] != b["cevap"]:
                hatalar.append("son temiz cevap farklı")
            if turler[0] != "durum":
                hatalar.append("ilk olay 'durum' değil")
            if b["kapsam_disi"]:
                if "kaynaklar" in turler or "metin" in turler:
                    hatalar.append("kapsam dışında kaynak/metin olayı var")
            else:
                if "kaynaklar" not in turler:
                    hatalar.append("kaynaklar olayı yok")
                elif "metin" in turler and turler.index("metin") < turler.index("kaynaklar"):
                    hatalar.append("metin, kaynaklardan önce geldi")
                if "Bu konuda Enstitü kaynaklarında" in akan:
                    hatalar.append("ret cümlesi akışta GÖRÜNDÜ")
                if not (b["ham_cevap"] or "").startswith(akan):
                    hatalar.append("akan metin ham cevabın başı değil")
                if cihaz.senaryo == "normal" and akan != b["ham_cevap"]:
                    hatalar.append("normal cevap eksik aktı")
                if cihaz.senaryo == "sadece_ret" and not b["bilgi_yok"]:
                    hatalar.append("'bilgi_yok' işaretlenmedi")
                if cihaz.senaryo != "sadece_ret" and b["bilgi_yok"]:
                    hatalar.append("'bilgi_yok' yanlışlıkla işaretlendi")
                if cihaz.senaryo == "sonda_ret" and ay["rag"].get("ret_kalibi_temizle", True) \
                        and not b["ret_kalibi_temizlendi"]:
                    hatalar.append("sondaki ret cümlesi temizlenmedi")
                # Gösterilen puan, AYNI çalıştırmada cevapla()'nın kullandığı puanla aynı olmalı (B ↔ B).
                ilk = kaynak_ol[0]["rerank_puani"] if kaynak_ol else None
                if b.get("en_iyi_rr") is not None and (ilk is None or abs(ilk - b["en_iyi_rr"]) > 2e-4):
                    hatalar.append(f"gösterilen en iyi puan {ilk} ≠ bu çalıştırmada cevapla() {b['en_iyi_rr']}")
                # A ↔ B: reranker'a iki ayrı istek gittiği için binde birkaç oynama olağan (GPU'da paralel
                # toplama). Hata sayılmaz; yalnızca belirgin farkta bilgi olarak yazılır.
                if a.get("en_iyi_rr") is not None and b.get("en_iyi_rr") is not None \
                        and abs(a["en_iyi_rr"] - b["en_iyi_rr"]) > 0.05:
                    bilgi_notlari.append(f"reranker puanı iki çalıştırmada {a['en_iyi_rr']:.3f} / {b['en_iyi_rr']:.3f}")

        durum = "AYNI"
        if hatalar and any(h.startswith(("modele giden", "parça listesi")) for h in hatalar):
            a2, a2_cagri = ciplak(soru)                # çıplak yol kendi içinde kararlı mı?
            if a2_cagri != a_cagri or [p["chunk_id"] for _, p in a2["kaynaklar"]] != \
                    [p["chunk_id"] for _, p in a["kaynaklar"]]:
                durum = "KARARSIZ"
                kararsiz.append(sid)
        if hatalar and durum != "KARARSIZ":
            durum = "FARK"
            sorunlu.append(sid)
        bilgi = "kapsam dışı" if a["kapsam_disi"] else f"{len(a['kaynaklar'])} parça"
        print(f"[{no:>3}/{len(gorevler)}] {sid:<8} {cihaz.senaryo:<10} {durum:<8} ({bilgi})")
        for h in hatalar:
            print(f"           ↳ {h}")
        for h in bilgi_notlari:
            print(f"           · bilgi: {h}")

    print(f"\nSüre: {time.time() - t_bas:.0f} sn")
    if kararsiz:
        print(f"Not: {len(kararsiz)} soruda çıplak cevapla() bile iki çalıştırmada farklı sonuç verdi "
              f"(reranker puanları çok yakın; garsondan bağımsız): {', '.join(kararsiz)}")
    if sorunlu:
        print(f"SONUÇ: FARK VAR — {len(sorunlu)}/{len(gorevler)} soru ({', '.join(sorunlu)}); ayrıntılar yukarıda.")
        sys.exit(1)
    print(f"SONUÇ: {len(gorevler) - len(kararsiz)}/{len(gorevler)} soru birebir aynı — "
          f"garson cevapla()'yı değiştirmiyor.")


if __name__ == "__main__":
    main()
