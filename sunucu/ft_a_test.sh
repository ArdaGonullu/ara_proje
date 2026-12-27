#!/bin/bash
# F1 — Yol A testi: LoRA'sı GÖMÜLMÜŞ tek model dosyasının Titan'da denenmesi (İNDİRME YOK, ~15 dk).
# Üretim dosyalarına DOKUNMAZ: QAT GGUF ve baslat.sh aynen kalır. Yeni model, SOHBET_EK="-m <dosya>" ile
# yüklenir (llama-server son -m'yi kullanır); yüklenen dosya sunucunun /props cevabından doğrulanır.
#   Sıra: taban (30 soru) → Yol A (30) → taban tekrar (30)  [ısınma dengesi + belirlenimcilik kontrolü]
#   Ölçülen: hız, asistan kafası kabul oranı, girdi token sayıları (tokenizer/şablon aynı mı), kaç cevap değişti,
#            Yol A cevaplarının Yol B (ayrı LoRA, hiz_ftp_lora) cevaplarına benzerliği.
#   Sorular: 10_hiz'in sabit 30 sorusu (yalnızca hız/duman testi; kaliteye göre ayar YAPILMAZ).
# Kullanım (Titan'da, nvidia-smi ile GPU boşken; model ~/fbe-rag/modeller/ft/ altında):
#   setsid nohup bash ~/fbe-rag/proje/sunucu/ft_a_test.sh > ~/fbe-rag/ft_a_test.log 2>&1 < /dev/null &
# Bitince logun son satırı: "FT YOL A TESTİ BİTTİ (...)"
set -u
cd ~/fbe-rag/proje && source .venv/bin/activate
MODEL=${MODEL:-$HOME/fbe-rag/modeller/ft/gemma-4-E4B-qat-fbe-pilot-q4_0.gguf}
OZET=$(dirname "$MODEL")/yol_a_ozet.json
OUT=~/fbe-rag/ft_a; mkdir -p "$OUT"
echo "Başlangıç $(date '+%d.%m %H:%M')"
[ -f "$MODEL" ] || { echo "HATA: model dosyası yok: $MODEL"; echo "FT YOL A TESTİ BİTTİ (hata)"; exit 1; }
echo "===== 0) dosya kontrolü ====="
SHA=$(sha256sum "$MODEL" | cut -d' ' -f1); echo "model: $MODEL ($(du -h "$MODEL" | cut -f1)) sha256 ${SHA:0:16}…"
URETIM=$(ls -S ~/fbe-rag/modeller/gemma4-e4b-qat/*.gguf | grep -v '/mtp-' | head -1)
python3 - "$OZET" "$SHA" "$URETIM" <<'PY'
import json, os, sys
ozet, sha, uretim = sys.argv[1:4]
iz = os.path.expanduser("~/fbe-rag/donmus/d41/parmak_izleri.sha256")
u_sha = next((l.split()[0] for l in open(iz) if l.strip().endswith(os.path.basename(uretim))), None) if os.path.exists(iz) else None
print("üretim dosyası (dondurulmuş parmak izi):", os.path.basename(uretim), (u_sha or "?")[:16] + "…")
if os.path.exists(ozet):
    o = json.load(open(ozet))
    print("Colab özetindeki son dosya sha256 ile aynı mı:", o.get("son_sha256") == sha)
    print("Colab'da karşılaştırılan Google dosyası = Titan'daki üretim dosyası mı:", o.get("google_sha256") == u_sha)
    t = o.get("taban_google_karsilastirma", {})
    print(f"Colab: LoRA'sız bizim Q4_0 ↔ Google: {t.get('ayni')}/{t.get('ortak')} tensör bayt bayt aynı, farklı {t.get('farkli')}, tür farkı {t.get('tip_farki')}")
else:
    print("yol_a_ozet.json yok (", ozet, ") — sha256 karşılaştırması atlandı")
PY
hazir_bekle() {
  for i in $(seq 1 90); do
    curl -sf http://127.0.0.1:8080/health >/dev/null && curl -sf http://127.0.0.1:8081/health >/dev/null \
      && curl -sf http://127.0.0.1:8082/health >/dev/null && return 0; sleep 5; done; return 1; }
kos() {   # kos <etiket> [SOHBET_EK değeri]
  ~/fbe-rag/llama/durdur.sh >/dev/null; sleep 3
  SOHBET_MODEL=gemma4-qat SOHBET_EK="${2:-}" ~/fbe-rag/llama/baslat.sh | grep -i sohbet
  if hazir_bekle; then
    echo "yüklenen model: $(curl -s http://127.0.0.1:8080/props | python3 -c 'import json,sys; print(json.load(sys.stdin).get("model_path"))')"
    python src/10_hiz.py --etiket "$1" --n 30 > "$OUT/$1.log" 2>&1 || echo "HATA: $1 yarıda kaldı ($OUT/$1.log)"
    grep -h "HIZ ÖZETİ" "$OUT/$1.log" | sed 's/^.*HIZ ÖZETİ/HIZ ÖZETİ/'
  else
    echo "HATA: $1 için sunucu açılmadı — sohbet.log son satırlar:"; tail -15 ~/fbe-rag/llama/sohbet.log
  fi
}
echo "===== 1) taban ====="; kos fta_taban1
echo "===== 2) Yol A (LoRA gömülü tek dosya) ====="; kos fta_a "-m $MODEL"
echo "===== 3) taban tekrar ====="; kos fta_taban2
~/fbe-rag/llama/durdur.sh >/dev/null
echo "===== karşılaştırma ====="
python3 - <<'PY'
import json, os, difflib
D = "veri/degerlendirme"
L = lambda e: {r["id"]: r for r in map(json.loads, open(f"{D}/hiz_{e}.jsonl"))} if os.path.exists(f"{D}/hiz_{e}.jsonl") else {}
t1, a, t2, b = L("fta_taban1"), L("fta_a"), L("fta_taban2"), L("ftp_lora")
if not (t1 and a and t2): print("eksik koşu var, karşılaştırma yapılamadı"); raise SystemExit
ort = [i for i in a if i in t1 and i in t2 and all(R[i].get("zamanlama") and R[i].get("cevap") for R in (t1, a, t2))]
def ozet(R):
    z = lambda k: sum((R[i]["zamanlama"].get(k) or 0) for i in ort)
    return (sum(R[i]["toplam"] for i in ort) / len(ort), z("prompt_n") / (z("prompt_ms") / 1000), z("predicted_n") / (z("predicted_ms") / 1000),
            z("draft_n_accepted") / z("draft_n") if z("draft_n") else 0, z("predicted_n") / len(ort))
for ad, R in (("taban1", t1), ("Yol A", a), ("taban2", t2)):
    o = ozet(R); print(f"{ad:7s}: toplam {o[0]:.2f} sn | okuma {o[1]:.0f} tok/sn | yazma {o[2]:.1f} tok/sn | kabul %{o[3]*100:.0f} | cevap ort {o[4]:.0f} token")
tb = [(ozet(t1)[i] + ozet(t2)[i]) / 2 for i in range(5)]; l = ozet(a)
print(f"Yol A / taban ortalaması: toplam {100*(l[0]/tb[0]-1):+.1f}% | okuma {100*(l[1]/tb[1]-1):+.1f}% | yazma {100*(l[2]/tb[2]-1):+.1f}% | kabul {100*(l[3]-tb[3]):+.1f} puan | cevap uzunluğu {100*(l[4]/tb[4]-1):+.1f}%")
pt = lambda R, i: (R[i]["zamanlama"].get("prompt_n") or 0) + (R[i]["zamanlama"].get("cache_n") or 0)
ayni_tok = sum(pt(a, i) == pt(t1, i) and a[i].get("token") == t1[i].get("token") for i in ort)
print(f"girdi token sayıları tabanla aynı (tokenizer + şablon aynı mı): {ayni_tok}/{len(ort)}")
print(f"belirlenimcilik: taban1 = taban2 birebir aynı cevap {sum(t1[i]['cevap'] == t2[i]['cevap'] for i in ort)}/{len(ort)}")
print(f"Yol A cevabı tabandan farklı: {sum(a[i]['cevap'] != t1[i]['cevap'] for i in ort)}/{len(ort)}")
bozuk = [i for i in ort if len(a[i]["cevap"].strip()) < 10 or "<|" in a[i]["cevap"] or "<turn" in a[i]["cevap"]]
print("bozuk görünen Yol A cevabı (çok kısa / özel token sızmış):", bozuk or "yok")
if b:
    ob = [i for i in ort if i in b and b[i].get("cevap")]
    ben = lambda x, y: difflib.SequenceMatcher(None, x, y).ratio()
    ort_ = lambda f: sum(f(i) for i in ob) / len(ob)
    print(f"metin benzerliği (0–1, {len(ob)} soru): Yol A↔Yol B {ort_(lambda i: ben(a[i]['cevap'], b[i]['cevap'])):.2f} | "
          f"Yol A↔taban {ort_(lambda i: ben(a[i]['cevap'], t1[i]['cevap'])):.2f} | Yol B↔taban {ort_(lambda i: ben(b[i]['cevap'], t1[i]['cevap'])):.2f}")
    print(f"Yol A = Yol B birebir aynı cevap: {sum(a[i]['cevap'] == b[i]['cevap'] for i in ob)}/{len(ob)}")
for i in ort[:3]:
    print("=" * 90, f"\n{i} SORU: {a[i].get('soru', '')[:150]}\n--- taban ---\n{t1[i]['cevap']}\n--- Yol A ---\n{a[i]['cevap']}")
PY
echo "======================================================================"
echo "FT YOL A TESTİ BİTTİ ($(date '+%d.%m %H:%M')) — ayrıntı: $OUT ve veri/degerlendirme/hiz_fta_*.jsonl"
echo "======================================================================"
