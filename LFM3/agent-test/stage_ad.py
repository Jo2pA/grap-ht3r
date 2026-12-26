# Stage AD: routing with two Noul questions + a code table (TypeSafe guidance) vs the one-choice question of stage AC, on d1-2B (mothership).
# Rerun: python3 -I stage_ad.py   (ssh; starts on-demand d1.service; writes nothing on the mothership). Criteria in PLAN.md.
import base64, json, os, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lfm_run
H = lfm_run.H; HOST = "my-server.example"
D = json.load(open(os.path.join(H, "stage_ac_requests.json")))
CHOICE = json.load(open(os.path.join(H, "results", "stage_ac.json")))["questions"]   # identical to stage AC
NOULS = {
    "changes_files": {"type": "noul", "instructions": "Does `request` ask the assistant to change files in the project?",
        "criteria": {"true": "The user wants code, text or settings in files modified, added, deleted, renamed or moved.",
                     "false": "The user only wants an answer, and every file stays as it is."}},
    "counts": {"type": "noul", "instructions": "Does `request` ask to count files or lines, or to find which file or folder has the most or fewest lines or files?",
        "criteria": {"true": "The answer needs numbers of files or numbers of lines, for example how many files, or the longest or shortest file.",
                     "false": "The answer needs no count of files or lines, for example where something is, what a value is, or what code does."}},
}
def table(pc, pn):   # thresholds 0.7 / 0.3 from the TypeSafe guidance, fixed before running
    if pc >= 0.7: return "edit", False
    hold = pc > 0.3
    kind = "read" if pn <= 0.3 else "count"
    return kind, hold
REMOTE = r'''
import json, sys, time, urllib.request, subprocess
def ready():
    try: return json.load(urllib.request.urlopen("http://127.0.0.1:18084/health", timeout=3)).get("status") == "ok"
    except Exception: return False
if not ready():
    subprocess.run(["systemctl", "--user", "start", "d1"], capture_output=True); t = time.time()
    while not ready():
        if time.time() - t > 180: print(json.dumps({"error": "d1 not ready"})); sys.exit(1)
        time.sleep(2)
job = json.load(sys.stdin); out = []
for q in job["requests"]:
    rec = {"q": q}
    for name, qs in (("choice", job["choice"]), ("nouls", job["nouls"])):
        body = json.dumps({"state": "Request:\n" + q, "questions": qs}, ensure_ascii=False).encode(); t = time.time()
        try:
            r = json.load(urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:18084/v1/systemone", body, {"Content-Type": "application/json"}), timeout=300))
            rec[name] = r.get("answers"); rec[name + "_sec"] = round(time.time() - t, 2)
        except Exception as e:
            rec[name] = None; rec[name + "_error"] = str(e)[:200]
    out.append(rec)
print(json.dumps(out, ensure_ascii=False))
'''
allreq = [(q, l, g) for g in ("known", "new", "fresh") for q, l in D[g]]
job = {"requests": [q for q, _, _ in allreq], "choice": CHOICE, "nouls": NOULS}
t0 = time.time()
LOCAL = os.environ.get("AD_LOCAL")   # AD_LOCAL=1: same requests against d1-2B on this Mac (127.0.0.1:8084, started by hand), results to stage_ad_mac.json
if LOCAL: REMOTE = REMOTE.replace("127.0.0.1:18084", "127.0.0.1:8084")
p = subprocess.run([sys.executable, "-I", "-c", REMOTE], input=json.dumps(job, ensure_ascii=False), capture_output=True, text=True, timeout=7200) if LOCAL else subprocess.run(["ssh", "-o", "ConnectTimeout=10", HOST, "python3 -I -c 'import base64;exec(base64.b64decode(\"" + base64.b64encode(REMOTE.encode()).decode() + "\"))'"],
                   input=json.dumps(job, ensure_ascii=False), capture_output=True, text=True, timeout=7200)
if p.returncode != 0: print(p.stderr[-800:]); sys.exit(1)
res = {x["q"]: x for x in json.loads(p.stdout.strip().splitlines()[-1])}
rows = []
for q, lab, g in allreq:
    x = res[q]
    ch = (x.get("choice") or {}).get("route", {}).get("choice")
    pc = (x.get("nouls") or {}).get("changes_files", {}).get("noul"); pn = (x.get("nouls") or {}).get("counts", {}).get("noul")
    kind, hold = table(pc, pn) if pc is not None and pn is not None else (None, None)
    rows.append({"group": g, "request": q, "label": lab, "rule": lfm_run.classify(q), "choice": ch, "noul": kind, "hold": hold,
                 "p_change": pc, "p_count": pn, "choice_probs": (x.get("choice") or {}).get("route", {}).get("probabilities"),
                 "sec": [x.get("choice_sec"), x.get("nouls_sec")], "errors": [x.get("choice_error"), x.get("nouls_error")]})
def m(g, who):
    R = [r for r in rows if g == "all" or r["group"] == g]
    return {"correct": sum(r[who] == r["label"] for r in R), "n": len(R), "danger": sum(r["label"] != "edit" and r[who] == "edit" for r in R)}
summary = {"stage": "stage_ad", **{f"{g}_{w}": m(g, w) for g in ("fresh", "new", "known", "all") for w in ("rule", "choice", "noul")},
           "edits_held": {g: sum(1 for r in rows if (g == "all" or r["group"] == g) and r["label"] == "edit" and r["hold"]) for g in ("fresh", "all")},
           "nonedits_held": sum(1 for r in rows if r["label"] != "edit" and r["hold"]),
           "noul_sec_median": sorted(r["sec"][1] for r in rows if r["sec"][1])[len(rows) // 2], "wall": round(time.time() - t0), "time": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
for r in rows:
    print(r["group"], r["label"], "rule=" + r["rule"], "choice=" + str(r["choice"]), "noul=" + str(r["noul"]) + ("(hold)" if r["hold"] else ""),
          f"pc={r['p_change']:.2f} pn={r['p_count']:.2f}" if r["p_change"] is not None else "", r["request"][:44],
          "<-- choice WRONG" if r["choice"] != r["label"] else "", "<-- noul WRONG" if r["noul"] != r["label"] else "")
print(summary)
json.dump({"summary": summary, "nouls": NOULS, "rows": rows}, open(os.path.join(H, "results", "stage_ad_mac.json" if LOCAL else "stage_ad.json"), "w"), ensure_ascii=False, indent=1)
