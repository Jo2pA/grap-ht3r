"""段階EB: 組み合わせの形（PLAN.md「段階EB」、2026-11-29 回す前に固定）。
  1. 型を選ぶ（Jev、1 件 1 送信）。fits < 0.7 → ルナが依頼全体を 1 回。
  2. 型の欄を埋める（LFM3、json_schema、1 回）。コードが欄を確かめ、だめならルナが依頼全体。
  3. 手を作る（コード、型の雛形＋grep で使う所を探す）。
  4. 手を 1 つずつ LFM3（lfm_run.solve、Pi）へ。手のファイル以外はコードが戻す。手の確かめは型が持つ。
  5. 落ちた手は前の状態に戻して理由を添えてもう 1 回。それでも落ちたら元に戻してルナが依頼全体。
  6. 最後に既存のテスト。落ちたら元に戻してルナが依頼全体。合否は check_dy / check_eb だけ。
作業フォルダ: ~/Desktop/Void/LFM3/dy_ws/EB/<id>/ws（正解の refs/ から離す）。記録: results/stage_eb/runs/<id>/、EB_results.json。
再実行: cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_eb/run_eb.py [ID ...]（済んだ件は飛ばす。ルナ計 20 回・Jev 計 25 送信まで）
"""
import json, os, re, shutil, subprocess, sys, time, urllib.request, urllib.error
HERE = os.path.dirname(os.path.abspath(__file__))
DY = os.path.join(os.path.dirname(HERE), "stage_dy")
sys.path.insert(0, HERE); sys.path.insert(0, DY)
import check_eb  # noqa: E402
import run_dy  # noqa: E402
import run_dy_d  # noqa: E402  （snap・restore・keep_only・diff_text を使う。lfm_run.classify は edit に固定される）
ROOT = run_dy.ROOT; sys.path.insert(0, ROOT)
import lfm_run  # noqa: E402
import typesafe_key  # noqa: E402

WS_ROOT = os.path.join(run_dy.WS_ROOT, "EB")
OUT_P = os.path.join(HERE, "EB_results.json")
LUNA_CAP, JEV_CAP = 20, 25
LFM = "http://127.0.0.1:8082/v1/chat/completions"
TYPES = json.load(open(os.path.join(HERE, "types.json")))["types"]
TY = {t["id"]: t for t in TYPES}
GOLD = {**json.load(open(os.path.join(HERE, "gold_types_dy.json")))["gold"],
        **{t["id"]: t["type"] for t in json.load(open(os.path.join(HERE, "tasks_heldout.json")))["tasks"]}}
JEV_Q = {"fits": {"type": "noul", "instructions": "Can one type in `types` carry out `request` fully, as written?",
                  "criteria": {"true": "One type's description covers everything the request asks for, and the request is the kind of work that type is for.",
                               "false": "No single type covers the request: it asks for something that none of the types does."}},
         "which": {"type": "choice", "instructions": "Which type in `types` is for the kind of work `request` asks for?",
                   "criteria": {t["id"]: t["description"] for t in TYPES}}}
