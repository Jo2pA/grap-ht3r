#!/bin/sh
# LFM3-1.7B for Pi / PiUI (2026-11-15): thinking on, 32k context, port 8082.
# Settings from ~/Desktop/Void/LFM3/agent-test/PLAN.md (stages V/W): --reasoning on, -c 32768 (8192 gave empty answers).
# server.sh (thinking off, 8k) is kept unchanged for the older uses.
set -eu
SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
exec "$SCRIPT_DIR/runtime/llama-server" \
  -m "$SCRIPT_DIR/models/LFM3-1.7B-Q4_K_M.gguf" -c "${LFM3_CTX_SIZE:-32768}" -ngl 99 \
  --host 127.0.0.1 --port "${LFM3_PORT:-8082}" --alias LFM3-1.7B \
  --temp 0.1 --top-k 50 --repeat-penalty 1.1 --reasoning on
