#!/usr/bin/env python3
# Stage BU (PLAN.md): research recipe v2 (the 5 fixes on stage BT). v1 = research_pipeline.py is kept.
#   python3 -I research_pipeline_v2.py <out_dir> "<request>" [--force-research]
#     -> <out_dir>/sources.md, run.json, pages/NN.txt, lfm_calls.jsonl, d1_calls.jsonl, widen.jsonl
#   python3 -I research_pipeline_v2.py gate-test   -> the gate (fix 1) on stage BS's 24 requests + T1, results/stage_bu/gate.json
# Only choice maxima and ranks are read from d1, never a value line. LFM3 (8082) only lists names from one page.
import datetime, json, os, re, subprocess, sys, time, urllib.request
H = os.path.dirname(os.path.abspath(__file__))
D1 = "http://127.0.0.1:8084/v1/systemone"; LFM = "http://127.0.0.1:8082/v1/chat/completions"; GW = "http://127.0.0.1:8321/fetch"
RECIPES = os.path.join(H, "results", "stage_bs", "recipes.json")
TOP, CHARS = 16, 12000
SCHEMA = {"type": "object", "properties": {"names": {"type": "array", "maxItems": 10, "items": {"type": "string"}}}, "required": ["names"]}
ASK_WORDS = r"(について)?(書いて(ある|る)|の)?(記事|ページ|ソース|資料)?(を|も)?(いくつか)?(探して|調べて|集めて|拾って|まとめて|教えて|ちょうだい|ほしい|欲しい|出して|知りたい|md\s*に\s*して)(きて|くる|くれ|ください)?"
GENERIC = {"ai", "md", "mdに", "llm", "pc", "os", "the", "and", "for", "x", "4.x"}
D1LOG = None

