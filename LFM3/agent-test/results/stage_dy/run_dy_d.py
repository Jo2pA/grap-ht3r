"""段階DY 組 D: 4 つの道具で LFM3 に渡す（2026-11-29、A・B の結果を見ながら書いたが、判定の線は PLAN.md に先に固定済み）。
  1. 分解（ルナ）: 依頼を手順に分ける。1 手 = 1〜2 ファイルの書き換え、確かめのコード付き。ルナの答えの JSON を読む。分解はルナに写しの上でさせ、ファイルの変更は捨てる。
  2. 文脈（コード）: 各手に、その手のファイルのいまの中身と、前の手でしたことの差分を付ける。
     （PLAN の「候補から Jev が選ぶ」は、この題材のファイルが全部小さく丸ごと付けられるので使わない。）
  3. 順番（コード）: 1 手ずつ lfm_run.solve に渡す。終わったら、その手のファイル以外の変更をコードが元に戻す。
     その手の確かめ（ルナが書いたコード）と既存のテストが通れば次へ。
  4. 再分解（ルナ）: 落ちた手は、その手の前の状態に戻してからルナが小さく分け直す（深さ 2 まで）。それでも落ちたらルナがその手を自分で行う（肩代わり）。
  LFM3 への手の依頼には、前置き COMMON のテストの文を入れない（テストはコードが回す）。
再実行: cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_dy/run_dy_d.py [ID ...]（済んだ件は飛ばす、ルナは計 45 回まで）
"""
import json, os, re, shutil, subprocess, sys, time, glob
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import check_dy  # noqa: E402
import run_dy  # noqa: E402
ROOT = run_dy.ROOT
sys.path.insert(0, ROOT)
import lfm_run  # noqa: E402
lfm_run.classify = lambda q: "edit"

WS_ROOT = os.path.join(run_dy.WS_ROOT, "D")
OUT_P = os.path.join(HERE, "D_results.json")
LUNA_CAP = 45
MAX_DEPTH = 2

DECOMPOSE = """次の依頼を、小さいモデル（1.7B）が 1 手ずつ実行できる手順に分けてください。ファイルは変えないでください（この作業フォルダは写しで、変更は捨てます）。

{common}
決まり:
- 1 手は 1〜2 ファイルの書き換えにする。手の指示は、何をどこにどう書くかを具体的に書く（関数名・値・行を明示）。
- 各手に、その手ができたかを確かめる Python のコードを付ける。作業フォルダの直下で `python3 -c` で実行し、できていなければ例外か 0 以外で終わるもの。標準ライブラリと shelf だけを使う。
- 依頼にないファイルを変える手は作らない。
{extra}
答えの最後に、次の形の JSON だけを ```json と ``` で囲んで書いてください:
{{"steps": [{{"id": "s1", "files": ["相対パス", ...], "instruction": "日本語の指示", "check": "Python のコード"}}]}}
"""

STEP_PROMPT = """作業フォルダは小さな Python の本の一覧 shelf です。次の 1 手だけを行ってください。ほかのファイルは変えないでください。終わったら、したことを 1 行で答えて終えてください。

全体の依頼（参考）: {req}

この手: {instruction}
変えてよいファイル: {files}

{context}"""

TAKEOVER = """この作業フォルダで、次の 1 手だけを行ってください。ほかのファイルは変えないでください。

全体の依頼（参考）: {req}
この手: {instruction}
変えてよいファイル: {files}
できたかの確かめ（python3 -c で実行）:
{check}
"""


def luna(prompt, ws, d, tag):
    t = time.time()
    p = subprocess.run([sys.executable, run_dy.DELEGATE, "--new", "--blind", "--lane", "dyd", "--dir", ws, prompt],
                       capture_output=True, text=True, timeout=1800, stdin=subprocess.DEVNULL)
    open(os.path.join(d, f"{tag}_prompt.txt"), "w").write(prompt)
    open(os.path.join(d, f"{tag}_stdout.txt"), "w").write(p.stdout)
    calls = os.path.join(ws, ".luna", "calls.jsonl")
    last = [json.loads(l) for l in open(calls) if l.strip()][-1] if os.path.exists(calls) else {}
    outs = sorted(glob.glob(os.path.join(ws, ".luna", "out", "*.txt")), key=os.path.getmtime)
    text = open(outs[-1]).read() if outs else p.stdout
    return {"exit": p.returncode, "sec": round(time.time() - t, 1), "usage": last.get("usage"),
            "quota_latest": last.get("quota_latest"), "session_id": last.get("session_id")}, text


