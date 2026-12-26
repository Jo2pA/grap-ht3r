"""優先 3・HZ-P（2026-12-19、Claude）: BUILD_PAR=2|3|4 で書く段の候補を同時に作る（FIX_SKIP_OK=1・CLI_SIGNAL=1・BUILD_TRIES=3 と組。頭は HXZGP<k>/hg<r>p<k>）。
段階HZG（2026-12-19、Claude）: FIX_SKIP_OK=1 で、選んだ書き方が既存テスト＋CLI を通っていたら直す段を飛ばす（ACCEPT=1 と組。頭は HXZG/hg・HYZG/yg）。
段階HZ（2026-12-19、Claude）: ACCEPT=1 で、書く段の選び直しの合図に Bonsai の受け入れテスト（stage_hz/runs/<課題>/test_accept.py、作業フォルダには置かない）を足す。
全部は通らなければ、既存テスト＋CLI を通った回のうち受け入れテストの通った数が最も多い回を採る。BUILD_TRIES=3・TASKSET=hx|hy と組。頭は HXZ/hz・HYZ/yz。
段階HY（2026-12-19、Claude）: TASKSET=hy で題材を shelf（stage_dy/fixture）・課題を stage_hy/tasks_hy.json・判定を check_hy.py に替える（頭に HY / y）。SPLIT_FROM=ys1。
段階HX（2026-12-19、Claude）: TASKSET=hx で課題を stage_hx/tasks_hx.json・判定を check_hx.py に替える（名前の頭に HX / h が付く）。
SPLIT_ONLY=1（Bonsai だけ立てる）で分ける段だけ回して split_steps.json を残す。SPLIT_FROM=hs1 でそれを読む。
再実行: TASKSET=hx SPLIT_ONLY=1 REP=1 python3 -I results/stage_ca/run_ca.py ／ TASKSET=hx PLANNER=lfm3 PLAN_THINK=off PLAN_SCHEMA=1 SPLIT_FROM=hs1 CLI_SIGNAL=1 BUILD_TRIES=3 REP=1 python3 -I results/stage_ca/run_ca.py
段階SW5（2026-12-19、Claude）: BUILD_TRIES=3 で、書く段のあと既存テストか CLI の確かめが落ちたら、元に戻して書く段をやり直す（3 回まで）。CLI_SIGNAL=1 と組で使う。
再実行: PLANNER=lfm3 PLAN_THINK=off PLAN_SCHEMA=1 SPLIT_FROM=r1 CLI_SIGNAL=1 BUILD_TRIES=3 REP=1 python3 -I results/stage_ca/run_ca.py X-1
段階SW4（2026-12-19、Claude）: CLI_SIGNAL=1 で直す段に CLI の確かめ（stage_cav/cli_check.py）の結果も渡す。SPLIT_FROM=r1 と組で使う。
再実行: PLANNER=lfm3 PLAN_THINK=off PLAN_SCHEMA=1 SPLIT_FROM=r1 CLI_SIGNAL=1 REP=1 python3 -I results/stage_ca/run_ca.py X-1
段階SW3（2026-12-19、Claude）: SPLIT_FROM=r1 で分ける段を段階CA の runs_r1/<課題>/split_steps.json の読み込みに替える（Bonsai は呼ばない）。PLANNER=lfm3 PLAN_THINK=off PLAN_SCHEMA=1 と組で使う。
再実行: PLANNER=lfm3 PLAN_THINK=off PLAN_SCHEMA=1 SPLIT_FROM=r1 REP=1 python3 -I results/stage_ca/run_ca.py
段階SW2c（2026-12-18）: PLAN_SCHEMA=1 で分ける・直すの応答をスキーマで制約する
再実行: PLANNER=lfm3 PLAN_THINK=off PLAN_SCHEMA=1 REP=1 python3 -I results/stage_ca/run_ca.py
段階SW2b（2026-12-18）: PLAN_THINK=off で分ける・直すの思考を無効にする
再実行: PLANNER=lfm3 PLAN_THINK=off REP=1 python3 -I results/stage_ca/run_ca.py
段階SW2（2026-12-18）: PLANNER=lfm3 で分ける・直すを LFM3 に替える
再実行: LFM3/server_agent.sh を先に起動し、PLANNER=lfm3 REP=1 python3 -I results/stage_ca/run_ca.py
段階CA（2026-12-14、PLAN.md「段階CA」）: Bonsai 2.5 が手を分け、LFM3 が手を 1 つずつ書き、Bonsai が直しの手を 1 回だけ出す。
課題は段階XR の tasks_xr.json、判定は check_xr.py（XR と同じ）。両サーバーを並べて立てる（ユーザーの指示）。
  1. 分ける（Bonsai :8142、1 回）: 依頼・allowed・全ファイルの中身 → {"steps":[{file, instruction}]}（1 手 1 ファイル、6 手まで、allowed の .py だけ）
  2. 書く（LFM3 :8082、Pi、手ごと）: run_eb の手のループと同じ（対象ファイルの中身＋前の手の差分、keep_only、2 回まで）。確かめは構文と「変えた」だけ。
     2 回とも落ちた手は元に戻して次の手へ進む（直しの段で拾えるように）。
  3. 直し（Bonsai、1 回）: 既存テストを走らせ、依頼・全差分・テスト出力の末尾 → 直しの手 0〜3 個 → LFM3 が書く。check_xr の probe は見せない。
  4. check_xr.check で判定。
再実行: Bonsai25/server.sh と LFM3/server_agent.sh を起動してから
  cd ~/Desktop/Void/LFM3/agent-test && REP=0 python3 -I results/stage_ca/run_ca.py X-3   （REP=0 は配線の確かめ、数えない。済んだ件は飛ばす）
"""
import json, os, re, shutil, subprocess, sys, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); RES = os.path.dirname(HERE); ROOT = os.path.dirname(RES)
for p in (ROOT, os.path.join(RES, "stage_xr"), os.path.join(RES, "stage_eb"), os.path.join(RES, "stage_dy")): sys.path.insert(0, p)
import lfm_run, check_xr, run_dy_d  # noqa: E402
import run_eb  # noqa: E402  （check_step だけ使う）
lfm_run.classify = lambda q: "edit"
BONSAI = ("http://127.0.0.1:8142/v1/chat/completions", "/Users/YOU/Desktop/Void/Bonsai25/model")
REP = os.environ.get("REP", "0"); FIXGATE = os.environ.get("FIXGATE") == "1"  # 段階CAG（2026-12-15）: 1 ならテストが通ったら直しの段を飛ばす
PLANNER = os.environ.get("PLANNER", "bonsai")
assert PLANNER in ("bonsai", "lfm3")
PLAN_THINK = os.environ.get("PLAN_THINK", "on")
assert PLAN_THINK in ("on", "off")
assert PLAN_THINK != "off" or PLANNER == "lfm3"
PLAN_SCHEMA = os.environ.get("PLAN_SCHEMA", "0")
assert PLAN_SCHEMA in ("0", "1")
assert PLAN_SCHEMA != "1" or (PLANNER == "lfm3" and PLAN_THINK == "off")
assert not (PLANNER == "lfm3" and FIXGATE)
if PLANNER == "lfm3": BONSAI = ("http://127.0.0.1:8082/v1/chat/completions", "LFM3-1.7B")
PRE = "CAG" if FIXGATE else "CA"; TAG = f"g{REP}" if FIXGATE else f"r{REP}"
if PLANNER == "lfm3": PRE, TAG = "SW2", f"s{REP}"
if PLANNER == "lfm3" and PLAN_THINK == "off": PRE, TAG = "SW2b", f"t{REP}"
if PLAN_SCHEMA == "1": PRE, TAG = "SW2c", f"u{REP}"
SPLIT_FROM = os.environ.get("SPLIT_FROM", "")
assert SPLIT_FROM in ("", "r1", "hs1", "ys1")
assert not SPLIT_FROM or PLAN_SCHEMA == "1"
if SPLIT_FROM: PRE, TAG = "SW3", f"v{REP}"
CLI_SIGNAL = os.environ.get("CLI_SIGNAL", "0")
assert CLI_SIGNAL in ("0", "1")
assert CLI_SIGNAL == "0" or SPLIT_FROM
if CLI_SIGNAL == "1":
    PRE, TAG = "SW4", f"w{REP}"; sys.path.insert(0, os.path.join(RES, "stage_cav")); import cli_check  # noqa: E402
