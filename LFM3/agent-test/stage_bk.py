#!/usr/bin/env python3
# Stage BK (PLAN.md): stage BJ's judging, with the task tags' input/output/gloss replaced by Opus's finer rewrite
# (results/stage_bk/ann_t*.json). Writes results/stage_bk/bj.json -> renamed bk.json, and d1_calls.jsonl.
#   python3 -I stage_bk.py
import glob, json, os, sys
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import stage_bj as bj
OUT = os.path.join(H, "results", "stage_bk")

def load_ann():
    ann = bj.load_ann(); n = 0
    for f in sorted(glob.glob(os.path.join(OUT, "ann_t*.json"))):
        for e in json.load(open(f, encoding="utf-8")):
            if ann.get(e["tag"], {}).get("kind") == "task":
                ann[e["tag"]] = {**ann[e["tag"]], **{k: e.get(k, "") for k in ("input", "output", "gloss")}}; n += 1
    print("replaced", n, flush=True); return ann

if __name__ == "__main__":
    bj.main(out=OUT, loader=load_ann); os.replace(os.path.join(OUT, "bj.json"), os.path.join(OUT, "bk.json"))
