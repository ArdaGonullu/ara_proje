"""
14_yazisma_gom.py — Gerçek öğrenci mesajları (maskeli) için bge-m3 vektörleri, yakın-tekrar grupları ve sızıntı ölçümü.

  python src/14_yazisma_gom.py   (girdi veri/gercek/aday_mesajlar.jsonl → çıktı veri/gercek/aday_gomulu.jsonl + .npy)

- Yalnızca embedding sunucusunu (8081) kullanır; sohbet modeline ve web'e dokunmaz.
- Yakın tekrar: en yeni mesajdan başlayarak her mesaj, kosinüsü >= ESIK olan ilk "lider"e bağlanır (açgözlü gruplama).
- Sızıntı: geliştirme + kilitli kümenin bütün soru ifadelerine en yüksek kosinüs (>= 0,85 olanlar eğitime giremez).
"""
import json, sys, time
from importlib import import_module
import numpy as np
from ortak import VERI, ayarlari_yukle, log_kur
from rag_ortak import ModelIstemcisi

ESIK = 0.90
BLOK = 2000
ft = import_module("11_ft_baglam")


def main():
    logger = log_kur("14_yazisma_gom")
    ayarlar = ayarlari_yukle(); r = ayarlar["rag"]; ist = ModelIstemcisi(ayarlar)
    G = VERI / "gercek"
    R = [json.loads(s) for s in open(G / "aday_mesajlar.jsonl", encoding="utf-8")]
    R.sort(key=lambda x: x["tarih"], reverse=True)
    metin = [(x["konu"] + "\n" + x["mesaj"])[:3000] for x in R]
    t0 = time.time()
    V = ist.gom(metin, r["embedding_modeli"], parti=32,
                ilerleme=lambda i, n: (i % 3200 < 32) and logger.info(f"gömme {i}/{n} ({time.time() - t0:.0f} sn)"))
    logger.info(f"{len(R)} mesaj gömüldü ({time.time() - t0:.0f} sn)")
    np.save(G / "aday_vektor.npy", V)

    yasak = ft.yasak_sorular()
    Y = ist.gom([q for _, q in yasak], r["embedding_modeli"], parti=32)
    S = V @ Y.T
    yj = S.argmax(1); yk = S.max(1)

    lider = np.full(len(R), -1); liderler = []
    L = np.zeros((0, V.shape[1]), dtype=np.float32)
    for b in range(0, len(R), BLOK):
        blok = V[b:b + BLOK]
        sl = blok @ L.T if len(L) else np.zeros((len(blok), 0), dtype=np.float32)
        yeni = []
        for i in range(len(blok)):
            gi = b + i
            en, ei = (sl[i].max(), sl[i].argmax()) if sl.shape[1] else (-1, -1)
            if yeni:
                sy = blok[[j - b for j in yeni]] @ blok[i]
                if sy.max() > en: en, ei = sy.max(), len(liderler) + int(sy.argmax())
            if en >= ESIK:
                lider[gi] = liderler[ei] if ei < len(liderler) else yeni[ei - len(liderler)]
            else:
                yeni.append(gi); lider[gi] = gi
        liderler += yeni; L = V[liderler]
        logger.info(f"gruplama {min(b + BLOK, len(R))}/{len(R)} | lider {len(liderler)}")
    boyut = np.bincount(lider, minlength=len(R))
    with open(G / "aday_gomulu.jsonl", "w", encoding="utf-8") as f:
        for i, x in enumerate(R):
            f.write(json.dumps({"id": x["id"], "sira": i, "lider": R[lider[i]]["id"], "grup_boyutu": int(boyut[lider[i]]),
                                "yasak_kosinus": round(float(yk[i]), 3), "yasak_id": yasak[yj[i]][0]}, ensure_ascii=False) + "\n")
    logger.info(f"lider {len(liderler)} | sızıntı >=0,85: {(yk >= 0.85).sum()} | >=0,80: {(yk >= 0.80).sum()}")
    print("YAZIŞMA GÖMME BİTTİ")


if __name__ == "__main__":
    main()
