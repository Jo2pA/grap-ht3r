#!/bin/zsh
# 段階CA の見たあとの確かめ（2026-12-14 23:09）: r1 の X-1 から、Bonsai の直しの手で入った " ORDER BY 1" だけを取り除いた写しを check_xr にかける。
# 結果（23:09）: pass True。→ r1 の X-1 は直しの手が無ければ合格だった。
# 再実行: zsh results/stage_ca/cf_x1_r1.sh
cd ~/Desktop/Void/LFM3/agent-test
T=$(mktemp -d); cp -R ~/Desktop/Void/LFM3/dy_ws/CA_r1/X-1 $T/ws
sed -i '' 's/ ORDER BY 1//' $T/ws/pantry/store.py
python3 -I results/stage_xr/check_xr.py X-1 $T/ws
