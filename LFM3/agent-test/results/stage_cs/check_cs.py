#!/usr/bin/env python3
# Stage CS: check the trial runs with stage Y's checkers (y2 on the PiUI copy, n1 on luna_ws).  python3 -I results/stage_cs/check_cs.py
import json, os, importlib.util
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(H))
s = importlib.util.spec_from_file_location("stage_y", os.path.join(ROOT, "stage_y.py")); SY = importlib.util.module_from_spec(s); s.loader.exec_module(SY)
def rec(name):
    t = open(os.path.join(H, f"run_{name}.txt")).read(); return json.loads(t[: t.index("\n}\n") + 2])
y2, n1 = rec("y2"), rec("n1a")
print("y2 (PiUI copy, gate", y2["gate"] + "):", SY.y2(os.path.join(y2["run_dir"], "ws")))
print("n1 (luna_ws, gate", n1["gate"] + "):", SY.n1(n1["luna_ws"]))
print("n1 LFM3 only (PiUI copy):", SY.n1(os.path.join(n1["run_dir"], "ws")))
print("luna_meta:", sorted(os.listdir(os.path.join(n1["run_dir"], "luna_meta"))))
print("luna_ws files:", sorted(os.path.relpath(os.path.join(d, f), n1["luna_ws"]) for d, _, fs in os.walk(n1["luna_ws"]) for f in fs if "__pycache__" not in d))