BUILD_TRIES = int(os.environ.get("BUILD_TRIES", "1"))
assert BUILD_TRIES in (1, 3)
assert BUILD_TRIES == 1 or CLI_SIGNAL == "1"
if BUILD_TRIES == 3: PRE, TAG = "SW5", f"x{REP}"
TASKSET = os.environ.get("TASKSET", "xr"); SPLIT_ONLY = os.environ.get("SPLIT_ONLY", "0")
assert TASKSET in ("xr", "hx", "hy") and SPLIT_ONLY in ("0", "1")
assert (SPLIT_FROM == "ys1") <= (TASKSET == "hy")
assert (SPLIT_FROM == "hs1") <= (TASKSET == "hx") and (SPLIT_FROM == "r1") <= (TASKSET == "xr")
assert SPLIT_ONLY == "0" or (PLANNER == "bonsai" and not FIXGATE and TASKSET in ("hx", "hy"))
if SPLIT_ONLY == "1": PRE, TAG = "split", f"s{REP}"
if TASKSET == "hx":
    PRE, TAG = "HX" + PRE, "h" + TAG; sys.path.insert(0, os.path.join(RES, "stage_hx")); import check_hx  # noqa: E402
if TASKSET == "hy":
    PRE, TAG = "HY" + PRE, "y" + TAG; sys.path.insert(0, os.path.join(RES, "stage_hy")); import check_hy  # noqa: E402
