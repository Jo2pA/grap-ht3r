#!/usr/bin/env python3
# Stage AU (PLAN.md): re-rank stage AT's B2 search candidates with Jev instead of d1. Replay only: no web search, no LFM3.
# Candidates = the "rank" step of each B2 run's search_expand.jsonl (title, url, d1 value); snippets come from the gateway's
# 30-day search cache (search/web/cache.sqlite3), read directly. One Jev request per run: 2 nouls per candidate.
#   python3 -I stage_au.py run      sends to Jev (skips runs already saved; stops at the daily cap of 400)
#   python3 -I stage_au.py score    -> results/stage_au/au.json
# The API key comes from the macOS Keychain (typesafe_key.py) and goes only into the Authorization header; nothing here prints it.
import datetime, hashlib, json, os, sqlite3, sys
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import stage_at as at, hybrid_router as hr, typesafe_key as tk
OUT = os.path.join(H, "results", "stage_au"); CALLS = os.path.join(OUT, "jev_calls.jsonl")
CACHE = os.path.join(H, "..", "search", "web", "cache.sqlite3")
MODEL = "jev-latest"

QUESTIONS = {  # wording is fixed before the first send; no list names, nothing specific to one test question
    "out": {"instructions": "Is what the tool or model in `{r}` produces the kind of thing that `request` wants to get?",
            "criteria": {"true": "The result says the tool or model outputs the kind of data or file the request asks for.",
                         "false": "The tool or model outputs a different kind of thing, or the result does not say what it outputs."}},
    "specific": {"instructions": "Is `{r}` about one named tool, model or service?",
                 "criteria": {"true": "The result is the page, repository, paper or model card of one named tool, model or service.",
                              "false": "The result is a general article, guide, comparison list, forum thread or news piece."}},
}

def runs():
    for k in at.Q:
        for rep in (1, 2):
            p = os.path.join(at.OUT, k, f"B2-r{rep}", "search_expand.jsonl")
            if not os.path.exists(p): continue
            rows = [json.loads(l) for l in open(p, encoding="utf-8")]
            rank = [r for r in rows if r.get("step") == "rank"]
            if rank: yield k, rep, rows, rank[0]["ranked"]

def snippets(rows):
    """url -> snippet, from the cache entries of the searches this run made (same key as gateway.do_search)."""
    c = sqlite3.connect(CACHE); out = {}
    for r in rows:
        if r.get("step") != "search": continue
        key = json.dumps(["searxng", str(r["q"])[:200], None, None, r["n"]])
        row = c.execute("select v from cache where k=?", (hashlib.sha256(("search" + key).encode()).hexdigest(),)).fetchone()
        for x in (json.loads(row[0]).get("results") or []) if row else []: out.setdefault(x["url"], x.get("snippet", ""))
    c.close(); return out

def payload(k, ranked, snip):
    results = {f"r{i}": {"title": x.get("title", ""), "url": x["url"], "snippet": snip.get(x["url"], "")} for i, x in enumerate(ranked, 1)}
    qs = {f"{name}_{rid}": {"type": "noul", "instructions": q["instructions"].format(r="results." + rid), "criteria": q["criteria"]}
          for rid in results for name, q in QUESTIONS.items()}
    return {"model": MODEL, "state": {"request": at.Q[k], "results": results}, "questions": qs}

def calls_today():
    today = datetime.date.today().isoformat(); n = hr.jev_calls_today()
    if os.path.exists(CALLS):
        n += sum(1 for l in open(CALLS, encoding="utf-8") if json.loads(l).get("jev_sent") and json.loads(l)["time"].startswith(today))
    return n

