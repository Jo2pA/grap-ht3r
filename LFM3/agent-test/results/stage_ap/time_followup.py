# How much time the v2 follow-up adds (2026-11-17). d1 on 8084, nothing else running. Each request: main questions once,
# then the follow-up for its v2 hits. Times are wall-clock ms of the HTTP call.
#   python3 -I results/stage_ap/time_followup.py
import json, os, sys, time
H = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, H)
import hybrid_router as hr, gate_rules as g, stage_ap2 as s
q, _ = hr.load_questions(); items = {x["id"]: x for x in s.load("items.json")}
rows = []
for i in s.load("dev.json") + [items[k] for k in s.load("holdout_ids.json")]:
    r = i["request"]; t = time.time(); s.d1_main(r, q); main = (time.time() - t) * 1000
    h = g.hits(r); fol = None
    if h: t = time.time(); s.d1_follow(r, g, h); fol = (time.time() - t) * 1000
    rows.append({"id": i["id"], "main_ms": round(main), "follow_ms": round(fol) if fol else None, "hits": h})
m = sorted(x["main_ms"] for x in rows); f = sorted(x["follow_ms"] for x in rows if x["follow_ms"])
med = lambda a: a[len(a) // 2]
out = {"n": len(rows), "main_median_ms": med(m), "main_mean_ms": round(sum(m) / len(m)), "hit": len(f), "follow_median_ms": med(f), "follow_mean_ms": round(sum(f) / len(f)),
       "added_per_request_mean_ms": round(sum(f) / len(rows)), "time": time.strftime("%Y-%m-%d %H:%M %Z")}
json.dump({"summary": out, "rows": rows}, open(os.path.join(H, "results", "stage_ap", "time_followup.json"), "w"), indent=1)
print(json.dumps(out, indent=1))
