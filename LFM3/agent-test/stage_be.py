#!/usr/bin/env python3
# Stage BE (PLAN.md): can d1 tell "the right tag is not in the list"? A stricter question on the top-5 tags of stage BC.
#   python3 -I stage_be.py    -> results/stage_be/be.json, d1_calls.jsonl
import json, os, sys, time, urllib.request
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import stage_at as at, stage_bb as bb, stage_bc as bc
OUT = os.path.join(H, "results", "stage_be")
REMOVE = {k: set(bc.STRICT[k]) | set(bc.BROAD.get(k, [])) for k in at.Q}; REMOVE["C"].add("SpeechToSpeech")

def ask(request, terms, log):
    qs = {f"t{i}": {"type": "noul", "instructions": f'Does the tag "{t}" name the task that `request` asks for, with the same kind of input and the same kind of output?',
                    "criteria": {"true": "A tool in this field takes the kind of thing the request gives and produces the kind of thing the request wants.",
                                 "false": "The tag names a broader area, a neighbouring task, a tool or platform, or a general word, not this task itself."}}
          for i, t in enumerate(terms)}
    body = {"state": {"request": request}, "questions": qs}; t0 = time.monotonic()
    req = urllib.request.Request(bb.D1, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r: d = json.load(r)
    ms = int((time.monotonic() - t0) * 1000)
    log.write(json.dumps({"time": bb.now(), "body": body, "answers": d.get("answers"), "ms": ms}, ensure_ascii=False) + "\n")
    return [d["answers"][f"t{i}"]["noul"] for i in range(len(terms))], ms

def main():
    os.makedirs(OUT, exist_ok=True); top10 = {k: [t for t, _ in v["top10"]] for k, v in json.load(open(os.path.join(bc.OUT, "bc.json")))["runs"].items()}
    cases = []
    for k in "IVCP": cases.append((f"{k}-ある", k, top10[k][:5], "ある"))
    for k in "MF": cases.append((f"{k}-無い", k, top10[k][:5], "無い"))
    for k in "IVCP": cases.append((f"{k}-模擬", k, [t for t in top10[k] if t not in REMOVE[k]][:5], "無い"))
    log = open(os.path.join(OUT, "d1_calls.jsonl"), "a", encoding="utf-8"); rows, ok = [], 0
    for name, k, terms, truth in cases:
        ps, ms = ask(at.Q[k], terms, log); best = max(range(len(ps)), key=lambda i: ps[i]); mx = ps[best]
        verdict = "ある" if mx >= 0.7 else "無い" if mx < 0.3 else "保留"
        right = (verdict == "ある" and terms[best] in bc.STRICT[k]) if truth == "ある" else verdict == "無い"
        ok += right; rows.append({"case": name, "terms": terms, "p": [round(p, 3) for p in ps], "verdict": verdict, "pick": terms[best] if verdict == "ある" else None, "right": right, "ms": ms})
        print(f"{name}: {verdict} ({'OK' if right else 'NG'}) max {mx:.3f} {terms[best]} | " + ", ".join(f"{t} {p:.2f}" for t, p in zip(terms, ps)), flush=True)
    read = "見分けられる" if ok >= 8 else "見分けられない" if ok <= 5 else "保留"
    json.dump({"time": bb.now(), "cases": rows, "correct": ok, "reading": read}, open(os.path.join(OUT, "be.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps({"correct": ok, "of": len(cases), "reading": read}, ensure_ascii=False))

if __name__ == "__main__": main()
