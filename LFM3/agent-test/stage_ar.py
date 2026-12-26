#!/usr/bin/env python3
# Stage AR (PLAN.md): can answer_check.py tell wrong answers from right ones? Code only vs d1 vs Jev as the per-sentence checker.
# Material: stage AQ's 16 answers (writer.json's answer where code wrote it) and the tool results of the same run. LFM is not run.
#   python3 -I stage_ar.py run     (d1 on 8084; sends sentence + 600-char source windows to Jev; every call is logged)
#   python3 -I stage_ar.py score
import json, os, sys, time, urllib.request
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import answer_check as ac, hybrid_router as hr
OUT = os.path.join(H, "results", "stage_ar"); AQ = os.path.join(H, "results", "stage_aq")
RUNS = [("aj1", f"D-q{q}-r{r}") for q in range(1, 7) for r in (1, 2)] + [("wan", f"D-r{r}") for r in (1, 2, 3, 4)]
WRONG = {"D-q1-r1", "D-q1-r2", "D-r1", "D-r2", "D-r3"}   # stage AQ's eye scores, fixed before running
LOG = os.path.join(OUT, "calls.jsonl")

def answer_of(d):
    run = ac.load_run(d); wp = os.path.join(d, "writer.json")
    if not run["answer"].strip() and os.path.exists(wp): run["answer"] = json.load(open(wp))["answer"]
    return run

def jev_post_factory():
    key = __import__("typesafe_key").load_key()
    def post(payload):
        body = json.dumps({"model": "jev-latest", **payload}, ensure_ascii=False).encode()
        req = urllib.request.Request(hr.JEV_URL, body, {"Content-Type": "application/json", "Authorization": "Bearer " + key})
        with urllib.request.urlopen(req, timeout=60) as resp: j = json.load(resp)
        a = j["answers"]["citation"]
        with open(LOG, "a", encoding="utf-8") as f: f.write(json.dumps({"t": time.time(), "who": "jev", "input_tokens": (j.get("usage") or {}).get("input_tokens")}) + "\n")
        return {"choice": a.get("choice"), "probabilities": a.get("probabilities") or {}}
    return post

def d1_post(payload):
    req = urllib.request.Request(ac.D1_URL, json.dumps(payload, ensure_ascii=False).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as resp: a = json.load(resp)["answers"]["citation"]
    with open(LOG, "a", encoding="utf-8") as f: f.write(json.dumps({"t": time.time(), "who": "d1"}) + "\n")
    return {"choice": a.get("choice"), "probabilities": a.get("probabilities") or {}}

def run_all():
    jev = jev_post_factory()
    for kind, lb in RUNS:
        p = os.path.join(OUT, f"{lb}.json")
        if os.path.exists(p): continue
        run = answer_of(os.path.join(AQ, kind, lb)); a, res = run["answer"], run["results"]
        base = {"urls": ac.check_urls(a, res), "numbers": ac.check_numbers(a, run["question"], res), "code": ac.check_code(a, res)}
        out = {"label": lb, "wrong": lb in WRONG, "answer": a, **base,
               "claims_d1": ac.check_claims(a, res, True, d1_post), "claims_jev": ac.check_claims(a, res, True, jev)}
        json.dump(out, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(lb, "claims", len(out["claims_d1"]), "contradicted d1", sum(c["status"] == "contradicted" for c in out["claims_d1"]),
              "jev", sum(c["status"] == "contradicted" for c in out["claims_jev"]), flush=True)
    jev = None

def score():
    rows = []
    for kind, lb in RUNS:
        x = json.load(open(os.path.join(OUT, f"{lb}.json")))
        code = {"url_unseen": sum(u["status"] == "unseen" for u in x["urls"]), "num_not_in_src": sum(n["found"] != "source" for n in x["numbers"])}
        st = lambda cs, s: sum(c["status"] == s for c in cs)
        rows.append({"label": lb, "wrong": x["wrong"], "claims": len(x["claims_d1"]), **code,
                     "d1_contra": st(x["claims_d1"], "contradicted"), "d1_unver": st(x["claims_d1"], "unverified") + st(x["claims_d1"], "no_source"),
                     "jev_contra": st(x["claims_jev"], "contradicted"), "jev_unver": st(x["claims_jev"], "unverified") + st(x["claims_jev"], "no_source")})
    W = [r for r in rows if r["wrong"]]; R = [r for r in rows if not r["wrong"]]
    f = lambda rs, k: sum(r[k] > 0 for r in rs)
    summ = {who: {"wrong_flagged": f(W, k), "right_flagged": f(R, k)} for who, k in (("code_url_unseen", "url_unseen"), ("code_number", "num_not_in_src"), ("d1", "d1_contra"), ("jev", "jev_contra"))}
    calls = [json.loads(l) for l in open(LOG)] if os.path.exists(LOG) else []
    summ["calls"] = {"d1": sum(c["who"] == "d1" for c in calls), "jev": sum(c["who"] == "jev" for c in calls),
                     "jev_input_tokens": sum(c.get("input_tokens") or 0 for c in calls if c["who"] == "jev")}
    json.dump({"rows": rows, "summary": summ, "time": time.strftime("%Y-%m-%d %H:%M %Z")}, open(os.path.join(OUT, "ar.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for r in rows: print(r)
    print(json.dumps(summ, indent=1))

if __name__ == "__main__":
    w = sys.argv[1] if len(sys.argv) > 1 else ""
    if w == "run": run_all(); score()
    elif w == "score": score()
    else: print("Use: stage_ar.py run|score"); sys.exit(2)
