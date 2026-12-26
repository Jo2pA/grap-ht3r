#!/usr/bin/env python3
# Stage AY (PLAN.md): LFM3's kind query (old toEnglish2 prompt) vs input/output fields joined by code ("{input} to {output} {also}").
# 6 questions x 3 runs each; checked with word rules written from the request texts. No web search.
#   python3 -I stage_ay.py    -> results/stage_ay/ay.json; every LFM3 call in results/stage_ay/lfm_calls.jsonl
import datetime, json, os, re, sys, time, urllib.request
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import stage_at as at
OUT = os.path.join(H, "results", "stage_ay"); LFM = "http://127.0.0.1:8082/v1/chat/completions"
REQ = {k: v + " Web で調べて、日本語で、出典を付けて答えて。" for k, v in at.Q.items()}
JP = re.compile(r"[぀-ヿ一-鿿]")
RULES = {  # (must match all, must not match any)
    "M": ([r"motion|animation|animate"], [r"from video|video to", r"creates? (blender |3d )?models?\b"]),
    "I": ([r"image|photo|picture", r"3d"], []),
    "V": ([r"song|music|audio|track", r"vocal|voice|singing"], []),
    "F": ([r"handwrit", r"latex|equation|formula|math"], []),
    "C": ([r"voice", r"sing|song"], []),
    "P": ([r"video", r"skeleton|bone|motion|mocap"], []),
}
OLD_USER = ("Here is a request written in Japanese:\n<<<\n{r}\n>>>\nWrite two short English web search queries (each at most 12 words).\n"
            "- english_query: finds what the request is looking for.\n- kind_query: describes the kind of tool by what goes in and what comes out "
            "(like \"AI that generates X from Y\"). If the request says \"not ...\", keep that condition. Do not include names of software products.\n"
            "Leave out instructions about answer language, length or citations.")
OLD_SCHEMA = {"type": "object", "properties": {"english_query": {"type": "string"}, "kind_query": {"type": "string"}}, "required": ["english_query", "kind_query"]}
NEW_USER = ("Here is a request written in Japanese:\n<<<\n{r}\n>>>\nThe request looks for a tool. Answer in short English noun phrases.\n"
            "- input: what the user gives the tool (1-4 words).\n- output: what the tool should produce (1-5 words). If the request says \"not X\", do not use X as the output.\n"
            "- also: any other condition the request states about the tool (0-3 words), or an empty string.\nDo not include names of software products.")
NEW_SCHEMA = {"type": "object", "properties": {"input": {"type": "string"}, "output": {"type": "string"}, "also": {"type": "string"}}, "required": ["input", "output", "also"]}

def call(system, user, schema, log, tag):
    b = {"messages": [{"role": "system", "content": system}, {"role": "user", "content": user}], "max_tokens": 120, "temperature": 0.1,
         "chat_template_kwargs": {"enable_thinking": False}, "response_format": {"type": "json_schema", "json_schema": {"name": "out", "schema": schema}}}
    t0 = time.monotonic()
    with urllib.request.urlopen(urllib.request.Request(LFM, json.dumps(b).encode(), {"Content-Type": "application/json"}), timeout=60) as r: d = json.load(r)
    raw = d["choices"][0]["message"]["content"]; ms = int((time.monotonic() - t0) * 1000)
    log.write(json.dumps({"time": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "stage": "AY", "tag": tag, "request_body": b, "raw": raw, "ms": ms}, ensure_ascii=False) + "\n"); log.flush()
    try: return json.loads(raw)
    except Exception: return {}

def build(o): return " ".join(x for x in (f"{str(o.get('input', '')).strip()} to {str(o.get('output', '')).strip()}", str(o.get("also", "")).strip()) if x).strip()

def ok(k, q):
    low = q.lower(); must, never = RULES[k]
    return bool(q) and not JP.search(q) and all(re.search(p, low) for p in must) and not any(re.search(p, low) for p in never)

def main():
    os.makedirs(OUT, exist_ok=True); log = open(os.path.join(OUT, "lfm_calls.jsonl"), "a", encoding="utf-8"); rows = {}
    for k in at.Q:
        rows[k] = {"old": [], "new": []}
        for i in range(3):
            o = call("You write English web search queries. Do not answer the request.", OLD_USER.format(r=REQ[k][:600]), OLD_SCHEMA, log, f"{k}-old-{i}")
            q = str(o.get("kind_query", "")).strip(); rows[k]["old"].append({"q": q, "ok": ok(k, q)})
            n = call("You describe what a requested tool takes and makes. Do not answer the request.", NEW_USER.format(r=REQ[k][:600]), NEW_SCHEMA, log, f"{k}-new-{i}")
            q2 = build(n); rows[k]["new"].append({"q": q2, "fields": n, "ok": ok(k, q2)})
    old = sum(x["ok"] for r in rows.values() for x in r["old"]); new = sum(x["ok"] for r in rows.values() for x in r["new"]); m_new = sum(x["ok"] for x in rows["M"]["new"])
    reading = "新を入れる" if new >= 16 and new - old >= 3 and m_new >= 2 else "入れない" if new - old < 3 else "保留"
    out = {"runs": rows, "old_ok": old, "new_ok": new, "M_new_ok": m_new, "reading": reading}
    json.dump(out, open(os.path.join(OUT, "ay.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for k, r in rows.items():
        for a, b in zip(r["old"], r["new"]): print(f"{k} old {'OK' if a['ok'] else '--'} {a['q'][:70]:70} | new {'OK' if b['ok'] else '--'} {b['q']}")
    print(json.dumps({x: out[x] for x in ("old_ok", "new_ok", "M_new_ok", "reading")}, ensure_ascii=False))

if __name__ == "__main__": main()
