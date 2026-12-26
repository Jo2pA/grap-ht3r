# Stage AC: route requests (edit / count / read) with d1-2B on the mothership vs the keyword rules of lfm_run.classify. Criteria in PLAN.md.
# Rerun: python3 -I stage_ac.py   (ssh to the mothership; starts the on-demand d1.service, writes nothing there; results here)
import json, os, statistics, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lfm_run
H = lfm_run.H; HOST = "my-server.example"
D = json.load(open(os.path.join(H, "stage_ac_requests.json")))
QUESTIONS = {"route": {"type": "choice",
    "instructions": "A user gave this request to a coding assistant working in a project folder. What kind of work does the request ask for?",
    "criteria": {
        "edit": "The request asks to change the project: modify, add, delete, rename, move, create or fix code, text or settings in files.",
        "count": "The request asks to count files or lines, or to find the file with the most or fewest lines (the longest or shortest file), or the folder with the most files.",
        "read": "The request only asks a question that is answered by reading files (where something is, what a value is, what code does, list matches). Nothing is changed and no files or lines are counted."}}}
REMOTE = r'''
import json, sys, time, urllib.request, subprocess
def ready():
    try: return json.load(urllib.request.urlopen("http://127.0.0.1:18084/health", timeout=3)).get("status") == "ok"
    except Exception: return False
if not ready():
    subprocess.run(["systemctl", "--user", "start", "d1"], capture_output=True)
    t = time.time()
    while not ready():
        if time.time() - t > 180: print(json.dumps({"error": "d1 not ready"})); sys.exit(1)
        time.sleep(2)
job = json.load(sys.stdin); out = []
for q in job["requests"]:
    for k in range(job["repeat"]):
        body = json.dumps({"state": "Request:\n" + q, "questions": job["questions"]}, ensure_ascii=False).encode()
        t = time.time()
        try:
            r = json.load(urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:18084/v1/systemone", body, {"Content-Type": "application/json"}), timeout=300))
            a = (r.get("answers") or {}).get("route") or {}
            out.append({"q": q, "k": k, "choice": a.get("choice"), "probs": a.get("probabilities"), "sec": round(time.time() - t, 2), "usage": r.get("usage")})
        except Exception as e:
            out.append({"q": q, "k": k, "choice": None, "error": str(e)[:200], "sec": round(time.time() - t, 2)})
print(json.dumps(out, ensure_ascii=False))
'''
allreq = [(q, lab, "known") for q, lab in D["known"]] + [(q, lab, "new") for q, lab in D["new"]]
job = {"requests": [q for q, _, _ in allreq], "repeat": int(os.environ.get("AC_REPEAT", "3")), "questions": QUESTIONS}
t0 = time.time()
import base64   # fixed 21:43: json.dumps quoting broke the remote code (\n stayed literal); pass it base64-encoded
p = subprocess.run(["ssh", "-o", "ConnectTimeout=10", HOST, "python3 -I -c 'import base64;exec(base64.b64decode(\"" + base64.b64encode(REMOTE.encode()).decode() + "\"))'"], input=json.dumps(job, ensure_ascii=False), capture_output=True, text=True, timeout=7200)
if p.returncode != 0: print(p.stderr[-800:]); sys.exit(1)
res = json.loads(p.stdout.strip().splitlines()[-1])
by = {}
for x in res: by.setdefault(x["q"], []).append(x)
RULE_WORDS = lambda q: lfm_run.re.search(lfm_run.EDIT_WORDS, q, lfm_run.re.I) or lfm_run.re.search(lfm_run.COUNT_WORDS, q, lfm_run.re.I)
rows = []
for q, lab, grp in allreq:
    xs = by[q]; d1 = xs[0]["choice"]; rule = lfm_run.classify(q)
    hyb = rule if RULE_WORDS(q) else d1
    rows.append({"group": grp, "request": q, "label": lab, "rule": rule, "d1": d1, "hybrid": hyb, "d1_all": [x["choice"] for x in xs],
                 "probs": xs[0].get("probs"), "sec": [x["sec"] for x in xs], "error": xs[0].get("error")})
def score(grp, who): return sum(1 for r in rows if r["group"] == grp and r[who] == r["label"])
def danger(who): return sum(1 for r in rows if r["label"] != "edit" and r[who] == "edit")
secs = [s for r in rows for s in r["sec"]]
summary = {"stage": "stage_ac", "n_known": sum(r["group"] == "known" for r in rows), "n_new": sum(r["group"] == "new" for r in rows),
           **{f"{g}_{w}": score(g, w) for g in ("known", "new") for w in ("rule", "d1", "hybrid")},
           "danger_rule": danger("rule"), "danger_d1": danger("d1"), "danger_hybrid": danger("hybrid"),
           "d1_unstable": sum(1 for r in rows if len(set(r["d1_all"])) > 1), "errors": sum(1 for r in rows if r["error"]),
           "sec_median": statistics.median(secs), "sec_max": max(secs), "wall": round(time.time() - t0), "time": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
for r in rows:
    flag = "" if r["d1"] == r["label"] else "  <-- d1 WRONG"
    print(r["group"], r["label"], "rule=" + r["rule"], "d1=" + str(r["d1"]), r["d1_all"] if len(set(r["d1_all"])) > 1 else "", r["sec"][0], r["request"][:50] + flag)
print(summary)
json.dump({"summary": summary, "questions": QUESTIONS, "rows": rows}, open(os.path.join(H, "results", "stage_ac.json"), "w"), ensure_ascii=False, indent=1)
