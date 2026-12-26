#!/usr/bin/env python3
# Stage BH (PLAN.md): Opus's rule split into 3 d1 questions per tag (input / output / is-a-task), combined by a code table.
#   python3 -I stage_bh.py    -> results/stage_bh/bh.json, d1_calls.jsonl
import json, os, sys, time, urllib.request
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import stage_at as at, stage_bb as bb, stage_bc as bc, stage_be as be
OUT = os.path.join(H, "results", "stage_bh")
Q = {"in": ('Do the tools named by the tag "{t}" take as input the kind of thing that `request` gives?',
            "They start from the same kind of input as the request, such as the same kind of file or data.",
            "They start from a different kind of input, or the tag does not tell what goes in."),
     "out": ('Do the tools named by the tag "{t}" produce the kind of thing that `request` wants?',
             "They produce the same kind of result the request wants.",
             "They produce a different kind of result, or the tag does not tell what comes out."),
     "kind": ('Is "{t}" the name of a task, that is, something that is done?',
              "The tag names an activity or a task.",
              "The tag names a field of study, a product, model or company, a platform, a file format, or a general word.")}

def ask(request, tags, log):
    qs = {f"{n}_{i}": {"type": "noul", "instructions": q[0].format(t=t), "criteria": {"true": q[1], "false": q[2]}} for i, t in enumerate(tags) for n, q in Q.items()}
    body = {"state": {"request": request}, "questions": qs}; t0 = time.monotonic()
    with urllib.request.urlopen(urllib.request.Request(bb.D1, json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=60) as r: d = json.load(r)
    ms = int((time.monotonic() - t0) * 1000); log.write(json.dumps({"time": bb.now(), "body": body, "answers": d["answers"], "ms": ms}, ensure_ascii=False) + "\n")
    return [{n: d["answers"][f"{n}_{i}"]["noul"] for n in Q} for i in range(len(tags))], ms

def main():
    os.makedirs(OUT, exist_ok=True); top10 = {k: [t for t, _ in v["top10"]] for k, v in json.load(open(os.path.join(bc.OUT, "bc.json")))["runs"].items()}
    cases = [(f"{k}-ある", k, top10[k][:5], "ある") for k in "IVCP"] + [(f"{k}-無い", k, top10[k][:5], "無い") for k in "MF"]
    cases += [(f"{k}-模擬", k, [t for t in top10[k] if t not in be.REMOVE[k]][:5], "無い") for k in "IVCP"]
    log = open(os.path.join(OUT, "d1_calls.jsonl"), "a", encoding="utf-8"); rows, ok = [], 0
    for name, k, tags, truth in cases:
        ps, ms = ask(at.Q[k], tags, log)
        state = ["通る" if all(p[n] >= 0.7 for n in Q) else "落ちる" if any(p[n] < 0.3 for n in Q) else "未定" for p in ps]
        passing = [i for i, s in enumerate(state) if s == "通る"]
        verdict = "ある" if passing else "無い" if all(s == "落ちる" for s in state) else "保留"
        pick = tags[max(passing, key=lambda i: ps[i]["in"] * ps[i]["out"] * ps[i]["kind"])] if passing else None
        right = (verdict == "ある" and pick in bc.STRICT[k]) if truth == "ある" else verdict == "無い"
        ok += right; rows.append({"case": name, "tags": tags, "p": [{n: round(v, 3) for n, v in p.items()} for p in ps], "state": state, "verdict": verdict, "pick": pick, "right": right, "ms": ms})
        print(f"{name}: {verdict} pick {pick} ({'OK' if right else 'NG'}) | " + "; ".join(f"{t} in{p['in']:.2f} out{p['out']:.2f} kind{p['kind']:.2f} {s}" for t, p, s in zip(tags, ps, state)), flush=True)
    read = "見分けられる" if ok >= 8 else "見分けられない" if ok <= 5 else "保留"
    json.dump({"time": bb.now(), "cases": rows, "correct": ok, "reading": read}, open(os.path.join(OUT, "bh.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps({"correct": ok, "of": len(cases), "reading": read}, ensure_ascii=False))

if __name__ == "__main__": main()
