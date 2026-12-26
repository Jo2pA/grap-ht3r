#!/usr/bin/env python3
"""check_xr.py の 2026-12-18 変更（新しく足したファイルは範囲の検査で落とさない）の確かめ。正解 refs/X-3 から作る。
合格すべき: 何もしない／新しい _check.py を足す／新しいフォルダ scratch/run.sh を足す。不合格のままであるべき: 元にある README.md を書き換える／README.md を消す。
再実行: cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_p0j/test_newfiles.py
"""
import os, shutil, sys, tempfile
RES = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(RES, "stage_xr"))
import check_xr  # noqa
REF = os.path.join(RES, "stage_xr", "refs", "X-3")
def case(name, fn, want):
    d = os.path.join(tempfile.mkdtemp(), "ws"); shutil.copytree(REF, d, ignore=shutil.ignore_patterns("__pycache__")); fn(d)
    r = check_xr.check("X-3", d); ok = r["pass"] == want
    print(f"{'OK ' if ok else 'NG '} {name:22} pass={r['pass']} outside={r['outside_allowed']} extra_new={r['extra_new']}"); return ok
res = [
 case("nothing", lambda d: None, True),
 case("new _check.py", lambda d: open(f"{d}/_check.py", "w").write("print(1)\n"), True),
 case("new scratch/run.sh", lambda d: (os.makedirs(f"{d}/scratch"), open(f"{d}/scratch/run.sh", "w").write("echo\n")), True),
 case("edit README.md", lambda d: open(f"{d}/README.md", "a").write("\nnote\n"), False),
 case("delete README.md", lambda d: os.remove(f"{d}/README.md"), False),
]
print("ALL OK" if all(res) else "FAILED"); sys.exit(0 if all(res) else 1)
