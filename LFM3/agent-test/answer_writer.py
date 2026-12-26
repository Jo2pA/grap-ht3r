#!/usr/bin/env python3
# Code-run answer writing (2026-11-16, PLAN.md stage AN).
# When the d1 stop (guard_d1stop.js, D1STOP_HANDOFF=1) ends a Pi run before LFM3 wrote anything, code takes the request and
# the tool results that were collected, and asks LFM3 for the answer in a separate call with no tools and no thinking.
# Material: results that are not guard messages or fetch failures. Results d1 judged to answer a part get up to 6000 chars,
# others 1500, in the order they came, 16000 chars in all. Each is labelled [S<n>] with its URL/path.
#   python3 -I answer_writer.py RUN_DIR     writes RUN_DIR/writer.json and prints the answer (LFM3 on 8082)
import json, os, sys
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import answer_check as ac, model_scout as ms

KEY_MAX, OTHER_MAX, TOTAL_MAX = 6000, 1500, 16000
SYSTEM = ("あなたは調べ物の答えを書く係です。道具は使えません。下の「材料」だけを根拠に、依頼に答えてください。"
          "材料に書かれていないことは書かず、材料で分からなかった点は「材料では分からなかった」と書いてください。"
          "出典は、使った材料の URL を書いてください。依頼が求める言語・長さ・形式に従ってください。")

def bad(text):
    t = text.strip()
    return not t or t.startswith(("[guard]", "/fetch ", "web_fetch error", "wiki_read error"))

def key_heads(run_dir, threshold=0.7):
    """Starts (120 chars) of the results d1 judged to answer at least one part, from d1stop.jsonl."""
    p = os.path.join(run_dir, "d1stop.jsonl")
    if not os.path.exists(p): return set()
    heads = set()
    for line in open(p, encoding="utf-8"):
        r = json.loads(line)
        if r.get("ev") == "judge" and any(isinstance(v, (int, float)) and v >= threshold for v in (r.get("p") or {}).values()):
            heads.add(r.get("head", ""))
    return heads

def materials(results, heads):
    out, total = [], 0
    for r in results:
        text = r["text"]
        if bad(text): continue
        key = text[:120] in heads
        piece = text[: KEY_MAX if key else OTHER_MAX]
        if total + len(piece) > TOTAL_MAX: piece = piece[: max(0, TOTAL_MAX - total)]
        if not piece: break
        out.append({"n": len(out) + 1, "name": r["name"], "ref": r["ref"], "key": key, "text": piece}); total += len(piece)
    return out

def messages(request, mats):
    body = "\n\n".join(f"[S{m['n']}] {m['name']} {m['ref']}\n{m['text']}" for m in mats) or "（材料なし）"
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": f"依頼:\n{request}\n\n材料:\n{body}"}]

def write(run_dir, request=None, call=None, save=True):
    try: run = ac.load_run(run_dir)
    except (SystemExit, FileNotFoundError): run = {"question": request or "", "answer": "", "calls": [], "results": []}
    request = request or run["question"]
    mats = materials(run["results"], key_heads(run_dir))
    try: answer, error = ms.lfm(messages(request, mats), max_tokens=1500, call=call), None
    except Exception as e: answer, error = "", str(e)[:200]
    out = {"answer": answer, "error": error, "materials": [{k: m[k] for k in ("n", "name", "ref", "key")} | {"chars": len(m["text"])} for m in mats]}
    if save: json.dump(out, open(os.path.join(run_dir, "writer.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return out

if __name__ == "__main__":
    if len(sys.argv) != 2: print("Use: answer_writer.py RUN_DIR"); sys.exit(2)
    print(write(sys.argv[1])["answer"])
