#!/bin/bash
# 優先 5-a: 観点を明示した依頼文（v3）で受け入れテストを書かせて採点する。再実行: bash results/stage_hz/run_hz0c.sh
cd ~/Desktop/Void/LFM3/agent-test
~/Desktop/Void/Bonsai25/server.sh > results/stage_hz/server_bonsai_0c.log 2>&1 &
SP=$!
for i in $(seq 1 300); do curl -s 127.0.0.1:8142/v1/models >/dev/null && break; sleep 2; done
HZ_PROMPT=v3 python3 -I results/stage_hz/hz0.py
kill $SP; sleep 5; kill -9 $SP 2>/dev/null
lsof -nP -iTCP:8142 -sTCP:LISTEN || echo "8142 free"
