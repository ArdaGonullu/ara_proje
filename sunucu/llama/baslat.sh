#!/bin/bash
# FBE RAG — llama.cpp model sunucuları (Titan X, CUDA 12.2, sm_52)
#   8080: cevap modeli. Varsayılan (D39): gemma4:e4b-qat — Google QAT Q4_0 + Unsloth QAT MTP başı (1 yuva, draft-mtp).
#         SOHBET_MODEL=gemma4 → önceki üretim modeli Q4_K_M (Ollama dosyası + Ollama MTP başı). Aday modeller:
#         SOHBET_MODEL=qwen3.5-9b | cosmos-t1 | trendyol-t1   (dosyalar ~/fbe-rag/modeller altında)
#         SOHBET_MODEL=gemma4-q40 (D37 Q4_0 deneyi; SOHBET_DRAFT=ggml ile ggml-org'un MTP dosyası)
#         SOHBET_MODEL=gemma4-qat (D38 Google QAT Q4_0; SOHBET_DRAFT=ggml ile ggml-org MTP başı)
#   8081: bge-m3 (embedding)
#   8082: bge-reranker-v2-m3 (yeniden sıralama; model dosyası varsa) — ~/fbe-rag/modeller/bge-reranker-v2-m3-Q8_0.gguf
# Ayarlanabilir:  SOHBET_MODEL=<ad>  SOHBET_NP=<yuva sayısı>  SPEC=kapali  RERANKER=kapali
#                 SOHBET_BIN=<başka llama-server>  SOHBET_EK="<ek bayraklar>"  RERANKER_EK="<ek bayraklar>"
#                 (D36 hız deneyleri için; verilmezse üretim düzeni aynen. Sonra gelen bayrak öncekini ezer.)
#                 DUSUNME_BUTCE=-1  (düşünme açık; varsayılan 0 = kapalı)
#   ör. SOHBET_MODEL=cosmos-t1 baslat.sh   (model değiştirmek için önce: durdur.sh sohbet)
# Ayarların gerekçeleri: ~/fbe-rag/proje/deney_kaydi.md (D6: -ub 2048, D7-D10: draft-mtp)
cd ~/fbe-rag/llama
BIN=~/fbe-rag/llama.cpp/build/bin/llama-server
SBIN=${SOHBET_BIN:-$BIN}
M=~/fbe-rag/ollama/modeller
NP=${SOHBET_NP:-1}
# blob <model> <katman türü>: Ollama'nın indirdiği dosyalardan istenen katmanın yolunu bulur
blob() { python3 -c "import json; m=json.load(open('$M/manifests/registry.ollama.ai/library/$1')); print('$M/blobs/'+[l['digest'] for l in m['layers'] if l['mediaType'].endswith('.$2')][0].replace(':','-'))"; }
calisiyor() { [ -f "$1.pid" ] && kill -0 "$(cat "$1.pid")" 2>/dev/null; }
MD=~/fbe-rag/modeller
SOHBET_MODEL=${SOHBET_MODEL:-gemma4-qat}   # D39 kararı (28.11): Google QAT Q4_0 + QAT MTP başı; eski Q4_K_M için SOHBET_MODEL=gemma4
SPEC_ARG=""; SPEC_AD="asistan kafası yok"
case "$SOHBET_MODEL" in
  gemma4)      MPATH="$(blob gemma4/e4b model)"; ALIAS="gemma4:e4b"
               if [ "${SPEC:-acik}" != "kapali" ]; then
                 SPEC_ARG="--spec-type draft-mtp -md $(blob gemma4/e4b draft) -ngld 99"; SPEC_AD="draft-mtp"; fi ;;
  gemma4-q40)  Q=$MD/gemma4-e4b-q4_0      # D37: ggml-org Q4_0 (en büyük dosya = model, en küçük = MTP başı)
               MPATH="$(ls -S "$Q"/*.gguf 2>/dev/null | head -1)"; ALIAS="gemma4:e4b-q4_0"
               if [ "${SPEC:-acik}" != "kapali" ]; then   # SOHBET_DRAFT=ggml → ggml-org MTP dosyası, yoksa Ollama'nınki
                 if [ "${SOHBET_DRAFT:-}" = "ggml" ]; then D="$(ls -S "$Q"/*.gguf | tail -1)"; else D="$(blob gemma4/e4b draft)"; fi
                 SPEC_ARG="--spec-type draft-mtp -md $D -ngld 99"; SPEC_AD="draft-mtp ($(basename "$D"))"; fi ;;
  gemma4-qat)  Q=$MD/gemma4-e4b-qat      # D38: Google resmî QAT Q4_0 (+ varsa Unsloth QAT MTP başı mtp-*.gguf)
               MPATH="$(ls -S "$Q"/*.gguf 2>/dev/null | grep -v '/mtp-' | head -1)"; ALIAS="gemma4:e4b-qat"
               if [ "${SPEC:-acik}" != "kapali" ]; then
                 D="$(ls "$Q"/mtp-*.gguf 2>/dev/null | head -1)"
                 if [ -z "$D" ] || [ "${SOHBET_DRAFT:-}" = "ggml" ]; then D="$(ls "$MD"/gemma4-e4b-q4_0/mtp-*.gguf | head -1)"; fi
                 SPEC_ARG="--spec-type draft-mtp -md $D -ngld 99"; SPEC_AD="draft-mtp ($(basename "$D"))"; fi ;;
  qwen3.5-9b)  MPATH="$MD/Qwen_Qwen3.5-9B-Q4_K_M.gguf"; ALIAS="qwen3.5-9b" ;;
  cosmos-t1)   MPATH="$MD/Turkish-Gemma-9b-T1.Q4_K_M.gguf"; ALIAS="cosmos-t1" ;;
  trendyol-t1) MPATH="$MD/Trendyol-LLM-8B-T1-Q4_K_M.gguf"; ALIAS="trendyol-t1" ;;
  *) echo "Bilinmeyen SOHBET_MODEL: $SOHBET_MODEL (gemma4 | gemma4-q40 | gemma4-qat | qwen3.5-9b | cosmos-t1 | trendyol-t1)"; exit 1 ;;
