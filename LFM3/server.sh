#!/bin/sh
set -eu

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
MODEL="$SCRIPT_DIR/models/LFM3-1.7B-Q4_K_M.gguf"
: "${LFM3_CTX_SIZE:=8192}"
: "${LFM3_PORT:=8082}"

exec "$SCRIPT_DIR/runtime/llama-server" \
  -m "$MODEL" -c "$LFM3_CTX_SIZE" -ngl 99 \
  --host 127.0.0.1 --port "$LFM3_PORT" --alias LFM3-1.7B \
  --temp 0.1 --top-k 50 --repeat-penalty 1.1 --reasoning off