JUDGE = {"hx": lambda: check_hx.check, "hy": lambda: check_hy.check}.get(TASKSET, lambda: check_xr.check)()
FXDIR = check_hy.FX["shelf"] if TASKSET == "hy" else check_xr.FX["pantry"]
ACCEPT = os.environ.get("ACCEPT", "0")
assert ACCEPT in ("0", "1")
assert ACCEPT == "0" or (BUILD_TRIES == 3 and TASKSET in ("hx", "hy"))
if ACCEPT == "1":
    PRE, TAG = {"hx": "HXZ", "hy": "HYZ"}[TASKSET], {"hx": "hz", "hy": "yz"}[TASKSET] + REP; sys.path.insert(0, os.path.join(RES, "stage_hz")); import hz1  # noqa: E402
FIX_SKIP_OK = os.environ.get("FIX_SKIP_OK", "0")
assert FIX_SKIP_OK in ("0", "1") and (FIX_SKIP_OK == "0" or ACCEPT == "1")
if FIX_SKIP_OK == "1": PRE, TAG = PRE + "G", {"hx": "hg", "hy": "yg"}[TASKSET] + REP
FIX_RECHECK = os.environ.get("FIX_RECHECK", "0")   # 優先 5-b（2026-12-19）: 1 なら直す段の後に検査をやり直し、良くなっていなければ直す前に戻す（ACCEPT=1・CLI_SIGNAL=1 と組）。既定 0 は従来どおり
assert FIX_RECHECK in ("0", "1") and (FIX_RECHECK == "0" or (ACCEPT == "1" and CLI_SIGNAL == "1"))
BUILD_PAR = int(os.environ.get("BUILD_PAR", "1"))   # 優先 3・HZ-P（2026-12-19）: 書く段の候補を BUILD_PAR 本ずつ同時に作る（LFM3 サーバー 1 台の並列の枠を使う）。1 なら従来どおり
assert 1 <= BUILD_PAR <= 4 and (BUILD_PAR == 1 or (FIX_SKIP_OK == "1" and CLI_SIGNAL == "1" and BUILD_TRIES == 3))
if BUILD_PAR > 1: PRE, TAG = PRE + f"P{BUILD_PAR}", TAG + f"p{BUILD_PAR}"
OUT = os.path.join(HERE, f"{PRE}_results_r{REP}.json"); WS_ROOT = os.path.expanduser(f"~/Desktop/Void/LFM3/dy_ws/{PRE}_r{REP}")
TASKS = {t["id"]: t for t in json.load(open({"hx": os.path.join(RES, "stage_hx", "tasks_hx.json"), "hy": os.path.join(RES, "stage_hy", "tasks_hy.json")}.get(TASKSET, os.path.join(RES, "stage_xr", "tasks_xr.json"))))["tasks"]}
MAX_SPLIT, MAX_FIX = 6, 3