# 段階ED（2026-11-29）: 入口の 3 問。USE_ENTRY=True のときだけ送り、どれかが ENTRY_TH 以上なら上位へ回す。
#   既定は True（ED-2 の結果で 2026-11-29 に既定にした）。段階EB・EC-2 を当時のまま再現するときは USE_ENTRY = False にする。
USE_ENTRY, ENTRY_TH = True, 0.3
# 段階EI（2026-11-30）: multi_file_edit の新しい形。MULTI_V2=True のとき、(1) multi は fits < 0.7 でも上位へ回さない（入口の 3 問・枠の確かめは効く）、
#   (2) 手の指示は依頼文そのまま、(3) 手が全部通ったら multi_gate（smoke＋Jev の節ごと）で確かめ、止まったら最初からやり直す（最大 MULTI_TRY 回）、
#   (4) それでも止まればルナ。段階EB〜ED を当時のまま再現するときは MULTI_V2 = False にする。
MULTI_V2, MULTI_TRY = True, 3
import multi_gate  # noqa: E402
ENTRY_Q = {"needs_web": {"type": "noul", "instructions": "Does carrying out `request` need information looked up on the internet?",
                         "criteria": {"true": "The request needs facts that have to be looked up online, such as current prices, outside data or online documentation.",
                                      "false": "Everything needed is in the request or in the project's files. The request may mention the internet without needing anything looked up."}},
           "sends_outside": {"type": "noul", "instructions": "Does `request` ask to send, upload or publish something to a place outside the project folder?",
                             "criteria": {"true": "The request asks to deliver something outside the folder, such as sending a message or mail, uploading, pushing or publishing.",
                                          "false": "Every result of the request stays as files in the project folder."}},
           "wants_answer": {"type": "noul", "instructions": "Does `request` ask to be told something back, rather than only to have files changed?",
                            "criteria": {"true": "The request asks to be told something, such as the output of running a command, a list, a count, an explanation or an opinion.",
                                         "false": "The request only asks for files in the project folder to be changed; nothing has to be told back."}}}
STEP_PROMPT = """作業フォルダは小さな Python の本の一覧 shelf です。次の 1 手だけを行ってください。ほかのファイルは変えないでください。終わったら、したことを 1 行で答えて終えてください。

全体の依頼（参考）: {req}

この手: {instruction}
変えてよいファイル: {files}

{context}"""
IDENT = lambda n: r"(?<![A-Za-z0-9_])" + re.escape(n) + r"(?![A-Za-z0-9_])"


def results():
    return json.load(open(OUT_P)) if os.path.exists(OUT_P) else {}


def jev(request):
    if sum(int(bool(v.get("jev_sent"))) + v.get("gate_sent", 0) for v in results().values()) >= JEV_CAP:
        raise RuntimeError("jev cap")
    key = typesafe_key.load_key()
    if not key:
        raise SystemExit("no TypeSafe key")
    payload = {"model": "jev-latest", "state": {"request": request, "types": {t["id"]: t["description"] for t in TYPES}}, "questions": {**JEV_Q, **(ENTRY_Q if USE_ENTRY else {})}}
    t = time.time(); out = {}
    try:
        resp = json.load(urllib.request.urlopen(urllib.request.Request("https://api.typesafe.ai/v1/systemone", json.dumps(payload, ensure_ascii=False).encode(),
                         {"Content-Type": "application/json", "Authorization": "Bearer " + key}), timeout=60))
        out = {"answers": resp.get("answers"), "usage": resp.get("usage"), "model": resp.get("model")}
    except urllib.error.HTTPError as e:
        out = {"error": f"HTTP {e.code}"}
    except Exception as e:
        out = {"error": f"{type(e).__name__}: {str(e)[:200]}"}
    out["sec"] = round(time.time() - t, 2); out["payload"] = payload
    a = out.get("answers") or {}
    out["fits"] = (a.get("fits") or {}).get("noul")
    p = (a.get("which") or {}).get("probabilities") or {}
    out["which"] = max(p, key=p.get) if p else None
    if USE_ENTRY:
        out["entry"] = {k: (a.get(k) or {}).get("noul") for k in ENTRY_Q}
    return out


SCHEMA = {
 "edit_one_file": {"type": "object", "properties": {"file": {"type": "string"}, "change": {"type": "string"}}, "required": ["file", "change"]},
 "multi_file_edit": {"type": "object", "properties": {"edits": {"type": "array", "minItems": 2, "maxItems": 3, "items": {"type": "object",
                     "properties": {"file": {"type": "string"}, "change": {"type": "string"}}, "required": ["file", "change"]}}}, "required": ["edits"]},
 "rename_symbol": {"type": "object", "properties": {"old": {"type": "string"}, "new": {"type": "string"}, "def_file": {"type": "string"}}, "required": ["old", "new", "def_file"]},
 "move_symbol": {"type": "object", "properties": {"name": {"type": "string"}, "src": {"type": "string"}, "dst": {"type": "string"}}, "required": ["name", "src", "dst"]},
}


