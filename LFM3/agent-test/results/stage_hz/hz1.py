"""段階HZ-1（2026-12-19、Claude（Opus 5.5）が回す前に書いた）: HZ-0 で Bonsai が書いた受け入れテストを、テストの関数ごとに数える。
元・正解・わざとの誤りで、通った関数の数を比べる。モデルは呼ばない。
再実行: cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_hz/hz1.py
"""
import json, os, re, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); RES = os.path.dirname(HERE)
for p in ("stage_hx", "stage_hy", "stage_xr", "stage_dy"): sys.path.insert(0, os.path.join(RES, p))
import check_hx, check_hy, validate_hx, validate_hy  # noqa: E402

def per_test(ws, code):
    """受け入れテストの関数ごとの合否 {名前: True/False} と、通った数を返す。"""
    d = os.path.join(tempfile.mkdtemp(), "ws"); shutil.copytree(ws, d, ignore=shutil.ignore_patterns("__pycache__", ".pi"))
    open(os.path.join(d, "tests", "test_accept.py"), "w").write(code)
    # 2026-12-19 直し: -v の出力を正規表現で読むと、docstring のあるテストを取りこぼした（測る側の誤り）。unittest の結果の物から直接取る。
    runner = ("import json, unittest\n"
              "s = unittest.defaultTestLoader.discover('tests', pattern='test_accept.py')\n"
              "r = unittest.TestResult(); s.run(r)\n"
              "bad = {t.id() for t, _ in r.failures + r.errors + r.unexpectedSuccesses}\n"
              "def walk(x):\n"
              "    for t in x:\n"
              "        yield from (walk(t) if isinstance(t, unittest.TestSuite) else [t])\n"
              "ids = [t.id() for t in walk(unittest.defaultTestLoader.discover('tests', pattern='test_accept.py'))]\n"
              "print(json.dumps({i.split('.')[-1] if '_FailedTest' not in i else i: i not in bad for i in ids}))\n")
    r = subprocess.run([sys.executable, "-B", "-c", runner], cwd=d, capture_output=True, text=True, timeout=120,
                       env={"PATH": os.environ.get("PATH", ""), "PYTHONDONTWRITEBYTECODE": "1"})
    shutil.rmtree(os.path.dirname(d), ignore_errors=True)
    try:
        res = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        res = {"_run_failed": False}
    return res, sum(res.values())

if __name__ == "__main__":
    out = {}; usable = 0
    for chk, val, pkg in ((check_hx, validate_hx, "pantry"), (check_hy, validate_hy, "shelf")):
        for tid in chk.TASKS:
            code = open(os.path.join(HERE, "runs", tid, "test_accept.py")).read()
            o, no = per_test(chk.FX[pkg], code); rf, nr = per_test(os.path.join(os.path.dirname(chk.__file__), "refs", tid), code); b, nb = per_test(val.ws_from("bad", tid), code)
            ok = nr > no and nr > nb; usable += ok
            out[tid] = {"usable": ok, "n_tests": len(rf), "orig": no, "ref": nr, "bad": nb, "ref_fails": [k for k, v in rf.items() if not v]}
            print(f"{tid} usable={ok!s:5} tests={len(rf)} pass: orig={no} ref={nr} bad={nb}  ref_fails={out[tid]['ref_fails']}")
    json.dump(out, open(os.path.join(HERE, "hz1_results.json"), "w"), ensure_ascii=False, indent=1)
    print("usable", usable, "/", len(out))
