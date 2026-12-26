# lfm_run.py — wrapper that compensates for LFM3's failure types (stage X, 2026-11-15). See PLAN.md.
#   classify -> gather project facts -> run Pi+LFM3 (guard / check / count tool) -> verify -> "ok" or "escalate".
# Everything here is mechanical; LFM3 is never asked whether it can do the task.
# Use:  import lfm_run; r = lfm_run.solve(request, workspace, out_dir)   (server with --reasoning on, -c 32768 running)
import difflib, json, os, re, subprocess, sys, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pi_run

H = pi_run.HERE
G = lambda n: os.path.join(H, "guard", n)
AGENT_DIR = os.path.join(H, "results", "pi-agent-v")          # maxTokens 6144 (thinking)
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv"}
TEXT_EXT = {".py", ".mjs", ".js", ".ts", ".json", ".md", ".txt", ".toml", ".yaml", ".yml", ".html", ".css", ".sh"}

# ---- 1. classify (rules on the request text only) ----
COUNT_WORDS = r"いくつ|何個|何件|何行|行数|いちばん|一番|最も|多い|少ない|how many|most|least|longest|shortest|count"
# 2026-11-18: 書いて no longer matches 書いてある/書いてあった/書いている/書いていた/書いてた (a state, not a request to write).
EDIT_WORDS = r"変えて|変更して|追加して|追加すること|削除して|消して|移して|直して|直すこと|更新して|作って|書いて(?!ある|あった|いる|いた|た)|にして|ようにして|rename|add |remove |move |change |update |create "

def classify(request):
    if re.search(EDIT_WORDS, request, re.I): return "edit"
    if re.search(COUNT_WORDS, request, re.I): return "count"
    return "read"

# ---- 2. gather facts (mechanical) ----
def walk_text(ws):
    for root, dirs, files in os.walk(ws):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith("."))
        for f in sorted(files):
            p = os.path.join(root, f)
            if os.path.splitext(f)[1] in TEXT_EXT and os.path.getsize(p) < 300_000:
                yield os.path.relpath(p, ws), p

def read_text(p):
    try: return open(p, encoding="utf-8").read()
    except Exception: return ""

def gather(request, ws, kind):
    files = list(walk_text(ws))
    facts = []
    rels = [r for r, _ in files]
    # paths named in the request that exist
    named = [t for t in re.findall(r"[A-Za-z0-9_./-]+\.[A-Za-z0-9]+", request) if os.path.exists(os.path.join(ws, t))]
    # identifiers in the request (ASCII names of 4+ chars, not path pieces)
    path_words = set(re.findall(r"[A-Za-z0-9_]+", " ".join(named)))
    idents = [w for w in dict.fromkeys(re.findall(r"[A-Za-z_][A-Za-z0-9_]{3,}", request)) if w not in path_words][:8]
    for w in idents:
        hits = []
        for rel, p in files:
            if rel.endswith(".md"): continue
            for i, line in enumerate(read_text(p).split("\n"), 1):
                if re.search(r"(?<![A-Za-z0-9_])" + re.escape(w) + r"(?![A-Za-z0-9_])", line): hits.append(f"{rel}:{i}: {line.strip()[:110]}")
        if hits: facts.append(f"`{w}` appears in:\n" + "\n".join("  " + h for h in hits[:6]) + (f"\n  (+{len(hits) - 6} more)" if len(hits) > 6 else ""))
    if kind == "edit":
        # import style of the folders that hold the named files, or of every folder with .py files when none is named
        folders = sorted({os.path.dirname(t) for t in named if t.endswith(".py")} or {os.path.dirname(r) for r in rels if r.endswith(".py")})
        for d in folders:
            lines = []
            for rel, p in files:
                if os.path.dirname(rel) == d and rel.endswith(".py"):
                    lines += [f"{rel}: {m.strip()}" for m in re.findall(r"^(?:from\s+[\w.]+\s+import\s+.+|import\s+[\w.]+)$", read_text(p), re.M)]
            if lines: facts.append(f"Imports already used in `{d or '.'}/` (write new imports in exactly this style):\n" + "\n".join("  " + x for x in lines[:6]))
    if len(rels) <= 40: facts.append("Files in the project:\n" + "\n".join("  " + r for r in rels))
    return facts, named, idents

