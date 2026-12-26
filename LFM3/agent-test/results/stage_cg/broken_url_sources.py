#!/usr/bin/env python3
# Stage CG (PLAN.md): which SearXNG engine returns the broken "http:///go/v1/..." URLs. Reads the gateway's search cache read-only (mode=ro), counts URLs by engine.
#   cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_cg/broken_url_sources.py  -> results/stage_cg/summary.json
import collections, json, os, sqlite3, urllib.parse
H = os.path.dirname(os.path.abspath(__file__)); DB = os.path.expanduser("~/Desktop/Void/LFM3/search/web/cache.sqlite3")
c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True); rows = c.execute("select ts, v from cache where kind='search'").fetchall(); c.close()
by = collections.defaultdict(collections.Counter); ex = {}; ts = [r[0] for r in rows]
for _, v in rows:
    for x in json.loads(v).get("results", []):
        u = x.get("url", ""); e = x.get("source", "?"); host = urllib.parse.urlsplit(u).netloc
        kind = "broken (empty host)" if not host else ("go/v1 redirect with host " + host if "/go/v1/" in u else "normal")
        by[e][kind] += 1
        if kind != "normal": ex.setdefault((e, kind), u[:90])
out = {"search_entries": len(rows), "engines": {e: dict(k) for e, k in sorted(by.items(), key=lambda t: -sum(t[1].values()))}, "examples": {f"{e} | {k}": u for (e, k), u in ex.items()}}
print(json.dumps(out, ensure_ascii=False, indent=1))
json.dump(out, open(os.path.join(H, "summary.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
