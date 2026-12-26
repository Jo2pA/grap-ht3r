"""段階EH の事後の分析（採否には使わない）: 54 個の最後の作業フォルダに段階EG の smoke（コマンドを動かす）を当て、Jev の節の確かめと組み合わせる。
再実行: python3 -I results/stage_eh/combo_posthoc.py -> results/stage_eh/combo_posthoc.json
"""
import json, os, sys
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(os.path.dirname(H), "stage_eg"))
import smoke
WS = os.path.expanduser("~/Desktop/Void/LFM3/dy_ws")
rows = json.load(open(os.path.join(H, "eh.json")))["rows"]
for r in rows:
    suf = "" if r["rep"] == "1" else f"_r{r['rep']}"
    r["smoke"] = smoke.smoke(os.path.join(WS, r["form"] + suf, r["id"], "ws"))[0]
    r["stop_combo"] = r["stop_clause"] or bool(r["smoke"])
S = {}
for g in ("stop_clause", "smoke", "stop_combo"):
    f = (lambda r: bool(r[g]))
    S[g] = {"caught_fail": f"{sum(f(r) for r in rows if not r['pass'])}/12", "false_stop": f"{sum(f(r) for r in rows if r['pass'])}/42",
            "missed": [r["form"] + r["rep"] + " " + r["id"] for r in rows if not r["pass"] and not f(r)],
            "false": [r["form"] + r["rep"] + " " + r["id"] for r in rows if r["pass"] and f(r)]}
print(json.dumps(S, ensure_ascii=False, indent=1))
json.dump({"summary": S, "rows": [{k: r[k] for k in ("form", "rep", "id", "pass", "stop_clause", "smoke", "stop_combo")} for r in rows]},
          open(os.path.join(H, "combo_posthoc.json"), "w"), ensure_ascii=False, indent=1)
