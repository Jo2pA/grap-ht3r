#!/usr/bin/env python3
# Stage AU-O (PLAN.md): the same re-ranking judged by Opus subagents, compared with Jev and d1.
# Inputs: results/stage_au/opus/input_<run>.json (shuffled ids, no d1/Jev values), map_<run>.json (x-id -> r-id),
#         output_<run>.json written by the Opus subagents ({"x1": {"out": p, "specific": p}, ...}).
#   python3 -I stage_au_opus.py    -> results/stage_au/opus/compare.json and a table
import json, os, sys
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import stage_at as at
AU = os.path.join(H, "results", "stage_au"); OP = os.path.join(AU, "opus")

def main():
    rows, tot = {}, {k: 0 for k in ("d1_top3", "jev_top3", "opus_top3", "d1_top8", "jev_top8", "opus_top8", "ov_jev", "ov_d1", "ov_jev_d1")}
    for f in sorted(os.listdir(OP)):
        if not f.startswith("output_"): continue
        run = f[7:-5]; k = run[0]
        au = json.load(open(os.path.join(AU, run + ".json"), encoding="utf-8"))
        res, ans = au["payload"]["state"]["results"], au["response"]["answers"]
        op = json.load(open(os.path.join(OP, f), encoding="utf-8")); mp = json.load(open(os.path.join(OP, f"map_{run}.json")))
        opus = {mp[x]: v["out"] * v["specific"] for x, v in op.items()}
        missing = set(res) - set(opus)
        if missing: raise SystemExit(f"{run}: Opus left out {sorted(missing)}")
        rank_p = {}
        for line in open(os.path.join(at.OUT, k, f"B2-r{run[-1]}", "search_expand.jsonl"), encoding="utf-8"):
            r = json.loads(line)
            if r.get("step") == "rank": rank_p = {x["url"]: x["p"] for x in r["ranked"]}; break
        val = {"d1": {r: rank_p[res[r]["url"]] for r in res}, "jev": {r: ans[f"out_{r}"]["noul"] * ans[f"specific_{r}"]["noul"] for r in res}, "opus": opus}
        top = {m: sorted(res, key=lambda r: -v[r]) for m, v in val.items()}
        named = lambda r: bool(at.hits(k, " ".join([res[r]["title"], res[r]["url"], res[r]["snippet"]])))
        row = {}
        for m in val:
            row[m + "_top3"] = sum(map(named, top[m][:3])); row[m + "_top8"] = sum(map(named, top[m][:8]))
            tot[m + "_top3"] += row[m + "_top3"]; tot[m + "_top8"] += row[m + "_top8"]
        row["ov_jev"] = len(set(top["opus"][:8]) & set(top["jev"][:8])); row["ov_d1"] = len(set(top["opus"][:8]) & set(top["d1"][:8]))
        row["ov_jev_d1"] = len(set(top["jev"][:8]) & set(top["d1"][:8]))
        for x in ("ov_jev", "ov_d1", "ov_jev_d1"): tot[x] += row[x]
        row["opus_first5"] = [(round(opus[r], 2), res[r]["title"][:50]) for r in top["opus"][:5]]
        rows[run] = row
    n = len(rows)
    mean = {x: round(tot[x] / n, 2) for x in ("ov_jev", "ov_d1", "ov_jev_d1")} if n else {}
    d3 = abs(tot["opus_top3"] - tot["jev_top3"])
    reading = "ほぼ同じ" if mean.get("ov_jev", 0) >= 6 and d3 <= 2 else "違う" if mean.get("ov_jev", 0) <= 4 else "一部違う"
    out = {"runs": rows, "total": tot, "mean_overlap_of_8": mean, "top3_diff_opus_jev": d3, "reading": reading, "n_runs": n}
    json.dump(out, open(os.path.join(OP, "compare.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for run, r in rows.items():
        print(f"{run}: top3 d1 {r['d1_top3']} jev {r['jev_top3']} opus {r['opus_top3']} | top8 d1 {r['d1_top8']} jev {r['jev_top8']} opus {r['opus_top8']} | overlap8 opus-jev {r['ov_jev']} opus-d1 {r['ov_d1']} jev-d1 {r['ov_jev_d1']}")
        print("   opus top5:", "; ".join(f"{p} {t}" for p, t in r["opus_first5"]))
    print(json.dumps({k: out[k] for k in ("total", "mean_overlap_of_8", "top3_diff_opus_jev", "reading", "n_runs")}, ensure_ascii=False))

if __name__ == "__main__": main()
