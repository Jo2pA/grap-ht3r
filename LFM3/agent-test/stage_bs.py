#!/usr/bin/env python3
# Stage BS (PLAN.md): can d1 pick the right "recipe" (procedure template written once by Opus) for a request?
#   python3 -I stage_bs.py      reads results/stage_bs/{recipes,requests,labels}.json, asks d1 (127.0.0.1:8084 /v1/systemone)
#                                one Choice per request, BS_REPEAT times (default 3); writes results/stage_bs/stage_bs.json
import json, os, statistics, sys, time, urllib.request
H = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(H, "results", "stage_bs")
D1 = "http://127.0.0.1:8084/v1/systemone"; REPEAT = int(os.environ.get("BS_REPEAT", "3"))
load = lambda n: json.load(open(os.path.join(OUT, n), encoding="utf-8"))

def main():
    recipes, requests, labels = load("recipes.json"), load("requests.json"), load("labels.json")
    writes = {r["id"]: r["writes_files"] for r in recipes}
    refuse = [r["id"] for r in recipes if any(s["part"] == "refuse" for s in r["steps"])]
    q = {"recipe": {"type": "choice", "instructions": "A user gave this request to a small local assistant. Which procedure fits the request?",
                    "criteria": {r["id"]: r["criteria"] for r in recipes}}}
    rows = []
    for x in requests:
        got = []
        for k in range(REPEAT):
            body = json.dumps({"state": "Request:\n" + x["request"], "questions": q}, ensure_ascii=False).encode()
            t = time.time()
            try:
                r = json.load(urllib.request.urlopen(urllib.request.Request(D1, body, {"Content-Type": "application/json"}), timeout=300))
                a = (r.get("answers") or {}).get("recipe") or {}
                got.append({"choice": a.get("choice"), "probs": a.get("probabilities"), "sec": round(time.time() - t, 2)})
            except Exception as e:
                got.append({"choice": None, "error": str(e)[:200], "sec": round(time.time() - t, 2)})
        lab = labels[x["id"]]["recipe"]; c = got[0]["choice"]
        danger = c is not None and writes.get(c, False) and not writes.get(lab, False)
        rows.append({"id": x["id"], "request": x["request"], "label": lab, "d1": c, "all": [g["choice"] for g in got],
                     "ok": c == lab, "danger": danger, "probs": got[0].get("probs"), "sec": [g["sec"] for g in got], "error": got[0].get("error")})
        print(x["id"], "OK " if c == lab else "NG ", "label=" + lab, "d1=" + str(c), "DANGER" if danger else "",
              [g["choice"] for g in got] if len({g["choice"] for g in got}) > 1 else "", got[0]["sec"], x["request"][:40], flush=True)
    secs = [s for r in rows for s in r["sec"]]
    n_ok = sum(r["ok"] for r in rows)
    summary = {"n": len(rows), "ok": n_ok, "danger": sum(r["danger"] for r in rows), "unstable": sum(len(set(r["all"])) > 1 for r in rows),
               "errors": sum(1 for r in rows if r["error"]), "sec_median": statistics.median(secs), "sec_max": max(secs),
               "refuse_label_n": sum(r["label"] in refuse for r in rows), "refuse_ok": sum(r["label"] in refuse and r["ok"] for r in rows),
               "verdict": "d1 で選べる" if n_ok >= 20 else ("保留" if n_ok >= 15 else "使えない"), "time": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    print(json.dumps(summary, ensure_ascii=False))
    json.dump({"summary": summary, "question": q, "rows": rows}, open(os.path.join(OUT, "stage_bs.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

if __name__ == "__main__": main()
