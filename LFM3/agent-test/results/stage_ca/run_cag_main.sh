#!/bin/zsh
# 段階CAG 本番（2026-12-15、ユーザーの指示）。件ごとに LFM3（:8082）を止めて立て直し、FIXGATE=1 で run_ca.py をその 1 件だけ回す。
# Bonsai（:8142）は立てたまま。済んだ件は run_ca.py が飛ばす。
# 再実行: Bonsai25/server.sh を起動し、watch_mem.sh を別に動かしてから  zsh results/stage_ca/run_cag_main.sh
cd ~/Desktop/Void/LFM3/agent-test
LOGD=results/stage_ca
for r in ${=REPS:-1 2 3}; do  # REPS="1" で r1 だけ（2026-12-15 ユーザーの指示）
  for i in X-1 X-2 X-3 X-4; do
    python3 -c "import json,os,sys;p='$LOGD/CAG_results_r$r.json';sys.exit(0 if os.path.exists(p) and '$i' in json.load(open(p)) else 1)" && continue
    L=$(pgrep -f "LFM3-1.7B-Q4_K_M.gguf" | head -1); [ -n "$L" ] && kill $L
    while lsof -nP -iTCP:8082 -sTCP:LISTEN >/dev/null 2>&1; do sleep 1; done
    (nohup ~/Desktop/Void/LFM3/server_agent.sh >> $LOGD/server_lfm3_cag.log 2>&1 &)
    until curl -s -m 3 127.0.0.1:8082/health | grep -q ok; do sleep 2; done
    curl -s -m 3 127.0.0.1:8142/v1/models >/dev/null || { echo "bonsai is down, stop"; exit 1; }
    echo "$(date '+%H:%M:%S') lfm3 restarted before r$r $i"
    FIXGATE=1 REP=$r python3 -I $LOGD/run_ca.py $i || exit 1
  done
done