SPLIT = """あなたは作業の段取り役です。小さな Python の台所の在庫一覧 pantry に対する次の依頼を、手に分けてください。
手は別の小さなモデルが 1 つずつ行います。そのモデルには、その手のファイルの今の中身と、前の手の差分と、あなたの書いた指示だけが見えます。
決まり:
- 1 手は 1 ファイルだけを変える。変えてよいファイルは次のうちの .py だけ: {allowed}
- 手は {n} 個まで。前の手の結果に頼る手は後に置く。
- 指示には、足す・消す・直す関数やクラスの名前、引数、戻り値、import の行を具体的に書く。ほかのファイルとのつながり（何をどこから import するか、何を呼ぶか）も書く。
- 返すのは JSON だけ: {{"steps": [{{"file": "pantry/…py", "instruction": "…"}}]}}

依頼:
{req}

作業フォルダのファイルの今の中身:
{files}"""

FIX = """あなたは作業の確かめ役です。小さな Python の台所の在庫一覧 pantry に対する依頼を、別のモデルが手に分けて行いました。
差分とテストの結果を読み、依頼どおりでない所やテストが落ちる所があれば、直しの手を出してください。直す所が無ければ空のリストを返してください。
決まり:
- 1 手は 1 ファイルだけを変える。変えてよいファイルは次のうちの .py だけ: {allowed}
- 手は {n} 個まで。指示には直す場所（関数名・行の中身）と直し方を具体的に書く。
- 返すのは JSON だけ: {{"steps": [{{"file": "pantry/…py", "instruction": "…"}}]}}

依頼:
{req}

ここまでの差分（元の作業フォルダから）:
{diff}

既存テストの結果: {test}"""

STEP = """作業フォルダは小さな Python の台所の在庫一覧 pantry です。次の 1 手だけを行ってください。ほかのファイルは変えないでください。終わったら、したことを 1 行で答えて終えてください。

全体の依頼（参考）: {req}

この手: {instruction}
変えてよいファイル: {files}

{context}"""


if TASKSET == "hy":   # 段階HY: 題材の名前だけ替える
    SPLIT, FIX, STEP = (t.replace("台所の在庫一覧 pantry", "本の一覧 shelf").replace("pantry/…py", "shelf/…py") for t in (SPLIT, FIX, STEP))

def strip_json(t):
    u = t.strip()
    if u.startswith("```"):
        u = re.sub(r"^```[a-zA-Z]*\n?", "", u); u = re.sub(r"\n?```\s*$", "", u)
    i, j = u.find("{"), u.rfind("}")
    return u[i:j + 1] if i >= 0 and j > i else u


def steps_schema(allowed, minimum, maximum):
    return {"type": "object", "properties": {"steps": {"type": "array", "minItems": minimum, "maxItems": maximum,
            "items": {"type": "object", "properties": {"file": {"type": "string", "enum": [f for f in allowed if f.endswith(".py")]},
            "instruction": {"type": "string", "maxLength": 800}}, "required": ["file", "instruction"], "additionalProperties": False}}},
            "required": ["steps"], "additionalProperties": False}


def bonsai(prompt, d, name, max_tokens=2500, schema=None):
    body = {"model": BONSAI[1], "messages": [{"role": "user", "content": prompt}], "max_tokens": max_tokens, "temperature": 0}
    if PLANNER == "lfm3" and PLAN_THINK == "off": body["chat_template_kwargs"] = {"enable_thinking": False}
    if PLAN_SCHEMA == "1" and schema is not None: body["response_format"] = {"type": "json_schema", "json_schema": {"name": "steps", "schema": schema}}
    open(os.path.join(d, f"{name}_prompt.txt"), "w").write(prompt)
    t = time.time()
    with urllib.request.urlopen(urllib.request.Request(BONSAI[0], json.dumps(body, ensure_ascii=False).encode(), {"Content-Type": "application/json"}), timeout=900) as r:
        out = json.load(r)
    sec = round(time.time() - t, 1)
    raw = out["choices"][0]["message"]["content"]; usage = out.get("usage")
    if PLANNER == "lfm3" and "reasoning_content" in out["choices"][0]["message"]:
        open(os.path.join(d, f"{name}_reasoning.txt"), "w").write(out["choices"][0]["message"]["reasoning_content"] or "")
    open(os.path.join(d, f"{name}_raw.txt"), "w").write(raw)
    try:
        steps = json.loads(strip_json(raw))["steps"]
    except Exception as e:
        return None, f"not JSON: {type(e).__name__}", sec, usage
    return steps, None, sec, usage