def parse_steps(text):
    m = re.findall(r"```json\s*(\{.*?\})\s*```", text, re.S)
    if not m:
        return None
    try:
        return json.loads(m[-1])["steps"]
    except Exception:
        return None


def snap(ws):
    return {k: open(v, "rb").read() for k, v in check_dy.walk(ws).items()}


def restore(ws, s):
    now = check_dy.walk(ws)
    for k, p in now.items():
        if k not in s:
            os.remove(p)
    for k, b in s.items():
        p = os.path.join(ws, k)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "wb").write(b)


def keep_only(ws, before, files):
    """その手のファイル以外の変更を元に戻す（コードの決まり）。戻したファイルの名前を返す。"""
    after = snap(ws)
    reverted = []
    for k in set(before) | set(after):
        if k in files:
            continue
        if before.get(k) != after.get(k):
            reverted.append(k)
            p = os.path.join(ws, k)
            if k in before:
                open(p, "wb").write(before[k])
            elif os.path.exists(p):
                os.remove(p)
    return sorted(reverted)


def run_check(ws, code):
    env = {"PATH": os.environ.get("PATH", ""), "PYTHONDONTWRITEBYTECODE": "1"}
    c = subprocess.run([sys.executable, "-B", "-c", code], cwd=ws, env=env, capture_output=True, text=True, timeout=60)
    t = subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests"], cwd=ws, env=env,
                       capture_output=True, text=True, timeout=60)
    err = (c.stderr.strip().splitlines() or [""])[-1][:300]
    return c.returncode == 0 and t.returncode == 0, {"check_ok": c.returncode == 0, "check_err": err, "tests_ok": t.returncode == 0}


def diff_text(a, b):
    import difflib
    out = []
    for k in sorted(set(a) | set(b)):
        if a.get(k) != b.get(k):
            out += difflib.unified_diff((a.get(k) or b"").decode(errors="replace").splitlines(),
                                        (b.get(k) or b"").decode(errors="replace").splitlines(), k, k, lineterm="")
    return "\n".join(out)


class Ctx:
    def __init__(s, task, d, ws):
        s.task, s.d, s.ws = task, d, ws
        s.luna_calls, s.luna_log, s.steps_log, s.history = 0, [], [], []

    def call_luna(s, kind, prompt, ws):
        if s.luna_calls_total() >= LUNA_CAP:
            raise RuntimeError("luna cap")
        r, text = luna(prompt, ws, s.d, f"luna{len(s.luna_log)+1:02d}_{kind}")
        s.luna_log.append({"kind": kind, **r}); s.luna_calls += 1
        return text

    def luna_calls_total(s):
        res = json.load(open(OUT_P)) if os.path.exists(OUT_P) else {}
        return sum(v.get("luna_calls", 0) for v in res.values()) + s.luna_calls

    def plan(s, extra=""):
        s.n_plan = getattr(s, "n_plan", 0) + 1
        pw = os.path.join(os.path.dirname(s.ws), f"plan_ws{s.n_plan}")  # 正解の refs/ から離す
        shutil.rmtree(pw, ignore_errors=True); shutil.copytree(s.ws, pw, ignore=shutil.ignore_patterns("__pycache__", ".luna"))
        text = s.call_luna("decompose", DECOMPOSE.format(common=run_dy.COMMON.format(req=s.task["request"]), extra=extra), pw)
        shutil.rmtree(pw, ignore_errors=True)
        return parse_steps(text)

    def do_step(s, st, depth):
        before = snap(s.ws)
        files = st.get("files") or []
        ctx = "\n".join(f"[{f} のいまの中身]\n" + (before[f].decode(errors="replace") if f in before else "(まだ無い)") for f in files)
        if s.history:
            ctx += "\n\n[前の手でしたこと（差分）]\n" + "\n".join(s.history)[-3000:]
        prompt = STEP_PROMPT.format(req=s.task["request"], instruction=st["instruction"], files=", ".join(files), context=ctx)
        out = os.path.join(s.d, "steps", f"{len(s.steps_log)+1:02d}_{st.get('id','s')}_d{depth}")
        os.makedirs(out, exist_ok=True)
        r = lfm_run.solve(prompt, s.ws, os.path.join(out, "run"), test_cmd=run_dy.TEST_CMD, do_review=False)
        reverted = keep_only(s.ws, before, files)
        ok, info = run_check(s.ws, st.get("check") or "pass")
        rec = {"step": st.get("id"), "depth": depth, "by": "lfm3", "files": files, "ok": ok, **info, "reverted": reverted,
               "mech": r["status_mechanical"], "sec": r["seconds"], "n_tool_calls": r["n_tool_calls"]}
        s.steps_log.append(rec)
        if ok:
            s.history.append(diff_text(before, snap(s.ws))); return True
        restore(s.ws, before)
        if depth < MAX_DEPTH:
            extra = (f"\nこれは全体の依頼のうち、次の 1 手を、さらに小さく分け直す依頼です。小さいモデルはこの手に失敗しました。\n"
                     f"この手: {st['instruction']}\n変えてよいファイル: {', '.join(files)}\n確かめ: {st.get('check')}\n"
                     f"失敗の様子: 確かめ {info['check_ok']}（{info['check_err']}）、テスト {info['tests_ok']}、ほかのファイルを変えて戻された {reverted}\n"
                     f"この 1 手だけを、2〜4 の小さな手に分けてください。")
            sub = s.plan(extra)
            if sub:
                for x in sub:
                    if not s.do_step(x, depth + 1):
                        return False
                return True
        # 肩代わり
        s.call_luna("takeover", TAKEOVER.format(req=s.task["request"], instruction=st["instruction"], files=", ".join(files),
                                                check=st.get("check")), s.ws)
        keep_only(s.ws, before, files + ["LUNA_WORKLOG.md"])
        ok2, info2 = run_check(s.ws, st.get("check") or "pass")
        s.steps_log.append({"step": st.get("id"), "depth": depth, "by": "luna", "files": files, "ok": ok2, **info2})
        if ok2:
            s.history.append(diff_text(before, snap(s.ws)))
        return ok2


