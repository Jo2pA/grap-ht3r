#!/usr/bin/env python3
# Hybrid request router with a log (2026-11-16). Same rule as stage AF "T3", which was measured in PLAN.md:
#   d1-2B (this Mac, 127.0.0.1:8084, started by ../d1_server.sh) answers for every request;
#   only when d1 is unsure (0.1 < P(changes files) < 0.9) is Jev (TypeSafe API, external) asked, and its answer decides.
#   Decision table (fixed in stage AD): P(change) >= 0.7 -> edit; else P(count) <= 0.3 -> read; else count.
# Every routed request is appended to routing_log/routes.jsonl, escalated or not, so analyze_escalations.py can compare them.
# The log holds request text locally. Escalated requests were sent to Jev (outside this Mac).
# Jev's answers are for comparison and analysis only: never use them as training labels for a classifier (SecondWind rule).
#   python3 -I hybrid_router.py "README に使い方を足して"          route one request (prints the decision, logs it)
#   python3 -I hybrid_router.py --no-jev "..."                      d1 only; escalation is logged as "wanted" but not sent
#   HYBRID_JEV_DAILY_MAX (default 2000 since 2026-11-30; 400 before) caps Jev calls per day, counted from the log (only sends made through route()). Set by the user 2026-11-17.
#   HYBRID_GATE=0 turns off the rules v2 follow-up (gate_rules.py, on by default since 2026-11-17; logged in "gate").
import datetime, hashlib, json, os, sys, time, urllib.error, urllib.request

H = os.path.dirname(os.path.abspath(__file__))
if H not in sys.path: sys.path.insert(0, H)  # typesafe_key.py lives next to this file
LOG_DIR = os.path.join(H, "routing_log")
LOG = os.path.join(LOG_DIR, "routes.jsonl")
D1_URL = os.environ.get("D1_URL", "http://127.0.0.1:8084/v1/systemone")
JEV_URL = "https://api.typesafe.ai/v1/systemone"
BAND = (0.1, 0.9)  # stage AF T3, chosen on stages AD/AE and checked on unseen fresh2
JEV_DAILY_MAX = int(os.environ.get("HYBRID_JEV_DAILY_MAX", "2000"))  # user, 2026-11-17: budget about 30 yen/day (400); user 2026-11-30: raised to 2000 a day; Jev is $0.042 per M input tokens