def run_all():
    os.makedirs(OUT, exist_ok=True); key = tk.load_key()
    if not key: raise SystemExit("no TypeSafe key in the Keychain (python3 -I typesafe_key.py status)")
    for k, rep, rows, ranked in runs():
        f = os.path.join(OUT, f"{k}-r{rep}.json")
        if os.path.exists(f): continue
        if calls_today() >= hr.JEV_DAILY_MAX: raise SystemExit(f"daily Jev cap {hr.JEV_DAILY_MAX} reached; stopped")
        snip = snippets(rows); p = payload(k, ranked, snip)
        rec = {"time": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "source": "stage_au", "label": f"{k}-r{rep}", "jev_sent": True}
        try: body, ms = hr._post(hr.JEV_URL, p, {"Authorization": "Bearer " + key}, timeout=120)
        except Exception as e:
            rec["error"] = str(e)[:300]; open(CALLS, "a", encoding="utf-8").write(json.dumps(rec, ensure_ascii=False) + "\n")
            raise SystemExit(f"{k}-r{rep}: Jev error {rec['error']}")
        rec.update(ms=ms, model=body.get("model")); open(CALLS, "a", encoding="utf-8").write(json.dumps(rec, ensure_ascii=False) + "\n")
        json.dump({"payload": p, "response": body, "ms": ms, "snippets_found": sum(1 for x in ranked if snip.get(x["url"]))},
                  open(f, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(k, rep, f"{len(ranked)} candidates, {ms} ms, model {body.get('model')}", flush=True)

def name_page(k, x, snip): return bool(at.hits(k, " ".join([x.get("title", ""), x["url"], snip])))

def score():
    out, tot = {}, {"d1_top3": 0, "jev_top3": 0, "d1_top8": 0, "jev_top8": 0}
    for k, rep, rows, ranked in runs():
        f = os.path.join(OUT, f"{k}-r{rep}.json")
        if not os.path.exists(f): continue
        d = json.load(open(f, encoding="utf-8")); ans = d["response"]["answers"]; snip = {r["url"]: r["snippet"] for r in d["payload"]["state"]["results"].values()}
        rid = {x["url"]: f"r{i}" for i, x in enumerate(ranked, 1)}
        jv = lambda x: ans[f"out_{rid[x['url']]}"]["noul"] * ans[f"specific_{rid[x['url']]}"]["noul"]
        d1o = sorted(ranked, key=lambda x: -x["p"]); jo = sorted(ranked, key=lambda x: -jv(x))
        row = {"candidates": len(ranked), "snippets_found": d["snippets_found"]}
        for nm, order in (("d1", d1o), ("jev", jo)):
            row[nm + "_top3"] = sum(name_page(k, x, snip[x["url"]]) for x in order[:3]); row[nm + "_top8"] = sum(name_page(k, x, snip[x["url"]]) for x in order[:8])
            row[nm + "_first8"] = [(round(x["p"] if nm == "d1" else jv(x), 2), x.get("title", "")[:50], at.hits(k, x.get("title", "") + " " + x["url"] + " " + snip[x["url"]])) for x in order[:8]]
            tot[nm + "_top3"] += row[nm + "_top3"]; tot[nm + "_top8"] += row[nm + "_top8"]
        out[f"{k}-r{rep}"] = row
    cin = out.get("M-r1", {}).get("jev_first8", [])[:3]
    drop2 = [r for r, v in out.items() if v["d1_top8"] - v["jev_top8"] >= 2]
    verdict = ("効いた" if tot["jev_top3"] > tot["d1_top3"] and any("Cinevva" in h for _, _, h in cin) and not drop2
               else "効かなかった" if tot["jev_top3"] <= tot["d1_top3"] else "保留")
    res = {"runs": out, "total": tot, "M_r1_cinevva_top3": any("Cinevva" in h for _, _, h in cin), "top8_drop2": drop2, "verdict": verdict}
    json.dump(res, open(os.path.join(OUT, "au.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for r, v in out.items():
        print(f"== {r} ({v['candidates']} cand, {v['snippets_found']} snippets) top3 d1 {v['d1_top3']} jev {v['jev_top3']} | top8 d1 {v['d1_top8']} jev {v['jev_top8']}")
        for (a, b) in zip(v["d1_first8"], v["jev_first8"]): print(f"   d1 {a[0]:.2f} {a[1]:50} {','.join(a[2]):12} | jev {b[0]:.2f} {b[1]:50} {','.join(b[2])}")
    print(json.dumps({k: res[k] for k in ("total", "M_r1_cinevva_top3", "top8_drop2", "verdict")}, ensure_ascii=False))

if __name__ == "__main__":
    {"run": run_all, "score": score}.get((sys.argv[1:] or [""])[0], lambda: print("Use: stage_au.py run|score"))()
