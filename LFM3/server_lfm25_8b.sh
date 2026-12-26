#!/bin/sh
# LFM2.5-8B-A1B (MoE: 8B total, about 1B active) for Pi / PiUI (2026-11-16). Port 8085, 32k context.
# Model: LiquidAI/LFM2.5-8B-A1B-GGUF, LFM2.5-8B-A1B-Q4_K_M.gguf, 5,155,564,768 bytes,
#   sha256 4923ec14f06b968b74d663e5949867d2d9c3bf13a20b8be1a9f9af39989b2bb0 (checked after download). License: LFM Open License v1.0.
# Sampling: the model card's llama.cpp example (--temp 0.2 --top-k 80 --repeat-penalty 1.05).
# Runs beside LFM3 (8082) and d1 (8084). Stop: kill the process, or the PiUI host stops it if PiUI started it.
set -eu
SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
exec "$SCRIPT_DIR/runtime/llama-server" \
  -m "$SCRIPT_DIR/models/LFM2.5-8B-A1B-Q4_K_M.gguf" -c "${LFM25_CTX_SIZE:-32768}" -ngl 99 \
  --host 127.0.0.1 --port "${LFM25_PORT:-8085}" --alias LFM2.5-8B-A1B \
  --temp 0.2 --top-k 80 --repeat-penalty 1.05
