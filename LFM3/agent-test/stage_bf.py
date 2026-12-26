#!/usr/bin/env python3
# Stage BF (PLAN.md): fallback when the wiki has no tag. d1 (8084) walks OpenAlex's taxonomy (field -> subfield -> topics ->
# keywords) by rank only; the 2 chosen keywords query GitHub and arXiv (stage AZ's functions). No text generation anywhere.
#   python3 -I stage_bf.py    -> results/stage_bf/bf.json, d1_calls.jsonl, api_calls.jsonl
import json, os, sys, time, urllib.parse, urllib.request
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import stage_at as at, stage_av as av, stage_az as az, stage_bb as bb
OUT = os.path.join(H, "results", "stage_bf"); TOPICS = os.path.join(OUT, "openalex_topics.json")
az.OUT = OUT; az.CACHE = os.path.join(OUT, "cache")  # keep this stage's API cache and log here

def load_topics():
    if os.path.exists(TOPICS): return json.load(open(TOPICS, encoding="utf-8"))
    out, page = [], 1  # page numbers, not cursors: the 2nd cursor page returned 401 at 19:31 (cause unknown)
    while True:
        url = "https://api.openalex.org/topics?" + urllib.parse.urlencode({"per-page": 200, "page": page, "select": "id,display_name,keywords,subfield,field"})
        b = az.get("hf", url)
        if b is None: raise SystemExit(f"OpenAlex page {page} failed; see api_calls.jsonl")
        d = json.loads(b); out += d["results"]; page += 1
        if not d["results"] or len(out) >= d["meta"]["count"]: break
    json.dump(out, open(TOPICS, "w", encoding="utf-8"), ensure_ascii=False); return out

def rank(request, terms, log, stat):
    ps = []
    for s in range(0, len(terms), bb.CHUNK):
        p, ms, err = bb.ask(request, terms[s:s + bb.CHUNK], log); ps += p; stat["calls"] += 1; stat["ms"] += ms; stat["errors"] += err
    return [t for t, _ in sorted(zip(terms, ps), key=lambda x: -(x[1] if x[1] is not None else -1))], dict(zip(terms, ps))

def main():
    os.makedirs(OUT, exist_ok=True); topics = load_topics(); print("topics", len(topics), flush=True)
    fields = sorted({t["field"]["display_name"] for t in topics})
    log = open(os.path.join(OUT, "d1_calls.jsonl"), "a", encoding="utf-8"); rows, tot_new = {}, 0
    for k in at.Q:
        req = at.Q[k]; stat = {"calls": 0, "ms": 0, "errors": 0}
        f = rank(req, fields, log, stat)[0][0]
        subs = sorted({t["subfield"]["display_name"] for t in topics if t["field"]["display_name"] == f}); sf = rank(req, subs, log, stat)[0][0]
        tps = [t for t in topics if t["subfield"]["display_name"] == sf]; tr = rank(req, [t["display_name"] for t in tps], log, stat)[0][:3]
        kws = list(dict.fromkeys(kw["display_name"] for t in tps if t["display_name"] in tr for kw in (t.get("keywords") or [])))
        kr, kp = rank(req, kws, log, stat); chosen = kr[:2]
        cands, fails = az.gather(chosen, "none")
        items = json.load(open(os.path.join(av.OUT, k, "items.json"), encoding="utf-8")); base, _ = az.baseline(k, items); cov = az.cover(items, cands)
        new = sorted(cov - base); tot_new += len(new)
        rows[k] = {"field": f, "subfield": sf, "topics": tr, "keywords_n": len(kws), "keywords_top5": [(x, round(kp[x], 3)) for x in kr[:5]], "chosen": chosen,
                   "cands": len(cands), "fails": fails, "covered": sorted(cov), "new": new, "d1": stat}
        print(f"== {k}: {f} > {sf} > {tr} | kw {rows[k]['keywords_top5']} | cands {len(cands)} new {new} | d1 {stat['calls']} calls {stat['ms'] / 1000:.1f} s", flush=True)
    read = "受け皿として価値あり" if tot_new >= 6 else "価値なし" if tot_new <= 3 else "保留"
    json.dump({"time": bb.now(), "runs": rows, "new_total": tot_new, "reading": read}, open(os.path.join(OUT, "bf.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps({"new_total": tot_new, "reading": read}, ensure_ascii=False))

if __name__ == "__main__": main()
