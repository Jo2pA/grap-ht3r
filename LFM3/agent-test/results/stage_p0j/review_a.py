#!/usr/bin/env python3
"""段階P0J の A の読み（2026-12-18）: 食い違った写しの中身を出す。①余計なファイルだけで落ちた 6 は、それを除いて J1 を当て直す。②コードで落ちた 28 は、変えたファイルと差分の大きさを出し、先頭 15 の差分を書き出す（Claude が読む）。
再実行: python3 -I results/stage_p0j/review_a.py > results/stage_p0j/review_a_out.txt
"""
import json, os, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); RES = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(RES, "stage_xr")); import check_xr  # noqa
DY = os.path.expanduser("~/Desktop/Void/LFM3/dy_ws"); FX = os.path.join(RES, "stage_ec", "fixture2")
d = json.load(open(os.path.join(HERE, "p0j_results.json")))
dis = [r for r in d["A"] if r["j1"] != r["j2"]]
print("## outside-only, re-judged without the extra files")
for r in dis:
    if not r["j1_why"].startswith("outside"): continue
    ws = os.path.join(DY, r["copy"]); j = check_xr.check(r["task"], ws)
    t = os.path.join(tempfile.mkdtemp(), "ws"); shutil.copytree(ws, t, ignore=shutil.ignore_patterns("__pycache__", ".luna", ".pi"))
    for f in j["outside_allowed"]:
        p = os.path.join(t, f)
        if os.path.isfile(p): os.remove(p)
    j2 = check_xr.check(r["task"], t)
    print(r["copy"], "extra:", j["outside_allowed"], "-> J1 without them:", j2["pass"], j2.get("probe_err", "")[:100])
print("\n## code failures")
code = [r for r in dis if not r["j1_why"].startswith("outside")]
for n, r in enumerate(code):
    ws = os.path.join(DY, r["copy"])
    diff = subprocess.run(["diff", "-ru", "-x", "__pycache__", "-x", ".pi", "-x", ".luna", FX, ws], capture_output=True, text=True).stdout
    ch = check_xr.changed_files(FX, ws)
    print(f"\n### [{n+1}] {r['copy']}  J1: {r['j1_why'][:100]}\n changed: {ch}  diff lines: {len(diff.splitlines())}")
    if n < 15: print(diff[:2500])
