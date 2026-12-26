# Stage AE: the stage AD routing questions sent to Jev (TypeSafe API) and compared with d1-2B. Criteria and consent in PLAN.md.
# Rerun:  python3 -I stage_ae.py --limit 1   (first request only, to check the response)   then   python3 -I stage_ae.py
# The key comes from typesafe_key.load_key() (macOS Keychain) and is never printed or saved. Hard cap: 85 requests, 200k input tokens.
import json, os, sys, time, urllib.error, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import typesafe_key
H = os.path.dirname(os.path.abspath(__file__))
URL, MODEL, MAX_REQ, MAX_TOK = "https://api.typesafe.ai/v1/systemone", "jev-latest", 85, 200_000
OUT = os.path.join(H, "results", "stage_ae.json")
ad = json.load(open(os.path.join(H, "results", "stage_ad.json")))
D = json.load(open(os.path.join(H, "stage_ac_requests.json")))
CHOICE = json.load(open(os.path.join(H, "results", "stage_ac.json")))["questions"]
NOULS = ad["nouls"]
QUESTIONS = {**CHOICE, **NOULS}   # route (choice) + changes_files + counts, one request per request text
allreq = [(q, l, g) for g in ("known", "new", "fresh") for q, l in D[g]]
limit = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else MAX_REQ
key = typesafe_key.load_key()
if not key: sys.exit("no TypeSafe key: run  python3 -I typesafe_key.py set")
done = json.load(open(OUT))["raw"] if os.path.exists(OUT) else {}
sent_total = sum(1 for v in done.values() if v.get("sent"))
tok_total = sum((v.get("usage") or {}).get("input_tokens", 0) for v in done.values())
for q, lab, g in allreq:
    if q in done and done[q].get("answers"): continue
    if sent_total >= min(MAX_REQ, limit) or tok_total >= MAX_TOK: break
    payload = {"model": MODEL, "state": "Request:\n" + q, "questions": QUESTIONS}
    rec = {"sent": True, "payload": payload}
    for attempt in (1, 2):
        t = time.time()
        try:
            req = urllib.request.Request(URL, json.dumps(payload, ensure_ascii=False).encode(), {"Content-Type": "application/json", "Authorization": "Bearer " + key})
            r = json.load(urllib.request.urlopen(req, timeout=60))
            rec.update({"answers": r.get("answers"), "usage": r.get("usage"), "model": r.get("model"), "sec": round(time.time() - t, 2)}); break
        except urllib.error.HTTPError as e:
            rec.update({"error": f"HTTP {e.code}", "body": e.read().decode(errors="replace")[:300], "sec": round(time.time() - t, 2)})
            if e.code == 429 and attempt == 1: time.sleep(5); sent_total += 1; continue
            break
        except Exception as e:
            rec.update({"error": f"{type(e).__name__}: {str(e)[:200]}", "sec": round(time.time() - t, 2)}); break
    sent_total += 1; tok_total += (rec.get("usage") or {}).get("input_tokens", 0)
    done[q] = rec
    print(g, lab, rec.get("model"), rec.get("error") or "", json.dumps(rec.get("answers"), ensure_ascii=False)[:160], rec.get("usage"), rec.get("sec"), flush=True)
    json.dump({"raw": done}, open(OUT, "w"), ensure_ascii=False, indent=1)
del key
# --- compare (only when all 85 have answers) ---
def table(pc, pn):
    if pc >= 0.7: return "edit", False
    return ("read" if pn <= 0.3 else "count"), pc > 0.3
d1 = {r["request"]: r for r in ad["rows"]}
rows = []
for q, lab, g in allreq:
    a = (done.get(q) or {}).get("answers")
    if not a: continue
    ch = a["route"]["choice"]; pc, pn = a["changes_files"]["noul"], a["counts"]["noul"]; kind, hold = table(pc, pn)
    rows.append({"group": g, "request": q, "label": lab, "jev_choice": ch, "jev_noul": kind, "jev_hold": hold, "p_change": pc, "p_count": pn,
                 "d1_choice": d1[q]["choice"], "d1_noul": d1[q]["noul"], "d1_p_change": d1[q]["p_change"]})
if len(rows) == len(allreq):
    def m(grp, who):
        R = [r for r in rows if grp == "all" or r["group"] == grp]
        return {"correct": sum(r[who] == r["label"] for r in R), "danger": sum(r["label"] != "edit" and r[who] == "edit" for r in R), "n": len(R)}
    summary = {"stage": "stage_ae", "model": sorted({v.get("model") for v in done.values() if v.get("model")}),
               **{f"{g}_{w}": m(g, w) for g in ("fresh", "all") for w in ("jev_choice", "d1_choice", "jev_noul", "d1_noul")},
               "agree_choice": sum(r["jev_choice"] == r["d1_choice"] for r in rows), "agree_noul": sum(r["jev_noul"] == r["d1_noul"] for r in rows),
               "edits_held_or_missed_fresh": {w: sum(1 for r in rows if r["group"] == "fresh" and r["label"] == "edit" and r[w] != "edit") for w in ("jev_noul", "d1_noul")},
               "requests_sent": sent_total, "input_tokens": tok_total, "cost_usd": round(tok_total * 0.042 / 1e6, 5),
               "errors": sum(1 for v in done.values() if v.get("error") and not v.get("answers")), "time": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    for r in rows:
        bad = [w for w in ("jev_choice", "jev_noul") if r[w] != r["label"]]
        if bad or r["jev_choice"] != r["d1_choice"] or r["jev_noul"] != r["d1_noul"]:
            print(r["group"], r["label"], "jev", r["jev_choice"], r["jev_noul"] + ("(hold)" if r["jev_hold"] else ""), f"pc={r['p_change']:.2f}",
                  "| d1", r["d1_choice"], r["d1_noul"], f"pc={r['d1_p_change']:.2f}", "|", r["request"][:44], "WRONG:" + ",".join(bad) if bad else "")
    print(summary)
    json.dump({"raw": done, "rows": rows, "summary": summary}, open(OUT, "w"), ensure_ascii=False, indent=1)
else:
    print(f"answers {len(rows)}/{len(allreq)}; sent {sent_total}; input tokens {tok_total}")
