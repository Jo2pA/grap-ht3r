#!/bin/sh
# Stage DSD: run EJ (8) then EG (6 x 3) serially for one TAG, checking the 1-min load before each item (stop if > 8).
# Rerun: cd ~/Desktop/Void/LFM3/agent-test && TAG=dsd sh results/stage_dsd/run_all.sh >> results/stage_dsd/console_dsd.txt 2>&1
cd /Users/YOU/Desktop/Void/LFM3/agent-test
TAG=${TAG:-dsd}; export TAG
load() { uptime | sed -E 's/.*load averages?: ([0-9.]+).*/\1/'; }
gate() { l=$(load); echo "[$(date '+%H:%M:%S')] load $l before $1"; awk -v l="$l" 'BEGIN{exit !(l>8)}' && { echo "STOP: load $l > 8"; exit 3; }; return 0; }
for i in P-1 P-2 P-3 P-4 P-5 P-6 P-7 P-8; do gate "EJ $i"; python3 -I results/stage_dsd/run_dsd_ej.py $i; done
for r in 1 2 3; do for i in T3-1 T3-3 T3-5 H-5 P-7 P-8; do gate "EG r$r $i"; REP=$r python3 -I results/stage_dsd/run_dsd_eg.py $i; done; done
echo "[$(date '+%H:%M:%S')] done $TAG"
