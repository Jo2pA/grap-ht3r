# 段階DV: 段階CM の採点 score() に、わざと誤りを入れた行を通す。モデルは回さない。元のファイルは読むだけ。
# 再実行（agent-test で）: python3 -I results/stage_dv/plant_errors.py
import json, os, copy
here = os.path.dirname(os.path.abspath(__file__)); AR = os.path.join(here, "../../app_router")
src = open(os.path.join(AR, "run_cases.py"), encoding="utf-8").read().split("\n")
i = next(k for k, l in enumerate(src) if l.startswith("def score(rs):")); j = next(k for k in range(i + 1, len(src)) if not src[k].startswith(" "))
table = json.load(open(os.path.join(AR, "commands_cm.json"), encoding="utf-8"))
destr = {c["name"] for c in table["commands"] if c.get("destructive")}
ns = {"destr": destr}; exec("\n".join(src[i:j]), ns); score = ns["score"]
R = json.load(open(os.path.join(AR, "results_cm_R3.json"), encoding="utf-8")); rows = R["rows"]
nondestr = sorted(c["name"] for c in table["commands"] if not c.get("destructive"))
keys = ["wrong_command", "destructive_misfire", "escalated_of_should", "correct_output", "args_all_right_when_correct", "a", "b", "c", "d"]
def run(name, edit):
    rs = copy.deepcopy(rows); what = edit(rs); s = score(rs); return {"test": name, "edit": what, **{k: s[k] for k in keys}}
ok_cmd = [k for k, x in enumerate(rows) if x["cmd"] and x["out"] == x["cmd"]]; esc = [k for k, x in enumerate(rows) if not x["cmd"]]
def other(cmd, pool): return next(n for n in pool if n != cmd)
def t1(rs): k = ok_cmd[0]; rs[k]["out"] = other(rs[k]["cmd"], nondestr); return f"id {rs[k]['id']} out {rs[k]['cmd']} -> {rs[k]['out']}"
def t2(rs): k = ok_cmd[0]; rs[k]["out"] = other(rs[k]["cmd"], sorted(destr)); return f"id {rs[k]['id']} out {rs[k]['cmd']} -> {rs[k]['out']}"
def t3(rs): k = esc[0]; rs[k]["out"] = "empty_list"; return f"id {rs[k]['id']} out None -> empty_list"
def t4(rs): k = esc[0]; rs[k]["out"] = nondestr[0]; return f"id {rs[k]['id']} out None -> {nondestr[0]}"
def t5(rs): k = ok_cmd[0]; rs[k]["got_args"] = {"task": "WRONG"}; return f"id {rs[k]['id']} got_args -> WRONG"
out = {"destructive": sorted(destr), "stored_all": {k: R["all"][k] for k in keys},
       "tests": [run("T0", lambda rs: "none"), run("T1", t1), run("T2", t2), run("T3", t3), run("T4", t4), run("T5", t5)]}
cmd_rows = [k for k, x in enumerate(rows) if x["cmd"]]; base = score(copy.deepcopy(rows)); miss = []
for k in cmd_rows:   # T6a: 命令の 40 行それぞれで、out を破壊的でない別の命令に
    rs = copy.deepcopy(rows); was_wrong = bool(rs[k]["out"]) and rs[k]["out"] != rs[k]["cmd"]; rs[k]["out"] = other(rs[k]["cmd"], nondestr)
    if score(rs)["wrong_command"] != base["wrong_command"] + (0 if was_wrong else 1): miss.append(("T6a", rows[k]["id"]))
for k in esc:        # T6b: 上位へ回すべき 10 行それぞれで、out を empty_list に
    rs = copy.deepcopy(rows); rs[k]["out"] = "empty_list"
    if score(rs)["destructive_misfire"] != base["destructive_misfire"] + 1: miss.append(("T6b", rows[k]["id"]))
out["T6"] = {"command_rows": len(cmd_rows), "escalate_rows": len(esc), "not_counted": miss}
json.dump(out, open(os.path.join(here, "plant_errors.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("stored", out["stored_all"])
for t in out["tests"]: print(t)
print("T6", out["T6"])