# ---- 2b. JSON structure (stage AA): keys, types and list lengths of a named JSON file, without its values ----
def json_shape(p, max_lines=45, depth=4):
    try: data = json.load(open(p, encoding="utf-8"))
    except Exception: return None
    out = []
    def walk(v, loc, d):
        if len(out) >= max_lines: return
        if isinstance(v, dict):
            out.append(f"{loc or '(root)'}: object with keys {', '.join(list(v)[:20])}" + (" ..." if len(v) > 20 else ""))
            if d < depth:
                for k, x in v.items():
                    if isinstance(x, (dict, list)): walk(x, f"{loc}.{k}" if loc else k, d + 1)
        elif isinstance(v, list):
            el = next((x for x in v if isinstance(x, (dict, list))), None)
            out.append(f"{loc}: list of {len(v)}" + ("" if el is not None else (f" {type(v[0]).__name__}" if v else "")))
            if el is not None and d < depth: walk(el, loc + "[*]", d + 1)
    walk(data, "", 0)
    return "\n".join("  " + x for x in out[:max_lines])

# ---- 4. verification ----
def snapshot(ws):
    return {rel: read_text(p) for rel, p in walk_text(ws)}

def unified(before, after):
    out = []
    for rel in sorted(set(before) | set(after)):
        if before.get(rel) != after.get(rel):
            out += list(difflib.unified_diff((before.get(rel) or "").split("\n"), (after.get(rel) or "").split("\n"), "a/" + rel, "b/" + rel, lineterm="", n=2))
    return "\n".join(out)

def run_cmd(cmd, ws):
    p = subprocess.run(["/bin/sh", "-c", cmd], cwd=ws, capture_output=True, text=True, timeout=60)
    return p.returncode, (p.stderr + p.stdout).strip()[-400:]

def verify(request, ws, kind, r, out_dir, before, after, test_cmd):
    reasons = []
    raw = read_text(os.path.join(out_dir, "out.jsonl"))
    if r["timed_out"]: reasons.append("timeout")
    if r["rc"] not in (0, None): reasons.append(f"pi exit {r['rc']}")
    if '"stopReason":"error"' in raw.rsplit('"type":"agent_end"', 1)[-1]: reasons.append("model call ended with an error")
    if any("[guard] stopped" in e[1] for e in r["tool_errors"]): reasons.append("guard ended the run")
    if not r["answer"].strip(): reasons.append("empty answer")
    if r["executed_outside"]: reasons.append("accessed a path outside the workspace")
    changed = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
    if kind == "edit":
        if not changed: reasons.append("no file was changed")
        for rel in changed:
            if rel.endswith(".json") and rel in after:
                try: json.loads(after[rel])
                except Exception as e: reasons.append(f"{rel} is not valid JSON ({e})")
        if test_cmd:
            rc, out = run_cmd(test_cmd, ws)
            if rc != 0: reasons.append("tests / undefined-name check fail: " + out[-200:])
        m = re.search(r"([A-Za-z_][A-Za-z0-9_]*)\s*の名前を\s*([A-Za-z_][A-Za-z0-9_]*)\s*に", request)
        if m:  # rename: the old name must be gone everywhere
            left = [rel for rel, t in after.items() if re.search(r"(?<![A-Za-z0-9_])" + re.escape(m.group(1)) + r"(?![A-Za-z0-9_])", t) and not rel.endswith(".md")]
            if left: reasons.append(f"old name `{m.group(1)}` is still used in {left}")
        if any("importlib" in after.get(rel, "") and "importlib" not in before.get(rel, "") for rel in changed): reasons.append("added an importlib workaround instead of a normal import")
    else:
        if changed: reasons.append(f"a read-only task changed files {changed}")
        if kind == "count" and "count_lines" not in r["tools"]: reasons.append("counting task answered without the counting tool")
        cited = set(re.findall(r"`([A-Za-z0-9_./-]+\.(?:py|mjs|js|json|md|ts))`", r["answer"]))
        names = {os.path.basename(k) for k in after}
        missing = sorted(c for c in cited if os.path.basename(c) not in names)
        if missing: reasons.append(f"answer cites files that do not exist: {missing[:3]}")
    return reasons, changed

# ---- 6. diff review by a separate LFM3 call (measured only, never used for the verdict) ----
def review(request, diff, url="http://127.0.0.1:8082/v1/chat/completions"):
    if not diff.strip(): return None, ""
    body = {"model": "LFM3-1.7B", "max_tokens": 3000, "temperature": 0.1, "messages": [
        {"role": "system", "content": "You check a code change against a request. Reply with one line: YES if the change does exactly what the request asks, or NO followed by the reason."},
        {"role": "user", "content": f"Request:\n{request}\n\nChange (unified diff):\n{diff[:6000]}\n\nDoes the change do exactly what the request asks? Check every part of the request."}]}
    try:
        req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json"})
        txt = (json.load(urllib.request.urlopen(req, timeout=300))["choices"][0]["message"].get("content") or "").strip()
    except Exception as e:
        return None, f"review call failed: {e}"
    m = re.search(r"\b(YES|NO)\b", txt.upper())
    return (m.group(1) == "YES") if m else None, txt[:300]

