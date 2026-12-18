#!/bin/bash
# 🔴 TITAN — Funnel'ı ve ikinci Tailscale bağlantısını kapatır (eski fbe-demo adresi). Alan adı (VPS) etkilenmez.
# Kapı ve motor çalışmaya devam eder (yerelde). Laboratuvarın Tailscale bağlantısına dokunmaz.
# Kullanım:  bash sunucu/web/funnel_durdur.sh
DIZIN=$HOME/fbe-rag/tailscale2
if [ -f "$DIZIN/tailscaled.pid" ] && kill -0 "$(cat "$DIZIN/tailscaled.pid")" 2>/dev/null; then
  kill "$(cat "$DIZIN/tailscaled.pid")"
  for i in $(seq 1 10); do kill -0 "$(cat "$DIZIN/tailscaled.pid")" 2>/dev/null || break; sleep 1; done
  rm -f "$DIZIN/tailscaled.pid"
  echo "Funnel kapatıldı (eski fbe-demo adresi kapandı; chat.hilab.yildiz.edu.tr etkilenmez)"
else
  rm -f "$DIZIN/tailscaled.pid"
  echo "Funnel zaten kapalı"
fi
