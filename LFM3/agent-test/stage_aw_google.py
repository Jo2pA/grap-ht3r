#!/usr/bin/env python3
# Stage AW 3rd try (PLAN.md): Google results (results/stage_aw/google_20261118.txt) for set O (Opus's name-free queries)
# and set L (LFM3 B2 r1 kind queries), scored with stage_av.in_pool against stage AV's Opus items.
#   python3 -I stage_aw_google.py    -> results/stage_aw/aw_google.json
import json, os, sys
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import stage_av as av
SRC = os.path.join(H, "results", "stage_aw", "google_20261118.txt")

def load():
    sets, cur = {"O": {}, "L": {}}, None
    for line in open(SRC, encoding="utf-8"):
        line = line.rstrip("\n")
        if line.startswith("## "):
            s, k, q = line[3:].split(" ", 2); cur = sets[s].setdefault(k, []); continue
        if not line or line.startswith("#"): continue
        t, u = line.rsplit(" | ", 1); cur.append({"title": t, "url": "https://" + u})
    return sets

def main():
    sets, out = load(), {}
    for s, per in sets.items():
        tot_i = tot_in = 0; rows = {}
        for k in av.at.Q:
            items = json.load(open(os.path.join(av.OUT, k, "items.json"), encoding="utf-8")); cands = per.get(k, [])
            marks = [av.in_pool(it, cands) for it in items]
            rows[k] = {"pool": len(cands), "items": len(items), "found": [it["name"] for it, m in zip(items, marks) if m]}
            tot_i += len(items); tot_in += len(rows[k]["found"])
        out[s] = {"runs": rows, "items": tot_i, "in_pool": tot_in, "share": round(tot_in / tot_i, 2)}
    o, l = out["O"]["share"], out["L"]["share"]
    reading = ("検索語の側" if o >= 0.50 and o - l >= 0.20 else "エンジンの側" if l >= 0.50 and o - l < 0.20
               else "事前知識か製品名入りの検索から" if o <= 0.35 and l <= 0.35 else "保留")
    out["reading"] = reading
    json.dump(out, open(os.path.join(H, "results", "stage_aw", "aw_google.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for k in av.at.Q:
        print(f"{k}: O {len(out['O']['runs'][k]['found'])}/{out['O']['runs'][k]['items']} (pool {out['O']['runs'][k]['pool']}) {out['O']['runs'][k]['found']} | L {len(out['L']['runs'][k]['found'])} (pool {out['L']['runs'][k]['pool']}) {out['L']['runs'][k]['found']}")
    print(json.dumps({"O": o, "L": l, "O_in": out["O"]["in_pool"], "L_in": out["L"]["in_pool"], "items": out["O"]["items"], "reading": reading}, ensure_ascii=False))

if __name__ == "__main__": main()
