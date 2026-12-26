#!/usr/bin/env python3
# Stage AX (PLAN.md): can LFM3 pick tool/model names out of list articles? No search engine: pages come from the Google
# results saved in stage AW (set O), fetched through the gateway; LFM3 (8082) lists names; scored against stage AV's Opus items.
#   python3 -I stage_ax.py    -> results/stage_ax/ax.json, every LFM3 call in results/stage_ax/lfm_calls.jsonl
import datetime, json, os, re, sys, time, urllib.request
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import stage_av as av, stage_aw_google as awg
OUT = os.path.join(H, "results", "stage_ax"); GW = "http://127.0.0.1:8321/fetch"; LFM = "http://127.0.0.1:8082/v1/chat/completions"
LISTY = re.compile(r"best|top \d|\d+\s*選|選|比較|comparison|guide|おすすめ|alternatives|\bvs\b|honest", re.I)
MAXP, CHARS = 4, 12000
SCHEMA = {"type": "object", "properties": {"names": {"type": "array", "maxItems": 15, "items": {"type": "string"}}}, "required": ["names"]}

def post(url, body, timeout):
    req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r: return json.load(r)

def ask_names(request, body):
    msg = [{"role": "system", "content": "You pick names from a text. Do not answer the request."},
           {"role": "user", "content": "Request (Japanese):\n<<<\n" + request + "\n>>>\nText of a web page:\n<<<\n" + body[:CHARS] + "\n>>>\n"
            "List up to 15 names of specific tools, apps, models or services in the text that do what the request asks for. "
            "Copy each name exactly as written in the text. Do not list general words or categories. If there is none, return an empty list."}]
    b = {"messages": msg, "max_tokens": 300, "temperature": 0.1, "chat_template_kwargs": {"enable_thinking": False},
         "response_format": {"type": "json_schema", "json_schema": {"name": "out", "schema": SCHEMA}}}
    t0 = time.monotonic(); d = post(LFM, b, 180); ms = int((time.monotonic() - t0) * 1000)
    raw = d["choices"][0]["message"]["content"]
    try: names = [str(x).strip() for x in json.loads(raw).get("names", [])]
    except Exception: names = []
    return names, raw, ms, b

def core(name):
    n = re.sub(r"\(.*?\)|（.*?）", "", name).strip()
    n = re.sub(r"\s+(v?\d+(\.\d+)*)$", "", n).strip()
    return n.lower()

def match(c, names): return any(len(c) >= 3 and len(x) >= 3 and (c in x or x in c) for x in (n.lower() for n in names))
def in_text(c, text): return len(c) >= 3 and re.search(r"(?<![a-z0-9])" + re.escape(c) + r"(?![a-z0-9])", text.lower()) is not None

def main():
    os.makedirs(OUT, exist_ok=True); sets = awg.load()["O"]; log = open(os.path.join(OUT, "lfm_calls.jsonl"), "a", encoding="utf-8")
    rows, tot, ceil_n, got_n, pages_ok = {}, 0, 0, 0, 0
    for k in av.at.Q:
        request = av.at.Q[k]; seen, pages = set(), []
        for r in sets.get(k, []):
            if r["url"] in seen or not LISTY.search(r["title"]): continue
            seen.add(r["url"])
            if len(pages) >= MAXP: break
            f = post(GW, {"url": r["url"], "max_chars": 20000}, 60)
            if f.get("outcome") != "ok" or len(f.get("markdown", "")) < 300:
                pages.append({"url": r["url"], "outcome": f.get("outcome"), "chars": len(f.get("markdown", ""))}); continue
            body = f["markdown"]; names, raw, ms, b = ask_names(request, body); pages_ok += 1
            log.write(json.dumps({"time": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "stage": "AX", "q": k, "url": r["url"],
                                  "request_body": b, "raw": raw, "ms": ms}, ensure_ascii=False) + "\n"); log.flush()
            pages.append({"url": r["url"], "outcome": "ok", "chars": len(body), "names": names, "ms": ms, "text": body[:CHARS]})
            print(k, r["url"][:80], f"{len(body)} chars, {ms} ms, {len(names)} names", flush=True)
        items = json.load(open(os.path.join(av.OUT, k, "items.json"), encoding="utf-8"))
        text = " ".join(p.get("text", "") for p in pages); names = [n for p in pages for n in p.get("names", [])]
        ce = [it["name"] for it in items if in_text(core(it["name"]), text)]
        got = [it["name"] for it in items if match(core(it["name"]), names)]
        rows[k] = {"pages": [{x: p[x] for x in p if x != "text"} for p in pages], "items": len(items), "ceiling": ce, "picked": got}
        tot += len(items); ceil_n += len(ce); got_n += len(got)
    ratio = round(got_n / ceil_n, 2) if ceil_n else None
    reading = ("判定しない（ページ不足）" if pages_ok < 10 else "2段目を作る価値あり" if ratio >= 0.6 and got_n >= 15
               else "LFM3は名前を拾えない" if ratio < 0.4 else "保留")
    out = {"runs": rows, "items": tot, "ceiling": ceil_n, "picked": got_n, "picked_over_ceiling": ratio, "pages_ok": pages_ok, "reading": reading}
    json.dump(out, open(os.path.join(OUT, "ax.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for k, r in rows.items(): print(f"== {k}: ceiling {len(r['ceiling'])}/{r['items']} {r['ceiling']} | picked {len(r['picked'])} {r['picked']}")
    print(json.dumps({x: out[x] for x in ("items", "ceiling", "picked", "picked_over_ceiling", "pages_ok", "reading")}, ensure_ascii=False))

if __name__ == "__main__": main()
