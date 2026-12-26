#!/usr/bin/env python3
# Stage AZ (PLAN.md): skip the search engines; query Hugging Face, GitHub and arXiv directly and see how many of stage AV's
# Opus items land in the candidates. Condition K: keyphrases written by Claude from the request (fixed in PLAN.md before the run).
# Condition L: LFM3 (8082) writes the keyphrases and the HF task, 3 runs per question. Scored with stage_av.in_pool.
#   python3 -I stage_az.py    -> results/stage_az/az.json, console on stdout
# API responses are cached in results/stage_az/cache/ (a rerun does not call the APIs again); every real call is in api_calls.jsonl.
import datetime, hashlib, json, os, re, sys, time, urllib.parse, urllib.request
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import stage_at as at, stage_av as av, stage_ax as ax
OUT = os.path.join(H, "results", "stage_az"); CACHE = os.path.join(OUT, "cache")
HF_TASKS = sorted(json.load(open(os.path.join(OUT, "probe", "hf_tasks.json"), encoding="utf-8")))
K = {"M": (["text to motion", "motion generation blender"], "none"),
     "I": (["image to 3d", "single image 3d reconstruction"], "image-to-3d"),
     "V": (["vocal separation", "music source separation"], "audio-to-audio"),
     "F": (["handwritten math latex", "image to latex"], "image-to-text"),
     "C": (["voice conversion", "singing voice conversion"], "audio-to-audio"),
     "P": (["video motion capture", "human mesh recovery video"], "keypoint-detection")}
RUNS = 3
STOP = {"to", "of", "the", "a", "an", "from", "for", "and", "with", "in", "into", "on"}
GAP = {"github": 6.5, "arxiv": 3.5, "hf": 1.0}
_last = {}

def now(): return datetime.datetime.now().astimezone().isoformat(timespec="seconds")

def get(src, url):
    os.makedirs(CACHE, exist_ok=True); f = os.path.join(CACHE, hashlib.sha256(url.encode()).hexdigest()[:24] + ".txt")
    if os.path.exists(f): return open(f, encoding="utf-8").read()
    wait = GAP[src] - (time.monotonic() - _last.get(src, -99))
    if wait > 0: time.sleep(wait)
    req = urllib.request.Request(url, headers={"User-Agent": "stage-az-test/0.1", "Accept": "application/json"})
    t0 = time.monotonic(); rec = {"time": now(), "src": src, "url": url}
    try:
        with urllib.request.urlopen(req, timeout=40) as r: body = r.read().decode("utf-8", "replace"); rec["status"] = r.status
    except Exception as e:
        rec["error"] = str(e)[:200]; body = None
    _last[src] = time.monotonic(); rec["ms"] = int((time.monotonic() - t0) * 1000)
    open(os.path.join(OUT, "api_calls.jsonl"), "a", encoding="utf-8").write(json.dumps(rec, ensure_ascii=False) + "\n")
    if body is None: return None
    open(f, "w", encoding="utf-8").write(body); return body

def github(q):
    b = get("github", "https://api.github.com/search/repositories?" + urllib.parse.urlencode({"q": q, "sort": "stars", "per_page": 10}))
    if b is None: return None
    return [{"title": r["full_name"] + " " + (r.get("description") or ""), "url": r["html_url"], "src": "github"} for r in json.loads(b).get("items", [])]

def arxiv(q):
    words = [w for w in q.lower().split() if w not in STOP]
    sq = " AND ".join("all:" + w for w in words)
    b = get("arxiv", "https://export.arxiv.org/api/query?" + urllib.parse.urlencode({"search_query": sq, "max_results": 10, "sortBy": "relevance"}))
    if b is None: return None
    out = []
    for e in re.findall(r"<entry>(.*?)</entry>", b, re.S):
        t = re.search(r"<title>(.*?)</title>", e, re.S); i = re.search(r"<id>(.*?)</id>", e)
        if t and i: out.append({"title": " ".join(t.group(1).split()), "url": i.group(1).strip(), "src": "arxiv"})
    return out

def hf(task):
    if task == "none": return []
    b = get("hf", "https://huggingface.co/api/models?" + urllib.parse.urlencode({"pipeline_tag": task, "sort": "downloads", "limit": 10}))
    if b is None: return None
    return [{"title": m["id"] + " " + task, "url": "https://huggingface.co/" + m["id"], "src": "hf"} for m in json.loads(b)]

def gather(phrases, task):
    cands, fails = [], []
    for name, res in [("github " + p, github(p)) for p in phrases] + [("arxiv " + p, arxiv(p)) for p in phrases] + [("hf " + task, hf(task))]:
        if res is None: fails.append(name)
        else: cands += res
    return cands, fails