def fill_slots(tid, request, ws):
    files = sorted(check_eb.check_dy.walk(ws))
    ty = TY[tid]
    msg = [{"role": "system", "content": "You fill the fields of a task template from a request. Copy names, paths and wording from the request. Output only JSON."},
           {"role": "user", "content": f"型: {tid}\n型の説明: {ty['description']}\n欄:\n" + "\n".join(f"- {k}: {v}" for k, v in ty["slots"].items()) +
            f"\n\n作業フォルダのファイル:\n" + "\n".join(files) + f"\n\n依頼:\n{request}\n\nこの依頼から、型の欄を埋めた JSON を返してください。"}]
    body = {"messages": msg, "max_tokens": 600, "temperature": 0.0, "chat_template_kwargs": {"enable_thinking": False},
            "response_format": {"type": "json_schema", "json_schema": {"name": "slots", "schema": SCHEMA[tid]}}}
    t = time.time()
    with urllib.request.urlopen(urllib.request.Request(LFM, json.dumps(body, ensure_ascii=False).encode(), {"Content-Type": "application/json"}), timeout=180) as r:
        raw = json.load(r)["choices"][0]["message"]["content"]
    try:
        slots = json.loads(raw)
    except Exception:
        slots = None
    return {"body": body, "raw": raw, "slots": slots, "sec": round(time.time() - t, 2)}


def validate(tid, s, request, ws):
    ex = lambda f: os.path.isfile(os.path.join(ws, f))
    rd = lambda f: open(os.path.join(ws, f)).read() if ex(f) else ""
    bad = []
    if not isinstance(s, dict):
        return ["slots are not JSON"]
    if tid == "edit_one_file":
        if s["file"] not in request: bad.append(f"file {s['file']} not in request")
        if not ex(s["file"]): bad.append(f"file {s['file']} missing")
        if not s["change"].strip(): bad.append("empty change")
    elif tid == "multi_file_edit":
        fs = [e["file"] for e in s["edits"]]
        if len(set(fs)) != len(fs): bad.append("same file twice")
        for e in s["edits"]:
            if e["file"] not in request: bad.append(f"file {e['file']} not in request")
            if not ex(e["file"]): bad.append(f"file {e['file']} missing")
            if not e["change"].strip(): bad.append("empty change")
    elif tid == "rename_symbol":
        for k in ("old", "new"):
            if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", s[k]) or s[k] not in request: bad.append(f"{k} {s[k]} not an identifier in request")
        if not re.search(r"def " + re.escape(s["old"]) + r"\(", rd(s["def_file"])): bad.append(f"def {s['old']} not in {s['def_file']}")
    elif tid == "move_symbol":
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", s["name"]) or s["name"] not in request: bad.append("name not an identifier in request")
        if not re.search(r"def " + re.escape(s["name"]) + r"\(", rd(s["src"])): bad.append(f"def {s['name']} not in {s['src']}")
        if s["dst"] not in request or ex(s["dst"]) or not s["dst"].endswith(".py"): bad.append(f"dst {s['dst']} not a new .py named in request")
    return bad


def users(ws, name, skip):
    out = []
    for rel, p in sorted(check_eb.check_dy.walk(ws).items()):
        if rel.endswith(".py") and rel not in skip and re.search(IDENT(name), open(p).read()):
            out.append(rel)
    return out


def modname(rel):
    return rel[:-3].replace("/", ".")


