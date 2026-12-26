#!/bin/zsh
# 段階HY の 1（2026-12-19、PLAN.md「段階HY」）: Bonsai だけを立て、分ける段だけを回す。最後に止める（自分が立てた物だけ）。
# 再実行: zsh results/stage_hy/run_hy_split.sh > results/stage_hy/console_split.txt 2>&1
cd ~/Desktop/Void/LFM3/agent-test
SL=results/stage_hy/server_bonsai.log
for p in 8082 8142; do lsof -nP -iTCP:$p -sTCP:LISTEN >/dev/null 2>&1 && { echo "port $p busy, stop"; exit 1; }; done
~/Desktop/Void/Bonsai25/server.sh >> $SL 2>&1 &
SP=$!
for i in $(seq 1 300); do curl -s -m 3 127.0.0.1:8142/v1/models >/dev/null && break; sleep 2; done
echo "$(date '+%H:%M:%S') bonsai (pid $SP) up  $(uptime | sed 's/.*load/load/')"
TASKSET=hy SPLIT_ONLY=1 REP=1 python3 -I results/stage_ca/run_ca.py; rc=$?
pkill -TERM -P $SP 2>/dev/null; kill $SP 2>/dev/null; sleep 3
lsof -nP -iTCP:8142 -sTCP:LISTEN -t | while read q; do [ "$(ps -o ppid= -p $q | tr -d ' ')" = "$SP" -o "$q" = "$SP" ] && kill -9 $q; done
echo "rc $rc; bonsai stopped $(date '+%F %T')"; lsof -nP -iTCP:8142 -sTCP:LISTEN || echo "8142 free"
