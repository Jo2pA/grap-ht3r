#!/bin/sh
# d1-2B (Liquid AI decision model) on this Mac: 127.0.0.1:8084, POST /v1/systemone. Added 2026-11-15 (agent-test stage AD).
# The model file is a copy of the mothership's ~/models/d1-2b/d1-2B-Q4_K_M.gguf
#   sha256 adca5789ad30ae6027e8e936749bb9f19673097492ab26fa1c5b69643ca50b4b
# Use:  ./d1_server.sh        (foreground; Ctrl-C to stop)    stop from elsewhere: pkill -f 'models/d1-2B-Q4_K_M.gguf'
# Coexists with server.sh (LFM3 on 8082): about 1.1 GB more memory.
cd "$(dirname "$0")" || exit 1
exec "$PWD/runtime/llama-server" -m "$PWD/models/d1-2B-Q4_K_M.gguf" \
  --host 127.0.0.1 --port "${D1_PORT:-8084}" --alias d1-2b -ngl 99 -b 8192 -ub 8192
