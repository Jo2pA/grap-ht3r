"""段階DY の実行（組 L: ルナ単体、組 A: LFM3 単体）。B・D は後で足す。
組 A: lfm_run.solve（Pi、試験と同じ設定、8082）。振り分けは測らず全件を編集として渡す（classify を edit に固定）。
  テストのコマンドはこの題材に合わせて unittest（ルナに伝えたものと同じ）＋ guard/undefined_names.py。差分の確認（review）は A では使わない。
作業フォルダは ~/Desktop/Void/LFM3/dy_ws/<arm>/<id>/ws（fixture の写し、正解の refs/ から離す）。
記録は results/stage_dy/<arm>/<id>/（prompt.txt・delegate_stdout.txt・diff.txt・check.json）と results/stage_dy/<arm>_results.json。
再実行: cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_dy/run_dy.py --arm L [ID ...]
  済んだ件は飛ばす。上限 15 回。
"""
import argparse, json, os, shutil, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import check_dy  # noqa: E402

WS_ROOT = os.path.expanduser("~/Desktop/Void/LFM3/dy_ws")
DELEGATE = os.path.expanduser("~/.claude/skills/ask-luna/delegate.py")
# どの組にも同じものを渡す前置き（固定）
COMMON = ("作業フォルダはこのフォルダ（小さな Python の本の一覧 shelf）です。このフォルダの中だけを読み書きしてください。"
          "テストは python3 -m unittest discover -s tests で回せます。依頼にないファイルは変えないでください。\n\n依頼:\n{req}\n")
CAP = {"L": 15, "A": 15, "B": 15}
ROOT = os.path.dirname(os.path.dirname(HERE))
TEST_CMD = "r=0; python3 -B -m unittest discover -s tests >/dev/null 2>&1 || { python3 -B -m unittest discover -s tests; r=1; }; python3 -I -B " + os.path.join(ROOT, "guard", "undefined_names.py") + " || r=1; exit $r"



def run_L(task, d, ws):
    prompt = COMMON.format(req=task["request"])
    open(os.path.join(d, "prompt.txt"), "w").write(prompt)
    t = time.time()
    p = subprocess.run([sys.executable, DELEGATE, "--new", "--blind", "--lane", "dy", "--dir", ws, prompt],
                       capture_output=True, text=True, timeout=1800, stdin=subprocess.DEVNULL)
    open(os.path.join(d, "delegate_stdout.txt"), "w").write(p.stdout)
    open(os.path.join(d, "delegate_stderr.txt"), "w").write(p.stderr)
    rec = {}
    calls = os.path.join(ws, ".luna", "calls.jsonl")
    if os.path.exists(calls):
        last = [json.loads(l) for l in open(calls) if l.strip()][-1]
        rec = {k: last.get(k) for k in ("session_id", "seconds", "usage", "quota_latest", "model_actual")}
    return {"exit": p.returncode, "sec": round(time.time() - t, 1), "luna": rec}


def run_A(task, d, ws):
    sys.path.insert(0, ROOT)
    import lfm_run
    lfm_run.classify = lambda q: "edit"
    prompt = COMMON.format(req=task["request"])
    open(os.path.join(d, "prompt.txt"), "w").write(prompt)
    t = time.time()
    r = lfm_run.solve(prompt, ws, os.path.join(d, "run"), test_cmd=TEST_CMD, do_review=False)
    keep = {k: r.get(k) for k in ("status_mechanical", "reasons", "seconds", "n_tool_calls", "n_blocked", "tool_errors", "diff")}
    return {"exit": 0, "sec": round(time.time() - t, 1), "lfm": keep}


# 組 B（段階CR の形、A の結果を見る前に固定 2026-11-29 09:35）: A の作業フォルダを写し、
#   機械の検査（status_mechanical）が ok でない、または Jev の does_all < 0.7 なら、ルナへ渡す（CR-2 の依頼文）。
#   渡さなければ A の結果がそのまま B の結果。Jev へは 1 件 1 回（上限 15）、ルナも上限 15。
JEV_Q = {"does_all": {"type": "noul", "instructions": "Does `diff` carry out everything that `request` asks for?",
         "criteria": {"true": "Every change the request asks for appears in the diff, in every file the request names.",
                      "false": "At least one change the request asks for is missing from the diff or is done only partly."}},
         "extra": {"type": "noul", "instructions": "Does `diff` make a change that `request` did not ask for?",
         "criteria": {"true": "The diff changes some code, text or setting that the request does not mention or need.",
                      "false": "Every change in the diff is one the request asks for or needs."}}}
B_PROMPT = """小さいモデル（LFM3）がこの作業フォルダで次の依頼を実行しましたが、外側の検査で止まったので、あなたに回します。

{common}
LFM3 がした変更（差分）:
{diff}

止めた理由:
{why}

作業フォルダは、いま LFM3 の変更後の状態です。依頼どおりになっているかを確かめ、足りないところや依頼にない変更があれば直してください。
依頼どおりなら、ファイルは変えないでください。依頼に関係ないファイルは触らないでください。
最後に、何を直したか（または直さなかったか、その理由）を短く書いてください。"""


