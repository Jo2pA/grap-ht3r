#!/bin/zsh
# 段階SW2c（2026-12-18、PLAN.md「段階SW2c」）: SW2 と同じで、分ける・直すの段は考える OFF ＋ JSON スキーマ。件ごとに LFM3 を立て直す（段階CA の再開後と同じ）。最後に止める。
# 再実行: zsh results/stage_sw2/run_sw2c.sh > results/stage_sw2/console_c.txt 2>&1   （済んだ件は run_ca.py が飛ばす）
cd ~/Desktop/Void/LFM3/agent-test
LOGD=results/stage_ca; SL=results/stage_sw2/server_lfm3_c.log
stop_mine() { [ -n "$SP" ] && kill $SP 2>/dev/null; sleep 2; [ -n "$SP" ] && kill -9 $SP 2>/dev/null; SP=""; }
for r in 1 2 3; do
  for i in X-1 X-2 X-3 X-4; do
    python3 -c "import json,os,sys;p='$LOGD/SW2c_results_r$r.json';sys.exit(0 if os.path.exists(p) and '$i' in json.load(open(p)) else 1)" && continue
    stop_mine
    while lsof -nP -iTCP:8082 -sTCP:LISTEN >/dev/null 2>&1; do sleep 1; done
    ~/Desktop/Void/LFM3/server_agent.sh >> $SL 2>&1 &
    SP=$!
    until curl -s -m 3 127.0.0.1:8082/health | grep -q ok; do sleep 2; done
    echo "$(date '+%H:%M:%S') lfm3 (pid $SP) restarted before r$r $i  $(uptime | sed 's/.*load/load/')"
    PLANNER=lfm3 PLAN_THINK=off PLAN_SCHEMA=1 REP=$r python3 -I $LOGD/run_ca.py $i || { stop_mine; exit 1; }
  done
done
stop_mine; echo "server stopped $(date '+%F %T')"
