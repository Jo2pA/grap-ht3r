#!/usr/bin/env python3
# Stage AT (PLAN.md): search widening v2 (search_expand.js widen2, SEARCH_EXPAND=2) vs. without. Criteria fixed before running.
# A runs are reused: M = results/ask/motion-20261117-r3,-r4; I/V/F = stage AS's A. New here: C/P x A x 2, and B2 for all.
#   python3 -I stage_at.py run      C/P x A/B2 x 2, I/V/F x B2 x 2, M x B2 x 4 (18 runs; finished runs are skipped)
#   python3 -I stage_at.py score    -> results/stage_at/at.json
import json, os, re, sys, time
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import stage_aq as aq, stage_al as al, stage_as as s1
OUT = os.path.join(H, "results", "stage_at")
Q = dict(s1.Q, C="人の声を別の人の声に変えられるAIはある？歌にも使えるもの", P="動画に映っている人の動きを、3Dキャラクターの骨の動きとして取り出せるAIはある？")
NAMES = dict(s1.NAMES,
    C=["RVC", "Retrieval-based Voice Conversion", "so-vits-svc", "Seed-VC", "DDSP-SVC", "OpenVoice", "kNN-VC", "Kits.ai", "Voicemod", "w-okada", "Applio"],
    P=["Move.ai", "DeepMotion", "Rokoko", "Plask", "WHAM", "GVHMR", "4D-Humans", "MediaPipe", "OpenPose", "QuickMagic", "Wonder Studio", "Flow Studio", "RADiCAL", "Animate 3D"])
FIELD = {"M": r"text[- ]to[- ]motion|text2motion|motion generation|motion synthesis"}   # looked at, not part of the verdict

def run_dir(k, arm, rep): return os.path.join(OUT, k, f"{arm}-r{rep}")

def one(k, arm, rep):
    d = run_dir(k, arm, rep); os.makedirs(d, exist_ok=True)
    if arm == "B2": os.environ["SEARCH_EXPAND"] = "2"; os.environ["SEARCH_EXPAND_LOG"] = os.path.join(d, "search_expand.jsonl")
    else: os.environ.pop("SEARCH_EXPAND", None); os.environ.pop("SEARCH_EXPAND_LOG", None)
    if not os.path.exists(os.path.join(d, "done.json")):
        ok, why = search_ok()
        if not ok: raise SystemExit(f"search returns nothing before {k} {arm} {rep} ({why}); stopped")
    r, w = aq.one(Q[k] + s1.SUFFIX, d)
    print(k, arm, rep, f"{r['seconds']}s", len(r["tools"]), "tools", "writer" if w and not r["answer"].strip() else "lfm", "|", aq.final(r, w)[:90].replace("\n", " "), flush=True)

def search_ok(query="open source speech recognition model"):
    """One real search straight to SearXNG (not the gateway, whose 30-day cache would answer, 2026-11-18): True only if it returns results."""
    import urllib.request, urllib.parse
    try:
        d = json.load(urllib.request.urlopen("http://127.0.0.1:8888/search?" + urllib.parse.urlencode({"q": query, "format": "json"}), timeout=30))
        n = len(d.get("results") or [])
        return n > 0, f"{n} results, unresponsive {d.get('unresponsive_engines')}"
    except Exception as e: return False, str(e)[:120]

def run_all():
    if not (al.alive(8082) and al.alive(8084) and al.alive(8321)): raise SystemExit("LFM3 8082, d1 8084 and the search gateway 8321 must be running")
    ok, why = search_ok()
    if not ok: raise SystemExit(f"search returns nothing ({why}); not running")
    for rep in (1, 2):
        for k in ("C", "P"):
            for arm in ("A", "B2"): one(k, arm, rep)
        for k in ("I", "V", "F"): one(k, "B2", rep)
    for rep in (1, 2, 3, 4): one("M", "B2", rep)

def hits(k, text): return [n for n in NAMES[k] if re.search(r"(?<![A-Za-z])" + re.escape(n) + r"(?![A-Za-z])", text, re.I)]

def a_dirs(k):
    if k == "M": return [(3, os.path.join(H, "results", "ask", "motion-20261117-r3")), (4, os.path.join(H, "results", "ask", "motion-20261117-r4"))]
    if k in ("I", "V", "F"): return [(i, s1.run_dir(k, "A", i)) for i in (1, 2)]
    return [(i, run_dir(k, "A", i)) for i in (1, 2)]

def score():
    rows = []
    for k in Q:
        for arm, rep, d in [("A", i, d) for i, d in a_dirs(k)] + [("B2", i, run_dir(k, "B2", i)) for i in (1, 2, 3, 4)]:
            x = s1.load(d)
            if not x: continue
            r, w = x; ans = aq.final(r, w); se = os.path.join(d, "search_expand.jsonl")
            steps = [json.loads(l) for l in open(se)] if os.path.exists(se) else []
            terms = next((s["terms"] for s in steps if s.get("step") == "terms"), None)
            used = [s["q"] for s in steps if s.get("step") == "search"][4:]
            rank = next((s["ranked"] for s in steps if s.get("step") == "rank"), [])
            top8 = " ".join(f"{x.get('title', '')} {x['url']}" for x in rank[:8])
            rows.append({"q": k, "arm": arm, "rep": rep, "hits": hits(k, ans), "seconds": r["seconds"], "n_tools": len(r["tools"]),
                         "by": "writer" if w and not r["answer"].strip() else "lfm", "english": next(({"english": s.get("english"), "kind": s.get("kind")} for s in steps if s.get("step") == "english"), None),
                         "term_searches": used, "field_term": bool(k in FIELD and re.search(FIELD[k], " ".join(used), re.I)) if steps else None,
                         "top8_hits": hits(k, top8) if steps else None, "terms_kept": terms,
                         "expand_error": next((s["error"] for s in steps if s.get("step") == "error"), None), "dir": os.path.relpath(d, H), "answer": ans})
    summ = {f"{k}{arm}": {"n": len(rs), "hit": sum(bool(x["hits"]) for x in rs), "seconds_mean": round(sum(x["seconds"] for x in rs) / max(1, len(rs)), 1)}
            for k in Q for arm in ("A", "B2") for rs in [[x for x in rows if x["q"] == k and x["arm"] == arm]]}
    json.dump({"rows": rows, "summary": summ, "time": time.strftime("%Y-%m-%d %H:%M %Z")}, open(os.path.join(OUT, "at.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(summ, ensure_ascii=False))
    for x in rows: print(x["q"], x["arm"], x["rep"], "hits", x["hits"], "| term searches", x["term_searches"], "| top8", x["top8_hits"], "| err", x["expand_error"])

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    if what == "run": run_all(); score()
    elif what == "score": score()
    else: print("Use: stage_at.py run|score"); sys.exit(2)
