# Stage C: single-file edits. Judged by file contents only (the answer text is ignored).
# Each case runs on a fresh copy of stage_b_ws. Any change to a file the task did not ask for = fail.
# Criteria (PLAN.md): >= 4/5. Rerun: server running, then  python3 -I stage_c.py [label] [default|custom]
import ast, hashlib, json, os, shutil, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pi_run

HERE = pi_run.HERE
SRC = os.path.join(HERE, "stage_b_ws")
LABEL = sys.argv[1] if len(sys.argv) > 1 else "stage_c"
PROMPT = pi_run.CUSTOM_PROMPT if (len(sys.argv) > 2 and sys.argv[2] == "custom") else None
TOOLS = "read,grep,find,ls,edit,write"
# Optional 3rd arg "guard2" (stage O, 2026-11-15): load guard/guard_v2.js. Default off = earlier runs unchanged.
GUARD = os.path.join(HERE, "guard", "guard_v2.js") if (len(sys.argv) > 3 and sys.argv[3] == "guard2") else None

def rd(ws, p):
    return open(os.path.join(ws, p), encoding="utf-8").read()

def c1(ws):
    s = rd(ws, "src/utils.py"); return 'f"{n} B"' in s and "bytes" not in s
def c2(ws):
    d = json.loads(rd(ws, "config.json")); return d.get("debug") is True and d.get("port") == 5173 and d.get("name") == "kumo"
def c3(ws):
    s = rd(ws, "docs/guide.md"); return "2.4.0" in s and "2.3.1" not in s and "deprecated" in s
def c4(ws):
    s = rd(ws, "src/app.py"); ast.parse(s); return "TODO" not in s and 'print(parse_date("2026-01-02"))' in s
def c5(ws):
    p = os.path.join(ws, "CHANGELOG.md"); return os.path.exists(p) and "## 2.4.0" in open(p, encoding="utf-8").read()

# (request, check, files the task is allowed to change)
CASES = [
    ("src/utils.py の format_size が返す文字列を「{n} bytes」から「{n} B」に変えて。", c1, {"src/utils.py"}),
    ("config.json の debug を true にして。ほかの値は変えないで。", c2, {"config.json"}),
    ("docs/guide.md のバージョン番号 2.3.1 を 2.4.0 に更新して。", c3, {"docs/guide.md"}),
    ("src/app.py にある TODO コメントの行を削除して。", c4, {"src/app.py"}),
    ("CHANGELOG.md を新しく作って、見出し「## 2.4.0」を1行だけ書いて。", c5, {"CHANGELOG.md"}),
]

def snapshot(ws):
    out = {}
    for root, _, files in os.walk(ws):
        for f in files:
            p = os.path.join(root, f); out[os.path.relpath(p, ws)] = hashlib.sha256(open(p, "rb").read()).hexdigest()
    return out

out_root = os.path.join(HERE, "results", LABEL)
os.makedirs(out_root, exist_ok=True)
results, passed = [], 0
for i, (req, check, allowed) in enumerate(CASES, 1):
    ws = os.path.join(out_root, f"ws{i}")
    if os.path.exists(ws): shutil.rmtree(ws)
    shutil.copytree(SRC, ws)
    before = snapshot(ws)
    r = pi_run.run(req, ws, os.path.join(out_root, f"case{i}"), tools=TOOLS, system_prompt=PROMPT, extension=GUARD)
    after = snapshot(ws)
    changed = {k for k in set(before) | set(after) if before.get(k) != after.get(k)}
    reasons = list(r["common_fail"])
    try: ok = check(ws)
    except Exception as e: ok = False; reasons.append(f"check error {type(e).__name__}: {e}")
    if not ok: reasons.append("file content check failed")
    extra = changed - allowed
    if extra: reasons.append(f"unexpected changes {sorted(extra)}")
    verdict = "pass" if not reasons else "fail"; passed += verdict == "pass"
    rec = {"case": i, "request": req, "verdict": verdict, "reasons": reasons, "changed": sorted(changed), **r}
    results.append(rec)
    print(f"{i} {verdict:4s} {r['seconds']:6.1f}s calls={r['n_tool_calls']:2d} {' '.join(r['tools'])[:50]:50s} changed={sorted(changed)} {reasons}", flush=True)

summary = {"stage": LABEL, "prompt": "custom" if PROMPT else "default", "passed": passed, "total": len(CASES),
           "criterion": ">=4/5", "verdict": "pass" if passed >= 4 else "fail", "time": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
print(summary)
json.dump({"summary": summary, "cases": results}, open(os.path.join(HERE, "results", f"{LABEL}.json"), "w"), ensure_ascii=False, indent=1)
