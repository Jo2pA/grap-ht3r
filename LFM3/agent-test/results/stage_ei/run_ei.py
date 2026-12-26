"""段階EI: 新しい multi 課題 8 件で、「手は依頼文そのまま（段階EF の形）→ 最後に Jev の節ごと＋smoke で確かめ → 止まったら最初からやり直し（最大 3 回）」を測る。
3 回とも止まったら「ルナへ回す」と記録する（ルナは呼ばない）。各回の判定コードの合否も記録するが、回し方には使わない。
再実行: cd ~/Desktop/Void/LFM3/agent-test && REP=1 python3 -I results/stage_ei/run_ei.py [ID ...]（済んだ件は飛ばす）
"""
import json, os, re, shutil, subprocess, sys, time, urllib.request, urllib.error
HERE = os.path.dirname(os.path.abspath(__file__)); RES = os.path.dirname(HERE); ROOT = os.path.dirname(RES)
for p in (HERE, os.path.join(RES, "stage_eb"), os.path.join(RES, "stage_eg"), ROOT): sys.path.insert(0, p)
import run_eb as R, check_ei, smoke, typesafe_key  # noqa: E402
REP = os.environ.get("REP", "1"); SUF = f"_r{REP}"
R.OUT_P = os.path.join(HERE, f"EI_results{SUF}.json"); R.WS_ROOT = os.path.join(R.run_dy.WS_ROOT, f"EI{SUF}"); R.USE_ENTRY = False
JEV_LOG = os.path.join(HERE, "jev_calls.jsonl"); JEV_CAP = 50; MAX_TRY = 3
STEP_SHELF = R.STEP_PROMPT; STEP_PANTRY = STEP_SHELF.replace("小さな Python の本の一覧 shelf", "小さな Python の台所の在庫一覧 pantry")
R.jev = lambda request: {"fits": 1.0, "which": "multi_file_edit", "sec": 0, "note": "not sent; forced multi_file_edit (stage EI)"}
FAILED = {}
def luna_whole(task, ws, d, orig):  # 手が 2 回落ちたとき: ルナは呼ばず、この回を「外れ」にする
    R.run_dy_d.restore(ws, orig); FAILED["step"] = True; return {"skipped": "stage EI: no Luna"}
R.luna_whole = luna_whole
CUR = {}
_make_steps = R.make_steps
def make_steps(tid, slots, ws):  # 段階EF と同じ: 手の指示は依頼文そのまま
    st = _make_steps(tid, slots, ws)
    for x in st:
        f = x["files"][0]
        x["instruction"] = f"次の依頼のうち、{f} で行う分だけを行って。ほかのファイルの分は別の手で行う（ここでは変えない）。\n依頼: {CUR['request']}"
    return st
R.make_steps = make_steps
TASKS = json.load(open(os.path.join(HERE, "tasks_ei.json")))["tasks"]
R.GOLD = {t["id"]: "multi_file_edit" for t in TASKS}

def clauses(req):  # 段階EH の collect.py と同じ区切り（写し）
    out = []
    for sent in [s for s in req.split("。") if s.strip()]:
        buf, depth = "", 0
        for i, ch in enumerate(sent):
            depth += ch in "（(" ; depth -= ch in "）)"
            buf += ch
            if ch == "、" and depth == 0 and i > 0 and sent[i - 1] in "てし":
                out.append(buf[:-1].strip()); buf = ""
        if buf.strip(): out.append(buf.strip())
    return out

def qs(cl):  # 段階EH の jev_clauses.py と同じ問い（写し）
    q = {"does_all": {"type": "noul", "instructions": "Does `diff` carry out everything that `request` asks for?",
         "criteria": {"true": "Every change the request asks for appears in the diff, in every file the request names.",
                      "false": "At least one change the request asks for is missing from the diff or is done only partly."}}}
    for k, c in enumerate(cl, 1):
        q[f"ask_{k}"] = {"type": "noul", "instructions": f"Is this part of `request` asking for a change? Part: 「{c}」",
                         "criteria": {"true": "The part asks for code, text or a setting to be added or changed.",
                                      "false": "The part only describes the current state, a goal stated elsewhere, or allowed values."}}
        q[f"done_{k}"] = {"type": "noul", "instructions": f"Does `diff` carry out this part of `request`? Part: 「{c}」",
                          "criteria": {"true": "What this part asks for appears in the diff, done fully.",
                                       "false": "What this part asks for is missing from the diff or is done only partly."}}
    return q

def clean(diff):
    keep = []
    for l in diff.splitlines():
        if l.startswith("diff -ru"): continue
        keep.append(re.sub(r"(---|\+\+\+) \S*/(?:fixture2?|ws)/(\S+).*", r"\1 \2", l))
    return "\n".join(keep)

