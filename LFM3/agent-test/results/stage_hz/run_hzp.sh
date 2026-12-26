#!/bin/bash
# 優先 3・HZ-P: BUILD_PAR=$1（2|3|4）で HZG と同じ 24 回を回す。REP_LIST で回を選ぶ（既定 "1 2 3"）、TASKS で課題を選ぶ。
# 再実行: bash results/stage_hz/run_hzp.sh 3   （済んだ件は飛ばす）
# 配線の確かめ（数えない）: REP_LIST=0 TASKS=H-2 bash results/stage_hz/run_hzp.sh 3
BP=$1; [ -z "$BP" ] && exit 2
cd ~/Desktop/Void/LFM3/agent-test
LOGD=results/stage_ca; SL=results/stage_hz/server_lfm3_p$BP.log; ML=results/stage_hz/mem_p$BP.log; TL=results/stage_hz/therm_p$BP.log
SP=""; MP=""
stop_mine() { [ -n "$SP" ] && kill $SP 2>/dev/null; sleep 2; [ -n "$SP" ] && kill -9 $SP 2>/dev/null; SP=""; [ -n "$MP" ] && kill $MP 2>/dev/null; MP=""; }
( while true; do echo "$(date '+%F %T') $(pmset -g therm | tr '\n' ' ')" >> $TL; sleep 60; done ) &
TP=$!
trap 'stop_mine; kill $TP 2>/dev/null' EXIT
for r in ${REP_LIST:-1 2 3}; do for i in ${TASKS:-H-1 H-2 H-3 H-4 Y-1 Y-2 Y-3 Y-4}; do
  case $i in H-*) TS=hx; SF=hs1; OUTP=HXZGP$BP;; Y-*) TS=hy; SF=ys1; OUTP=HYZGP$BP;; esac
  python3 -c "import json,os,sys;p='$LOGD/${OUTP}_results_r$r.json';sys.exit(0 if os.path.exists(p) and '$i' in json.load(open(p)) else 1)" && continue
  stop_mine
  while lsof -nP -iTCP:8082 -sTCP:LISTEN >/dev/null 2>&1; do sleep 1; done
  ~/Desktop/Void/LFM3/server_agent.sh >> $SL 2>&1 &
  SP=$!
  until curl -s -m 3 127.0.0.1:8082/health | grep -q ok; do sleep 2; done
  ( while kill -0 $SP 2>/dev/null; do echo "$(date '+%F %T') r$r $i rss_kb $(ps -o rss= -p $SP)" >> $ML; sleep 5; done ) &
  MP=$!
  echo "$(date '+%H:%M:%S') lfm3 (pid $SP) restarted before r$r $i  $(uptime | sed 's/.*load/load/')"
  TASKSET=$TS PLANNER=lfm3 PLAN_THINK=off PLAN_SCHEMA=1 SPLIT_FROM=$SF CLI_SIGNAL=1 BUILD_TRIES=3 ACCEPT=1 FIX_SKIP_OK=1 BUILD_PAR=$BP REP=$r python3 -I $LOGD/run_ca.py $i || { echo "run_ca failed"; exit 1; }
done; done
stop_mine; echo "server stopped $(date '+%F %T')"
