# Stage AF: hybrid routing. d1-2B (this Mac, 127.0.0.1:8084) for every request; Jev only when d1 is unsure (T3: 0.1<p_change<0.9; T4 also when d1's two methods disagree).
# For the comparison Jev is asked about all fresh2 requests (cap 24). Criteria and consent in PLAN.md.
# Rerun: (cd .. && ./d1_server.sh &) then  python3 -I stage_af.py      results: results/stage_af.json
import json, os, sys, time, urllib.error, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import typesafe_key
H = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(H, "results", "stage_af.json")
D = json.load(open(os.path.join(H, "stage_ac_requests.json")))
CHOICE = json.load(open(os.path.join(H, "results", "stage_ac.json")))["questions"]
NOULS = json.load(open(os.path.join(H, "results", "stage_ad.json")))["nouls"]
Q = {**CHOICE, **NOULS}
REQS = D["fresh2"]; MAX_JEV = 24
def post(url, payload, headers):
    req = urllib.request.Request(url, json.dumps(payload, ensure_ascii=False).encode(), {"Content-Type": "application/json", **headers})
    t = time.time(); r = json.load(urllib.request.urlopen(req, timeout=60)); return r, round(time.time() - t, 2)
def table(pc, pn):
    if pc >= 0.7: return "edit"
    return "read" if pn <= 0.3 else "count"
prev = json.load(open(OUT))["raw"] if os.path.exists(OUT) else {}
key = typesafe_key.load_key(); jev_sent = sum(1 for v in prev.values() if v.get("jev_sent"))
rows = []
for q, lab in REQS:
    rec = prev.get(q, {})
    if not rec.get("d1"):
        r, sec = post("http://127.0.0.1:8084/v1/systemone", {"state": "Request:\n" + q, "questions": Q}, {})
        rec.update({"d1": r["answers"], "d1_sec": sec})
    if not rec.get("jev") and jev_sent < MAX_JEV:
        try:
            r, sec = post("https://api.typesafe.ai/v1/systemone", {"model": "jev-latest", "state": "Request:\n" + q, "questions": Q}, {"Authorization": "Bearer " + key})
            rec.update({"jev": r["answers"], "jev_sec": sec, "jev_usage": r.get("usage"), "jev_model": r.get("model")})
        except urllib.error.HTTPError as e:
            rec.update({"jev_error": f"HTTP {e.code}"})
        rec["jev_sent"] = True; jev_sent += 1
    prev[q] = rec
    json.dump({"raw": prev}, open(OUT, "w"), ensure_ascii=False, indent=1)
    d, j = rec["d1"], rec.get("jev")
    dpc, dpn = d["changes_files"]["noul"], d["counts"]["noul"]; d_noul = table(dpc, dpn); d_choice = d["route"]["choice"]
    j_noul = table(j["changes_files"]["noul"], j["counts"]["noul"]) if j else None
    t3 = 0.1 < dpc < 0.9; t4 = t3 or d_choice != d_noul
    rows.append({"request": q, "label": lab, "d1_noul": d_noul, "d1_choice": d_choice, "jev_noul": j_noul, "d1_p_change": dpc,
                 "jev_p_change": j["changes_files"]["noul"] if j else None, "t3_ask": t3, "t4_ask": t4,
                 "T3": j_noul if t3 else d_noul, "T4": j_noul if t4 else d_noul})
del key
def m(w): return {"correct": sum(r[w] == r["label"] for r in rows), "danger": sum(r["label"] != "edit" and r[w] == "edit" for r in rows),
                  "missed_edit": sum(r["label"] == "edit" and r[w] != "edit" for r in rows)}
summary = {"stage": "stage_af", "n": len(rows), **{w: m(w) for w in ("d1_choice", "d1_noul", "jev_noul", "T3", "T4")},
           "T3_sent_to_jev": sum(r["t3_ask"] for r in rows), "T4_sent_to_jev": sum(r["t4_ask"] for r in rows),
           "jev_requests": jev_sent, "jev_input_tokens": sum((v.get("jev_usage") or {}).get("input_tokens", 0) for v in prev.values()),
           "d1_sec_median": sorted(v["d1_sec"] for v in prev.values())[len(prev) // 2], "time": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
summary["jev_cost_usd"] = round(summary["jev_input_tokens"] * 0.042 / 1e6, 5)
for r in rows:
    bad = [w for w in ("d1_noul", "jev_noul", "T3", "T4") if r[w] != r["label"]]
    print(r["label"], f"d1 pc={r['d1_p_change']:.2f} {r['d1_noul']}/{r['d1_choice']}", f"jev pc={r['jev_p_change']:.2f} {r['jev_noul']}", "ask" if r["t3_ask"] else "   ",
          r["request"][:40], ("WRONG:" + ",".join(bad)) if bad else "")
print(summary)
json.dump({"raw": prev, "rows": rows, "summary": summary}, open(OUT, "w"), ensure_ascii=False, indent=1)
