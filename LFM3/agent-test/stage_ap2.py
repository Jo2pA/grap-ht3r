#!/usr/bin/env python3
# Stage AP part 2 (PLAN.md): refine the gate rules on new requests written and labelled by Opus.
#   python3 -I stage_ap2.py split           results/stage_ap/new_requests.json + new_labels.json -> dev.json / holdout_ids.json (seed 20261117)
#   python3 -I stage_ap2.py d1 dev          d1's main answers for the dev split (no Jev), for making rules
#   python3 -I stage_ap2.py devreport       where d1 disagrees with the Opus labels on dev, with v1 hits
#   python3 -I stage_ap2.py run holdout     d1 + follow-ups for v1 and v2 hits + Jev for hits/band on holdout
#   python3 -I stage_ap2.py score           holdout table with the user-checked labels (results/stage_ap/holdout_user.json)
import json, os, random, sys, time
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import hybrid_router as hr, gate_rules_v1 as g1
OUT = os.path.join(H, "results", "stage_ap")
P = lambda n: os.path.join(OUT, n)
def load(n, default=None): return json.load(open(P(n), encoding="utf-8")) if os.path.exists(P(n)) else default
def save(n, x): json.dump(x, open(P(n), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

def split():
    reqs = load("new_requests.json"); labels = {x["id"]: x for x in load("new_labels.json")}
    items = [{"id": i + 1, "request": r, "opus": labels[i + 1]["label"], "opus_ambiguous": labels[i + 1]["ambiguous"]} for i, r in enumerate(reqs)]
    ids = [x["id"] for x in items]; random.Random(20261117).shuffle(ids)
    hold = sorted(ids[:30]); save("holdout_ids.json", hold)
    save("items.json", items); save("dev.json", [x for x in items if x["id"] not in hold])
    print(len(items), "items;", len(items) - 30, "dev;", 30, "holdout")

def d1_main(request, q):
    return hr.summarize(hr._post(hr.D1_URL, {"state": "Request:\n" + request, "questions": q}, {})[0]["answers"])

def d1_follow(request, rules_mod, hits):
    if not hits: return {}
    fq = {f"f_{h}": rules_mod.FOLLOW[h] for h in hits}
    ans = hr._post(hr.D1_URL, {"state": {"request": request}, "questions": fq}, {})[0]["answers"]
    return {n[2:]: a["noul"] for n, a in ans.items()}

def d1_dev():
    q, _ = hr.load_questions(); raw = load("dev_raw.json", {})
    for x in load("dev.json"):
        k = str(x["id"])
        if k not in raw: raw[k] = {"d1": d1_main(x["request"], q)}; save("dev_raw.json", raw)
    print(len(raw), "dev requests asked")

def devreport():
    raw = load("dev_raw.json")
    rows = []
    for x in load("dev.json"):
        d = raw[str(x["id"])]["d1"]; dec = hr.table(d["p_change"], d["p_count"])
        rows.append({**x, "d1": dec, "band": hr.in_band(d["p_change"]), "p_change": round(d["p_change"], 2), "p_count": round(d["p_count"], 2), "v1": g1.hits(x["request"])})
    wrong = [r for r in rows if r["d1"] != r["opus"]]
    print(f"dev {len(rows)}: d1 disagrees with Opus on {len(wrong)} (in band {sum(r['band'] for r in wrong)}); v1 hits {sum(bool(r['v1']) for r in rows)}")
    for r in wrong: print(r["id"], "opus", r["opus"], "d1", r["d1"], r["p_change"], r["p_count"], "band" if r["band"] else "", r["v1"], r["request"])
    save("devreport.json", rows)

def run_holdout():
    import gate_rules as g2
    q, _ = hr.load_questions(); raw = load("holdout_raw.json", {}); key = None
    items = {x["id"]: x for x in load("items.json")}
    for i in load("holdout_ids.json"):
        x = items[i]; k = str(i); rec = raw.get(k, {})
        if "d1" not in rec: rec["d1"] = d1_main(x["request"], q)
        rec["v1"] = g1.hits(x["request"]); rec["v2"] = g2.hits(x["request"])
        if "f1" not in rec: rec["f1"] = d1_follow(x["request"], g1, rec["v1"])
        if "f2" not in rec: rec["f2"] = d1_follow(x["request"], g2, rec["v2"])
        if (rec["v1"] or rec["v2"] or hr.in_band(rec["d1"]["p_change"])) and "jev" not in rec:
            key = key or __import__("typesafe_key").load_key()
            rec["jev"] = hr.summarize(hr._post(hr.JEV_URL, {"model": "jev-latest", "state": "Request:\n" + x["request"], "questions": q}, {"Authorization": "Bearer " + key})[0]["answers"])
        raw[k] = rec; save("holdout_raw.json", raw)
    key = None; print(len(raw), "holdout requests done")

def score():
    import gate_rules as g2
    raw = load("holdout_raw.json"); user = load("holdout_user.json"); items = {x["id"]: x for x in load("items.json")}
    rows = []
    for i in load("holdout_ids.json"):
        x = raw[str(i)]; lab = user[str(i)]
        d1 = hr.table(x["d1"]["p_change"], x["d1"]["p_count"]); jev = hr.table(x["jev"]["p_change"], x["jev"]["p_count"]) if x.get("jev") else None
        t3 = jev if hr.in_band(x["d1"]["p_change"]) and jev else d1
        def gs(mod, hits, f):
            out = t3
            for h in hits: out = mod.decide(h, f[h], out)
            return out
        rows.append({"id": i, "request": items[i]["request"], "label": lab, "opus": items[i]["opus"], "d1": d1, "jev": jev, "T3": t3,
                     "GJ1": jev if x["v1"] and jev else t3, "GS1": gs(g1, x["v1"], x["f1"]),
                     "GJ2": jev if x["v2"] and jev else t3, "GS2": gs(g2, x["v2"], x["f2"]), "v1": x["v1"], "v2": x["v2"]})
    arms = ("T3", "GJ1", "GS1", "GJ2", "GS2")
    summ = {a: {"errors": sum(r[a] != r["label"] for r in rows), "fixed": sum(r["T3"] != r["label"] and r[a] == r["label"] for r in rows),
                "broken": sum(r["T3"] == r["label"] and r[a] != r["label"] for r in rows)} for a in arms}
    summ["opus_vs_user_disagree"] = sum(r["opus"] != r["label"] for r in rows)
    summ["v1_hits"] = sum(bool(r["v1"]) for r in rows); summ["v2_hits"] = sum(bool(r["v2"]) for r in rows)
    save("ap2.json", {"rows": rows, "summary": summ, "time": time.strftime("%Y-%m-%d %H:%M %Z")})
    for r in rows: print(r["id"], r["label"], *(f"{a}:{r[a]}" for a in ("d1",) + arms), r["v1"], r["v2"], r["request"])
    print(json.dumps(summ, ensure_ascii=False, indent=1))

if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["split"]: split()
    elif a == ["d1", "dev"]: d1_dev()
    elif a == ["devreport"]: devreport()
    elif a == ["run", "holdout"]: run_holdout()
    elif a == ["score"]: score()
    else: print(__doc__ or "see header"); sys.exit(2)
