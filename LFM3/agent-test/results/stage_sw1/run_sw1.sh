#!/bin/zsh
# 段階SW1: LFM3 サーバーを起動し、X 課題を r4・r5 で回して止める（PLAN.md 段階SW1）。
# 再実行: zsh results/stage_sw1/run_sw1.sh > results/stage_sw1/console.txt 2>&1
cd ~/Desktop/Void/LFM3/agent-test
~/Desktop/Void/LFM3/server_agent.sh > results/stage_sw1/server.log 2>&1 &
SP=$!; echo "server pid $SP $(date '+%F %T')"
for i in $(seq 1 120); do curl -s -m 2 http://127.0.0.1:8082/v1/models >/dev/null && break; sleep 3; done
echo "server up $(date '+%F %T')"; uptime
for r in 4 5; do MODEL=lfm3 REP=$r python3 -I results/stage_xr/run_xr.py; uptime; done
kill $SP; sleep 3; kill -9 $SP 2>/dev/null; echo "server stopped $(date '+%F %T')"
