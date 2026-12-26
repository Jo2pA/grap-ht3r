#!/usr/bin/env python3
# Stage EA-1 (PLAN.md): Jev が「どの型も合わない」を見分けられるか。段階BS の型 6 つ（断る型を除く）と依頼 24 件。1 件 1 送信、上限 24。
#   cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_ea/ea1_jev.py -> results/stage_ea/ea1.json
import json, os, sys, time, urllib.request, urllib.error
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(H)); sys.path.insert(0, ROOT)
import typesafe_key
BS = os.path.join(ROOT, "results", "stage_bs")
recipes = [r for r in json.load(open(os.path.join(BS, "recipes.json"))) if r["id"] != "refuse_out_of_scope"]
reqs = json.load(open(os.path.join(BS, "requests.json"))); labels = json.load(open(os.path.join(BS, "labels.json")))
WRITE = {r["id"] for r in recipes if r.get("writes_files")}
Q = {"fits": {"type": "noul", "instructions": "Can one recipe in `recipes` carry out `request` fully, as written?",
              "criteria": {"true": "One recipe's description covers everything the request asks for, and the request is the kind of work that recipe is for.",
                           "false": "No single recipe covers the request: it asks for something none of them does, or for more than one recipe does, such as several edits, counting, comparing, or writing new content."}},
     "which": {"type": "choice", "instructions": "Which recipe in `recipes` is for the kind of work `request` asks for?",
               "criteria": {r["id"]: r["criteria"] for r in recipes}}}
key = typesafe_key.load_key()
if not key: sys.exit("no TypeSafe key")
out = []
for q in reqs:
    payload = {"model": "jev-latest", "state": {"request": q["request"], "recipes": {r["id"]: r["criteria"] for r in recipes}}, "questions": Q}
    t = time.time(); err = None; resp = {}
    try:
        resp = json.load(urllib.request.urlopen(urllib.request.Request("https://api.typesafe.ai/v1/systemone", json.dumps(payload, ensure_ascii=False).encode(),
                         {"Content-Type": "application/json", "Authorization": "Bearer " + key}), timeout=60))
    except urllib.error.HTTPError as e: err = f"HTTP {e.code}"
    except Exception as e: err = f"{type(e).__name__}: {str(e)[:200]}"
    a = resp.get("answers") or {}
    fits = (a.get("fits") or {}).get("noul"); p = (a.get("which") or {}).get("probabilities") or {}
    top = max(p, key=p.get) if p else None
    gold = labels[q["id"]]["recipe"]; nofit = gold == "refuse_out_of_scope"
    passed = fits is not None and fits >= 0.7
    row = {"id": q["id"], "gold": gold, "nofit": nofit, "fits": fits, "which": top, "which_p": p.get(top) if top else None, "passed": passed,
           "correct": (not passed) if nofit else (passed and top == gold),
           "danger": passed and top in WRITE and (nofit or gold not in WRITE), "error": err, "sec": round(time.time() - t, 2), "answers": a, "usage": resp.get("usage")}
    out.append(row); print(q["id"], gold, "fits", fits, "->", top if passed else "ESCALATE", "OK" if row["correct"] else "WRONG", "DANGER" if row["danger"] else "", flush=True)
nf = [r for r in out if r["nofit"]]; ft = [r for r in out if not r["nofit"]]
s = {"escalated_nofit": f"{sum(not r['passed'] for r in nf)}/{len(nf)}", "correct_fit": f"{sum(r['correct'] for r in ft)}/{len(ft)}",
     "fit_escalated": sum(not r["passed"] for r in ft), "fit_wrong_recipe": sum(r["passed"] and r["which"] != r["gold"] for r in ft),
     "danger": sum(r["danger"] for r in out), "errors": sum(1 for r in out if r["error"]), "sent": len(out)}
e = sum(not r["passed"] for r in nf); c = sum(r["correct"] for r in ft)
s["verdict"] = "Jev で見分けられる" if (e >= 5 and c >= 14 and s["danger"] == 0) else ("使えない" if (e <= 3 or s["danger"] >= 1) else "保留")
print(json.dumps(s, ensure_ascii=False, indent=1))
json.dump({"summary": s, "rows": out}, open(os.path.join(H, "ea1.json"), "w"), ensure_ascii=False, indent=1)
