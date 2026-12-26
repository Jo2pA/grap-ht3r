#!/usr/bin/env python3
# Stage CV (PLAN.md) trial items (b), (c), (d) and the record-only Y4-2 case: call ask_lfm.judge directly on recorded diffs of stage Z.
#   cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_cv/unit_judge.py   -> results/stage_cv/unit_judge.json   (4 Jev sends, 3 Opus calls, 9 LFM3 calls)
import importlib.util, json, os
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(H))
s = importlib.util.spec_from_file_location("ask_lfm", os.path.expanduser("~/.claude/skills/ask-lfm/ask_lfm.py")); A = importlib.util.module_from_spec(s); s.loader.exec_module(A)
z = {(r["case"], r["run"]): r for r in json.load(open(os.path.join(ROOT, "results", "stage_z.json")))["rows"]}
N1 = "src/textutil.py の関数 slugify を、新しいファイル src/slug.py に移して。src/report.py は slug から import して使うように直すこと。"
Y2 = "src/settings.py の DEBUG を削除して、代わりに VERBOSE = True を追加して。"
Y4 = "src/utils.py と src/app.py にある TODO コメントの行を、両方とも削除して。"
out = {}
def run(name, passed, *a, **k):
    rec = {}; why = A.judge(*a, rec, **k); out[name] = {"rec": rec, "why": why, "pass": passed(rec, why)}
    json.dump(out, open(os.path.join(H, "unit_judge.json"), "w"), ensure_ascii=False, indent=1); print(name, json.dumps(out[name], ensure_ascii=False), flush=True)
both = lambda rec: len(rec.get("review_votes", [])) == 3 and "jev_does_all" in rec
run("b copied-not-moved (N1-1): Opus must escalate", lambda rec, why: rec.get("judge") == "opus" and rec.get("opus_verdict") == "escalate" and both(rec), N1, z[("N1", 1)]["diff"])
run("c Opus binary missing: back to the stage CU rule", lambda rec, why: rec.get("judge") == "jev" and bool(rec.get("opus_fallback")) and why is None, Y2, z[("Y2", 1)]["diff"], opus_bin="/nonexistent/claude")
run("record only: blank lines left (Y4-2), truth = wrong", lambda rec, why: None, Y4, z[("Y4", 2)]["diff"])
os.environ["ASK_LFM_TODAY"] = "2026-12-11"
run("d after the interim (2026-12-11): Jev only", lambda rec, why: rec.get("judge") == "jev" and "review_votes" not in rec and "opus_verdict" not in rec and "opus_sec" not in rec, Y2, z[("Y2", 1)]["diff"])
os.environ["ASK_LFM_TODAY"] = "2026-12-10"; print("interim active on 2026-12-10:", A.interim_active())
