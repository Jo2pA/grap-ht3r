#!/bin/sh
set -eu

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
MODEL="$SCRIPT_DIR/models/LFM3-1.7B-Q4_K_M.gguf"
: "${LFM3_CTX_SIZE:=8192}"
: "${LFM3_MAX_TOKENS:=1024}"

exec "$SCRIPT_DIR/runtime/llama-cli" \
  -m "$MODEL" -c "$LFM3_CTX_SIZE" -n "$LFM3_MAX_TOKENS" -ngl 99 \
  --temp 0.1 --top-k 50 --repeat-penalty 1.1 "$@"
