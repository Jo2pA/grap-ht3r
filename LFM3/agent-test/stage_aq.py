#!/usr/bin/env python3
# Stage AQ (PLAN.md): as stage AN, but d1 judges only web_fetch/wiki_read/read results.
# Stage AN was: the d1 stop with handoff -- once d1 says the material is enough (or past budget 30), the next tool call
# ends the run, and if LFM3 wrote nothing, code (answer_writer.py) writes the answer with a tools-free call. Same questions and
# counts as stage AM; A and B are AM's saved runs. LFM3 on 8082 and d1 on 8084. Criteria were fixed before running.
#   python3 -I stage_aq.py run      Wan x4 + stage AJ1's 6 questions x2 (condition D)
#   python3 -I stage_aq.py score    table from saved runs (final answer = LFM3's own, else the writer's)
import json, os, sys, time
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
os.environ["D1STOP_HANDOFF"] = "1"   # read by guard_d1stop.js through stage_am.run_pi's env
os.environ["D1STOP_JUDGE_TOOLS"] = "web_fetch,wiki_read,read"   # stage AQ: d1 judges page text only, not search snippets
import stage_am as am, stage_aj as aj, stage_al as al, answer_writer as aw
OUT = os.path.join(H, "results", "stage_aq")

def one(prompt, d):
    r = am.run_pi("B", prompt, d)
    wp = os.path.join(d, "writer.json")
    if not r["answer"].strip() and not os.path.exists(wp): aw.write(d, request=prompt)
    w = json.load(open(wp)) if os.path.exists(wp) else None
    return r, w

def final(r, w): return r["answer"] if r["answer"].strip() else (w or {}).get("answer", "")

def run_all():
    if not al.alive(8082) or not al.alive(8084): raise SystemExit("LFM3 (8082) and d1 (8084) must be running")
    for rep in (1, 2, 3, 4):
        d = os.path.join(OUT, "wan", f"D-r{rep}"); r, w = one(al.WAN, d)
        print("D wan", rep, f"{r['seconds']}s", len(r["tools"]), "tools", am.stop_info(d), "writer" if w else "lfm", "|", final(r, w)[:100].replace("\n", " "), flush=True)
    for qi, q in enumerate(aj.AJ1_Q):
        for rep in (1, 2):
            d = os.path.join(OUT, "aj1", f"D-q{qi + 1}-r{rep}"); r, w = one(q + aj.AJ1_SUFFIX, d)
            print("D aj1", f"q{qi + 1} r{rep}", f"{r['seconds']}s", len(r["tools"]), "tools", am.stop_info(d), "writer" if w else "lfm", "|", final(r, w)[:100].replace("\n", " "), flush=True)

def score():
    rows = []
    for kind, labels in (("wan", [f"D-r{i}" for i in (1, 2, 3, 4)]), ("aj1", [f"D-q{q}-r{r}" for q in range(1, 7) for r in (1, 2)])):
        for lb in labels:
            d = os.path.join(OUT, kind, lb); p = os.path.join(d, "done.json")
            if not os.path.exists(p): continue
            r = json.load(open(p)); wp = os.path.join(d, "writer.json"); w = json.load(open(wp)) if os.path.exists(wp) else None
            ans = final(r, w)
            rows.append({"kind": kind, "label": lb, "empty": not ans.strip(), "by": "writer" if w else "lfm", "writer_error": (w or {}).get("error"),
                         "n_tools": len(r["tools"]), "seconds": r["seconds"], "timed_out": r["timed_out"], "stop": am.stop_info(d),
                         "materials": len((w or {}).get("materials", [])), "answer": ans})
    summ = {k: {"n": len(rs), "empty": sum(x["empty"] for x in rs), "by_writer": sum(x["by"] == "writer" for x in rs),
                "tool_calls_mean": round(sum(x["n_tools"] for x in rs) / max(1, len(rs)), 1), "seconds_mean": round(sum(x["seconds"] for x in rs) / max(1, len(rs)), 1)}
            for k in ("wan", "aj1") for rs in [[x for x in rows if x["kind"] == k]]}
    json.dump({"rows": rows, "summary": summ, "time": time.strftime("%Y-%m-%d %H:%M %Z")}, open(os.path.join(OUT, "aq.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(summ, ensure_ascii=False, indent=1))

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    if what == "run": run_all(); score()
    elif what == "score": score()
    else: print("Use: stage_aq.py run|score"); sys.exit(2)
