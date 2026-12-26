#!/bin/zsh
# 段階XL: Bonsai 2.5 を起動し、X-3 を「テストは自動で回る」の 1 行つきで 3 回回して、サーバーを止める（PLAN.md 段階XL）。
# 再実行: zsh results/stage_xl/run_xl.sh > results/stage_xl/console.txt 2>&1
cd ~/Desktop/Void/LFM3/agent-test
~/Desktop/Void/Bonsai25/server.sh > results/stage_xl/server.log 2>&1 &
SP=$!; echo "server pid $SP $(date '+%F %T')"
for i in $(seq 1 120); do curl -s -m 2 http://127.0.0.1:8142/v1/models >/dev/null && break; sleep 5; done
echo "server up $(date '+%F %T')"; uptime
for r in 1 2 3; do VARIANT=autotest MODEL=bonsai25 REP=$r python3 -I results/stage_xr/run_xr.py X-3; uptime; done
kill $SP; wait $SP 2>/dev/null; echo "server stopped $(date '+%F %T')"
python3 -I results/stage_p0j/leftover_trace.py | grep -A20 "bonsai25_autotest" > results/stage_xl/trace.txt
