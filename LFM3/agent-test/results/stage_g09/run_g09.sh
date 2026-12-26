#!/bin/bash
# 段階G09-0: LFM3 だけで HX・HY を丸ごと 1 回ずつ（3 回）。再実行: bash results/stage_g09/run_g09.sh（済んだ件は飛ばす）
cd ~/Desktop/Void/LFM3/agent-test
~/Desktop/Void/LFM3/server_agent.sh > results/stage_g09/server_lfm3.log 2>&1 &
SP=$!
for i in $(seq 1 120); do curl -s 127.0.0.1:8082/health >/dev/null && break; sleep 2; done
for r in 1 2 3; do for ts in hx hy; do TASKSET=$ts MODEL=lfm3 REP=$r python3 -I results/stage_xr/run_xr.py; done; done
pkill -TERM -P $SP; kill $SP 2>/dev/null; sleep 3
lsof -nP -iTCP:8082 -sTCP:LISTEN || echo "8082 free"