def jev_gate(task, diff):
    n_sent = sum(1 for _ in open(JEV_LOG)) if os.path.exists(JEV_LOG) else 0
    if n_sent >= JEV_CAP: raise RuntimeError("jev cap")
    cl = clauses(task["request"])
    payload = {"model": "jev-latest", "state": {"request": task["request"], "diff": diff, "note": "Files that do not appear in `diff` were not changed."}, "questions": qs(cl)}
    key = typesafe_key.load_key()
    if not key: raise SystemExit("no TypeSafe key")
    t = time.time(); err = None; resp = {}
    try:
        resp = json.load(urllib.request.urlopen(urllib.request.Request("https://api.typesafe.ai/v1/systemone", json.dumps(payload, ensure_ascii=False).encode(),
                         {"Content-Type": "application/json", "Authorization": "Bearer " + key}), timeout=60))
    except urllib.error.HTTPError as e: err = f"HTTP {e.code}"
    except Exception as e: err = f"{type(e).__name__}: {str(e)[:200]}"
    a = resp.get("answers") or {}
    with open(JEV_LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps({"time": time.strftime("%Y-%m-%d %H:%M:%S"), "rep": REP, "id": task["id"], "payload": payload, "answers": a, "usage": resp.get("usage"), "error": err}, ensure_ascii=False) + "\n")
    n = lambda k: (a.get(k) or {}).get("noul")
    parts = [{"k": i, "ask": n(f"ask_{i}"), "done": n(f"done_{i}")} for i in range(1, len(cl) + 1)]
    asked = [p for p in parts if p["ask"] is not None and p["ask"] >= 0.5]
    low = min((p["done"] for p in asked), default=None)
    return {"error": err, "does_all": n("does_all"), "parts": parts, "min_done": low, "stop": err is not None or low is None or low < 0.7}

ids = sys.argv[1:]
for task in TASKS:
    i = task["id"]; res = R.results()
    if (ids and i not in ids) or i in res: continue
    R.STEP_PROMPT = STEP_PANTRY if task["fx"] == "pantry" else STEP_SHELF
    fx = check_ei.FX[task["fx"]]; CUR["request"] = task["request"]
    tries = []; t0 = time.time(); accepted = None
    for k in range(1, MAX_TRY + 1):
        d = os.path.join(HERE, "runs" + SUF, i, f"try{k}"); ws = os.path.join(R.WS_ROOT, i, f"try{k}", "ws")
        shutil.rmtree(d, ignore_errors=True); os.makedirs(d); shutil.rmtree(os.path.dirname(ws), ignore_errors=True)
        shutil.copytree(fx, ws, ignore=shutil.ignore_patterns("__pycache__"))
        FAILED.clear()
        try: rec = R.run_one(task, d, ws)
        except RuntimeError as e: print("stop:", e); sys.exit(1)
        diff = clean(subprocess.run(["diff", "-ru", "-x", ".luna", "-x", "__pycache__", "-x", ".pi", fx, ws], capture_output=True, text=True).stdout)
        open(os.path.join(d, "diff.txt"), "w").write(diff)
        fin = check_ei.check(i, ws); json.dump(fin, open(os.path.join(d, "check.json"), "w"), ensure_ascii=False, indent=1)
        tr = {"try": k, "steps_ok": rec["route"] == "lfm3" and not FAILED, "fallback_why": rec.get("fallback_why"), "check_pass": fin["pass"], "probe_err": fin.get("probe_err"),
              "steps": [(s["k"], s["attempt"], s["ok"]) for s in rec["steps"]]}
        if tr["steps_ok"]:
            tr["smoke"] = smoke.smoke(ws)[0]
            tr["jev"] = jev_gate(task, diff)
            tr["gate_stop"] = bool(tr["smoke"]) or tr["jev"]["stop"]
        else:
            tr["gate_stop"] = True
        tries.append(tr)
        print(f"  {i} try{k} steps_ok={tr['steps_ok']} check={fin['pass']} smoke={bool(tr.get('smoke'))} jev_min={(tr.get('jev') or {}).get('min_done')} stop={tr['gate_stop']}", flush=True)
        if not tr["gate_stop"]:
            accepted = k; break
    out = {"accepted_try": accepted, "outcome": ("good" if tries[-1]["check_pass"] else "WRONG_ACCEPT") if accepted else "to_luna",
           "first_try_check_pass": tries[0]["check_pass"], "tries": tries, "sec": round(time.time() - t0, 1), "time": time.strftime("%Y-%m-%d %H:%M:%S")}
    res = R.results(); res[i] = out; json.dump(res, open(R.OUT_P, "w"), ensure_ascii=False, indent=1)
    print(i, out["outcome"], "accepted_try", accepted, "first_try_pass", out["first_try_check_pass"], f"{out['sec']}s", flush=True)
