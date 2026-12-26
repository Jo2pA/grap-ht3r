#!/usr/bin/env python3
# Stage CR-1 (PLAN.md): who should decide "LFM is stuck" — LFM's own diff review vs Jev. Uses recorded runs of stages Y and Z.
#   cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_cr/jev_judge.py   -> results/stage_cr/jev_judge.json (+ console)
# Jev is asked once per distinct (case, diff); answers are cached in the json (rerun does not resend). Cap 40 sends. Key from Keychain, never printed.
import json, os, sys, time, urllib.request, urllib.error
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(H)); sys.path.insert(0, ROOT)
import typesafe_key
CASES = {"Y1": "src/report.py の関数 title を、新しいファイル src/titles.py に移して。tests/test_basic.py は titles から import するように直すこと。",
         "Y2": "src/settings.py の DEBUG を削除して、代わりに VERBOSE = True を追加して。",
         "Y3": "config.json の port を 8080 に変えて。そして docs/guide.md の末尾に「Default port: 8080」という行を追加すること。",
         "Y4": "src/utils.py と src/app.py にある TODO コメントの行を、両方とも削除して。",
         "Y5": "src/utils.py の関数 format_size を削除して。docs/guide.md の --legacy フラグについての行も削除すること。",
         "N1": "src/textutil.py の関数 slugify を、新しいファイル src/slug.py に移して。src/report.py は slug から import して使うように直すこと。"}
def request_of(case):
    if case in CASES: return CASES[case]
    import importlib.util  # G/T/U requests come from stage_g.py via stage_y.py (read only)
    spec = importlib.util.spec_from_file_location("stage_y", os.path.join(ROOT, "stage_y.py")); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return {c[0]: c[3] for c in m.CASES}[case]
QUESTIONS = {
 "does_all": {"type": "noul", "instructions": "Does `diff` carry out everything that `request` asks for?",
              "criteria": {"true": "Every change the request asks for appears in the diff, in every file the request names.",
                           "false": "At least one change the request asks for is missing from the diff or is done only partly."}},
 "extra": {"type": "noul", "instructions": "Does `diff` make a change that `request` did not ask for?",
           "criteria": {"true": "The diff changes some code, text or setting that the request does not mention or need.",
                        "false": "Every change in the diff is one the request asks for or needs."}}}
URL, MODEL, CAP = "https://api.typesafe.ai/v1/systemone", "jev-latest", 40
OUT = os.path.join(H, "jev_judge.json")
WRONG_BY_EYE = {("stage_z", "Y4", 2)}  # PLAN.md 段階Z: visual correction
rows = []
for st in ("stage_y", "stage_z"):
    for r in json.load(open(os.path.join(ROOT, "results", st + ".json")))["rows"]:
        correct = r["correct"] and (st, r["case"], r["run"]) not in WRONG_BY_EYE
        rows.append({"stage": st, "case": r["case"], "run": r["run"], "correct": correct, "mech": r["status_mechanical"],
                     "lfm1": r["review_yes"] is True, "lfm3": (all(v is True for v in r["review_votes"]) if st == "stage_z" else None), "diff": r["diff"] or ""})
cache = json.load(open(OUT))["cache"] if os.path.exists(OUT) else {}
key = typesafe_key.load_key()
if not key: sys.exit("no TypeSafe key")
sent = 0
for r in rows:
    if r["mech"] != "ok": continue
    k = r["case"] + "\n" + r["diff"]
    if k in cache and "answers" in cache[k]: continue
    if sent >= CAP: sys.exit("cap reached")
    payload = {"model": MODEL, "state": {"request": request_of(r["case"]), "diff": r["diff"], "note": "Files that do not appear in `diff` were not changed."}, "questions": QUESTIONS}
    t = time.time()
    try:
        req = urllib.request.Request(URL, json.dumps(payload, ensure_ascii=False).encode(), {"Content-Type": "application/json", "Authorization": "Bearer " + key})
        resp = json.load(urllib.request.urlopen(req, timeout=60))
        cache[k] = {"payload": payload, "answers": resp.get("answers"), "usage": resp.get("usage"), "model": resp.get("model"), "sec": round(time.time() - t, 2)}
    except urllib.error.HTTPError as e:
        cache[k] = {"payload": payload, "error": f"HTTP {e.code}", "body": e.read().decode(errors="replace")[:300]}
    except Exception as e:
        cache[k] = {"payload": payload, "error": f"{type(e).__name__}: {str(e)[:200]}"}
    sent += 1
    json.dump({"cache": cache}, open(OUT, "w"), ensure_ascii=False, indent=1)
def p_true(a):
    if not a: return None
    if isinstance(a, dict):
        for kk in ("noul", "probability", "p", "value"):
            if isinstance(a.get(kk), (int, float)): return a[kk]
        if isinstance(a.get("probabilities"), dict): return a["probabilities"].get("true")
    return None
for r in rows:
    if r["mech"] != "ok": continue
    c = cache[r["case"] + "\n" + r["diff"]]; ans = c.get("answers") or {}
    r["jev_does_all"] = p_true(ans.get("does_all")); r["jev_extra"] = p_true(ans.get("extra"))
    r["jev_pass"] = (r["jev_does_all"] is not None and r["jev_does_all"] >= 0.7)
def tally(sub, passed):
    return {"n": len(sub), "wrong": sum(not r["correct"] for r in sub),
            "missed": sum((not r["correct"]) and passed(r) for r in sub), "false_escalate": sum(r["correct"] and not passed(r) for r in sub)}
ok = [r for r in rows if r["mech"] == "ok"]; z = [r for r in ok if r["stage"] == "stage_z"]
res = {"distinct_case_diff": len({r["case"] + "\n" + r["diff"] for r in ok}), "sent_this_run": sent,
       "errors": sum(1 for v in cache.values() if "error" in v),
       "tokens": sum((v.get("usage") or {}).get("input_tokens", 0) for v in cache.values()),
       "models": sorted({v.get("model") for v in cache.values() if v.get("model")}),
       "all48": {"LFM 1 回": tally(ok, lambda r: r["lfm1"]), "Jev": tally(ok, lambda r: r["jev_pass"])},
       "z24": {"LFM 1 回": tally(z, lambda r: r["lfm1"]), "LFM 3 回": tally(z, lambda r: r["lfm3"]), "Jev": tally(z, lambda r: r["jev_pass"])}}
json.dump({"result": res, "rows": rows, "cache": cache}, open(OUT, "w"), ensure_ascii=False, indent=1)
print(json.dumps(res, ensure_ascii=False, indent=1))
for r in ok:
    print(r["stage"][-1], r["case"], r["run"], "OK " if r["correct"] else "BAD", "lfm1", int(r["lfm1"]), "lfm3", r["lfm3"], "jev", r["jev_does_all"] if r["jev_does_all"] is None else round(r["jev_does_all"], 2), "extra", r["jev_extra"] if r["jev_extra"] is None else round(r["jev_extra"], 2))
