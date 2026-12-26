#!/usr/bin/env python3
# One ad-hoc question to LFM3 as a Pi agent, same setup as stage AQ (guard_d1stop with handoff, d1 judges page text,
# answer_writer if LFM3 writes nothing). Logs (events, d1stop.jsonl, writer.json, done.json) go to results/ask/<label>/.
#   python3 -I ask_once.py LABEL "question"
import json, os, sys, time
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import stage_aq as aq, stage_al as al
if len(sys.argv) != 3: print("Use: ask_once.py LABEL QUESTION"); sys.exit(2)
label, q = sys.argv[1], sys.argv[2]
if not al.alive(8082) or not al.alive(8084): raise SystemExit("LFM3 (8082) and d1 (8084) must be running")
d = os.path.join(H, "results", "ask", label)
r, w = aq.one(q, d)
out = {"question": q, "time": time.strftime("%Y-%m-%d %H:%M %Z"), "seconds": r["seconds"], "n_tools": len(r["tools"]),
       "by": "writer" if w and not r["answer"].strip() else "lfm", "answer": aq.final(r, w)}
json.dump(out, open(os.path.join(d, "ask.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps(out, ensure_ascii=False, indent=1))
