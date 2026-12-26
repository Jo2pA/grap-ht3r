#!/usr/bin/env python3
# Stage AW (PLAN.md): Opus's name-free search queries (from stage AV's subagent logs) sent through our SearXNG gateway,
# scored with stage_av.in_pool against stage AV's Opus items. Separates "query wording" from "engine / prior knowledge".
#   AW_GAP=200 python3 -I stage_aw.py    -> results/stage_aw/aw.json (8 searches, n=10; cached by the gateway afterwards;
#   AW_GAP waits that many seconds after each search that went out)
import json, os, sys, time, urllib.request
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import stage_av as av
OUT = os.path.join(H, "results", "stage_aw"); GW = "http://127.0.0.1:8321/search"
QUERIES = {  # Opus's queries without product names, copied verbatim from the stage AV subagent transcripts
    "M": ["text to 3D motion generation model Blender animation 2026"],
    "I": ["single image to 3D model AI open source 2026", "画像1枚から3Dモデル生成 AI サービス"],
    "V": ["ボーカル抽出 ソフト 曲 歌声だけ 取り出す おすすめ"],
    "F": ["handwritten math photo to LaTeX converter", "手書き 数式 写真 LaTeX 変換 アプリ"],
    "C": ["AI 声変換 歌声 サービス 2026"],
    "P": ["AI video to 3D animation motion capture FBX skeleton markerless 2026"],
}
B2_SHARE = 14 / 49
GAP = int(os.environ.get("AW_GAP", 0))

def search(q):
    req = urllib.request.Request(GW, json.dumps({"query": q, "n": 10}).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r: return json.load(r)

def main():
    os.makedirs(OUT, exist_ok=True); rows, tot_i, tot_in, bad = {}, 0, 0, 0
    for k, qs in QUERIES.items():
        cands, info = [], []
        for q in qs:
            r = search(q); bad += r.get("outcome") != "ok"
            if not r.get("cached"): time.sleep(GAP)  # Brave is suspended 180 s after a burst (SearXNG log 2026-11-18 12:55)
            cands += r.get("results", [])
            info.append({"q": q, "outcome": r.get("outcome"), "n": len(r.get("results", [])), "cached": r.get("cached"),
                         "engines": sorted({x.get("source", "") for x in r.get("results", [])})})
        items = json.load(open(os.path.join(av.OUT, k, "items.json"), encoding="utf-8"))
        marks = [av.in_pool(it, cands) for it in items]
        rows[k] = {"searches": info, "pool_size": len(cands), "items": len(items), "in_pool": sum(map(bool, marks)),
                   "b2_pool_size": len(av.pool(k)), "b2_in_pool": sum(bool(av.in_pool(it, av.pool(k))) for it in items),
                   "found": [it["name"] for it, m in zip(items, marks) if m], "missing": [it["name"] for it, m in zip(items, marks) if not m]}
        tot_i += len(items); tot_in += rows[k]["in_pool"]
    share = round(tot_in / tot_i, 2); m_hit = any(any(n in x for n in ("HY-Motion", "Kimodo", "MoMask")) for x in rows["M"]["found"])
    reading = ("判定しない（検索失敗が多い）" if bad >= 3 else "検索語の側" if share >= 0.50 and m_hit
               else "エンジンの側か事前知識" if share <= 0.35 else "保留")
    out = {"runs": rows, "items": tot_i, "in_pool": tot_in, "share": share, "b2_share": round(B2_SHARE, 2), "M_research_hit": m_hit, "bad_searches": bad, "reading": reading}
    json.dump(out, open(os.path.join(OUT, "aw.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for k, r in rows.items():
        print(f"== {k}: {r['in_pool']}/{r['items']} (pool {r['pool_size']}) | B2 {r['b2_in_pool']}/{r['items']} (pool {r['b2_pool_size']})")
        for s in r["searches"]: print(f"   {s['outcome']} n={s['n']} cached={s['cached']} {s['engines']} {s['q']}")
        print("   found:", ", ".join(r["found"])); print("   missing:", ", ".join(r["missing"]))
    print(json.dumps({x: out[x] for x in ("items", "in_pool", "share", "b2_share", "M_research_hit", "bad_searches", "reading")}, ensure_ascii=False))

if __name__ == "__main__": main()
