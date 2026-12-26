#!/usr/bin/env python3
# Stage BJ (PLAN.md): Opus wrote each tag's kind/input/output/gloss once (results/stage_bj/ann_b*.json, tag names only);
# d1 (8084) now only checks the request against that description. kind is checked in code.
#   python3 -I stage_bj.py    -> results/stage_bj/bj.json, d1_calls.jsonl
import glob, json, os, sys, time, urllib.request
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import stage_at as at, stage_bb as bb, stage_bc as bc, stage_be as be
OUT = os.path.join(H, "results", "stage_bj")
Q = {"in": ("Is `tag.input` the same kind of thing that `request` gives?", "The request gives that kind of thing.", "The request gives a different kind of thing."),
     "out": ("Is `tag.output` the same kind of thing that `request` wants?", "The request wants that kind of result.", "The request wants a different kind of result.")}

def load_ann():
    ann = {}
    for f in sorted(glob.glob(os.path.join(OUT, "ann_b*.json"))):
        for e in json.load(open(f, encoding="utf-8")): ann[e["tag"]] = e
    return ann

def ask(request, tag, a, log):
    body = {"state": {"request": request, "tag": {"name": tag, "input": a.get("input", ""), "output": a.get("output", ""), "gloss": a.get("gloss", "")}},
            "questions": {n: {"type": "noul", "instructions": q[0], "criteria": {"true": q[1], "false": q[2]}} for n, q in Q.items()}}
    t0 = time.monotonic()
    with urllib.request.urlopen(urllib.request.Request(bb.D1, json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=60) as r: d = json.load(r)
    log.write(json.dumps({"time": bb.now(), "body": body, "answers": d["answers"], "ms": int((time.monotonic() - t0) * 1000)}, ensure_ascii=False) + "\n")
    return {n: d["answers"][n]["noul"] for n in Q}

def main(out=OUT, loader=None):  # out/loader added 2026-11-18 for stage BK; defaults keep stage BJ unchanged
    ann = (loader or load_ann)(); missing = [t for t in bc.TAGS if t not in ann]
    kinds = {}
    for e in ann.values(): kinds[e.get("kind")] = kinds.get(e.get("kind"), 0) + 1
    print("annotated", len(ann), "missing", len(missing), "kinds", kinds, flush=True)
    top10 = {k: [t for t, _ in v["top10"]] for k, v in json.load(open(os.path.join(bc.OUT, "bc.json")))["runs"].items()}
    cases = [(f"{k}-ある", k, top10[k][:5], "ある") for k in "IVCP"] + [(f"{k}-無い", k, top10[k][:5], "無い") for k in "MF"]
    cases += [(f"{k}-模擬", k, [t for t in top10[k] if t not in be.REMOVE[k]][:5], "無い") for k in "IVCP"]
    log = open(os.path.join(out, "d1_calls.jsonl"), "a", encoding="utf-8"); rows, ok = [], 0
    for name, k, tags, truth in cases:
        det = []
        for t in tags:
            a = ann.get(t, {}); kind = a.get("kind", "missing")
            if kind != "task": det.append((t, kind, None, "落ちる")); continue
            p = ask(at.Q[k], t, a, log)
            s = "通る" if all(v >= 0.7 for v in p.values()) else "落ちる" if any(v < 0.3 for v in p.values()) else "未定"
            det.append((t, kind, p, s))
        passing = [d for d in det if d[3] == "通る"]
        verdict = "ある" if passing else "無い" if all(d[3] == "落ちる" for d in det) else "保留"
        pick = max(passing, key=lambda d: d[2]["in"] * d[2]["out"])[0] if passing else None
        right = (verdict == "ある" and pick in bc.STRICT[k]) if truth == "ある" else verdict == "無い"
        ok += right; rows.append({"case": name, "verdict": verdict, "pick": pick, "right": right,
                                  "tags": [{"tag": t, "kind": kd, "ann": ann.get(t), "p": p and {n: round(v, 3) for n, v in p.items()}, "state": s} for t, kd, p, s in det]})
        print(f"{name}: {verdict} pick {pick} ({'OK' if right else 'NG'}) | " + "; ".join(
            f"{t}[{kd}]" + (f" in{p['in']:.2f} out{p['out']:.2f}" if p else "") + f" {s}" for t, kd, p, s in det), flush=True)
    read = "見分けられる" if ok >= 8 else "見分けられない" if ok <= 5 else "保留"
    json.dump({"time": bb.now(), "annotated": len(ann), "missing": missing, "kinds": kinds, "cases": rows, "correct": ok, "reading": read},
              open(os.path.join(out, "bj.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps({"correct": ok, "of": len(cases), "reading": read}, ensure_ascii=False))

if __name__ == "__main__": main()
