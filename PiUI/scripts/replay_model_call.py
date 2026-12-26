#!/usr/bin/env python3
# python3 -I scripts/replay_model_call.py <runDir>/model-calls/NNNN.json [--port 8082] [--stream-as-saved]
# (2026-12-15) Send one saved model call (record_proxy.mjs) to the model server again, unchanged except stream=false
# (so the reply comes back as one JSON). Prints the reply and saves it next to the input as NNNN.replay-<time>.json.
import json, os, sys, time, urllib.request
args = sys.argv[1:]
if not args: sys.exit(__doc__ or "usage: replay_model_call.py <file> [--port N]")
src = args[0]; port = args[args.index("--port") + 1] if "--port" in args else "8082"
entry = json.load(open(src, encoding="utf-8"))
body = dict(entry["request"]); body["stream"] = False; body.pop("stream_options", None)
t = time.time()
req = urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions", json.dumps(body, ensure_ascii=False).encode(), {"Content-Type": "application/json"})
with urllib.request.urlopen(req, timeout=1800) as r: resp = json.load(r)
sec = round(time.time() - t, 1)
out = src[:-5] + time.strftime(".replay-%Y%m%dT%H%M%S.json")
json.dump({"replayed_from": os.path.basename(src), "port": port, "sec": sec, "request": body, "response": resp}, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
m = resp["choices"][0]["message"]
print(f"{sec}s finish={resp['choices'][0].get('finish_reason')} saved {out}\n{m.get('content') or ''}")
for c in m.get("tool_calls") or []: print("tool_call:", c["function"]["name"], c["function"]["arguments"])
