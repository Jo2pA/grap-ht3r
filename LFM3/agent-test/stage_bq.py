#!/usr/bin/env python3
# Stage BQ (PLAN.md): polish the edit Verifier with Claude's judgements.
#   python3 -I stage_bq.py collect    LFM3 edits each task of results/stage_bq/tasks.json through PiUI (ask_lfm.py --edit);
#                                     ledger -> verifier_log/edits.jsonl, judge packets -> results/stage_bq/packets/
#   python3 -I stage_bq.py compare    v1 (and edit_verifier.py rules, if present) vs Claude labels (labels.json) and,
#                                     for the held-out ids, the user's labels (user_labels.json)
import importlib, json, os, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
OUT = os.path.join(H, "results", "stage_bq")
R = os.environ.get("BQ_ROUND", "1"); SUF = "" if R == "1" else R   # round 2 (2026-11-18): harder tasks, files with suffix 2
LEDGER = os.path.join(H, "verifier_log", f"edits{SUF}.jsonl"); PACK = os.path.join(OUT, f"packets{SUF}")
WS = {"b": os.path.join(H, "stage_b_ws"), "t": os.path.join(H, "stage_t_ws"), "h": os.path.join(H, "stage_bq2_ws")}
ASK = os.path.expanduser("~/.claude/skills/ask-lfm/ask_lfm.py")

def collect():
    tasks = json.load(open(os.path.join(OUT, f"tasks{SUF}.json"), encoding="utf-8")); os.makedirs(os.path.dirname(LEDGER), exist_ok=True)
    done = {json.loads(l)["id"] for l in open(LEDGER, encoding="utf-8")} if os.path.exists(LEDGER) else set()
    os.makedirs(PACK, exist_ok=True)
    for tid, w, req in tasks:
        if tid in done: continue
        p = subprocess.run([sys.executable, "-I", ASK, WS[w], req, "--edit"], capture_output=True, text=True, timeout=1500)
        head = p.stdout.split("---- diff")[0]
        try: r = json.loads(head)
        except Exception: r = {"error": "unreadable output: " + (p.stdout + p.stderr)[-300:]}
        run_dir = r.get("run_dir"); diff = ""
        if run_dir and os.path.exists(os.path.join(run_dir, "edit-diff.txt")): diff = open(os.path.join(run_dir, "edit-diff.txt"), encoding="utf-8").read()
        rec = {"id": tid, "workspace": w, "request": req, "run_dir": run_dir, "status": r.get("status"), "error": r.get("error"),
               "v1": r.get("edit_status"), "v1_reason": r.get("edit_reason"), "changed": r.get("changed"), "answer": r.get("answer"), "sec": r.get("sec")}
        open(LEDGER, "a", encoding="utf-8").write(json.dumps(rec, ensure_ascii=False) + "\n")
        # judge packet: request + original files + the diff; no Verifier rules, no v1 verdict
        files = {}
        for root, _, fs in os.walk(WS[w]):
            for f in fs:
                if "__pycache__" in root: continue
                q = os.path.join(root, f); files[os.path.relpath(q, WS[w])] = open(q, encoding="utf-8").read()
        json.dump({"id": tid, "request": req, "original_files": files, "diff_copy_vs_original": diff or "(no file changed)"},
                  open(os.path.join(PACK, f"{tid}.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(tid, rec["status"], rec["v1"], [c["file"] for c in rec["changed"] or []], rec["sec"], rec["error"] or "", flush=True)

def compare():
    rows = [json.loads(l) for l in open(LEDGER, encoding="utf-8")]
    hold = set(json.load(open(os.path.join(OUT, f"split{SUF}.json")))["holdout"])
    claude = {k: v["label"] for k, v in json.load(open(os.path.join(OUT, f"labels{SUF}.json"), encoding="utf-8")).items()}
    user = json.load(open(os.path.join(OUT, f"user_labels{SUF}.json"), encoding="utf-8")) if os.path.exists(os.path.join(OUT, f"user_labels{SUF}.json")) else {}
    rules = None
    if os.path.exists(os.path.join(H, "edit_verifier.py")): rules = importlib.import_module("edit_verifier")
    out = {"train": {}, "holdout": {}}
    for r in rows:
        v2 = rules.verdict(r, json.load(open(os.path.join(PACK, f"{r['id']}.json"), encoding="utf-8"))) if rules else None
        row = {"v1": r["v1"], "v2": v2, "claude": claude.get(r["id"]), "user": user.get(r["id"])}
        out["holdout" if r["id"] in hold else "train"][r["id"]] = row
    def tally(part, truth):
        t = {"n": 0}
        for v in ("v1", "v2"):
            t[v] = {"agree": 0, "miss": 0, "false_alarm": 0}
        for row in out[part].values():
            gold = row[truth]
            if gold not in ("correct", "wrong"): continue
            t["n"] += 1
            for v in ("v1", "v2"):
                if row[v] is None: continue
                ok = row[v] == "ok"
                if ok == (gold == "correct"): t[v]["agree"] += 1
                elif ok: t[v]["miss"] += 1
                else: t[v]["false_alarm"] += 1
        return t
    res = {"train_vs_claude": tally("train", "claude"), "holdout_vs_user": tally("holdout", "user"), "holdout_vs_claude": tally("holdout", "claude"),
           "claude_vs_user_holdout": sum(1 for r in out["holdout"].values() if r["user"] and r["claude"] == r["user"]), "rows": out}
    json.dump(res, open(os.path.join(OUT, f"compare{SUF}.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in res.items() if k != "rows"}, ensure_ascii=False, indent=1))
    for part in ("train", "holdout"):
        for k, r in out[part].items():
            if r["claude"] and (r["v1"] == "ok") != (r["claude"] == "correct"): print(" ", part, k, r)

if __name__ == "__main__":
    {"collect": collect, "compare": compare}.get((sys.argv[1:] or [""])[0], lambda: print("Use: stage_bq.py collect|compare"))()
