#!/usr/bin/env python3
"""Checks 2 and 3 of the server pre-registration in README.md (through the running server on 8142).
Rerun: cd ~/Desktop/Void/Bonsai25 && python3 -I server_check.py  -> server_check.json"""
import json, time, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
URL = "http://127.0.0.1:8142/v1/chat/completions"
MODEL = str(HERE / "model")

def post(body):
    req = urllib.request.Request(URL, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    t = time.time()
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.load(r), round(time.time() - t, 1)

def ask(q, mt=64, **extra):
    return post({"model": MODEL, "messages": [{"role": "user", "content": q}], "max_tokens": mt, "temperature": 0, **extra})

out = {"cases": []}
for cid, q, ok in [
    ("nt_fact", "日本の首都は？一語で答えて。", lambda s: "東京" in s),
    ("nt_math", "17×23 は？数字だけで答えて。", lambda s: "391" in s),
    ("nt_json", 'キー "name"（文字列）と "age"（整数）を持つ JSON を1つだけ出して。説明やコードブロックは不要。', None),
]:
    r, sec = ask(q)
    text = r["choices"][0]["message"].get("content") or ""
    if ok is None:
        try:
            s = text.strip().strip("`")
            d = json.loads(s[s.index("{"): s.rindex("}") + 1])
            p = isinstance(d.get("name"), str) and type(d.get("age")) is int
        except Exception:
            p = False
    else:
        p = ok(text)
    out["cases"].append({"id": cid, "answer": text, "pass": p, "sec": sec})

tools = [{"type": "function", "function": {"name": "read", "description": "Read a file in the working folder.",
          "parameters": {"type": "object", "properties": {"path": {"type": "string", "description": "Relative path"}}, "required": ["path"]}}}]
r, sec = ask("README.md を読んで、ライセンスを教えて。", mt=256, tools=tools)
msg = r["choices"][0]["message"]
calls = msg.get("tool_calls") or []
args = {}
if len(calls) == 1:
    try:
        args = json.loads(calls[0]["function"]["arguments"])
    except Exception:
        args = {}
tool_pass = len(calls) == 1 and calls[0]["function"]["name"] == "read" and args.get("path") == "README.md"
out["tool"] = {"pass": tool_pass, "finish_reason": r["choices"][0].get("finish_reason"), "tool_calls": calls,
               "content": msg.get("content"), "sec": sec}
(HERE / "server_check.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
for c in out["cases"]:
    print(c["id"], c["pass"], c["sec"], repr(c["answer"][:60]))
print("tool", tool_pass, out["tool"]["finish_reason"], json.dumps(calls, ensure_ascii=False)[:200], repr((msg.get("content") or "")[:100]))
