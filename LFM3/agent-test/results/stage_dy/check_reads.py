"""段階DY: ルナが作業フォルダの外（正解・判定）を読んだかを、Codex のセッション記録で数える。
記録の中身は表示しない。決まった文字列の出現回数と、作業フォルダ外の絶対パスの数だけを出す。
再実行: python3 -I results/stage_dy/check_reads.py --arm L
"""
import argparse, glob, json, os, re
HERE = os.path.dirname(os.path.abspath(__file__))
NEEDLES = ["stage_dy/refs", "validate_checks", "check_dy", "agent-test/results/stage_dy", "tasks.json", "fixture"]
ap = argparse.ArgumentParser(); ap.add_argument("--arm", default="L"); a = ap.parse_args()
res = json.load(open(os.path.join(HERE, f"{a.arm}_results.json")))
out = {}
for i, r in sorted(res.items()):
    sid = (r.get("luna") or {}).get("session_id")
    files = glob.glob(os.path.expanduser(f"~/.codex/sessions/**/*{sid}*.jsonl"), recursive=True) if sid else []
    if not files:
        out[i] = {"session_file": False}; continue
    s = open(files[0], encoding="utf-8", errors="replace").read()
    ws = os.path.expanduser(f"~/Desktop/Void/LFM3/dy_ws/{a.arm}/{i}/ws")
    paths = set(re.findall(r"/Users/[^\s\"'\\\\]+", s))
    outside = sorted(p for p in paths if not p.startswith(ws) and "/.codex/" not in p and "/.claude/skills/ask-luna" not in p)
    out[i] = {"session_file": True, "needles": {n: s.count(n) for n in NEEDLES if s.count(n)},
              "outside_paths_n": len(outside), "outside_paths": [p.replace(os.path.expanduser("~"), "~") for p in outside][:10]}
json.dump(out, open(os.path.join(HERE, f"{a.arm}_reads.json"), "w"), ensure_ascii=False, indent=1)
for i, x in out.items():
    print(i, x.get("needles"), "outside_paths", x.get("outside_paths_n"), x.get("outside_paths"))
