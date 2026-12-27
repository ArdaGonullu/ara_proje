#!/bin/bash
# F1 — pilot LoRA'nın Titan'da denenmesi (İNDİRME YOK, ~15 dk). Üretim dosyalarına DOKUNMAZ:
#   QAT GGUF aynen kalır, LoRA ayrı dosyadan "--lora" ile yüklenir (SOHBET_EK üzerinden; baslat.sh değişmez).
#   Sıra: taban (30 soru) → LoRA'lı (30) → taban tekrar (30)  [ısınma dengesi + belirlenimcilik kontrolü]
#   Ölçülen: hız (okuma/yazma/toplam), asistan kafası kabul oranı, kaç cevap değişti, örnek cevaplar.
#   Sorular: geliştirme kümesinden 10_hiz'in sabit 30 sorusu (yalnızca hız/duman testi; kaliteye göre ayar YAPILMAZ).
# Kullanım (Titan'da, nvidia-smi ile GPU boşken; LoRA dosyası ~/fbe-rag/modeller/lora/ altında):
#   setsid nohup bash ~/fbe-rag/proje/sunucu/ft_pilot_test.sh > ~/fbe-rag/ft_pilot_test.log 2>&1 < /dev/null &
# Bitince logun son satırı: "FT PİLOT TESTİ BİTTİ (...)"
set -u
cd ~/fbe-rag/proje && source .venv/bin/activate
LORA=${LORA:-$HOME/fbe-rag/modeller/lora/fbe_lora_pilot_f16.gguf}
OUT=~/fbe-rag/ft_pilot; mkdir -p "$OUT"
echo "Başlangıç $(date '+%d.%m %H:%M')"
[ -f "$LORA" ] || { echo "HATA: LoRA dosyası yok: $LORA"; echo "FT PİLOT TESTİ BİTTİ (hata)"; exit 1; }
echo "LoRA: $LORA ($(du -h "$LORA" | cut -f1)) sha256 $(sha256sum "$LORA" | cut -c1-16)…"
hazir_bekle() {
  for i in $(seq 1 90); do
    curl -sf http://127.0.0.1:8080/health >/dev/null && curl -sf http://127.0.0.1:8081/health >/dev/null \
      && curl -sf http://127.0.0.1:8082/health >/dev/null && return 0; sleep 5; done; return 1; }
kos() {   # kos <etiket> [SOHBET_EK değeri]
  ~/fbe-rag/llama/durdur.sh >/dev/null; sleep 3
  SOHBET_MODEL=gemma4-qat SOHBET_EK="${2:-}" ~/fbe-rag/llama/baslat.sh | grep -i sohbet
  if hazir_bekle; then
    python src/10_hiz.py --etiket "$1" --n 30 > "$OUT/$1.log" 2>&1 || echo "HATA: $1 yarıda kaldı ($OUT/$1.log)"
    grep -h "HIZ ÖZETİ" "$OUT/$1.log" | sed 's/^.*HIZ ÖZETİ/HIZ ÖZETİ/'
  else
    echo "HATA: $1 için sunucu açılmadı — sohbet.log son satırlar:"; tail -15 ~/fbe-rag/llama/sohbet.log
  fi
}
echo "===== 1) taban (LoRA yok) ====="; kos ftp_taban1
echo "===== 2) LoRA'lı ====="
: > /tmp/ftp_logbas; wc -l < ~/fbe-rag/llama/sohbet.log > /tmp/ftp_logbas
kos ftp_lora "--lora $LORA"
echo "--- sohbet.log içinde LoRA satırları ---"
tail -n +"$(cat /tmp/ftp_logbas)" ~/fbe-rag/llama/sohbet.log | grep -iE "lora|adapter" | head -8
echo "===== 3) taban tekrar ====="; kos ftp_taban2
~/fbe-rag/llama/durdur.sh >/dev/null
echo "===== karşılaştırma ====="
python3 - <<'PY'
import json, os
D = "veri/degerlendirme"
L = lambda e: {r["id"]: r for r in map(json.loads, open(f"{D}/hiz_{e}.jsonl"))} if os.path.exists(f"{D}/hiz_{e}.jsonl") else {}
t1, lo, t2 = L("ftp_taban1"), L("ftp_lora"), L("ftp_taban2")
if not (t1 and lo and t2): print("eksik koşu var, karşılaştırma yapılamadı"); raise SystemExit
ort = [i for i in lo if i in t1 and i in t2 and all(R[i].get("zamanlama") and R[i].get("cevap") for R in (t1, lo, t2))]
def ozet(R):
    z = lambda k: sum((R[i]["zamanlama"].get(k) or 0) for i in ort)
    return (sum(R[i]["toplam"] for i in ort) / len(ort), z("prompt_n") / (z("prompt_ms") / 1000), z("predicted_n") / (z("predicted_ms") / 1000),
            z("draft_n_accepted") / z("draft_n") if z("draft_n") else 0, z("predicted_n") / len(ort))
for ad, R in (("taban1", t1), ("LoRA", lo), ("taban2", t2)):
    a = ozet(R); print(f"{ad:7s}: toplam {a[0]:.2f} sn | okuma {a[1]:.0f} tok/sn | yazma {a[2]:.1f} tok/sn | kabul %{a[3]*100:.0f} | cevap ort {a[4]:.0f} token")
tb = [(ozet(t1)[i] + ozet(t2)[i]) / 2 for i in range(5)]; l = ozet(lo)
print(f"LoRA / taban ortalaması: toplam {100*(l[0]/tb[0]-1):+.1f}% | okuma {100*(l[1]/tb[1]-1):+.1f}% | yazma {100*(l[2]/tb[2]-1):+.1f}% | kabul {100*(l[3]-tb[3]):+.1f} puan | cevap uzunluğu {100*(l[4]/tb[4]-1):+.1f}%")
print(f"belirlenimcilik: taban1 = taban2 birebir aynı cevap {sum(t1[i]['cevap'] == t2[i]['cevap'] for i in ort)}/{len(ort)}")
print(f"LoRA'lı cevap tabandan farklı: {sum(lo[i]['cevap'] != t1[i]['cevap'] for i in ort)}/{len(ort)}")
bozuk = [i for i in ort if len(lo[i]["cevap"].strip()) < 10 or "<|" in lo[i]["cevap"] or "<turn" in lo[i]["cevap"]]
print("bozuk görünen LoRA cevabı (çok kısa / özel token sızmış):", bozuk or "yok")
for i in ort[:3]:
    print("=" * 90, f"\n{i} SORU: {lo[i].get('soru', '')[:150]}\n--- taban ---\n{t1[i]['cevap']}\n--- LoRA ---\n{lo[i]['cevap']}")
PY
echo "======================================================================"
echo "FT PİLOT TESTİ BİTTİ ($(date '+%d.%m %H:%M')) — ayrıntı: $OUT ve veri/degerlendirme/hiz_ftp_*.jsonl"
echo "======================================================================"
