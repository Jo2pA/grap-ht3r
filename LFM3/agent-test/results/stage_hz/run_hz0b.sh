#!/bin/bash
# 段階HZ-0b: Bonsai に決まりを 2 つ足した依頼文で受け入れテストを書かせ、元・正解・わざとの誤りに当てる。再実行: bash results/stage_hz/run_hz0b.sh
cd ~/Desktop/Void/LFM3/agent-test
~/Desktop/Void/Bonsai25/server.sh > results/stage_hz/server_bonsai_0b.log 2>&1 &
SP=$!
for i in $(seq 1 300); do curl -s 127.0.0.1:8142/v1/models >/dev/null && break; sleep 2; done
HZ_PROMPT=v2 python3 -I results/stage_hz/hz0.py
pkill -TERM -P $SP; kill $SP 2>/dev/null; sleep 3
lsof -nP -iTCP:8142 -sTCP:LISTEN || echo "8142 free"