def check_steps(steps, allowed, n):
    ok_files = [f for f in allowed if f.endswith(".py")]
    if not isinstance(steps, list): return "steps is not a list"
    if len(steps) > n: return f"{len(steps)} steps > {n}"
    for s in steps:
        if not isinstance(s, dict) or not isinstance(s.get("file"), str) or not isinstance(s.get("instruction"), str): return "bad step shape"
        if s["file"] not in ok_files: return f"file not allowed: {s['file']}"
    return None


def do_steps(task, steps, ws, d, phase, rec, history):
    for k, s in enumerate(steps, 1):
        st = {"files": [s["file"]], "instruction": s["instruction"], "pred": ("changed",)}
        ok = False; note = ""
        for attempt in (1, 2):
            before = run_dy_d.snap(ws)
            ctx = "\n".join(f"[{x} のいまの中身]\n" + (before[x].decode(errors="replace") if x in before else "(まだ無い)") for x in st["files"])
            if history: ctx += "\n\n[前の手でしたこと（差分）]\n" + "\n".join(history)[-3000:]
            if note: ctx += f"\n\n[前の試しは次の理由で戻した]\n{note}"
            prompt = STEP.format(req=task["request"], instruction=st["instruction"], files=", ".join(st["files"]), context=ctx)
            out = os.path.join(d, phase, f"{k:02d}_a{attempt}"); os.makedirs(out, exist_ok=True)
            open(os.path.join(out, "prompt.txt"), "w").write(prompt)
            r = lfm_run.solve(prompt, ws, os.path.join(out, "run"), test_cmd=run_eb.step_test_cmd("syntax", st["files"]), do_review=False)
            reverted = run_dy_d.keep_only(ws, before, st["files"])
            why = run_eb.check_step(ws, st, before, "syntax")
            rec["steps"].append({"phase": phase, "k": k, "attempt": attempt, "file": s["file"], "ok": not why, "why": why, "reverted": reverted,
                                 "mech": r["status_mechanical"], "sec": r["seconds"], "n_tool_calls": r["n_tool_calls"]})
            print(f"  {phase} {k}/{len(steps)} a{attempt} {s['file']} {'ok' if not why else 'NG ' + '; '.join(why)[:120]} {r['seconds']}s", flush=True)
            if not why:
                history.append(run_dy_d.diff_text(before, run_dy_d.snap(ws))); ok = True; break
            run_dy_d.restore(ws, before); note = "; ".join(why)
        if not ok: rec["failed_steps"].append(f"{phase} {k}")