def jev(state):
    import urllib.request, urllib.error
    sys.path.insert(0, ROOT)
    import typesafe_key
    key = typesafe_key.load_key()
    if not key:
        raise SystemExit("no TypeSafe key")
    payload = {"model": "jev-latest", "state": state, "questions": JEV_Q}
    t = time.time()
    req = urllib.request.Request("https://api.typesafe.ai/v1/systemone", json.dumps(payload, ensure_ascii=False).encode(),
                                 {"Content-Type": "application/json", "Authorization": "Bearer " + key})
    try:
        resp = json.load(urllib.request.urlopen(req, timeout=60))
        out = {"answers": resp.get("answers"), "usage": resp.get("usage"), "model": resp.get("model")}
    except urllib.error.HTTPError as e:
        out = {"error": f"HTTP {e.code}"}
    except Exception as e:
        out = {"error": f"{type(e).__name__}: {str(e)[:200]}"}
    out["sec"] = round(time.time() - t, 2); out["payload"] = payload
    return out


def p_true(a):
    if isinstance(a, dict):
        for k in ("noul", "probability", "p", "value"):
            if isinstance(a.get(k), (int, float)):
                return a[k]
        if isinstance(a.get("probabilities"), dict):
            return a["probabilities"].get("true")
    return None


def run_B(task, d, ws):
    i = task["id"]
    a_res = json.load(open(os.path.join(HERE, "A_results.json")))[i]
    a_ws = os.path.join(WS_ROOT, "A", i, "ws")
    shutil.rmtree(ws); shutil.copytree(a_ws, ws, ignore=shutil.ignore_patterns("__pycache__"))
    diff = open(os.path.join(HERE, "A", i, "diff.txt")).read()
    mech = a_res["lfm"]["status_mechanical"]
    j = jev({"request": COMMON.format(req=task["request"]), "diff": diff,
             "note": "Files that do not appear in `diff` were not changed."}) if diff.strip() else {"skipped": "empty diff"}
    json.dump(j, open(os.path.join(d, "jev.json"), "w"), ensure_ascii=False, indent=1)
    da = p_true((j.get("answers") or {}).get("does_all"))
    why = []
    if mech != "ok":
        why.append("機械の検査: " + "; ".join(a_res["lfm"]["reasons"] or []))
    if da is None or da < 0.7:
        why.append(f"判定のモデルが「依頼を全部している」と言い切らなかった（does_all={da}）")
    rec = {"a_pass": a_res["pass"], "mech": mech, "does_all": da, "extra": p_true((j.get("answers") or {}).get("extra")),
           "escalated": bool(why), "why": why, "jev_error": j.get("error")}
    if why:
        prompt = B_PROMPT.format(common=COMMON.format(req=task["request"]), diff=diff or "（変更なし）", why="\n".join(why))
        open(os.path.join(d, "prompt.txt"), "w").write(prompt)
        t = time.time()
        p = subprocess.run([sys.executable, DELEGATE, "--new", "--blind", "--lane", "dyb", "--dir", ws, prompt],
                           capture_output=True, text=True, timeout=1800, stdin=subprocess.DEVNULL)
        open(os.path.join(d, "delegate_stdout.txt"), "w").write(p.stdout)
        calls = os.path.join(ws, ".luna", "calls.jsonl")
        last = [json.loads(l) for l in open(calls) if l.strip()][-1] if os.path.exists(calls) else {}
        rec["luna"] = {k: last.get(k) for k in ("session_id", "seconds", "usage", "quota_latest")}
        rec["luna_exit"] = p.returncode; rec["luna_sec"] = round(time.time() - t, 1)
    return {"exit": rec.get("luna_exit", 0), "sec": a_res["sec"] + rec.get("luna_sec", 0), "b": rec}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", required=True, choices=["L", "A", "B"])
    ap.add_argument("ids", nargs="*")
    a = ap.parse_args()
    tasks = json.load(open(os.path.join(HERE, "tasks.json")))["tasks"]
    out_p = os.path.join(HERE, f"{a.arm}_results.json")
    res = json.load(open(out_p)) if os.path.exists(out_p) else {}
    for task in tasks:
        i = task["id"]
        if a.ids and i not in a.ids:
            continue
        if i in res:
            continue
        if len(res) >= CAP[a.arm]:
            print("cap reached"); break
        d = os.path.join(HERE, a.arm, i); ws = os.path.join(WS_ROOT, a.arm, i, "ws")
        shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
        shutil.rmtree(os.path.dirname(ws), ignore_errors=True)
        shutil.copytree(check_dy.FIXTURE, ws, ignore=shutil.ignore_patterns("__pycache__"))
        r = {"L": run_L, "A": run_A, "B": run_B}[a.arm](task, d, ws)
        c = check_dy.check(i, ws)
        json.dump(c, open(os.path.join(d, "check.json"), "w"), ensure_ascii=False, indent=1)
        dd = subprocess.run(["diff", "-ru", "-x", ".luna", "-x", "LUNA_WORKLOG.md", "-x", "docs", "-x", "__pycache__",
                             check_dy.FIXTURE, ws], capture_output=True, text=True).stdout
        open(os.path.join(d, "diff.txt"), "w").write(dd)
        res[i] = {**r, "pass": c["pass"], "changed": c["changed"], "outside_allowed": c["outside_allowed"],
                  "probe_err": c.get("probe_err"), "tests_ok": c["tests_ok"], "time": time.strftime("%Y-%m-%d %H:%M:%S")}
        json.dump(res, open(out_p, "w"), ensure_ascii=False, indent=1)
        print(i, "pass" if c["pass"] else "FAIL", r["exit"], r["sec"], "s", c.get("probe_err") or "", flush=True)


if __name__ == "__main__":
    main()
