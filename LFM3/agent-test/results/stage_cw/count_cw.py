# 段階CW: 「残す」186件のうち LFM3 に渡せる割合（B・C は機械、D は Claude の目の判定を d_judged.json から読む）
# 再実行: python3 -I count_cw.py
import json, os, collections
here = os.path.dirname(os.path.abspath(__file__))
rows = json.load(open(os.path.join(here, "../stage_cq/labels_nokosu.json")))["labels"]
B = [r for r in rows if r["cmd"] != "escalate"]
C = [r for r in B if r["rest"] == "none"]
partial = [r for r in B if r["rest"] != "none"]
out = {"A": len(rows), "B": len(B), "C": len(C), "partial_with_rest": len(partial),
       "C_by_cmd": dict(collections.Counter(r["cmd"] for r in C))}
jp = os.path.join(here, "d_judged.json")
if os.path.exists(jp):
    j = json.load(open(jp)); ids = {r["id"] for r in C}
    assert set(j) == ids, ("judged ids differ from C", sorted(ids ^ set(j)))
    D = [i for i in j if j[i]["ok"]]
    out["D"] = len(D); out["D_ids"] = D; out["D_pct"] = round(100 * len(D) / len(rows), 1)
    out["not_D_reasons"] = dict(collections.Counter(j[i]["why"] for i in j if not j[i]["ok"]))
json.dump(out, open(os.path.join(here, "count_cw.json"), "w"), ensure_ascii=False, indent=1)
print(json.dumps(out, ensure_ascii=False, indent=1))
