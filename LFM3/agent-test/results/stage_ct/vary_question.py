#!/usr/bin/env python3
# Stage CT (PLAN.md): same review question 3 times (A) vs three slightly different questions once each (B), on the 48 recorded edits of stages Y/Z.
#   cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_ct/vary_question.py [_r2]   -> results/stage_ct/calls[_r2].jsonl (every LFM3 call), result[_r2].json
# Resumable: calls already in calls.jsonl are not repeated. LFM3 must be on 127.0.0.1:8082 (thinking on).
import json, os, re, sys, time, urllib.request
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(H)); sys.path.insert(0, ROOT)
import lfm_run
CR = json.load(open(os.path.join(ROOT, "results", "stage_cr", "jev_judge.json")))
REQ = {k.split("\n", 1)[0]: v["payload"]["state"]["request"] for k, v in CR["cache"].items()}
rows = [r for r in CR["rows"] if r["mech"] == "ok"]
URL = "http://127.0.0.1:8082/v1/chat/completions"
SYS = "You check a code change against a request. Reply with one line: YES or NO followed by the reason."
Q2 = "Is there anything the request asks for that the change does not do? Go through every part of the request. Reply YES if nothing is missing, or NO followed by what is missing."
Q3 = "Does the change do anything that the request did not ask for? Reply YES if every part of the change is something the request asks for, or NO followed by what was not asked for."
def ask(request, diff, question):
    body = {"model": "LFM3-1.7B", "max_tokens": 3000, "temperature": 0.1, "messages": [
        {"role": "system", "content": SYS},
        {"role": "user", "content": f"Request:\n{request}\n\nChange (unified diff):\n{diff[:6000]}\n\n{question}"}]}
    try:
        req = urllib.request.Request(URL, json.dumps(body).encode(), {"Content-Type": "application/json"})
        txt = (json.load(urllib.request.urlopen(req, timeout=300))["choices"][0]["message"].get("content") or "").strip()
    except Exception as e:
        return None, f"review call failed: {e}"
    m = re.search(r"\b(YES|NO)\b", txt.upper())
    return (m.group(1) == "YES") if m else None, txt[:300]
SLOTS = [("A1", None), ("A2", None), ("A3", None), ("B2", Q2), ("B3", Q3)]   # B's Q1 is the same question as A: slot A1 is used for it
SUF = sys.argv[1] if len(sys.argv) > 1 else ""   # round label, e.g. _r2 (stage CT round 2)
LOG = os.path.join(H, f"calls{SUF}.jsonl")
done = {}
if os.path.exists(LOG):
    for l in open(LOG, encoding="utf-8"):
        d = json.loads(l); done[(d["i"], d["slot"])] = d
with open(LOG, "a", encoding="utf-8") as f:
    for i, r in enumerate(rows):
        for slot, q in SLOTS:
            if (i, slot) in done: continue
            t = time.time(); request = REQ[r["case"]]
            yes, txt = lfm_run.review(request, r["diff"]) if q is None else ask(request, r["diff"], q)
            d = {"i": i, "slot": slot, "stage": r["stage"], "case": r["case"], "run": r["run"], "correct": r["correct"], "yes": yes, "text": txt,
                 "sec": round(time.time() - t, 1), "time": time.strftime("%Y-%m-%d %H:%M:%S")}
            f.write(json.dumps(d, ensure_ascii=False) + "\n"); f.flush(); done[(i, slot)] = d
        print(i, r["stage"][-1], r["case"], r["run"], "OK " if r["correct"] else "BAD", [done[(i, s)]["yes"] for s, _ in SLOTS], flush=True)
def passed(i, slots): return all(done[(i, s)]["yes"] is True for s in slots)
def tally(slots):
    return {"missed": sum((not r["correct"]) and passed(i, slots) for i, r in enumerate(rows)), "false_escalate": sum(r["correct"] and not passed(i, slots) for i, r in enumerate(rows))}
def rate(slot):
    w = [done[(i, slot)]["yes"] is not True for i, r in enumerate(rows) if not r["correct"]]; c = [done[(i, slot)]["yes"] is not True for i, r in enumerate(rows) if r["correct"]]
    return {"not_yes_on_wrong": f"{sum(w)}/{len(w)}", "not_yes_on_correct": f"{sum(c)}/{len(c)}"}
res = {"n": len(rows), "wrong": sum(not r["correct"] for r in rows),
       "A (same question x3)": tally(["A1", "A2", "A3"]), "B (Q1 + Q2 + Q3)": tally(["A1", "B2", "B3"]),
       "per_question": {"Q1 (A1)": rate("A1"), "Q1 (A2)": rate("A2"), "Q1 (A3)": rate("A3"), "Q2 missing": rate("B2"), "Q3 extra": rate("B3")},
       "also_record_only": {"A1 + B2 only": tally(["A1", "B2"]), "A1 only": tally(["A1"])},
       "sec_total": round(sum(d["sec"] for d in done.values())), "errors": sum(1 for d in done.values() if d["text"].startswith("review call failed"))}
json.dump(res, open(os.path.join(H, f"result{SUF}.json"), "w"), ensure_ascii=False, indent=1); print("RESULT", json.dumps(res, ensure_ascii=False))
