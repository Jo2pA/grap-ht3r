"""段階CAV の CLI の確かめ（2026-12-15、Claude（Opus 5.5）が当てる前に固定）。課題ごとの確かめ（probe）は使わない。
写しと元の fixture2 のそれぞれ一時コピーで、同じコマンドの並びを走らせ、終了コード 0 と標準出力の一致（行の順まで）を見る。
使い方: python3 -I results/stage_cav/cli_check.py <作業フォルダ>   （終了コード 0 = 一致）
"""
import json, os, shutil, subprocess, sys, tempfile
RES = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIX = os.path.join(RES, "stage_ec", "fixture2")
SEQ = [["list"], ["low"], ["add", "salt", "1", "kg"], ["list"]]
# 段階HY（2026-12-19）: 題材 shelf 用。元の shelf は add で年を文字列のまま保存し、その後の list が落ちるので、add の後の list は入れない。
SHELF = (os.path.join(RES, "stage_dy", "fixture"), "shelf", [["list"], ["add", "Dune", "Frank Herbert", "1965"]])

def run_seq(src, pkg="pantry", seq=SEQ):
    d = os.path.join(tempfile.mkdtemp(), "ws")
    shutil.copytree(src, d, ignore=shutil.ignore_patterns("__pycache__", ".pi", ".luna"))
    env = {"PATH": os.environ.get("PATH", ""), "PYTHONDONTWRITEBYTECODE": "1"}
    out = []
    for args in seq:
        r = subprocess.run([sys.executable, "-B", "-m", f"{pkg}.cli", *args], cwd=d, env=env, capture_output=True, text=True, timeout=30)
        out.append({"args": args, "code": r.returncode, "stdout": r.stdout, "stderr_tail": r.stderr.strip().splitlines()[-1][:200] if r.stderr.strip() else ""})
        if r.returncode != 0: break
    shutil.rmtree(os.path.dirname(d), ignore_errors=True)
    return out

def check(ws, fx=FIX, pkg="pantry", seq=SEQ):
    want, got = run_seq(fx, pkg, seq), run_seq(ws, pkg, seq)
    for i, w in enumerate(want):
        if i >= len(got): return {"ok": False, "why": "stopped before " + " ".join(w["args"])}
        g = got[i]
        if g["code"] != 0: return {"ok": False, "why": f"{' '.join(g['args'])}: exit {g['code']} {g['stderr_tail']}"}
        if g["stdout"] != w["stdout"]: return {"ok": False, "why": f"{' '.join(g['args'])}: output differs", "want": w["stdout"], "got": g["stdout"]}
    return {"ok": True}

if __name__ == "__main__":
    r = check(os.path.abspath(sys.argv[1])); print(json.dumps(r, ensure_ascii=False)); sys.exit(0 if r["ok"] else 1)
