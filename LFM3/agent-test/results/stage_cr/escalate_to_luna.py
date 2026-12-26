#!/usr/bin/env python3
# Stage CR-2 (PLAN.md): when the outer code escalates an LFM3 run, hand it to Luna (Codex CLI via ask-luna delegate.py). LFM3 does not decide this.
#   cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_cr/escalate_to_luna.py [CASE_RUN ...]   -> results/stage_cr/luna/<case_run>/ , luna_results.json
# Input: the escalated runs of stage Z (their ws is LFM3's post-edit folder; it is copied, never changed). Cap 9 Luna calls.
import json, os, shutil, subprocess, sys, time, importlib.util
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(H))
spec = importlib.util.spec_from_file_location("stage_y", os.path.join(ROOT, "stage_y.py")); SY = importlib.util.module_from_spec(spec); spec.loader.exec_module(SY)
CASE = {c[0]: c for c in SY.CASES}   # name -> (name, group, src, request, checker, reps)
DELEGATE = os.path.expanduser("~/.claude/skills/ask-luna/delegate.py"); CAP = 9
OUT = os.path.join(H, "luna_results.json")
PROMPT = """小さいモデル（LFM3）がこの作業フォルダで次の依頼を実行しましたが、外側の検査で止まったので、あなたに回します。

依頼:
{req}

LFM3 がした変更（差分）:
{diff}

止めた理由:
{why}

作業フォルダは、いま LFM3 の変更後の状態です。依頼どおりになっているかを確かめ、足りないところや依頼にない変更があれば直してください。
依頼どおりなら、ファイルは変えないでください。依頼に関係ないファイルは触らないでください。
最後に、何を直したか（または直さなかったか、その理由）を短く書いてください。"""
def why_of(r):
    if r["status_mechanical"] != "ok": return "機械の検査: " + "; ".join(r["reasons"])
    return "差分の確認（LFM3 に 3 回たずねた）で、YES でない答えがあった: " + " / ".join((t or "（空の答え）")[:200] for t in r["review_texts"])
rows = [r for r in json.load(open(os.path.join(ROOT, "results", "stage_z.json")))["rows"] if r["status"] == "escalate"]
want = sys.argv[1:]
res = json.load(open(OUT)) if os.path.exists(OUT) else {}
calls = sum(1 for v in res.values() if v.get("called"))
for r in rows:
    tag = f"{r['case']}_{r['run']}"
    if want and tag not in want: continue
    if tag in res and res[tag].get("called"): continue
    if calls >= CAP: print("cap reached"); break
    src = os.path.join(ROOT, "results", "stage_z", tag, "ws"); d = os.path.join(H, "luna", tag); ws = os.path.join(d, "ws")
    shutil.rmtree(d, ignore_errors=True); os.makedirs(d); shutil.copytree(src, ws)
    name, group, _, req, check, _ = CASE[r["case"]]
    prompt = PROMPT.format(req=req, diff=r["diff"], why=why_of(r)); open(os.path.join(d, "prompt.txt"), "w").write(prompt)
    t = time.time()
    p = subprocess.run([sys.executable, DELEGATE, "--new", "--lane", "lfm", "--dir", ws, prompt], capture_output=True, text=True, timeout=1800, stdin=subprocess.DEVNULL)
    sec = round(time.time() - t, 1); calls += 1
    open(os.path.join(d, "delegate_stdout.txt"), "w").write(p.stdout); open(os.path.join(d, "delegate_stderr.txt"), "w").write(p.stderr)
    try: after = bool(check(ws))
    except Exception as e: after = False
    dd = subprocess.run(["diff", "-ru", "-x", ".luna", "-x", "codex_worklog.md", "-x", "LUNA_WORKLOG.md", "-x", "__pycache__", "-x", ".pytest_cache", src, ws], capture_output=True, text=True).stdout
    open(os.path.join(d, "luna_diff.txt"), "w").write(dd)
    res[tag] = {"called": True, "case": r["case"], "run": r["run"], "lfm_correct_by_checker": r["correct"], "exit": p.returncode, "sec": sec,
                "correct_after_luna": after, "luna_changed_lines": sum(1 for l in dd.splitlines() if l[:1] in "+-" and l[:3] not in ("+++", "---")), "time": time.strftime("%Y-%m-%d %H:%M:%S")}
    json.dump(res, open(OUT, "w"), ensure_ascii=False, indent=1)
    print(tag, res[tag], flush=True)