SCHEMA = {"type": "object", "properties": {
    "keyphrases": {"type": "array", "minItems": 2, "maxItems": 2, "items": {"type": "string"}},
    "hf_task": {"type": "string", "enum": HF_TASKS + ["none"]}}, "required": ["keyphrases", "hf_task"]}

def ask_lfm(request):
    msg = [{"role": "user", "content": "A user asked (in Japanese):\n<<<\n" + request + "\n>>>\n"
            "Give search keyphrases for finding tools, models, code repositories and papers that do what the user wants.\n"
            "- keyphrases: 2 English keyphrases, each 2 to 4 words, the way researchers or developers name this task. No product or model names.\n"
            "- hf_task: the Hugging Face task tag that best matches what the tool takes in and produces, or \"none\" if no tag fits."}]
    b = {"messages": msg, "max_tokens": 200, "temperature": 0.1, "chat_template_kwargs": {"enable_thinking": False},
         "response_format": {"type": "json_schema", "json_schema": {"name": "out", "schema": SCHEMA}}}
    t0 = time.monotonic(); d = ax.post(ax.LFM, b, 180); ms = int((time.monotonic() - t0) * 1000)
    raw = d["choices"][0]["message"]["content"]
    try: o = json.loads(raw); phrases, task = [str(x) for x in o["keyphrases"]][:2], o["hf_task"]
    except Exception: phrases, task = [], "none"
    open(os.path.join(OUT, "lfm_calls.jsonl"), "a", encoding="utf-8").write(json.dumps(
        {"time": now(), "stage": "AZ", "request": b, "raw": raw, "ms": ms}, ensure_ascii=False) + "\n")
    return phrases, task, raw, ms

def baseline(k, items):
    pool = av.pool(k); picked = set(json.load(open(os.path.join(ax.OUT, "ax.json"), encoding="utf-8"))["runs"][k]["picked"]) - {"TripoSR"}
    return {it["name"] for it in items if av.in_pool(it, pool) or it["name"] in picked}, len(pool)

def cover(items, cands): return {it["name"] for it in items if av.in_pool(it, cands)}

def main():
    os.makedirs(OUT, exist_ok=True); rows = {}; tot = {"items": 0, "base": 0, "K_cov": 0, "K_new": 0, "L_new": [0] * RUNS, "L_cov": [0] * RUNS}
    for k in at.Q:
        items = json.load(open(os.path.join(av.OUT, k, "items.json"), encoding="utf-8")); base, b2n = baseline(k, items)
        kc, kf = gather(*K[k]); kcov = cover(items, kc)
        row = {"items": len(items), "base": sorted(base), "b2_pool": b2n, "K": {"phrases": K[k][0], "task": K[k][1], "cands": len(kc), "fails": kf,
               "covered": sorted(kcov), "new": sorted(kcov - base)}, "L": []}
        for rep in range(RUNS):
            ph, task, raw, ms = ask_lfm(at.Q[k]); lc, lf = gather(ph, task) if ph else ([], ["no phrases"]); lcov = cover(items, lc)
            row["L"].append({"phrases": ph, "task": task, "ms": ms, "cands": len(lc), "fails": lf, "covered": sorted(lcov), "new": sorted(lcov - base)})
            tot["L_new"][rep] += len(lcov - base); tot["L_cov"][rep] += len(lcov)
        tot["items"] += len(items); tot["base"] += len(base); tot["K_cov"] += len(kcov); tot["K_new"] += len(kcov - base)
        rows[k] = row
        print(f"== {k}: items {len(items)} base {len(base)} (B2 pool {b2n}) | K cands {len(kc)} cov {len(kcov)} new {sorted(kcov - base)} fails {kf}", flush=True)
        for r in row["L"]: print(f"   L {r['phrases']} {r['task']} | cands {r['cands']} cov {len(r['covered'])} new {r['new']} fails {r['fails']}", flush=True)
    kn = tot["K_new"]; lmean = round(sum(tot["L_new"]) / RUNS, 2)
    read_k = "この経路に価値あり" if kn >= 6 else "効かない" if kn <= 2 else "保留"
    read_l = "LFM3 の語でも回せる見込み" if lmean >= kn / 2 and lmean >= 3 else "律速は LFM3 の検索語"
    out = {"time": now(), "runs": rows, "total": tot, "L_new_mean": lmean, "reading_K": read_k, "reading_L": read_l}
    json.dump(out, open(os.path.join(OUT, "az.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps({x: out[x] for x in ("total", "L_new_mean", "reading_K", "reading_L")}, ensure_ascii=False))

if __name__ == "__main__": main()
