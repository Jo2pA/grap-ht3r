#!/usr/bin/env python3
# Stage BT (PLAN.md): research recipe end to end. LFM3 only extracts names and copied sentences from one page at a time.
#   python3 -I research_pipeline.py <out_dir> "<request>" [--force-research]   (--force-research: go on even if d1 picks another recipe; recorded as "forced")
#     -> <out_dir>/sources.md (the deliverable), run.json (every step), pages/NN.txt (fetched text), lfm_calls.jsonl, widen.jsonl
# Needs: d1 127.0.0.1:8084, LFM3 127.0.0.1:8082, search gateway 127.0.0.1:8321.
import datetime, json, os, re, subprocess, sys, time, urllib.request
H = os.path.dirname(os.path.abspath(__file__))
D1 = "http://127.0.0.1:8084/v1/systemone"; LFM = "http://127.0.0.1:8082/v1/chat/completions"; GW = "http://127.0.0.1:8321/fetch"
RECIPES = os.path.join(H, "results", "stage_bs", "recipes.json")
TOP, CHARS = 12, 12000
SCHEMA = {"type": "object", "properties": {
    "names": {"type": "array", "maxItems": 10, "items": {"type": "string"}},
    "sentences": {"type": "array", "maxItems": 3, "items": {"type": "string"}}}, "required": ["names", "sentences"]}
ASK_WORDS = r"(について)?(書いて(ある|る)|の)?(記事|ページ|ソース|資料)?(を|も)?(いくつか)?(探して|調べて|集めて|拾って|まとめて|教えて|ちょうだい|ほしい|欲しい|出して|知りたい|md\s*に\s*して|mdにして)"