def par_build(task, steps, ws, d, rec, history):
    """HZ-P: 候補を BUILD_PAR 本ずつ別の写しで同時に書く。候補の上限は max(3, BUILD_PAR)。
    1 つの波のどれかが既存テスト＋CLI＋受け入れテストを全部通れば止める（候補の順で最初の物を採る）。
    通らなければ次の波。最後は、既存テスト＋CLI を通った中で受け入れテストの通った数が最も多い物（同じ数なら早い候補）、無ければ最後の候補（HZG と同じ選び方）。"""
    import threading
    ncand = max(3, BUILD_PAR); acc_code = open(os.path.join(RES, "stage_hz", "runs", task["id"], "test_accept.py")).read()
    rec["build_tries"] = []; rec["wave_sec"] = []; kept = []; full = None; n0 = 0
    while n0 < ncand and full is None:
        wave = list(range(n0 + 1, min(ncand, n0 + BUILD_PAR) + 1)); n0 = wave[-1]; cands = []
        for n in wave:
            cws = f"{ws}_c{n}"; shutil.rmtree(cws, ignore_errors=True); shutil.copytree(ws, cws)
            cands.append({"n": n, "phase": "build" if n == 1 else f"build{n}", "ws": cws, "history": []})
        t1 = time.time()
        th = [threading.Thread(target=do_steps, args=(task, steps, c["ws"], d, c["phase"], rec, c["history"])) for c in cands]
        for x in th: x.start()
        for x in th: x.join()
        rec["wave_sec"].append(round(time.time() - t1, 1))
        for c in cands:
            tok, out = tests(c["ws"])
            cl = cli_check.check(c["ws"], *cli_check.SHELF) if TASKSET == "hy" else cli_check.check(c["ws"])
            ok = tok and cl["ok"]
            if not cl["ok"]: out = (out + "\n\nCLI の確かめ: 落ちた: " + cl.get("why", "")).strip()
            acc, nacc = hz1.per_test(c["ws"], acc_code)
            rec["build_tries"].append({"phase": c["phase"], "tests_ok": tok, "cli_ok": cl["ok"], "ok": ok, "acc_pass": nacc, "acc_total": len(acc), "acc": acc, "wave": len(rec["wave_sec"])})
            kept.append(dict(c, ok=ok, out=out, tests=tok, cli=cl, nacc=nacc, ntot=len(acc), snap=run_dy_d.snap(c["ws"])))
            print(f"  {c['phase']} (wave {len(rec['wave_sec'])}): tests {tok} cli {cl['ok']} accept {nacc}/{len(acc)}", flush=True)
        fulls = [k for k in kept if k["ok"] and k["ntot"] and k["nacc"] == k["ntot"]]
        if fulls: full = fulls[0]
    good = [k for k in kept if k["ok"]]
    pick = full or (max(good, key=lambda k: k["nacc"]) if good else kept[-1])
    run_dy_d.restore(ws, pick["snap"]); history[:] = pick["history"]
    rec["tests_after_build"] = pick["tests"]; rec["cli_after_build"] = pick["cli"]; rec["build_phase_used"] = pick["phase"]
    for k in kept: shutil.rmtree(k["ws"], ignore_errors=True)
    print(f"  picked {pick['phase']} (accept {pick['nacc']})", flush=True)
    return pick["ok"], pick["out"]


def tests(ws):
    t = subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests"], cwd=ws, capture_output=True, text=True, timeout=60,
                       env={"PATH": os.environ.get("PATH", ""), "PYTHONDONTWRITEBYTECODE": "1"})
    return t.returncode == 0, (t.stderr + t.stdout).strip()[-1500:]


