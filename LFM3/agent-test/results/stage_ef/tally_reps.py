"""EE・EF の 3 回分を件ごとに数える。再実行: python3 -I results/stage_ef/tally_reps.py"""
import json, os
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IDS = ["T3-1", "T3-3", "T3-5", "H-5", "P-7", "P-8"]
tab = {}
for form in ("EE", "EF"):
    d = os.path.join(R, "stage_" + form.lower())
    for rep, suf in (("1", ""), ("2", "_r2"), ("3", "_r3")):
        p = os.path.join(d, f"{form}_results{suf}.json")
        res = json.load(open(p)) if os.path.exists(p) else {}
        for i in IDS:
            tab.setdefault(i, {}).setdefault(form, []).append(res[i]["pass"] if i in res else None)
tot = {f: sum(1 for i in IDS for v in tab[i][f] if v) for f in ("EE", "EF")}
n = {f: sum(1 for i in IDS for v in tab[i][f] if v is not None) for f in ("EE", "EF")}
worse = [i for i in IDS if sum(bool(v) for v in tab[i]["EE"]) - sum(bool(v) for v in tab[i]["EF"]) >= 2]
verdict = "効く" if tot["EF"] - tot["EE"] >= 3 and not worse else ("効かない" if tot["EF"] <= tot["EE"] else "保留")
for i in IDS:
    print(i, "EE", "".join("o" if v else ("x" if v is False else "-") for v in tab[i]["EE"]), "EF", "".join("o" if v else ("x" if v is False else "-") for v in tab[i]["EF"]))
out = {"table": tab, "total": tot, "n": n, "ef_worse_by_2": worse, "verdict": verdict}
print(json.dumps({k: out[k] for k in ("total", "n", "ef_worse_by_2", "verdict")}, ensure_ascii=False))
json.dump(out, open(os.path.join(R, "stage_ef", "reps_tally.json"), "w"), ensure_ascii=False, indent=1)
