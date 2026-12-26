"""優先 5-a の採点（2026-12-19、Claude）。runs_v3/ のテストを、元・正解・わざとの誤りに関数ごとに当てて順位を見る（HZ-1 と同じ）。
回帰: HZG r2 H-1 の不合格の写しを、v1・v3 のテストが全部は通さないか。
再実行: cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_hz/hz0c_score.py
"""
import json, os, sys
R = "results"
for p in ("stage_hz", "stage_hx", "stage_hy", "stage_xr", "stage_dy"): sys.path.insert(0, f"{R}/{p}")
import hz1, check_hx, check_hy, validate_hx, validate_hy
rank = 0; n = 0
for chk, val, pkg in ((check_hx, validate_hx, "pantry"), (check_hy, validate_hy, "shelf")):
    for tid in chk.TASKS:
        f = f"{R}/stage_hz/runs_v3/{tid}/test_accept.py"
        if not os.path.exists(f): print(tid, "no test"); continue
        code = open(f).read(); n += 1
        _, no = hz1.per_test(chk.FX[pkg], code); rf, nr = hz1.per_test(os.path.join(os.path.dirname(chk.__file__), "refs", tid), code); _, nb = hz1.per_test(val.ws_from("bad", tid), code)
        ok = nr > no and nr > nb; rank += ok
        print(tid, f"orig {no} ref {nr}/{len(rf)} bad {nb} rank_ok {ok}")
print(f"rank {rank}/{n}")
reg = os.path.expanduser("~/Desktop/Void/LFM3/dy_ws/HXZG_r2/H-1")
for v in ("runs", "runs_v3"):
    acc, k = hz1.per_test(reg, open(f"{R}/stage_hz/{v}/H-1/test_accept.py").read())
    print("regression HZG r2 H-1", v, f"{k}/{len(acc)}", "caught" if k < len(acc) else "NOT caught")