def run_one(task, d, ws):
    fx = FXDIR; rec = {"steps": [], "failed_steps": []}; history = []
    orig = run_dy_d.snap(ws)
    files = "\n\n".join(f"[{k}]\n{v.decode(errors='replace')}" for k, v in sorted(orig.items()) if k.endswith(".py") or k.endswith(".json"))
    t0 = time.time()
    if SPLIT_FROM:   # 段階SW3: 保存済みの Bonsai の手を読む（呼ばない）
        src = os.path.join(HERE, f"runs_{SPLIT_FROM}", task["id"], "split_steps.json"); steps, err, sec, usage = json.load(open(src)), None, 0.0, {"from": src}
    else:
        steps, err, sec, usage = bonsai(SPLIT.format(allowed=", ".join(task["allowed"]), n=MAX_SPLIT, req=task["request"], files=files), d, "split", max_tokens=8000 if PLANNER == "lfm3" and PLAN_THINK == "on" else 2500, **({"schema": steps_schema(task["allowed"], 1, MAX_SPLIT)} if PLAN_SCHEMA == "1" else {}))
    rec.update(split_sec=sec, split_usage=usage, split_err=err or check_steps(steps, task["allowed"], MAX_SPLIT), split_steps=steps)
    print(f"  split {sec}s {usage} {rec['split_err'] or str(len(steps)) + ' steps'}", flush=True)
    if rec["split_err"]: return rec
    json.dump(steps, open(os.path.join(d, "split_steps.json"), "w"), ensure_ascii=False, indent=1)
    if SPLIT_ONLY == "1":   # 段階HX: 分ける段だけ（書く段は後で LFM3 だけを立てて回す）
        rec["total_sec"] = sec; return rec
    if BUILD_PAR > 1:   # HZ-P
        ok, out = par_build(task, steps, ws, d, rec, history)
    else:
        rec["build_tries"] = []; tries_kept = []
        for bt in range(1, BUILD_TRIES + 1):   # 段階SW5: 落ちたら元に戻して書き直す（BUILD_TRIES=1 なら従来どおり 1 回）
            phase = "build" if bt == 1 else f"build{bt}"
            if bt > 1: run_dy_d.restore(ws, orig); history.clear()
            t1 = time.time(); do_steps(task, steps, ws, d, phase, rec, history); rec["build_sec"] = round(time.time() - t1, 1)
            ok, out = tests(ws); rec["tests_after_build"] = ok
            if CLI_SIGNAL == "1":   # 段階SW4: CLI の確かめを直す段の合図に足す
                c = cli_check.check(ws, *cli_check.SHELF) if TASKSET == "hy" else cli_check.check(ws); rec["cli_after_build"] = c
                cli_txt = ("CLI の確かめ（list→add Dune Frank Herbert 1965 を元の作業フォルダと比べる）: " if TASKSET == "hy" else "CLI の確かめ（list→low→add salt 1 kg→list を元の作業フォルダと比べる）: ") + ("通った" if c["ok"] else "落ちた: " + c.get("why", "") + (f"\n期待した出力:\n{c['want']}\n実際の出力:\n{c['got']}" if "want" in c else ""))
                out = (out + "\n\n" + cli_txt).strip(); ok = ok and c["ok"]
            rec["build_tries"].append({"phase": phase, "tests_ok": rec["tests_after_build"], "cli_ok": rec.get("cli_after_build", {}).get("ok"), "ok": ok})
            rec["build_phase_used"] = phase
            if ACCEPT == "1":   # 段階HZ: 受け入れテストを数え、この回の作業フォルダと記録を取っておく
                acc, nacc = hz1.per_test(ws, open(os.path.join(RES, "stage_hz", "runs", task["id"], "test_accept.py")).read())
                rec["build_tries"][-1].update(acc_pass=nacc, acc_total=len(acc), acc=acc)
                tries_kept.append({"phase": phase, "ok": ok, "out": out, "tests": rec["tests_after_build"], "cli": rec.get("cli_after_build"), "nacc": nacc, "snap": run_dy_d.snap(ws), "history": list(history)})
                print(f"  {phase}: tests {rec['tests_after_build']} cli {rec.get('cli_after_build', {}).get('ok')} accept {nacc}/{len(acc)}", flush=True)
                if ok and acc and nacc == len(acc): break
                continue
            if BUILD_TRIES > 1: print(f"  {phase}: tests {rec['tests_after_build']} cli {rec.get('cli_after_build', {}).get('ok')}", flush=True)
            if ok: break
        if ACCEPT == "1" and not (tries_kept[-1]["ok"] and tries_kept[-1]["nacc"] == rec["build_tries"][-1]["acc_total"] and rec["build_tries"][-1]["acc_total"]):
            good = [t for t in tries_kept if t["ok"]]
            pick = max(good, key=lambda t: t["nacc"]) if good else tries_kept[-1]   # max は同じ数なら早い回を返す
            run_dy_d.restore(ws, pick["snap"]); history[:] = pick["history"]
            ok, out = pick["ok"], pick["out"]; rec["tests_after_build"] = pick["tests"]; rec["cli_after_build"] = pick["cli"]; rec["build_phase_used"] = pick["phase"]
            print(f"  picked {pick['phase']} (accept {pick['nacc']})", flush=True)
    diff = run_dy_d.diff_text(orig, run_dy_d.snap(ws))
    if (FIXGATE or FIX_SKIP_OK == "1") and ok:   # 段階HZG も同じ門
        rec.update(fix_skipped=True, total_sec=round(time.time() - t0, 1)); print("  fix skipped (tests passed)", flush=True)
        return rec
    fix, err, sec, usage = bonsai(FIX.format(allowed=", ".join(task["allowed"]), n=MAX_FIX, req=task["request"], diff=diff[-8000:] or "(変更なし)",
                                             test="通った" if ok else "落ちた\n" + out), d, "fix", max_tokens=8000 if PLANNER == "lfm3" and PLAN_THINK == "on" else 2000, **({"schema": steps_schema(task["allowed"], 0, MAX_FIX)} if PLAN_SCHEMA == "1" else {}))
    rec.update(fix_sec=sec, fix_usage=usage, fix_err=err or check_steps(fix, task["allowed"], MAX_FIX), fix_steps=fix)
    print(f"  fix {sec}s {usage} {rec['fix_err'] or str(len(fix)) + ' steps'}", flush=True)
    if not rec["fix_err"] and fix:
        pre_fix = run_dy_d.snap(ws)
        t2 = time.time(); do_steps(task, fix, ws, d, "fix", rec, history); rec["fixbuild_sec"] = round(time.time() - t2, 1)
        if FIX_RECHECK == "1":   # 優先 5-b: 直す段の前後に同じ検査を当て、後が良いときだけ後を採る
            def _score():
                t_ok, _ = tests(ws); c = cli_check.check(ws, *cli_check.SHELF) if TASKSET == "hy" else cli_check.check(ws)
                _, n = hz1.per_test(ws, open(os.path.join(RES, "stage_hz", "runs", task["id"], "test_accept.py")).read()); return (t_ok and c["ok"], n)
            post = _score(); post_snap = run_dy_d.snap(ws); run_dy_d.restore(ws, pre_fix); before = _score()
            if post > before: run_dy_d.restore(ws, post_snap)
            rec["fix_recheck"] = {"before": before, "after": post, "kept": "after" if post > before else "before"}
            print(f"  fix recheck before {before} after {post} -> kept {rec['fix_recheck']['kept']}", flush=True)
    rec["total_sec"] = round(time.time() - t0, 1)
    return rec