def post(url, body, timeout):
    req = urllib.request.Request(url, json.dumps(body, ensure_ascii=False).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r: return json.load(r)

def pick_recipe(request):
    rs = json.load(open(RECIPES, encoding="utf-8"))
    q = {"recipe": {"type": "choice", "instructions": "A user gave this request to a small local assistant. Which procedure fits the request?",
                    "criteria": {r["id"]: r["criteria"] for r in rs}}}
    a = post(D1, {"state": "Request:\n" + request, "questions": q}, 120)["answers"]["recipe"]
    return a.get("choice"), a.get("probabilities")

def to_query(request):
    q = re.sub(ASK_WORDS, " ", request)
    q = re.sub(r"[。、！？!?「」]|ベストプラクティス|どうやるのが定番|結論(だして|を出して)?", " ", q)
    return re.sub(r"\s+", " ", q).strip()[:200] or request[:200]

def norm(s): return re.sub(r"\s+", " ", s).strip()
def in_text(name, text):
    c = norm(name).lower()
    return len(c) >= 2 and re.search(r"(?<![a-z0-9])" + re.escape(c) + r"(?![a-z0-9])", norm(text).lower()) is not None
def sentence_in(s, text): return len(norm(s)) >= 15 and norm(s) in norm(text)

def extract(request, body, log):
    msg = [{"role": "system", "content": "You copy from a text. Do not answer the request."},
           {"role": "user", "content": "Request (Japanese):\n<<<\n" + request + "\n>>>\nText of a web page:\n<<<\n" + body[:CHARS] + "\n>>>\n"
            "1. names: up to 10 names of specific tools, apps, models, libraries, options or methods in the text that help with the request. "
            "Copy each name exactly as written in the text. No general words.\n"
            "2. sentences: up to 3 sentences from the text that say how to do what the request asks. Copy each sentence exactly, word for word.\n"
            "If the text has nothing for the request, return empty lists."}]
    b = {"messages": msg, "max_tokens": 600, "temperature": 0.1, "chat_template_kwargs": {"enable_thinking": False},
         "response_format": {"type": "json_schema", "json_schema": {"name": "out", "schema": SCHEMA}}}
    t0 = time.monotonic(); d = post(LFM, b, 240); ms = int((time.monotonic() - t0) * 1000); raw = d["choices"][0]["message"]["content"]
    log.write(json.dumps({"time": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "ms": ms, "request_body": b, "raw": raw}, ensure_ascii=False) + "\n"); log.flush()
    try: j = json.loads(raw); return [str(x).strip() for x in j.get("names", [])], [str(x).strip() for x in j.get("sentences", [])], ms
    except Exception: return [], [], ms

def rank_pages(request, pages):
    out = {}
    for s in range(0, len(pages), 6):
        part = pages[s:s + 6]
        state = {"request": request[:600], "pages": {f"p{i}": (p["title"] + "\n" + p["text"][:1500]) for i, p in enumerate(part)}}
        qs = {f"p{i}": {"type": "noul", "instructions": f"Does `pages.p{i}` explain a tool or a way to do what `request` asks for?",
                        "criteria": {"true": "The page describes such a tool, setting or method.",
                                     "false": "The page is about something else, or only mentions the topic in passing."}} for i in range(len(part))}
        a = post(D1, {"state": state, "questions": qs}, 300)["answers"]
        for i, p in enumerate(part): out[p["n"]] = a.get(f"p{i}", {}).get("noul")
    return out

def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]; force = "--force-research" in sys.argv  # stage BT: measure steps 2-8 even if d1 picks another recipe
    out_dir, request = os.path.abspath(args[0]), args[1]
    os.makedirs(os.path.join(out_dir, "pages"), exist_ok=True); t0 = time.monotonic()
    run = {"request": request, "started": datetime.datetime.now().astimezone().isoformat(timespec="seconds")}
    run["recipe"], run["recipe_probs"] = pick_recipe(request)
    run["forced"] = force and run["recipe"] != "web_research_sources_list"
    if run["recipe"] != "web_research_sources_list" and not force:
        run["stopped"] = "recipe is not web research"; json.dump(run, open(os.path.join(out_dir, "run.json"), "w"), ensure_ascii=False, indent=1); print(json.dumps(run, ensure_ascii=False)); return
    run["query"] = to_query(request)
    p = subprocess.run(["node", os.path.join(H, "widen_cli.mjs"), json.dumps({"request": request, "query": run["query"], "top": TOP, "log": os.path.join(out_dir, "widen.jsonl")}, ensure_ascii=False)],
                       capture_output=True, text=True, timeout=900, cwd=H)
    if p.returncode != 0: raise SystemExit("widen failed: " + p.stderr[-500:])
    w = json.loads(p.stdout.strip().splitlines()[-1]); run["tag"], run["queries"] = w["tag"], w["queries"]
    pages, log = [], open(os.path.join(out_dir, "lfm_calls.jsonl"), "a", encoding="utf-8")
    for n, r in enumerate(w["results"], 1):
        pg = {"n": n, "title": r["title"], "url": r["url"], "search_p": r.get("p")}
        try: f = post(GW, {"url": r["url"], "backend": "searxng", "max_chars": CHARS}, 90); text = str(f.get("markdown") or ""); pg["fetch"] = f.get("outcome")
        except Exception as e: text = ""; pg["fetch"] = "error: " + str(e)[:100]
        pg["text"] = text; open(os.path.join(out_dir, "pages", f"{n:02d}.txt"), "w", encoding="utf-8").write(text)
        if len(text) < 200: pg.update(names=[], sentences=[], dropped={"names": [], "sentences": []}, ms=0); pages.append(pg); continue
        names, sents, ms = extract(request, text, log)
        pg["names"] = [x for x in dict.fromkeys(names) if in_text(x, text)]; pg["sentences"] = [x for x in dict.fromkeys(sents) if sentence_in(x, text)]
        pg["dropped"] = {"names": [x for x in names if x not in pg["names"]], "sentences": [x for x in sents if x not in pg["sentences"]]}; pg["ms"] = ms
        pages.append(pg); print(n, pg["fetch"], len(pg["names"]), len(pg["sentences"]), "dropped", len(pg["dropped"]["names"]), len(pg["dropped"]["sentences"]), ms, r["url"][:70], flush=True)
    kept = [p for p in pages if p["names"] or p["sentences"]]
    rank = rank_pages(request, kept) if kept else {}
    for p in kept: p["d1"] = rank.get(p["n"])
    kept.sort(key=lambda p: -(p["d1"] or 0))
    md = [f"# 出典の一覧: {request}", "", f"- 作成: {datetime.datetime.now().astimezone().strftime('%Y-%m-%d %H:%M %Z')}（research_pipeline.py、段階BT）",
          "- **これは出典の一覧です。結論・比較・ベストプラクティスは書いていません。** 名前と文はページからそのまま写したもので、ページに文字どおりあることをコードで確かめています。",
          f"- 検索語: {', '.join(w['queries'])}（Wiki のタグ: {w['tag'] or 'なし'}）", ""]
    for i, p in enumerate(kept, 1):
        md += [f"## {i}. {p['title']}", "", f"- URL: {p['url']}"]
        if p["names"]: md.append("- 名前: " + "、".join(p["names"]))
        for s in p["sentences"]: md.append(f"- 「{norm(s)}」")
        md.append("")
    rest = [p for p in pages if p not in kept]
    if rest: md += ["## 読んだが何も残らなかったページ", ""] + [f"- {p['title']} — {p['url']}（{p['fetch']}）" for p in rest] + [""]
    open(os.path.join(out_dir, "sources.md"), "w", encoding="utf-8").write("\n".join(md))
    run["sec"] = round(time.monotonic() - t0, 1); run["pages"] = [{k: v for k, v in p.items() if k != "text"} for p in pages]
    json.dump(run, open(os.path.join(out_dir, "run.json"), "w"), ensure_ascii=False, indent=1)
    print(json.dumps({"recipe": run["recipe"], "tag": run["tag"], "pages": len(pages), "kept": len(kept), "sec": run["sec"]}, ensure_ascii=False))

if __name__ == "__main__": main()