def load_questions():
    """The exact questions used in stages AC/AD/AF (choice 'route' + nouls 'changes_files', 'counts')."""
    choice = json.load(open(os.path.join(H, "results", "stage_ac.json"), encoding="utf-8"))["questions"]
    nouls = json.load(open(os.path.join(H, "results", "stage_ad.json"), encoding="utf-8"))["nouls"]
    q = {**choice, **nouls}
    sha = hashlib.sha256(json.dumps(q, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:12]
    return q, sha

def table(p_change, p_count):
    if p_change >= 0.7: return "edit"
    return "read" if p_count <= 0.3 else "count"

def in_band(p_change):
    return BAND[0] < p_change < BAND[1]

def summarize(answers):
    """Keep only the numbers the analysis needs from a systemone answer."""
    r = answers.get("route", {})
    return {"p_change": answers["changes_files"]["noul"], "p_count": answers["counts"]["noul"],
            "choice": r.get("choice"), "choice_probs": r.get("probabilities")}

def _post(url, payload, headers, timeout=60):
    req = urllib.request.Request(url, json.dumps(payload, ensure_ascii=False).encode(), {"Content-Type": "application/json", **headers})
    t = time.time()
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        body = json.load(resp)
    return body, int((time.time() - t) * 1000)

def jev_calls_today(path=LOG):
    if not os.path.exists(path): return 0
    today = datetime.date.today().isoformat(); n = 0
    with open(path, encoding="utf-8") as f:
        for line in f:
            try: r = json.loads(line)
            except ValueError: continue
            if r.get("jev_sent") and str(r.get("time", "")).startswith(today): n += 1
    return n

def append(record, path=LOG):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")

def route(request, use_jev=True, source="live", label=None, log_path=LOG, d1_post=None, jev_post=None, key_loader=None):
    """Route one request. Returns the log record (also appended to log_path). d1_post/jev_post/key_loader are for tests."""
    q, sha = load_questions()
    payload = {"state": "Request:\n" + str(request), "questions": q}
    body, d1_ms = (d1_post or (lambda p: _post(D1_URL, p, {})))(payload)
    d1 = summarize(body["answers"])
    d1_decision = table(d1["p_change"], d1["p_count"])
    rec = {"time": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "source": source, "request": str(request),
           "questions_sha": sha, "band": list(BAND), "d1": d1, "d1_ms": d1_ms, "d1_decision": d1_decision,
           "escalated": in_band(d1["p_change"]), "jev_sent": False, "jev": None, "jev_decision": None, "jev_error": None,
           "final": d1_decision, "final_by": "d1", "label": label}
    if rec["escalated"]:
        if not use_jev:
            rec["jev_error"] = "not sent (--no-jev)"
        elif jev_calls_today(log_path) >= JEV_DAILY_MAX:
            rec["jev_error"] = f"not sent (daily cap {JEV_DAILY_MAX})"
        else:
            key = (key_loader or __import__("typesafe_key").load_key)()
            try:
                jb, jev_ms = (jev_post or (lambda p: _post(JEV_URL, p, {"Authorization": "Bearer " + key})))({"model": "jev-latest", **payload})
                rec.update({"jev_sent": True, "jev": {**summarize(jb["answers"]), "model": jb.get("model"),
                            "input_tokens": (jb.get("usage") or {}).get("input_tokens")}, "jev_ms": jev_ms})
                rec["jev_decision"] = table(rec["jev"]["p_change"], rec["jev"]["p_count"])
                rec["final"], rec["final_by"] = rec["jev_decision"], "jev"
            except (urllib.error.URLError, KeyError, ValueError) as e:
                # A failed call is an error, not an answer: the request falls back to d1's decision and is marked.
                rec["jev_sent"] = isinstance(e, urllib.error.HTTPError)
                rec["jev_error"] = f"{type(e).__name__}: {str(e)[:120]}"
            finally:
                key = None
    if os.environ.get("HYBRID_GATE", "1") != "0":
        apply_gate(rec, request, d1_post)
    append(rec, log_path)
    return rec

def apply_gate(rec, request, d1_post=None):
    """Rules v2 (gate_rules.py, PLAN.md stage AP part 2): for a request a rule hits, ask d1 one follow-up question per rule
    and let code change the decision. Everything is logged in rec["gate"] (hits, follow-up answers, before/after), so later
    reviews can find the requests the gate changed. A failed follow-up keeps the decision and is logged as an error."""
    import gate_rules as g
    hits = g.hits(request)
    rec["gate"] = {"rules_sha": _sha_of(g.__file__), "hits": hits, "follow": None, "before": rec["final"], "after": rec["final"], "changed": False, "error": None}
    if not hits: return
    try:
        fq = {f"f_{h}": g.FOLLOW[h] for h in hits}
        body, ms = (d1_post or (lambda p: _post(D1_URL, p, {})))({"state": {"request": str(request)}, "questions": fq})
        follow = {n[2:]: a["noul"] for n, a in body["answers"].items()}
        after = rec["final"]
        for h in hits: after = g.decide(h, follow[h], after)
        rec["gate"].update({"follow": follow, "after": after, "changed": after != rec["final"], "ms": ms})
        if after != rec["final"]: rec["final"], rec["final_by"] = after, rec["final_by"] + "+gate"
    except (urllib.error.URLError, KeyError, ValueError, TypeError) as e:
        rec["gate"]["error"] = f"{type(e).__name__}: {str(e)[:120]}"

def _sha_of(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()[:12]

if __name__ == "__main__":
    args = sys.argv[1:]
    use_jev = "--no-jev" not in args
    text = " ".join(a for a in args if a != "--no-jev").strip()
    if not text:
        print(__doc__ or "Use: python3 -I hybrid_router.py [--no-jev] \"request\""); sys.exit(2)
    r = route(text, use_jev=use_jev)
    print(json.dumps({**{k: r[k] for k in ("final", "final_by", "escalated", "d1_decision", "jev_decision", "jev_error")}, "gate": r.get("gate")}, ensure_ascii=False))
    print(f"d1 P(change)={r['d1']['p_change']:.2f} P(count)={r['d1']['p_count']:.2f}" + (f" | Jev P(change)={r['jev']['p_change']:.2f}" if r["jev"] else ""))
