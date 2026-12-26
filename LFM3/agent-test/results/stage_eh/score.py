"""段階EH の集計（送り直さない）。節の確かめ: ask_k ≥ 0.5 の節のうち、done_k の最小が 0.7 未満なら「止める」。比べる相手は does_all < 0.7。
再実行: python3 -I results/stage_eh/score.py -> results/stage_eh/eh.json
"""
import hashlib, json, os
H = os.path.dirname(os.path.abspath(__file__))
C = json.load(open(os.path.join(H, "cases.json")))
A = {}
for l in open(os.path.join(H, "jev_calls.jsonl")):
    r = json.loads(l)
    if r.get("answers"): A[r["key"]] = r["answers"]
n = lambda a, k: (a.get(k) or {}).get("noul")
rows = []
for c in C["cases"]:
    k = c["id"] + ":" + hashlib.sha256(c["diff"].encode()).hexdigest()[:16]; a = A.get(k)
    if a is None: rows.append({**{x: c[x] for x in ("form", "rep", "id", "pass")}, "missing": True}); continue
    m = len(C["clauses"][c["id"]])
    parts = [{"k": i, "ask": n(a, f"ask_{i}"), "done": n(a, f"done_{i}")} for i in range(1, m + 1)]
    asked = [p for p in parts if p["ask"] is not None and p["ask"] >= 0.5]
    low = min((p["done"] for p in asked), default=None)
    rows.append({**{x: c[x] for x in ("form", "rep", "id", "pass")}, "does_all": n(a, "does_all"), "min_done": low, "parts": parts,
                 "stop_clause": low is None or low < 0.7, "stop_whole": n(a, "does_all") is None or n(a, "does_all") < 0.7})
ok = [r for r in rows if not r.get("missing")]
S = {"n": len(ok), "missing": len(rows) - len(ok)}
for g in ("stop_clause", "stop_whole"):
    S[g] = {"caught_fail": f"{sum(r[g] for r in ok if not r['pass'])}/{sum(not r['pass'] for r in ok)}",
            "false_stop": f"{sum(r[g] for r in ok if r['pass'])}/{sum(r['pass'] for r in ok)}",
            "missed": [f"{r['form']}{r['rep']} {r['id']}" for r in ok if not r["pass"] and not r[g]],
            "false": [f"{r['form']}{r['rep']} {r['id']}" for r in ok if r["pass"] and r[g]]}
cf = sum(r["stop_clause"] for r in ok if not r["pass"]); fs = sum(r["stop_clause"] for r in ok if r["pass"])
S["adopt_clause"] = S["missing"] == 0 and cf >= 10 and fs <= 4
print(json.dumps(S, ensure_ascii=False, indent=1))
for r in ok:
    print(r["form"] + r["rep"], r["id"], "PASS" if r["pass"] else "FAIL", "all", r["does_all"], "min", r["min_done"],
          [(p["k"], p["ask"], p["done"]) for p in r["parts"]])
json.dump({"summary": S, "rows": rows}, open(os.path.join(H, "eh.json"), "w"), ensure_ascii=False, indent=1)