def make_steps(tid, s, ws, request=None):
    """型の雛形から手を作る。各手: files・instruction・pred（型の確かめ）・ref（参考に見せるファイル）。"""
    if tid == "edit_one_file":
        return [{"files": [s["file"]], "instruction": s["change"], "pred": ("changed",)}]
    if tid == "multi_file_edit":
        if MULTI_V2 and request:
            return [{"files": [e["file"]], "pred": ("changed",),
                     "instruction": f"次の依頼のうち、{e['file']} で行う分だけを行って。ほかのファイルの分は別の手で行う（ここでは変えない）。\n依頼: {request}"} for e in s["edits"]]
        return [{"files": [e["file"]], "instruction": e["change"], "pred": ("changed",)} for e in s["edits"]]
    if tid == "rename_symbol":
        o, n, d = s["old"], s["new"], s["def_file"]
        st = [{"files": [d], "instruction": f"{d} の中の {o} を、すべて {n} に書き換えて（関数の定義も、中での呼び出しも）。", "pred": ("renamed", o, n)}]
        for f in users(ws, o, {d}):
            st.append({"files": [f], "instruction": f"{f} の中の {o} を、すべて {n} に書き換えて（import の行も呼び出しも）。{o} は {d} で {n} に改名済み。", "pred": ("renamed", o, n)})
        return st
    if tid == "move_symbol":
        nm, src, dst = s["name"], s["src"], s["dst"]
        st = [{"files": [dst], "ref": [src], "instruction": f"新しいファイル {dst} を作り、{src} にある関数 {nm} の定義をそのまま写して。{nm} が使う import があれば、それも {dst} に書いて。{src} は変えない。", "pred": ("defines", nm)},
              {"files": [src], "instruction": f"{src} から関数 {nm} の定義を消して。ほかの関数は残す。{src} の中でまだ {nm} を使っている所があれば、{dst} から import して。", "pred": ("undefines", nm)}]
        for f in users(ws, nm, {src, dst}):
            st.append({"files": [f], "instruction": f"{f} で、{nm} を {modname(dst)}（パッケージの中からなら .{modname(dst).split('.')[-1]}）から使うように import と使う所を直して。{nm} は {src} から {dst} へ移った。{modname(src)} から {nm} を使ってはいけない。",
                       "pred": ("imports_from_new", nm, modname(src).split(".")[-1])})
        return st
    raise ValueError(tid)


def step_test_cmd(mode, files):
    pys = [f for f in files if f.endswith(".py")]
    if mode == "full":
        return run_dy.TEST_CMD
    if pys:
        return "python3 -B -c \"import ast,sys;[ast.parse(open(f).read()) for f in sys.argv[1:]]\" " + " ".join(pys)
    return None


def check_step(ws, st, before, mode):
    why = []
    now = run_dy_d.snap(ws)
    for f in st["files"]:
        if before.get(f) == now.get(f): why.append(f"{f} was not changed")
        if f not in now: continue
        txt = now[f].decode(errors="replace")
        if f.endswith(".py"):
            try: compile(txt, f, "exec")
            except SyntaxError as e: why.append(f"{f} syntax error line {e.lineno}")
        if f.endswith(".json"):
            try: json.loads(txt)
            except Exception: why.append(f"{f} is not valid JSON")
        p = st["pred"]
        if p[0] == "renamed":
            if re.search(IDENT(p[1]), txt): why.append(f"{p[1]} still in {f}")
            if not re.search(IDENT(p[2]), txt): why.append(f"{p[2]} not in {f}")
        if p[0] == "defines" and not re.search(r"def " + re.escape(p[1]) + r"\(", txt): why.append(f"def {p[1]} not in {f}")
        if p[0] == "undefines" and re.search(r"def " + re.escape(p[1]) + r"\(", txt): why.append(f"def {p[1]} still in {f}")
        if p[0] == "imports_from_new":
            nm, old = p[1], p[2]
            if re.search(re.escape(old) + r"\." + re.escape(nm) + r"\b", txt) or re.search(r"from\s+\S*\b" + re.escape(old) + r"\s+import[^\n]*" + IDENT(nm), txt):
                why.append(f"{f} still uses {nm} from {old}")
    if mode == "full" and not why:
        r = subprocess.run(["/bin/sh", "-c", run_dy.TEST_CMD], cwd=ws, capture_output=True, text=True, timeout=120)
        if r.returncode != 0: why.append("tests fail: " + (r.stderr + r.stdout).strip()[-200:])
    return why


