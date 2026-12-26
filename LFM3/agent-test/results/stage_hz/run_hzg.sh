#!/bin/zsh
# 段階HZG（2026-12-19、PLAN.md「段階HZG」）: HZ に直す段の門を足して H-1〜H-4・Y-1〜Y-4 を r1〜r3。件ごとに LFM3 を立て直す。最後に止める。
# 再実行: zsh results/stage_hz/run_hzg.sh > results/stage_hz/console_g.txt 2>&1   （済んだ件は飛ばす）
cd ~/Desktop/Void/LFM3/agent-test
LOGD=results/stage_ca; SL=results/stage_hz/server_lfm3_g.log
stop_mine() { [ -n "$SP" ] && kill $SP 2>/dev/null; sleep 2; [ -n "$SP" ] && kill -9 $SP 2>/dev/null; SP=""; }
for r in 1 2 3; do for i in H-1 H-2 H-3 H-4 Y-1 Y-2 Y-3 Y-4; do
  case $i in H-*) TS=hx; SF=hs1; OUTP=HXZG;; Y-*) TS=hy; SF=ys1; OUTP=HYZG;; esac
  python3 -c "import json,os,sys;p='$LOGD/${OUTP}_results_r$r.json';sys.exit(0 if os.path.exists(p) and '$i' in json.load(open(p)) else 1)" && continue
  stop_mine
  while lsof -nP -iTCP:8082 -sTCP:LISTEN >/dev/null 2>&1; do sleep 1; done
  ~/Desktop/Void/LFM3/server_agent.sh >> $SL 2>&1 &
  SP=$!
  until curl -s -m 3 127.0.0.1:8082/health | grep -q ok; do sleep 2; done
  echo "$(date '+%H:%M:%S') lfm3 (pid $SP) restarted before r$r $i  $(uptime | sed 's/.*load/load/')"
  TASKSET=$TS PLANNER=lfm3 PLAN_THINK=off PLAN_SCHEMA=1 SPLIT_FROM=$SF CLI_SIGNAL=1 BUILD_TRIES=3 ACCEPT=1 FIX_SKIP_OK=1 REP=$r python3 -I $LOGD/run_ca.py $i || { stop_mine; exit 1; }
done; done
stop_mine; echo "server stopped $(date '+%F %T')"