esac

if calisiyor sohbet; then echo "Sohbet sunucusu zaten çalışıyor: $(cat sohbet.model 2>/dev/null)"
elif [ ! -f "$MPATH" ]; then echo "Model dosyası yok: $MPATH"; exit 1
else
  nohup "$SBIN" -m "$MPATH" --alias "$ALIAS" -ngl 99 -c $((8192 * NP)) -np "$NP" -b 2048 -ub 2048 \
        $SPEC_ARG --host 127.0.0.1 --port 8080 --jinja --reasoning-budget "${DUSUNME_BUTCE:-0}" ${SOHBET_EK:-} >> sohbet.log 2>&1 &
  echo $! > sohbet.pid; echo "$ALIAS" > sohbet.model
  echo "Sohbet sunucusu başlatıldı: $ALIAS (port 8080, $NP yuva, $SPEC_AD, düşünme bütçesi ${DUSUNME_BUTCE:-0})${SOHBET_EK:+ ek: $SOHBET_EK}${SOHBET_BIN:+ ikili: $SOHBET_BIN}"
fi
if calisiyor embedding; then echo "Embedding sunucusu zaten çalışıyor"; else
  nohup "$BIN" -m "$(blob bge-m3/latest model)" --alias bge-m3 -ngl 99 --embedding --pooling cls \
        -c 8192 -b 4096 -ub 4096 --host 127.0.0.1 --port 8081 >> embedding.log 2>&1 &
  echo $! > embedding.pid; echo "Embedding sunucusu başlatıldı (port 8081)"
fi
RR=~/fbe-rag/modeller/bge-reranker-v2-m3-Q8_0.gguf
if [ "${RERANKER:-acik}" = "kapali" ]; then echo "Reranker istenmedi (RERANKER=kapali)"
elif calisiyor reranker; then echo "Reranker sunucusu zaten çalışıyor"
elif [ ! -f "$RR" ]; then echo "Reranker modeli yok ($RR) — atlandı"
else
  nohup "$BIN" -m "$RR" --alias bge-reranker-v2-m3 -ngl 99 --reranking -c 16384 -np 8 -b 2048 -ub 2048 \
        --host 127.0.0.1 --port 8082 ${RERANKER_EK:-} >> reranker.log 2>&1 &
  echo $! > reranker.pid; echo "Reranker sunucusu başlatıldı (port 8082)${RERANKER_EK:+ ek: $RERANKER_EK}"
fi
