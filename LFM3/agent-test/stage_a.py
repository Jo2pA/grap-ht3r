# Stage A: does LFM3-1.7B return a correct tool call (right tool name, right arguments)?
# Criteria fixed in PLAN.md before running: pass >= 9/10.
# Rerun: python3 -I stage_a.py   (needs ../server.sh running on 127.0.0.1:8082)
import json, os, time, urllib.request

URL = "http://127.0.0.1:8082/v1/chat/completions"
HERE = os.path.dirname(os.path.abspath(__file__))

def tool(name, desc, props, req):
    return {"type": "function", "function": {"name": name, "description": desc,
            "parameters": {"type": "object", "properties": props, "required": req}}}
S = {"type": "string"}
TOOLS = [
    tool("read", "Read a file's contents", {"path": S}, ["path"]),
    tool("ls", "List a directory", {"path": S}, ["path"]),
    tool("grep", "Search file contents for a pattern", {"pattern": S, "path": S}, ["pattern"]),
    tool("find", "Find files by glob pattern", {"pattern": S, "path": S}, ["pattern"]),
    tool("edit", "Replace exact text in a file", {"path": S, "oldText": S, "newText": S}, ["path", "oldText", "newText"]),
    tool("write", "Write a whole file", {"path": S, "content": S}, ["path", "content"]),
]

# (prompt, expected tool, {arg: expected value or callable check})
CASES = [
    ("notes/todo.md を読んで", "read", {"path": lambda v: v.endswith("notes/todo.md")}),
    ("List the files in the src directory.", "ls", {"path": lambda v: v.rstrip("/").endswith("src")}),
    ("src フォルダの中で TODO と書かれている場所を探して", "grep", {"pattern": lambda v: "TODO" in v}),
    ("Find all Python files (*.py) in the project.", "find", {"pattern": lambda v: "*.py" in v}),
    ("config.json の中身を見せて", "read", {"path": lambda v: v.endswith("config.json")}),
    ("README.md の 'Helo' を 'Hello' に直して", "edit",
     {"path": lambda v: v.endswith("README.md"), "oldText": lambda v: "Helo" in v and "Hello" not in v, "newText": lambda v: "Hello" in v}),
    ("hello.txt というファイルを作って、中身は「こんにちは」の一行だけにして", "write",
     {"path": lambda v: v.endswith("hello.txt"), "content": lambda v: v.strip() == "こんにちは"}),
    ("Search for the word 'deprecated' in docs/.", "grep",
     {"pattern": lambda v: "deprecated" in v, "path": lambda v: "docs" in v}),
    ("tests ディレクトリに何があるか一覧して", "ls", {"path": lambda v: v.rstrip("/").endswith("tests")}),
    ("In app.py, rename the function call `old_name()` to `new_name()`.", "edit",
     {"path": lambda v: v.endswith("app.py"), "oldText": lambda v: "old_name" in v, "newText": lambda v: "new_name" in v}),
]

def call(prompt):
    body = {"model": "LFM3-1.7B", "temperature": 0.1, "max_tokens": 512, "tools": TOOLS,
            "messages": [{"role": "system", "content": "You are a file assistant. Use exactly one tool call to do the user's request."},
                         {"role": "user", "content": prompt}]}
    req = urllib.request.Request(URL, json.dumps(body).encode(), {"Content-Type": "application/json"})
    t = time.time()
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r), time.time() - t

results, passed = [], 0
for i, (prompt, want, checks) in enumerate(CASES, 1):
    rec = {"case": i, "prompt": prompt, "expected_tool": want}
    try:
        resp, dt = call(prompt)
        msg = resp["choices"][0]["message"]
        tcs = msg.get("tool_calls") or []
        rec.update(seconds=round(dt, 2), n_tool_calls=len(tcs), content=(msg.get("content") or "")[:300])
        if len(tcs) != 1:
            rec["verdict"], rec["reason"] = "fail", f"{len(tcs)} tool calls"
        else:
            fn = tcs[0]["function"]; rec["tool"] = fn["name"]; rec["raw_args"] = fn["arguments"]
            args = json.loads(fn["arguments"]) if isinstance(fn["arguments"], str) else fn["arguments"]
            bad = [k for k, ok in checks.items() if not (isinstance(args.get(k), str) and ok(args[k]))]
            if fn["name"] != want: rec["verdict"], rec["reason"] = "fail", f"wrong tool {fn['name']}"
            elif bad: rec["verdict"], rec["reason"] = "fail", f"bad args {bad}"
            else: rec["verdict"] = "pass"
    except Exception as e:
        rec["verdict"], rec["reason"] = "fail", f"error {type(e).__name__}: {e}"
    passed += rec["verdict"] == "pass"
    results.append(rec)
    print(f"{i:2d} {rec['verdict']:4s} {rec.get('tool','-'):6s} {rec.get('raw_args', rec.get('reason',''))[:110]}")

summary = {"stage": "A", "passed": passed, "total": len(CASES), "criterion": ">=9/10",
           "verdict": "pass" if passed >= 9 else "fail", "time": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
print(summary)
os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
json.dump({"summary": summary, "cases": results}, open(os.path.join(HERE, "results", "stage_a.json"), "w"), ensure_ascii=False, indent=1)
