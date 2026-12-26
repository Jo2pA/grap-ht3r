#!/usr/bin/env python3
# Stage AO (PLAN.md): code rules (gate_rules.py) that catch requests where d1 tends to be confidently wrong.
# T3 = today's router (d1; Jev only when 0.1 < P(change) < 0.9). GJ = T3 + Jev whenever a rule hits.
# GS = T3, then for a hit, one follow-up question per rule to d1, read by code. 30 new requests, labels written before running.
#   python3 -I stage_ao.py run     (d1 on 8084; sends at most 30 short invented requests to Jev)   python3 -I stage_ao.py score
# Jev answers are for comparison only, never training labels. Raw answers: results/stage_ao/raw.json.
import json, os, sys, time
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import hybrid_router as hr, gate_rules as g
OUT = os.path.join(H, "results", "stage_ao"); RAW = os.path.join(OUT, "raw.json")

def run():
    reqs = json.load(open(os.path.join(OUT, "requests.json"), encoding="utf-8"))
    raw = json.load(open(RAW)) if os.path.exists(RAW) else {}
    q, sha = hr.load_questions(); key = None
    for r in reqs:
        k = str(r["id"]); rec = raw.get(k, {"request": r["request"]})
        state = "Request:\n" + r["request"]
        if "d1" not in rec: rec["d1"] = hr.summarize(hr._post(hr.D1_URL, {"state": state, "questions": q}, {})[0]["answers"])
        rec["hits"] = g.hits(r["request"])
        if rec["hits"] and "follow" not in rec:
            fq = {f"f_{h}": g.FOLLOW[h] for h in rec["hits"]}
            rec["follow"] = {h: a["noul"] for h, a in ((n[2:], a) for n, a in hr._post(hr.D1_URL, {"state": {"request": r["request"]}, "questions": fq}, {})[0]["answers"].items())}
        if (rec["hits"] or hr.in_band(rec["d1"]["p_change"])) and "jev" not in rec:
            key = key or __import__("typesafe_key").load_key()
            rec["jev"] = hr.summarize(hr._post(hr.JEV_URL, {"model": "jev-latest", "state": state, "questions": q}, {"Authorization": "Bearer " + key})[0]["answers"])
        raw[k] = rec; json.dump(raw, open(RAW, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(k, rec["hits"], {x: round(y, 2) for x, y in rec["d1"].items() if x.startswith("p_")}, rec.get("follow"), "jev" if rec.get("jev") else "", flush=True)
    key = None
    return raw, sha

def score():
    reqs = json.load(open(os.path.join(OUT, "requests.json"), encoding="utf-8")); raw = json.load(open(RAW))
    rows = []
    for r in reqs:
        x = raw[str(r["id"])]; d1 = hr.table(x["d1"]["p_change"], x["d1"]["p_count"])
        jev = hr.table(x["jev"]["p_change"], x["jev"]["p_count"]) if x.get("jev") else None
        t3 = jev if hr.in_band(x["d1"]["p_change"]) and jev else d1
        gj = jev if x["hits"] and jev else t3
        gs = t3
        for h in x["hits"]: gs = g.decide(h, x["follow"][h], gs)
        rows.append({"id": r["id"], "request": r["request"], "label": r["label"], "hits": x["hits"], "d1": d1, "jev": jev, "T3": t3, "GJ": gj, "GS": gs,
                     "p_change": round(x["d1"]["p_change"], 2), "p_count": round(x["d1"]["p_count"], 2), "follow": x.get("follow")})
    err = lambda arm, rs: sum(z[arm] != z["label"] for z in rs)
    summ = {arm: {"errors": err(arm, rows), "fixed_vs_T3": sum(z["T3"] != z["label"] and z[arm] == z["label"] for z in rows),
                  "broken_vs_T3": sum(z["T3"] == z["label"] and z[arm] != z["label"] for z in rows)} for arm in ("T3", "GJ", "GS")}
    hit = [z for z in rows if z["hits"]]; miss = [z for z in rows if not z["hits"]]
    summ["hits"] = len(hit); summ["d1_wrong_in_hits"] = err("d1", hit); summ["d1_wrong_in_misses"] = err("d1", miss)
    summ["jev_calls"] = sum(1 for z in rows if z["jev"]); summ["jev_calls_T3_only"] = sum(1 for z in rows if z["jev"] and hr.in_band(raw[str(z["id"])]["d1"]["p_change"]))
    json.dump({"rows": rows, "summary": summ, "time": time.strftime("%Y-%m-%d %H:%M %Z")}, open(os.path.join(OUT, "ao.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for z in rows: print(z["id"], z["label"], "d1", z["d1"], "T3", z["T3"], "GJ", z["GJ"], "GS", z["GS"], z["hits"], z["p_change"], z["p_count"], z["follow"], z["request"])
    print(json.dumps(summ, ensure_ascii=False, indent=1))

if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    if what == "run": run(); score()
    elif what == "score": score()
    else: print("Use: stage_ao.py run|score"); sys.exit(2)