def main():
    ids = sys.argv[1:]
    tasks = json.load(open(os.path.join(HERE, "tasks.json")))["tasks"]
    res = json.load(open(OUT_P)) if os.path.exists(OUT_P) else {}
    for task in tasks:
        i = task["id"]
        if (ids and i not in ids) or i in res:
            continue
        d = os.path.join(HERE, "D", i); ws = os.path.join(WS_ROOT, i, "ws")
        shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
        shutil.rmtree(os.path.dirname(ws), ignore_errors=True)
        shutil.copytree(check_dy.FIXTURE, ws, ignore=shutil.ignore_patterns("__pycache__"))
        c = Ctx(task, d, ws); t = time.time(); err = None
        try:
            steps = c.plan()
            json.dump(steps, open(os.path.join(d, "plan.json"), "w"), ensure_ascii=False, indent=1)
            if not steps:
                err = "no plan"
            else:
                for st in steps:
                    if not c.do_step(st, 1):
                        err = f"step {st.get('id')} failed"; break
        except RuntimeError as e:
            err = str(e)
        fin = check_dy.check(i, ws)
        json.dump(fin, open(os.path.join(d, "check.json"), "w"), ensure_ascii=False, indent=1)
        n_lfm = sum(1 for x in c.steps_log if x["by"] == "lfm3"); n_lfm_ok = sum(1 for x in c.steps_log if x["by"] == "lfm3" and x["ok"])
        res[i] = {"pass": fin["pass"], "probe_err": fin.get("probe_err"), "outside_allowed": fin["outside_allowed"], "err": err,
                  "sec": round(time.time() - t, 1), "luna_calls": c.luna_calls,
                  "luna_kinds": [x["kind"] for x in c.luna_log], "luna": c.luna_log,
                  "lfm_steps": n_lfm, "lfm_steps_ok": n_lfm_ok, "max_depth": max([x["depth"] for x in c.steps_log] or [0]),
                  "steps": c.steps_log, "time": time.strftime("%Y-%m-%d %H:%M:%S")}
        json.dump(res, open(OUT_P, "w"), ensure_ascii=False, indent=1)
        print(i, "pass" if fin["pass"] else "FAIL", "luna", c.luna_calls, [x["kind"] for x in c.luna_log],
              f"lfm {n_lfm_ok}/{n_lfm}", err or "", flush=True)


if __name__ == "__main__":
    main()