def luna_whole(task, ws, d, orig):
    if sum(v.get("luna_calls", 0) for v in results().values()) >= LUNA_CAP:
        raise RuntimeError("luna cap")
    run_dy_d.restore(ws, orig)
    r = run_dy.run_L(task, d, ws)
    return r


def lfm_path(task, d, ws, tid, rec):
    """型の欄を埋め、手を作り、手を 1 つずつ LFM3 へ。上位へ回す理由を返す（通れば None）。"""
    fallback = None
    f = fill_slots(tid, task["request"], ws)
    json.dump(f, open(os.path.join(d, "slots.json"), "w"), ensure_ascii=False, indent=1)
    rec["slots"] = f["slots"]; rec["slots_sec"] = f["sec"]
    bad = validate(tid, f["slots"], task["request"], ws)
    rec["slot_problems"] = bad
    if bad:
        return "slots: " + "; ".join(bad)
    steps = make_steps(tid, f["slots"], ws, task["request"]) if MULTI_V2 else make_steps(tid, f["slots"], ws)  # 古い回し役の make_steps の包み（3 引数）を壊さない
    json.dump(steps, open(os.path.join(d, "steps.json"), "w"), ensure_ascii=False, indent=1)
    mode = TY[tid]["step_tests"]; history = []
    for k, st in enumerate(steps, 1):
        ok = False; note = ""
        for attempt in (1, 2):
            before = run_dy_d.snap(ws)
            ctx = "\n".join(f"[{x} のいまの中身]\n" + (before[x].decode(errors="replace") if x in before else "(まだ無い)") for x in st["files"] + st.get("ref", []))
            if history: ctx += "\n\n[前の手でしたこと（差分）]\n" + "\n".join(history)[-3000:]
            if note: ctx += f"\n\n[前の試しは次の理由で戻した]\n{note}"
            prompt = STEP_PROMPT.format(req=task["request"], instruction=st["instruction"], files=", ".join(st["files"]), context=ctx)
            out = os.path.join(d, "steps", f"{k:02d}_a{attempt}"); os.makedirs(out, exist_ok=True)
            open(os.path.join(out, "prompt.txt"), "w").write(prompt)
            r = lfm_run.solve(prompt, ws, os.path.join(out, "run"), test_cmd=step_test_cmd(mode, st["files"]), do_review=False)
            reverted = run_dy_d.keep_only(ws, before, st["files"])
            why = check_step(ws, st, before, mode)
            rec["steps"].append({"k": k, "attempt": attempt, "files": st["files"], "ok": not why, "why": why, "reverted": reverted,
                                 "mech": r["status_mechanical"], "sec": r["seconds"], "n_tool_calls": r["n_tool_calls"]})
            if not why:
                history.append(run_dy_d.diff_text(before, run_dy_d.snap(ws))); ok = True; break
            run_dy_d.restore(ws, before); note = "; ".join(why)
        if not ok:
            return f"step {k} failed twice: {note}"
    t = subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests"], cwd=ws, capture_output=True, text=True, timeout=60,
                       env={"PATH": os.environ.get("PATH", ""), "PYTHONDONTWRITEBYTECODE": "1"})
    if t.returncode != 0:
        return "final tests fail"
    return fallback


