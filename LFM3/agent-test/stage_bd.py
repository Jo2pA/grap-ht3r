#!/usr/bin/env python3
# Stage BD (PLAN.md): narrow the 2022 LLM Wiki tags by text attached to each tag (its source notes and related wiki pages),
# char-bigram BM25, top 40; then d1 (8084) judges only those 40. Reads the wiki and the vault; writes nothing there.
#   python3 -I stage_bd.py    -> results/stage_bd/bd.json, d1_calls.jsonl
import json, math, os, re, sys, time
from collections import Counter
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import stage_at as at, stage_bb as bb, stage_bc as bc
OUT = os.path.join(H, "results", "stage_bd")
VAULT = os.path.expanduser("~/Documents/wiki"); WIKI = os.path.join(VAULT, "LLM Wiki", "wiki"); TAGDIR = os.path.join(WIKI, "tags")
TOPN, BODY, K1, B = 40, 4000, 1.2, 0.75

def grams(s):
    s = re.sub(r"[^0-9a-z぀-ヿ一-鿿]", "", s.lower()); return [s[i:i + 2] for i in range(len(s) - 1)]

def read(p, n=None):
    try: t = open(p, encoding="utf-8", errors="replace").read()
    except OSError: return None
    return t[:n] if n else t

PAGES = {}
for d, _, fs in os.walk(WIKI):
    for f in fs:
        if f.endswith(".md"): PAGES.setdefault(f[:-3], os.path.join(d, f))

def tag_docs():
    stats = {"notes": 0, "notes_missing": 0, "pages": 0, "pages_missing": 0}; docs = {}
    for t in bc.TAGS:
        page = read(os.path.join(TAGDIR, f"tag-{t}.md")) or ""
        rel = re.search(r"## Related Wiki(.*?)(## |\Z)", page, re.S); src = re.search(r"## Source Notes(.*)", page, re.S)
        links = re.findall(r"\[\[([^\]|#]+)", rel.group(1) if rel else ""); notes = re.findall(r"`([^`]+\.md)`", src.group(1) if src else "")
        titles, bodies = [t], []
        for n in notes:
            titles.append(os.path.basename(n)[:-3]); b = read(os.path.join(VAULT, n), BODY)
            stats["notes"] += 1; stats["notes_missing"] += b is None; bodies.append(b or "")
        for l in links:
            titles.append(l); p = PAGES.get(l.strip()); b = read(p, BODY) if p else None
            stats["pages"] += 1; stats["pages_missing"] += b is None; bodies.append(b or "")
        docs[t] = {"N1": " ".join(titles), "N2": " ".join(titles + bodies)}
    return docs, stats

def bm25(texts, query):
    toks = {k: Counter(grams(v)) for k, v in texts.items()}; N = len(toks)
    avg = sum(sum(c.values()) for c in toks.values()) / N; df = Counter(g for c in toks.values() for g in c)
    q = set(grams(query)); out = {}
    for k, c in toks.items():
        L = sum(c.values()); s = 0.0
        for g in q:
            f = c.get(g, 0)
            if f: s += math.log(1 + (N - df[g] + 0.5) / (df[g] + 0.5)) * f * (K1 + 1) / (f + K1 * (1 - B + B * L / avg))
        out[k] = s
    return sorted(texts, key=lambda k: -out[k])[:TOPN]

def main():
    os.makedirs(OUT, exist_ok=True); t0 = time.monotonic(); docs, stats = tag_docs(); build_s = round(time.monotonic() - t0, 1)
    print("index", stats, f"{build_s} s", flush=True)
    log = open(os.path.join(OUT, "d1_calls.jsonl"), "a", encoding="utf-8"); res = {}
    for k in at.Q:
        res[k] = {}
        for m in ("N1", "N2"):
            t1 = time.monotonic(); top = bm25({t: d[m] for t, d in docs.items()}, at.Q[k]); nar_ms = int((time.monotonic() - t1) * 1000)
            ps, d1_ms = [], 0
            for s in range(0, len(top), bb.CHUNK):
                p, ms, err = bb.ask(at.Q[k], top[s:s + bb.CHUNK], log); ps += p; d1_ms += ms
            ranked = sorted(zip(top, ps), key=lambda x: -(x[1] if x[1] is not None else -1))
            keep = [t for t in bc.STRICT[k] if t in top]
            r = {"kept": keep, "kept_rank_in_40": {t: top.index(t) + 1 for t in keep}, "d1_top5": [(t, round(p, 3)) for t, p in ranked[:5]],
                 "top1_right": bool(bc.STRICT[k]) and ranked[0][0] in bc.STRICT[k], "narrow_ms": nar_ms, "d1_ms": d1_ms, "bm25_top10": top[:10]}
            res[k][m] = r
            print(f"{k} {m}: kept {r['kept_rank_in_40']} | d1 top5 {r['d1_top5']} | narrow {nar_ms} ms d1 {d1_ms} ms", flush=True)
            print(f"   bm25 top10 {top[:10]}", flush=True)
    has = [k for k in bc.STRICT if bc.STRICT[k]]; summ = {}
    for m in ("N1", "N2"):
        keep = sum(1 for k in has if res[k][m]["kept"]); top1 = sum(1 for k in has if res[k][m]["top1_right"])
        sec = round(sum(res[k][m]["narrow_ms"] + res[k][m]["d1_ms"] for k in at.Q) / len(at.Q) / 1000, 1)
        summ[m] = {"kept": keep, "top1": top1, "sec_per_q": sec, "reading_narrow": "使える" if keep >= 3 else "使えない" if keep <= 1 else "保留",
                   "reading_combined": "絞り込み＋d1 成立" if top1 >= 3 else "不成立"}
    out = {"time": bb.now(), "index": stats, "index_build_s": build_s, "runs": res, "summary": summ}
    json.dump(out, open(os.path.join(OUT, "bd.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(summ, ensure_ascii=False))

if __name__ == "__main__": main()
