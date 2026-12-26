#!/bin/zsh
# 段階CA の見張り（段階CX の watch_mem.sh の写し。止める対象だけ run_ca.py に替えた）。2 秒ごとに Bonsai と LFM3 の footprint と全体の空き率を見て、
# 合計 18 GiB 超か空き 15% 未満か電池 15% 以下になったら、run_ca.py と両サーバーをその場で止める。問いの途中（読み込み中）の膨らみも拾う。
# 再実行: zsh results/stage_ca/watch_mem.sh（両サーバーの起動後）
LOG="$(dirname "$0")/watch_mem.log"
fpg() { footprint -p "$1" 2>/dev/null | sed -nE 's/.*Footprint: ([0-9.]+) (MB|GB).*/\1 \2/p' | awk '{print ($2=="GB")?$1:$1/1024}'; }
while true; do
  B=$(pgrep -f "Bonsai25/server.py" | head -1); L=$(pgrep -f "LFM3-1.7B-Q4_K_M.gguf" | head -1)
  [ -z "$B$L" ] && { echo "$(date '+%H:%M:%S') no servers, exit" >> "$LOG"; exit 0; }
  b=$(fpg $B); l=$(fpg $L); s=$(echo "${b:-0} ${l:-0}" | awk '{printf "%.2f", $1+$2}')
  f=$(memory_pressure -Q | sed -nE 's/.*free percentage: ([0-9]+)%.*/\1/p'); p=$(pmset -g batt | grep -o '[0-9]*%' | tr -d %)
  echo "$(date '+%H:%M:%S') bonsai ${b:-0} lfm3 ${l:-0} sum $s free ${f}% batt ${p}%" >> "$LOG"
  if awk "BEGIN{exit !($s > 18)}" || [ "$f" -lt 15 ] || [ "$p" -le 15 ]; then
    echo "$(date '+%H:%M:%S') LIMIT: sum $s free ${f}% batt ${p}% -> stop" >> "$LOG"
    pkill -f "stage_ca/run_ca.py"; kill $B $L 2>/dev/null; echo "stopped: sum $s free ${f}% batt ${p}%"; exit 1
  fi
  sleep 2
done
