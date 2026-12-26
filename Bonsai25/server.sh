#!/bin/sh
# Ternary Bonsai 2.5 27B (MLX 2-bit, mlx-vlm 0.6.3 server with the pack's loader) for Pi / PiUI (2026-12-11).
# Port 8142, loopback only. Model: prism-ml/Ternary-Bonsai-2.5-27B-mlx-2bit, model.safetensors 8,595,477,990 bytes,
#   sha256 b7b1cbfa351fca7039d0c9d5ac20e5ba3d69ec03c8a0d236a16e0c7f45b7cdd1 (checked). License: Apache-2.0.
# Peak memory about 9 GB on short prompts (README.md). Thinking is off by default.
# Stop: kill the process, or the PiUI host stops it if PiUI started it. One LLM server at a time.
set -eu
SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
cd "$SCRIPT_DIR"
exec "$SCRIPT_DIR/.venv/bin/python" "$SCRIPT_DIR/server.py" --model "$SCRIPT_DIR/model" --host 127.0.0.1 --port "${BONSAI25_PORT:-8142}"
