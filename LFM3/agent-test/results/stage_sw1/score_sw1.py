#!/usr/bin/env python3
"""段階SW1 の集計: LFM3（上限 12）の X 課題 r1〜r5 の写しに J1（今の check_xr）を当て、課題ごとに「5 回の中に合格が 1 つでもあるか」を数える。
再実行: cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_sw1/score_sw1.py > results/stage_sw1/score_out.txt
"""
import collections, json, os, sys
RES = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(RES, "stage_xr"))
import check_xr  # noqa
DY = os.path.expanduser("~/Desktop/Void/LFM3/dy_ws")
rows = []
for t in ("X-1", "X-2", "X-3", "X-4"):
    for r in range(1, 6):
        ws = os.path.join(DY, f"XR_lfm3_r{r}", t)
        if not os.path.isdir(ws): rows.append((t, r, None, "missing")); continue
        j = check_xr.check(t, ws)
        why = j.get("probe_err") or (j.get("tests_err", "")[-80:] if not j["tests_ok"] else "") or ("outside " + ",".join(j["outside_allowed"]) if j["outside_allowed"] else "")
        rows.append((t, r, j["pass"], why[:90]))
for t, r, p, why in rows: print(f"{t} r{r}\t{'pass' if p else 'FAIL' if p is False else '-'}\t{why}")
per = collections.defaultdict(list)
for t, r, p, _ in rows: per[t].append(p)
print("\nper task:", {t: f"{sum(1 for x in v if x)}/{sum(1 for x in v if x is not None)}" for t, v in per.items()})
print("tasks with >=1 pass in r1-r3:", sum(any(x for x in v[:3]) for v in per.values()), "/4")
print("tasks with >=1 pass in r1-r5:", sum(any(x for x in v) for v in per.values()), "/4")
print("single-attempt pass rate r1-r5:", sum(1 for _, _, p, _ in rows if p), "/", sum(1 for _, _, p, _ in rows if p is not None))
