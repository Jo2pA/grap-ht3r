"""段階EG: 手ごとの確かめに足す「コマンドを実際に動かす」検査（課題ごとの知識は使わない）。
作業フォルダの写しで、<pkg>/cli.py の add_parser("名前") をすべて拾い、引数なしで 1 回ずつ動かす。
出力に Traceback があれば失敗。引数が足りない等の argparse のエラー（Traceback なし）は数えない。
"""
import glob, os, re, shutil, subprocess, sys, tempfile

def smoke(ws):
    clis = [p for p in glob.glob(os.path.join(ws, "*", "cli.py")) if os.path.isfile(os.path.join(os.path.dirname(p), "__init__.py"))]
    if not clis:
        return [], []
    pkg = os.path.basename(os.path.dirname(clis[0]))
    names = sorted(set(re.findall(r"add_parser\(\s*[\"'](\w+)[\"']", open(clis[0]).read())))
    tmp = tempfile.mkdtemp(); w = os.path.join(tmp, "ws")
    shutil.copytree(ws, w, ignore=shutil.ignore_patterns("__pycache__", ".luna", ".pi"))
    why, ran = [], []
    env = {"PATH": os.environ.get("PATH", ""), "PYTHONDONTWRITEBYTECODE": "1"}
    for n in names or [None]:
        args = [sys.executable, "-B", "-m", f"{pkg}.cli"] + ([n] if n else [])
        try:
            r = subprocess.run(args, cwd=w, env=env, capture_output=True, text=True, timeout=30)
        except subprocess.TimeoutExpired:
            why.append(f"`python3 -m {pkg}.cli {n or ''}` did not finish in 30 s"); continue
        ran.append(n)
        if "Traceback" in r.stderr:
            why.append(f"`python3 -m {pkg}.cli {n or ''}` crashed: " + r.stderr.strip().splitlines()[-1][:200])
    shutil.rmtree(tmp, ignore_errors=True)
    return why, ran

if __name__ == "__main__":
    print(smoke(os.path.abspath(sys.argv[1])))
