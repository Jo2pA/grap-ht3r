#!/bin/zsh
# 段階CAV: 保存済みの 17 の写しに cli_check.py を当て、check_xr の結果と並べる（モデルは回さない）。
# 再実行: zsh results/stage_cav/run_cav.sh  → results/stage_cav/cav_results.txt
cd ~/Desktop/Void/LFM3/agent-test
OUT=results/stage_cav/cav_results.txt; : > $OUT
one() { # $1 名前 $2 写し $3 task
  c=$(python3 -I results/stage_cav/cli_check.py $2); x=$(python3 -I results/stage_xr/check_xr.py $3 $2 | python3 -c "import json,sys;print(json.load(sys.stdin)['pass'])")
  echo "$1\tjudge_pass=$x\tcli=$c" >> $OUT
}
for r in 1 2 3; do for i in X-1 X-2 X-3 X-4; do one CA_r$r/$i ~/Desktop/Void/LFM3/dy_ws/CA_r$r/$i $i; done; done
for i in X-1 X-2 X-3 X-4; do one CAG_r1/$i ~/Desktop/Void/LFM3/dy_ws/CAG_r1/$i $i; done
T=$(mktemp -d); cp -R ~/Desktop/Void/LFM3/dy_ws/CA_r1/X-1 $T/ws; sed -i '' 's/ ORDER BY 1//' $T/ws/pantry/store.py
one CA_r1/X-1_noORDERBY1 $T/ws X-1
cat $OUT