def post(url, body, timeout):
    req = urllib.request.Request(url, json.dumps(body, ensure_ascii=False).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r: return json.load(r)

def d1(state, questions):
    a = post(D1, {"state": state, "questions": questions}, 300).get("answers") or {}
    if D1LOG: D1LOG.write(json.dumps({"questions": list(questions), "answers": a}, ensure_ascii=False) + "\n"); D1LOG.flush()
    return a

def choice(instr, crit): return {"type": "choice", "instructions": instr, "criteria": crit}

# ---- fix 1: gate (three two-way choices + a code table), else stage BS's 7-way choice
GATE = {
    "collect": choice("Does this request ask to look things up on the web or in notes, or to collect articles, pages or sources about a topic?",
                      {"collect_sources": "The request asks to search, find, research or collect pages, articles or sources about a topic, even if it also asks for a summary or a md file.",
                       "no_collecting": "The request is about a file or folder the user names, or asks only to compute, count or change something."}),
    "change": choice("Does this request ask to change a file?",
                     {"change_file": "The request asks to modify, add to, replace or delete something in a file the user names.",
                      "no_change": "The request only asks to find, read, collect or explain; writing a new summary md of the findings is not changing a file."}),
    "count": choice("Does this request need counting, comparing items with each other, or arithmetic?",
                    {"needs_counting": "The answer needs counting things, comparing many items to find the most or least, or calculating a number.",
                     "no_counting": "The answer is found by looking up, reading or collecting, without counting or calculating."})}

def gate(request):
    a = d1("Request:\n" + request, GATE); g = {k: (a.get(k) or {}).get("choice") for k in GATE}
    if g == {"collect": "collect_sources", "change": "no_change", "count": "no_counting"}: return "web_research_sources_list", g
    rs = json.load(open(RECIPES, encoding="utf-8"))
    a2 = d1("Request:\n" + request, {"recipe": choice("A user gave this request to a small local assistant. Which procedure fits the request?",
                                                       {r["id"]: r["criteria"] for r in rs})})
    c = (a2.get("recipe") or {}).get("choice")
    if c == "web_research_sources_list": c = "refuse_out_of_scope" if g["count"] == "needs_counting" else c  # table: never research when counting is needed
    return c, g

def gate_test():
    global D1LOG
    out = os.path.join(H, "results", "stage_bu"); os.makedirs(out, exist_ok=True); D1LOG = open(os.path.join(out, "gate_d1_calls.jsonl"), "a", encoding="utf-8")
    bs = os.path.join(H, "results", "stage_bs"); reqs = json.load(open(os.path.join(bs, "requests.json"), encoding="utf-8")); labels = json.load(open(os.path.join(bs, "labels.json"), encoding="utf-8"))
    reqs = reqs + [{"id": "T1", "request": "blenderのモーション生成をAIで作るベストプラクティスについてまとめてmdにして。"}]; labels["T1"] = {"recipe": "web_research_sources_list"}
    rows = []
    for x in reqs:
        c, g = gate(x["request"]); lab = labels[x["id"]]["recipe"]
        rows.append({"id": x["id"], "label": lab, "got": c, "gate": g, "ok": c == lab, "research_err": (c == "web_research_sources_list") != (lab == "web_research_sources_list")})
        print(x["id"], "OK " if c == lab else "NG ", "label=" + lab, "got=" + str(c), g, x["request"][:36], flush=True)
    s = {"n": len(rows), "ok": sum(r["ok"] for r in rows), "research_routing_errors": sum(r["research_err"] for r in rows),
         "time": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    print(json.dumps(s, ensure_ascii=False)); json.dump({"summary": s, "rows": rows}, open(os.path.join(out, "gate.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

# ---- fix 2: several queries made by code
def to_query(request):
    q = re.sub(ASK_WORDS, " ", request)
    q = re.sub(r"[。、！？!?「」]|ベストプラクティス|どうやるのが定番|結論(だして|を出して)?", " ", q)
    return re.sub(r"\s+", " ", q).strip()[:200] or request[:200]

def key_terms(request):
    ts = re.findall(r"[A-Za-z][A-Za-z0-9.+\-_]*[A-Za-z0-9]|[A-Za-z]", request)
    return [t for t in dict.fromkeys(ts) if len(t) >= 2 and t.lower() not in GENERIC]

# ---- fix 4: literal check with "-", "." and "_" as part of words
def norm(s): return re.sub(r"\s+", " ", s).strip()
def in_text(name, text):
    c = norm(name).lower()
    return len(c) >= 2 and re.search(r"(?<![a-z0-9\-_.])" + re.escape(c) + r"(?![a-z0-9\-_])", norm(text).lower()) is not None

def list_names(request, body, log):
    msg = [{"role": "system", "content": "You pick names from a text. Do not answer the request."},
           {"role": "user", "content": "Request (Japanese):\n<<<\n" + request + "\n>>>\nText of a web page:\n<<<\n" + body[:CHARS] + "\n>>>\n"
            "List up to 10 names of specific tools, apps, models, libraries, options or methods in the text that help with the request. "
            "Copy each name exactly as written in the text. Do not list general words or categories. If there is none, return an empty list."}]
    b = {"messages": msg, "max_tokens": 300, "temperature": 0.1, "chat_template_kwargs": {"enable_thinking": False},
         "response_format": {"type": "json_schema", "json_schema": {"name": "out", "schema": SCHEMA}}}
    t0 = time.monotonic(); d = post(LFM, b, 240); ms = int((time.monotonic() - t0) * 1000); raw = d["choices"][0]["message"]["content"]
    log.write(json.dumps({"time": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "ms": ms, "request_body": b, "raw": raw}, ensure_ascii=False) + "\n"); log.flush()
    try: return [str(x).strip() for x in json.loads(raw).get("names", [])], ms
    except Exception: return [], ms

def context_of(name, text, w=160):
    i = norm(text).lower().find(norm(name).lower()); t = norm(text)
    return t[max(0, i - w): i + len(name) + w] if i >= 0 else ""

def judge_names(request, names, text):
    keep = []
    for s in range(0, len(names), 8):
        part = names[s:s + 8]
        state = {"request": request[:600], "uses": {f"n{i}": context_of(n, text) for i, n in enumerate(part)}}
        qs = {f"n{i}": choice(f'What is "{n}" as used in `uses.n{i}`?',
                              {"tool_for_request": f'"{n}" is the name of one specific tool, app, model, library, option or method that helps with `request`.',
                               "general_or_unrelated": f'"{n}" is a general word, a company or person, or something that does not help with `request`.',
                               "joined_names": f'"{n}" is several names run together without spaces, or a broken piece of a longer name.'}) for i, n in enumerate(part)}
        a = d1(state, qs)
        keep += [n for i, n in enumerate(part) if (a.get(f"n{i}") or {}).get("choice") == "tool_for_request"]
    return keep

# ---- fix 3: sentences cut by code, ranked by d1
def sentences(text):
    # stage BV: copy the page as it is. Only the markers at the start of a line (#, >, -, *, |, "1.") are cut,
    # so each sentence stays one unbroken piece of the page. Sentences with a markdown link are left out.
    out = []
    for line in text.splitlines():
        line = re.sub(r"^[\s#>*|\-]*(\d+[.)]\s+)?", "", line)
        for s in re.split(r"(?<=[。！？!?])|(?<=\.)\s+", line):
            s = norm(s)
            if 20 <= len(s) <= 200 and not re.match(r"^https?://", s) and "](" not in s: out.append(s)
    return list(dict.fromkeys(out))

SENT_BATCH, SENT_CAP, ENOUGH = 20, None, None  # stage BW: W1 = batch 1, W2 = + cap 40, W3 = + stop at 8 kept pages

def prefilter(request, sents, cap):
    # stage BW (W2): keep the `cap` sentences that share most with the request; ties keep page order
    if not cap or len(sents) <= cap: return sents
    keys = [k.lower() for k in key_terms(request)]; q = to_query(request)
    grams = {q[i:i + 2] for i in range(len(q) - 1) if re.fullmatch(r"[\u3040-\u30ff\u4e00-\u9fff]{2}", q[i:i + 2]) and re.search(r"[\u30a0-\u30ff\u4e00-\u9fff]", q[i:i + 2])}
    score = lambda x: 2 * sum(k in x.lower() for k in keys) + sum(g in x for g in grams)
    top = sorted(range(len(sents)), key=lambda i: (-score(sents[i]), i))[:cap]
    return [sents[i] for i in sorted(top)]

def top_sentences(request, sents, k=3):
    scored = []; sents = prefilter(request, sents, SENT_CAP)
    for s in range(0, len(sents), SENT_BATCH):
        part = sents[s:s + SENT_BATCH]
        state = {"request": request[:600], "sentences": {f"s{i}": x for i, x in enumerate(part)}}
        qs = {f"s{i}": {"type": "noul", "instructions": f"Does `sentences.s{i}` say how to do what `request` asks, or which tool or setting to use for it?",
                        "criteria": {"true": "The sentence gives a concrete way, tool, setting or step for the request.",
                                     "false": "The sentence is an introduction, navigation, an ad, or about something else."}} for i in range(len(part))}
        a = d1(state, qs); scored += [((a.get(f"s{i}") or {}).get("noul") or 0, x) for i, x in enumerate(part)]
    scored.sort(key=lambda t: -t[0]); return [x for _, x in scored[:k]]

# ---- fix 5: pages
def page_choice(request, title, text):
    a = d1({"request": request[:600], "page": title + "\n" + text[:2500]},
           {"page": choice("Is `page` about what `request` asks for?",
                           {"explains_request": "The page explains a tool, setting or way to do what `request` asks.",
                            "other_topic": "The page is about something else, a different version or tool than the one asked, or only mentions the topic in passing."})})
    return (a.get("page") or {}).get("choice")

def main():
    global D1LOG
    args = [a for a in sys.argv[1:] if not a.startswith("--")]; force = "--force-research" in sys.argv
    if args and args[0] == "gate-test": return gate_test()
    out_dir, request = os.path.abspath(args[0]), args[1]
    os.makedirs(os.path.join(out_dir, "pages"), exist_ok=True); t0 = time.monotonic(); D1LOG = open(os.path.join(out_dir, "d1_calls.jsonl"), "a", encoding="utf-8")
    run = {"request": request, "started": datetime.datetime.now().astimezone().isoformat(timespec="seconds")}
    run["recipe"], run["gate"] = gate(request); run["forced"] = force and run["recipe"] != "web_research_sources_list"
    if run["recipe"] != "web_research_sources_list" and not force:
        run["stopped"] = "recipe is not web research"; json.dump(run, open(os.path.join(out_dir, "run.json"), "w"), ensure_ascii=False, indent=1); print(json.dumps(run, ensure_ascii=False)); return
    q0, keys = to_query(request), key_terms(request)
    extra = [" ".join(keys)] if keys and " ".join(keys).lower() != q0.lower() else []
    extra += [" ".join(keys) + " github"] if keys else []
    run["query"], run["key_terms"] = q0, keys
    p = subprocess.run(["node", os.path.join(H, "widen_cli_v2.mjs"), json.dumps({"request": request, "query": q0, "extra": extra, "top": TOP, "log": os.path.join(out_dir, "widen.jsonl")}, ensure_ascii=False)],
                       capture_output=True, text=True, timeout=1200, cwd=H)
    if p.returncode != 0: raise SystemExit("widen failed: " + p.stderr[-500:])
    w = json.loads(p.stdout.strip().splitlines()[-1]); run["tag"], run["queries"], run["candidates"] = w["tag"], w["queries"], w.get("candidates")
    pages, log = [], open(os.path.join(out_dir, "lfm_calls.jsonl"), "a", encoding="utf-8")
    for n, r in enumerate(w["results"], 1):
        pg = {"n": n, "title": r["title"], "url": r["url"], "search_p": r.get("p")}
        if ENOUGH and sum(1 for q in pages if q["out"] is None and (q["names"] or q["sentences"])) >= ENOUGH:  # stage BW (W3)
            pg.update(names=[], sentences=[], dropped_names=[], ms=0, out="not read: enough pages"); pages.append(pg); continue
        try: f = post(GW, {"url": r["url"], "backend": "searxng", "max_chars": CHARS}, 90); text = str(f.get("markdown") or ""); pg["fetch"] = f.get("outcome")
        except Exception as e: text = ""; pg["fetch"] = "error: " + str(e)[:100]
        open(os.path.join(out_dir, "pages", f"{n:02d}.txt"), "w", encoding="utf-8").write(text)
        pg.update(names=[], sentences=[], dropped_names=[], ms=0)
        if len(text) < 200: pg["out"] = "no text"; pages.append(pg); continue
        missing = [k for k in keys if not in_text(k, text) and k.lower() not in (r["title"] or "").lower()]
        if missing: pg["out"] = "missing " + ", ".join(missing); pages.append(pg); print(n, "out:", pg["out"], r["url"][:70], flush=True); continue
        pg["page_choice"] = page_choice(request, r["title"] or "", text)
        if pg["page_choice"] != "explains_request": pg["out"] = "d1: other topic"; pages.append(pg); print(n, "out: d1 other", r["url"][:70], flush=True); continue
        names, ms = list_names(request, text, log); lit = [x for x in dict.fromkeys(names) if in_text(x, text)]
        pg["names"] = judge_names(request, lit, text) if lit else []; pg["dropped_names"] = [x for x in names if x not in pg["names"]]; pg["ms"] = ms
        pg["sentences"] = top_sentences(request, sentences(text)); pg["out"] = None
        pages.append(pg); print(n, "kept", len(pg["names"]), "names", len(pg["sentences"]), "sents, dropped", len(pg["dropped_names"]), ms, r["url"][:70], flush=True)
    kept = [p for p in pages if p["out"] is None and (p["names"] or p["sentences"])]
    md = [f"# 出典の一覧: {request}", "", f"- 作成: {datetime.datetime.now().astimezone().strftime('%Y-%m-%d %H:%M %Z')}（research_pipeline_v2.py、段階BU）",
          "- **これは出典の一覧です。結論・比較・ベストプラクティスは書いていません。** 名前と文はページからそのまま写したもので、ページに文字どおりあることをコードで確かめています。",
          f"- 検索語: {', '.join(w['queries'])}（Wiki のタグ: {w['tag'] or 'なし'}、候補 {w.get('candidates')} 件から上位 {len(pages)} 件を取得）", ""]
    for i, p in enumerate(kept, 1):
        md += [f"## {i}. {p['title']}", "", f"- URL: {p['url']}"]
        if p["names"]: md.append("- 名前: " + "、".join(p["names"]))
        for s in p["sentences"]: md.append(f"- 「{norm(s)}」")
        md.append("")
    rest = [p for p in pages if p not in kept]
    if rest: md += ["## 読んだが載せなかったページ", ""] + [f"- {p['title']} — {p['url']}（{p['out'] or '名前も文も残らず'}）" for p in rest] + [""]
    open(os.path.join(out_dir, "sources.md"), "w", encoding="utf-8").write("\n".join(md))
    run["sec"] = round(time.monotonic() - t0, 1); run["pages"] = pages
    json.dump(run, open(os.path.join(out_dir, "run.json"), "w"), ensure_ascii=False, indent=1)
    print(json.dumps({"recipe": run["recipe"], "forced": run["forced"], "tag": run["tag"], "candidates": w.get("candidates"), "pages": len(pages), "kept": len(kept), "sec": run["sec"]}, ensure_ascii=False))

if __name__ == "__main__": main()
