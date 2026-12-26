#!/bin/zsh
# 段階NB の電池見張り（stage_xr/battery_watch.sh の写し）（2026-12-14、電源アダプタなし）。5 分ごとに電池を記録し、15% 以下で回し役（run_nb1.py）と Nanbeige サーバーを止める。
# 再実行: zsh results/stage_nb/battery_watch.sh
LOG="$(dirname "$0")/battery_nb1.log"
for i in $(seq 60); do pgrep -f run_nb1.py >/dev/null && break; sleep 1; done   # 回し役が立ち上がるのを待つ
while pgrep -f run_nb1.py >/dev/null; do
  p=$(pmset -g batt | grep -o '[0-9]*%' | tr -d %)
  echo "$(date '+%H:%M') ${p}% load $(sysctl -n vm.loadavg | awk '{print $2}')" >> "$LOG"
  if [ "$p" -le 15 ]; then
    echo "$(date '+%H:%M') stop: battery ${p}% <= 15" >> "$LOG"
    pkill -f run_nb1.py; pkill -f "Nanbeige43/model"; echo "stopped at ${p}%"; exit 0
  fi
  sleep 300
done
echo "runner finished; last $(tail -1 "$LOG")"
