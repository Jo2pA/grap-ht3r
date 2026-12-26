#!/usr/bin/env python3
# Stage AS (PLAN.md): search widening by code (search/pi/search_expand.js, SEARCH_EXPAND=1) vs. without.
# Same setup as stage AQ (stage_aq.one: guard_d1stop with handoff, d1 judges page text, answer_writer). Criteria fixed before running.
#   python3 -I stage_as.py run      I/V/F x A/B x 2, then M x B x 4 (M's A = results/ask/motion-20261117-r3, -r4)
#   python3 -I stage_as.py score    hits by the fixed name lists -> results/stage_as/as.json
import json, os, re, sys, time
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import stage_aq as aq, stage_al as al
OUT = os.path.join(H, "results", "stage_as")
SUFFIX = " Web で調べて、日本語で、出典を付けて答えて。"
Q = {"M": "今時点で、動画ではなくblender modelの動きを生成するモデルはあるの？",
     "I": "写真1枚から、ぐるっと回して見られる立体のデータを作るAIはある？",
     "V": "曲の音声ファイルから、歌声だけを取り出せるソフトはある？",
     "F": "手書きの数式を撮った写真を、そのまま論文の数式の書き方に変換できるソフトはある？"}
NAMES = {"M": ["HY-Motion", "MotionGPT", "MDM", "Motion Diffusion Model", "T2M-GPT", "MoMask", "MotionLCM", "Uthana", "PINOC", "Cinevva"],
         "I": ["TRELLIS", "Hunyuan3D", "TripoSR", "Tripo", "Meshy", "Zero123", "InstantMesh", "Stable Fast 3D", "SF3D", "Rodin", "LGM", "CRM"],
         "V": ["Demucs", "Spleeter", "Ultimate Vocal Remover", "UVR", "MDX", "RoFormer", "Moises", "LALAL.AI", "iZotope RX", "Stem Splitter", "AudioShake"],
         "F": ["Mathpix", "pix2tex", "LaTeX-OCR", "SimpleTex", "Texify", "Nougat", "UniMERNet", "img2latex"]}

def run_dir(k, arm, rep): return os.path.join(OUT, k, f"{arm}-r{rep}")

def one(k, arm, rep):
    d = run_dir(k, arm, rep); os.makedirs(d, exist_ok=True)
    if arm == "B": os.environ["SEARCH_EXPAND"] = "1"; os.environ["SEARCH_EXPAND_LOG"] = os.path.join(d, "search_expand.jsonl")
    else: os.environ.pop("SEARCH_EXPAND", None); os.environ.pop("SEARCH_EXPAND_LOG", None)
    r, w = aq.one(Q[k] + SUFFIX, d)
    print(k, arm, rep, f"{r['seconds']}s", len(r["tools"]), "tools", "writer" if w and not r["answer"].strip() else "lfm", "|", aq.final(r, w)[:90].replace("\n", " "), flush=True)

def run_all():
    if not (al.alive(8082) and al.alive(8084) and al.alive(8321)): raise SystemExit("LFM3 8082, d1 8084 and the search gateway 8321 must be running")
    for rep in (1, 2):
        for k in ("I", "V", "F"):
            for arm in ("A", "B"): one(k, arm, rep)
    for rep in (1, 2, 3, 4): one("M", "B", rep)

def hits(k, ans):
    return [n for n in NAMES[k] if re.search(r"(?<![A-Za-z])" + re.escape(n) + r"(?![A-Za-z])", ans, re.I)]

def load(d):
    p = os.path.join(d, "done.json")
    if not os.path.exists(p): return None
    r = json.load(open(p)); wp = os.path.join(d, "writer.json"); w = json.load(open(wp)) if os.path.exists(wp) else None
    return r, w

def score():
    rows = []
    for k in Q:
        dirs = [("A", i, run_dir(k, "A", i)) for i in (1, 2)] + [("B", i, run_dir(k, "B", i)) for i in (1, 2, 3, 4)]
        if k == "M": dirs = [("A", 3, os.path.join(H, "results", "ask", "motion-20261117-r3")), ("A", 4, os.path.join(H, "results", "ask", "motion-20261117-r4"))] + dirs[2:]
        for arm, rep, d in dirs:
            x = load(d)
            if not x: continue
            r, w = x; ans = aq.final(r, w); se = os.path.join(d, "search_expand.jsonl")
            steps = [json.loads(l) for l in open(se)] if os.path.exists(se) else []
            rows.append({"q": k, "arm": arm, "rep": rep, "hits": hits(k, ans), "seconds": r["seconds"], "n_tools": len(r["tools"]),
                         "by": "writer" if w and not r["answer"].strip() else "lfm",
                         "terms": next((s["terms"] for s in steps if s.get("step") == "terms"), None),
                         "expand_error": next((s["error"] for s in steps if s.get("step") == "error"), None), "dir": os.path.relpath(d, H), "answer": ans})
    summ = {f"{k}{arm}": {"n": len(rs), "hit": sum(bool(x["hits"]) for x in rs), "seconds_mean": round(sum(x["seconds"] for x in rs) / max(1, len(rs)), 1)}
            for k in Q for arm in ("A", "B") for rs in [[x for x in rows if x["q"] == k and x["arm"] == arm]]}
    json.dump({"rows": rows, "summary": summ, "time": time.strftime("%Y-%m-%d %H:%M %Z")}, open(os.path.join(OUT, "as.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(summ, ensure_ascii=False))
    for x in rows: print(x["q"], x["arm"], x["rep"], x["hits"], x["terms"] and [t["term"] for t in x["terms"]], x["expand_error"])

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    if what == "run": run_all(); score()
    elif what == "score": score()
    else: print("Use: stage_as.py run|score"); sys.exit(2)
