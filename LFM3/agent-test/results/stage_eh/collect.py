"""段階EH: EE・EF・EG の 3 回ずつ（計 54）の差分と合否を集め、依頼を節に区切る。Jev には送らない。
再実行: python3 -I results/stage_eh/collect.py -> results/stage_eh/cases.json
"""
import json, os, re
H = os.path.dirname(os.path.abspath(__file__)); RES = os.path.dirname(H)
T = {t["id"]: t for t in json.load(open(os.path.join(RES, "stage_dy", "tasks.json")))["tasks"] + json.load(open(os.path.join(RES, "stage_eb", "tasks_heldout.json")))["tasks"]
     + json.load(open(os.path.join(RES, "stage_ec", "tasks_ec2.json")))["tasks"]}
IDS = ["T3-1", "T3-3", "T3-5", "H-5", "P-7", "P-8"]

def clauses(req):
    """節の区切り（2026-11-30、結果を見る前に固定）: 「。」で文に分け、さらに「て、」「し、」の後の読点で分ける。括弧の中では分けない。"""
    out = []
    for sent in [s for s in req.split("。") if s.strip()]:
        buf, depth = "", 0
        for i, ch in enumerate(sent):
            depth += ch in "（(" ; depth -= ch in "）)"
            buf += ch
            if ch == "、" and depth == 0 and i > 0 and sent[i - 1] in "てし":
                out.append(buf[:-1].strip()); buf = ""
        if buf.strip(): out.append(buf.strip())
    return out

def clean(diff):
    keep = []
    for l in diff.splitlines():
        if l.startswith("diff -ru"): continue
        l = re.sub(r"(---|\+\+\+) \S*/(?:fixture2?|ws)/(\S+).*", r"\1 \2", l)
        keep.append(l)
    return "\n".join(keep)

cases = []
for form in ("EE", "EF", "EG"):
    d = os.path.join(RES, "stage_" + form.lower())
    for rep, suf in (("1", ""), ("2", "_r2"), ("3", "_r3")):
        res = json.load(open(os.path.join(d, f"{form}_results{suf}.json")))
        for i in IDS:
            diff = clean(open(os.path.join(d, "runs" + suf, i, "diff.txt")).read())
            cases.append({"form": form, "rep": rep, "id": i, "pass": res[i]["pass"], "diff": diff, "empty": not diff.strip()})
out = {"clauses": {i: clauses(T[i]["request"]) for i in IDS}, "requests": {i: T[i]["request"] for i in IDS}, "cases": cases}
json.dump(out, open(os.path.join(H, "cases.json"), "w"), ensure_ascii=False, indent=1)
uniq = {(c["id"], c["diff"]) for c in cases if not c["empty"]}
print("cases", len(cases), "fail", sum(not c["pass"] for c in cases), "empty", sum(c["empty"] for c in cases), "unique diffs", len(uniq))
for i, cl in out["clauses"].items():
    print(i); [print("   -", c) for c in cl]
