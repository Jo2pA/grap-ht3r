#!/usr/bin/env python3
# Stage AV (PLAN.md): unrestricted Opus research on stage AT's 6 questions, compared with the name lists and with the
# candidates stage AT's B2 search collected (rank step, both runs).
# Inputs: results/stage_av/<k>/answer.md and items.json ([{"name", "url", "kind"}]) written by Opus subagents.
#   python3 -I stage_av.py    -> results/stage_av/av.json and a table
import json, os, re, sys
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import stage_at as at
OUT = os.path.join(H, "results", "stage_av")

def host(u): return re.sub(r"^https?://(www\.)?", "", u or "").split("/")[0].lower()

def pool(k):
    """All B2 candidates for question k: hosts and a lower-cased text blob (title + url) per candidate."""
    cands = []
    for rep in (1, 2):
        p = os.path.join(at.OUT, k, f"B2-r{rep}", "search_expand.jsonl")
        if not os.path.exists(p): continue
        for line in open(p, encoding="utf-8"):
            r = json.loads(line)
            if r.get("step") == "rank": cands += r["ranked"]
    return cands

SHARED = {"github.com", "huggingface.co", "arxiv.org", "note.com", "qiita.com", "zenn.dev", "medium.com", "youtube.com",
          "reddit.com", "sourceforge.net", "pypi.org", "x.com", "twitter.com", "apps.apple.com", "play.google.com"}
def site(u):
    """Host, or host + first two path parts for hosts many projects share (github.com/owner/repo). Fixed 2026-11-18 before reporting."""
    h = host(u)
    if h not in SHARED: return h
    parts = [x for x in re.sub(r"^https?://[^/]+", "", u or "").lower().split("/") if x][:2]
    return h + "/" + "/".join(parts)

def in_pool(item, cands):
    h = site(item.get("url")); n = item["name"].lower()
    for c in cands:
        if h and h == site(c["url"]): return "host"
    for c in cands:
        if re.search(r"(?<![a-z0-9])" + re.escape(n) + r"(?![a-z0-9])", (c.get("title", "") + " " + c["url"]).lower()): return "name"
    return ""

def main():
    rows, tot_items, tot_in = {}, 0, 0
    for k in at.Q:
        d = os.path.join(OUT, k)
        if not os.path.exists(os.path.join(d, "items.json")): continue
        items = json.load(open(os.path.join(d, "items.json"), encoding="utf-8")); ans = open(os.path.join(d, "answer.md"), encoding="utf-8").read()
        cands = pool(k); marks = [in_pool(it, cands) for it in items]
        rows[k] = {"hits": at.hits(k, ans), "items": len(items), "in_pool": sum(1 for m in marks if m), "pool_size": len(cands),
                   "first5": [(it["name"], it.get("kind"), m or "-") for it, m in zip(items[:5], marks[:5])],
                   "not_in_pool": [it["name"] for it, m in zip(items, marks) if not m]}
        tot_items += len(items); tot_in += rows[k]["in_pool"]
    share = round(tot_in / tot_items, 2) if tot_items else None
    out = {"runs": rows, "items": tot_items, "in_pool": tot_in, "share_in_pool": share,
           "reading": None if share is None else ("候補から選ぶ・答えに書く側" if share >= 0.5 else "検索で集める側にもある")}
    json.dump(out, open(os.path.join(OUT, "av.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for k, r in rows.items():
        print(f"== {k}: list names in answer {len(r['hits'])} {r['hits']} | items {r['items']}, in B2 pool {r['in_pool']} (pool {r['pool_size']})")
        print("   first5:", "; ".join(f"{n} [{kd}] {m}" for n, kd, m in r["first5"]))
        print("   not in pool:", ", ".join(r["not_in_pool"]))
    print(json.dumps({x: out[x] for x in ("items", "in_pool", "share_in_pool", "reading")}, ensure_ascii=False))

if __name__ == "__main__": main()
