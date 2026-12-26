#!/bin/zsh
# 段階XNTG の電池見張り（2026-12-14、電源アダプタなし）。5 分ごとに電池を記録し、15% 以下で回し役（run_xr.py）と Nanbeige サーバーを止める。
# 再実行: zsh results/stage_xr/battery_watch.sh
LOG="$(dirname "$0")/battery_xntg.log"
while pgrep -f run_xr.py >/dev/null; do
  p=$(pmset -g batt | grep -o '[0-9]*%' | tr -d %)
  echo "$(date '+%H:%M') ${p}% load $(sysctl -n vm.loadavg | awk '{print $2}')" >> "$LOG"
  if [ "$p" -le 15 ]; then
    echo "$(date '+%H:%M') stop: battery ${p}% <= 15" >> "$LOG"
    pkill -f run_xr.py; pkill -f "Nanbeige43/model"; echo "stopped at ${p}%"; exit 0
  fi
  sleep 300
done
echo "runner finished; last $(tail -1 "$LOG")"
