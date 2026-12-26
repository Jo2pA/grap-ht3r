#!/bin/zsh
# 段階HZ-0（2026-12-19、PLAN.md「段階HZ-0」）: Bonsai だけを立て、hz0.py を回す。最後に止める（自分が立てた物だけ）。
# 再実行: zsh results/stage_hz/run_hz0.sh > results/stage_hz/console_hz0.txt 2>&1
cd ~/Desktop/Void/LFM3/agent-test
SL=results/stage_hz/server_bonsai.log
for p in 8082 8142; do lsof -nP -iTCP:$p -sTCP:LISTEN >/dev/null 2>&1 && { echo "port $p busy, stop"; exit 1; }; done
~/Desktop/Void/Bonsai25/server.sh >> $SL 2>&1 &
SP=$!
for i in $(seq 1 300); do curl -s -m 3 127.0.0.1:8142/v1/models >/dev/null && break; sleep 2; done
echo "$(date '+%H:%M:%S') bonsai (pid $SP) up  $(uptime | sed 's/.*load/load/')"
python3 -I results/stage_hz/hz0.py; rc=$?
pkill -TERM -P $SP 2>/dev/null; kill $SP 2>/dev/null; sleep 3
lsof -nP -iTCP:8142 -sTCP:LISTEN -t | while read q; do [ "$(ps -o ppid= -p $q | tr -d ' ')" = "$SP" -o "$q" = "$SP" ] && kill -9 $q; done
echo "rc $rc; bonsai stopped $(date '+%F %T')"; lsof -nP -iTCP:8142 -sTCP:LISTEN || echo "8142 free"
