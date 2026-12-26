#!/bin/sh
# Stage DSD (2026-12-16): same arguments as LFM3/server_agent.sh, only -m changed (alias kept LFM3-1.7B so the runners need no edits).
# MODEL=base serves the stock LFM3 for the comparison runs.
set -eu
L=/Users/YOU/Desktop/Void/LFM3
if [ "${MODEL:-dsd}" = base ]; then M="$L/models/LFM3-1.7B-Q4_K_M.gguf"; else M="$L/models/coderplus-ds41-1214/coderplus-lfm3-ds41-1214-Q4_K_M.gguf"; fi
exec "$L/runtime/llama-server" -m "$M" -c 32768 -ngl 99 --host 127.0.0.1 --port 8082 --alias LFM3-1.7B \
  --temp 0.1 --top-k 50 --repeat-penalty 1.1 --reasoning on