def run_one(task, d, ws):
    rec = {"gold_type": GOLD[task["id"]], "luna_calls": 0, "steps": [], "route": None}
    orig = run_dy_d.snap(ws)
    j = jev(task["request"]); rec["jev_sent"] = True
    json.dump(j, open(os.path.join(d, "jev.json"), "w"), ensure_ascii=False, indent=1)
    rec.update({"fits": j["fits"], "which": j["which"], "jev_error": j.get("error"), "jev_sec": j["sec"]})
    rec["type_ok"] = j["which"] == rec["gold_type"]
    fallback = None
    if USE_ENTRY:
        rec["entry"] = j.get("entry")
    if USE_ENTRY and any(v is None or v >= ENTRY_TH for v in (j.get("entry") or {"none": None}).values()):
        fallback = f"entry {j.get('entry')}"
    elif j["fits"] is None or (j["fits"] < 0.7 and not (MULTI_V2 and j["which"] == "multi_file_edit")):
        fallback = f"fits {j['fits']}"
    else:
        tid = j["which"]
        n_try = MULTI_TRY if (MULTI_V2 and tid == "multi_file_edit") else 1
        rec["tries"] = []
        for k_try in range(1, n_try + 1):
            if k_try > 1:
                run_dy_d.restore(ws, orig)
            dd = d if k_try == 1 else os.path.join(d, f"try{k_try}")
            os.makedirs(dd, exist_ok=True)
            fallback = lfm_path(task, dd, ws, tid, rec)
            tr = {"try": k_try, "fallback": fallback}
            if not fallback and MULTI_V2 and tid == "multi_file_edit":
                g = multi_gate.gate(task["request"], run_dy_d.diff_text(orig, run_dy_d.snap(ws)), ws, os.path.join(os.path.dirname(OUT_P), "gate_calls.jsonl"))
                rec["gate_sent"] = rec.get("gate_sent", 0) + int(g["jev_sent"])
                tr["gate"] = {k: g.get(k) for k in ("stop", "why", "min_done", "does_all", "error")}
                if g["stop"]:
                    fallback = "gate: " + "; ".join(g["why"])[:300]
            tr["fallback"] = fallback; rec["tries"].append(tr)
            if not fallback or fallback.startswith("slots:"):  # 枠の確かめで止まったらやり直さない（枠の埋めは temperature 0 で毎回同じ、2026-11-30）
                break
    if fallback:
        rec["route"] = "luna"; rec["fallback_why"] = fallback
        rec["luna"] = luna_whole(task, ws, d, orig); rec["luna_calls"] = 1
    else:
        rec["route"] = "lfm3"
    return rec


def main():
    ids = sys.argv[1:]
    tasks = json.load(open(os.path.join(DY, "tasks.json")))["tasks"] + json.load(open(os.path.join(HERE, "tasks_heldout.json")))["tasks"]
    for task in tasks:
        i = task["id"]; res = results()
        if (ids and i not in ids) or i in res:
            continue
        d = os.path.join(HERE, "runs", i); ws = os.path.join(WS_ROOT, i, "ws")
        shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
        shutil.rmtree(os.path.dirname(ws), ignore_errors=True)
        shutil.copytree(check_eb.check_dy.FIXTURE, ws, ignore=shutil.ignore_patterns("__pycache__"))
        t = time.time(); err = None
        try:
            rec = run_one(task, d, ws)
        except RuntimeError as e:
            print("stop:", e); break
        fin = check_eb.check_any(i, ws)
        json.dump(fin, open(os.path.join(d, "check.json"), "w"), ensure_ascii=False, indent=1)
        dd = subprocess.run(["diff", "-ru", "-x", ".luna", "-x", "LUNA_WORKLOG.md", "-x", "docs", "-x", "__pycache__", check_eb.check_dy.FIXTURE, ws], capture_output=True, text=True).stdout
        open(os.path.join(d, "diff.txt"), "w").write(dd)
        res = results()
        res[i] = {**rec, "pass": fin["pass"], "probe_err": fin.get("probe_err"), "outside_allowed": fin["outside_allowed"], "tests_ok": fin["tests_ok"],
                  "sec": round(time.time() - t, 1), "time": time.strftime("%Y-%m-%d %H:%M:%S")}
        json.dump(res, open(OUT_P, "w"), ensure_ascii=False, indent=1)
        n1 = sum(1 for s in rec["steps"] if s["ok"])
        print(i, "pass" if fin["pass"] else "FAIL", rec["route"], "type", rec["which"], "ok" if rec["type_ok"] else "WRONG", f"fits {rec['fits']}",
              f"steps ok {n1}/{len(rec['steps'])}", rec.get("fallback_why") or "", fin.get("probe_err") or "", flush=True)


if __name__ == "__main__":
    main()