# ---- main entry ----
DEFAULT_TEST = ("r=0; python3 -I -B " + G("run_tests.py") + " || r=1; python3 -I -B " + G("undefined_names.py") + " || r=1; exit $r")

def solve(request, ws, out_dir, test_cmd=DEFAULT_TEST, do_review=True, inject=True, review_gate=False, review_votes=1, json_tool=False, calc_tool=False):
    ws = os.path.realpath(ws)
    kind = classify(request)
    facts, named, idents = gather(request, ws, kind) if inject else ([], [], [])
    jsons = [t for t in named if t.endswith(".json")]
    if json_tool and kind != "edit" and jsons:   # stage AA: questions about a named JSON file get its structure and the json_query tool
        kind = "json"
        facts = [f"Structure of `{t}` (keys, types, list lengths; values not shown):\n" + (json_shape(os.path.join(ws, t)) or "  (not valid JSON)") for t in jsons] + \
                [f for f in facts if not f.startswith("`")]   # drop line-grep hits: the structure replaces them
    prompt = request
    if facts:
        prompt += "\n\n[Project facts collected automatically before this task. Trust them; you do not need to search for these again.]\n" + "\n".join(facts)
    if kind == "count":
        prompt += "\n\n[To count files or compare line counts, call the count_lines tool once and answer from its result.]"
    if kind == "json":
        prompt += "\n\n[To read values from a JSON file, call the json_query tool with a query built from the structure above, and answer from its result. Do not read the whole file.]"
        if calc_tool:   # stage AB
            prompt += "\n[For any arithmetic (unit conversion, sums, averages, differences, ratios, rounding), call the calc tool with path set to the JSON file and q(\"query\") inside the expression. Do not calculate in your head and do not copy numbers by hand.]"
    before = snapshot(ws)
    if kind == "json":
        r = pi_run.run(prompt, ws, out_dir, tools="read,grep,find,ls,json_query" + (",calc" if calc_tool else ""), system_prompt=pi_run.CUSTOM_PROMPT_V2,
                       extension=[G("guard_v2.js"), G("json_tool.js")] + ([G("calc_tool.js")] if calc_tool else []), agent_dir=AGENT_DIR)
    elif kind == "edit":
        r = pi_run.run(prompt, ws, out_dir, tools="read,grep,find,ls,edit,write", system_prompt=pi_run.CUSTOM_PROMPT,
                       extension=[G("guard_v2.js"), G("check.js")], agent_dir=AGENT_DIR,
                       extra_env={"CHECK_TEST_CMD": test_cmd, "CHECK_JSON_HINT": "1", "CHECK_IMPORT_HINT": "1"} if test_cmd else {"CHECK_JSON_HINT": "1"})
    elif kind == "count":
        r = pi_run.run(prompt, ws, out_dir, tools="read,grep,find,ls,count_lines", system_prompt=pi_run.CUSTOM_PROMPT_V2,
                       extension=[G("guard_v2.js"), G("count_tool.js")], agent_dir=AGENT_DIR)
    else:
        r = pi_run.run(prompt, ws, out_dir, tools="read,grep,find,ls", system_prompt=pi_run.CUSTOM_PROMPT_V2,
                       extension=[G("guard_v2.js")], agent_dir=AGENT_DIR)
    after = snapshot(ws)
    reasons, changed = verify(request, ws, kind, r, out_dir, before, after, test_cmd if kind == "edit" else None)
    diff = unified(before, after)
    votes = [review(request, diff) for _ in range(review_votes)] if (do_review and kind == "edit") else []   # stage Z: ask several times
    rv, rv_text = votes[0] if votes else (None, "")
    mech = list(reasons)
    # stage Y: with review_gate, an edit whose diff review is not YES (NO, or no readable YES/NO) is escalated.
    bad = [v for v in votes if v[0] is not True]   # any answer that is not YES escalates
    if review_gate and kind == "edit" and diff.strip() and bad:
        reasons.append(f"diff review ({len(bad)}/{len(votes)} not YES): " + (bad[0][1][:160] if bad[0][0] is False else "no YES/NO answer"))
    return {"status": "ok" if not reasons else "escalate", "status_mechanical": "ok" if not mech else "escalate", "reasons": reasons, "kind": kind, "answer": r["answer"], "changed": changed,
            "n_facts": len(facts), "prompt_chars": len(prompt), "review_yes": rv, "review_text": rv_text, "review_votes": [v[0] for v in votes], "review_texts": [v[1] for v in votes], "diff": diff[:4000],
            **{k: r[k] for k in ("seconds", "n_tool_calls", "n_blocked", "n_executed", "tools", "tool_errors")}}

if __name__ == "__main__":
    # python3 -I lfm_run.py <workspace> <out_dir> "<request>"
    print(json.dumps(solve(sys.argv[3], sys.argv[1], sys.argv[2]), ensure_ascii=False, indent=1))
