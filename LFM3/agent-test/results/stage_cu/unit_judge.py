#!/usr/bin/env python3
# Stage CU (PLAN.md) trial items (b) and (c): call ask_lfm.judge directly.
#   cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_cu/unit_judge.py   -> results/stage_cu/unit_judge.json
# (b) a recorded "copied, not moved" diff (stage Z, N1 run 1) must escalate through Jev (1 real send).
# (c) with an unreachable Jev URL and a dummy key (the real key is not used), the judge must fall back to LFM3 x3.
import importlib.util, json, os
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(H))
s = importlib.util.spec_from_file_location("ask_lfm", os.path.expanduser("~/.claude/skills/ask-lfm/ask_lfm.py")); A = importlib.util.module_from_spec(s); s.loader.exec_module(A)
z = {(r["case"], r["run"]): r for r in json.load(open(os.path.join(ROOT, "results", "stage_z.json")))["rows"]}
N1 = "src/textutil.py の関数 slugify を、新しいファイル src/slug.py に移して。src/report.py は slug から import して使うように直すこと。"
Y2 = "src/settings.py の DEBUG を削除して、代わりに VERBOSE = True を追加して。"
out = {}
rec = {}; why = A.judge(N1, z[("N1", 1)]["diff"], rec); out["b"] = {"rec": rec, "why": why, "pass": rec.get("judge") == "jev" and why is not None}
rec = {}; why = A.judge(Y2, z[("Y2", 1)]["diff"], rec, url="http://127.0.0.1:9/none", key="dummy-not-a-real-key"); out["c"] = {"rec": rec, "why": why, "pass": rec.get("judge") == "lfm3" and bool(rec.get("judge_fallback")) and len(rec.get("review_votes", [])) == 3}
json.dump(out, open(os.path.join(H, "unit_judge.json"), "w"), ensure_ascii=False, indent=1); print(json.dumps(out, ensure_ascii=False, indent=1))
