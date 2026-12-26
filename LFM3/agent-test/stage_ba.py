#!/usr/bin/env python3
# Stage BA (PLAN.md): can Wikidata seed a search-term index? For each of the 6 fields, search Wikidata in English, take the
# top-10 hit with the most sitelinks as the field's item, and record its Japanese label/aliases and GitHub topic (P9100).
# No LFM3. Responses cached in results/stage_ba/cache/; every real call logged in api_calls.jsonl.
#   python3 -I stage_ba.py    -> results/stage_ba/ba.json and a table
import datetime, hashlib, json, os, time, urllib.error, urllib.parse, urllib.request
H = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(H, "results", "stage_ba"); CACHE = os.path.join(OUT, "cache")
API = "https://www.wikidata.org/w/api.php?"
FIELDS = {"M": ["text to motion"], "I": ["single image 3d reconstruction", "3d reconstruction"], "V": ["music source separation"],
          "F": ["handwritten math latex", "handwriting recognition"], "C": ["voice conversion"], "P": ["human pose estimation", "motion capture"]}
_last = [0.0]

def now(): return datetime.datetime.now().astimezone().isoformat(timespec="seconds")

def get(params):
    url = API + urllib.parse.urlencode({**params, "format": "json"})
    os.makedirs(CACHE, exist_ok=True); f = os.path.join(CACHE, hashlib.sha256(url.encode()).hexdigest()[:24] + ".json")
    if os.path.exists(f): return json.load(open(f, encoding="utf-8"))
    for attempt in range(3):  # 3 s gap and Retry-After on 429: added 17:41 after a 429 at the 1 s gap
        time.sleep(max(0, 3.0 - (time.monotonic() - _last[0])))
        rec = {"time": now(), "url": url}; t0 = time.monotonic()
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "stage-ba-test/0.1"}), timeout=30) as r: d = json.load(r)
            break
        except urllib.error.HTTPError as e:
            _last[0] = time.monotonic(); rec["error"] = e.code
            open(os.path.join(OUT, "api_calls.jsonl"), "a", encoding="utf-8").write(json.dumps(rec, ensure_ascii=False) + "\n")
            if e.code != 429 or attempt == 2: raise
            time.sleep(min(60, int(e.headers.get("Retry-After") or 10)))
    _last[0] = time.monotonic(); rec["ms"] = int((time.monotonic() - t0) * 1000)
    open(os.path.join(OUT, "api_calls.jsonl"), "a", encoding="utf-8").write(json.dumps(rec, ensure_ascii=False) + "\n")
    json.dump(d, open(f, "w", encoding="utf-8"), ensure_ascii=False); return d

def item_for(term):
    hits = get({"action": "wbsearchentities", "search": term, "language": "en", "limit": 10}).get("search", [])
    if not hits: return None, []
    ents = get({"action": "wbgetentities", "ids": "|".join(h["id"] for h in hits), "props": "labels|aliases|sitelinks|claims|descriptions",
                "languages": "en|ja"})["entities"]
    rows = []
    for h in hits:
        e = ents[h["id"]]
        rows.append({"id": h["id"], "en": e.get("labels", {}).get("en", {}).get("value"), "desc": e.get("descriptions", {}).get("en", {}).get("value"),
                     "sitelinks": len(e.get("sitelinks", {})), "ja": e.get("labels", {}).get("ja", {}).get("value"),
                     "ja_aliases": [a["value"] for a in e.get("aliases", {}).get("ja", [])],
                     "en_aliases": [a["value"] for a in e.get("aliases", {}).get("en", [])],
                     "github_topic": [c["mainsnak"].get("datavalue", {}).get("value") for c in e.get("claims", {}).get("P9100", [])]})
    best = max(rows, key=lambda r: r["sitelinks"])
    return (best if best["sitelinks"] > 0 else None), rows

def main():
    os.makedirs(OUT, exist_ok=True); res = {}
    for k, terms in FIELDS.items():
        for t in terms:
            best, rows = item_for(t)
            if best: break
        res[k] = {"term": t, "item": best, "hits": rows}
        b = best or {}
        print(f"{k} [{t}] -> {b.get('id')} {b.get('en')} | sitelinks {b.get('sitelinks')} | ja {b.get('ja')} {b.get('ja_aliases')} | gh {b.get('github_topic')}")
        print("   hits:", "; ".join(f"{r['en']} ({r['sitelinks']})" for r in rows))
    ja = sum(1 for v in res.values() if v["item"] and (v["item"]["ja"] or v["item"]["ja_aliases"]))
    gh = sum(1 for v in res.values() if v["item"] and v["item"]["github_topic"])
    reading = "種に使う" if ja >= 5 else "Wikidata は種に使えない" if ja <= 2 else "保留"
    out = {"time": now(), "fields": res, "with_ja": ja, "with_github_topic": gh, "reading": reading}
    json.dump(out, open(os.path.join(OUT, "ba.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps({x: out[x] for x in ("with_ja", "with_github_topic", "reading")}, ensure_ascii=False))

if __name__ == "__main__": main()