def main():
    res = json.load(open(OUT)) if os.path.exists(OUT) else {}
    ids = sys.argv[1:] or list(TASKS)
    for i in ids:
        if i in res: continue
        load1 = os.getloadavg()[0]
        if load1 > 8: print(f"stop: load {load1:.2f} > 8 before {i}", flush=True); break
        task = TASKS[i]; d = os.path.join(HERE, f"runs_{TAG}", i); ws = os.path.join(WS_ROOT, i)
        shutil.rmtree(d, ignore_errors=True); os.makedirs(d); shutil.rmtree(ws, ignore_errors=True)
        shutil.copytree(FXDIR, ws, ignore=shutil.ignore_patterns("__pycache__"))
        print(TAG, i, "start", time.strftime("%H:%M:%S"), flush=True)
        rec = run_one(task, d, ws)
        fin = JUDGE(i, ws)
        json.dump(fin, open(os.path.join(d, "check.json"), "w"), ensure_ascii=False, indent=1)
        open(os.path.join(d, "diff.txt"), "w").write(subprocess.run(["diff", "-ruN", "-x", "__pycache__", "-x", ".pi", FXDIR, ws], capture_output=True, text=True).stdout)
        res[i] = {"pass": fin["pass"], "tests_ok": fin["tests_ok"], "probe_ok": fin["probe_ok"], "probe_err": fin.get("probe_err"), "outside_allowed": fin["outside_allowed"],
                  "changed": fin["changed"], **{k: v for k, v in rec.items() if k != "steps"}, "n_step_runs": len(rec["steps"]),
                  "load_before": round(load1, 2), "time": time.strftime("%Y-%m-%d %H:%M:%S")}
        json.dump(rec["steps"], open(os.path.join(d, "steps_log.json"), "w"), ensure_ascii=False, indent=1)
        json.dump(res, open(OUT, "w"), ensure_ascii=False, indent=1)
        print(TAG, i, "pass" if fin["pass"] else "FAIL", f"{rec.get('total_sec')}s", "tests", fin["tests_ok"], "probe", fin["probe_ok"], fin.get("probe_err") or "",
              "outside", fin["outside_allowed"], "failed_steps", rec["failed_steps"], flush=True)


if __name__ == "__main__":
    main()
