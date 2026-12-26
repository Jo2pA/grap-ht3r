#!/usr/bin/env python3
# Stage BG (PLAN.md): the same tag selection as stages BC/BE, done by an Opus subagent. prepare -> blind inputs; score -> bg.json
import json, os, random, sys
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import stage_at as at, stage_bc as bc, stage_be as be
OUT = os.path.join(H, "results", "stage_bg")

def cases():
    out = [(f"{k}-ある", k, None, "ある") for k in "IVCP"] + [(f"{k}-無い", k, None, "無い") for k in "MF"]
    out += [(f"{k}-模擬", k, be.REMOVE[k], "無い") for k in "IVCP"]
    return out

def prepare():
    os.makedirs(OUT, exist_ok=True); cs = cases(); order = list(range(len(cs))); random.Random(20261118).shuffle(order)
    mp, inp = {}, {}
    for n, i in enumerate(order, 1):
        name, k, rm, truth = cs[i]; x = f"x{n:02d}"; tags = [t for t in bc.TAGS if not rm or t not in rm]
        open(os.path.join(OUT, f"tags_{x}.txt"), "w", encoding="utf-8").write("\n".join(tags) + "\n")
        inp[x] = {"request": at.Q[k], "tag_list_file": f"tags_{x}.txt"}; mp[x] = {"case": name, "q": k, "truth": truth}
    json.dump(inp, open(os.path.join(OUT, "input.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump(mp, open(os.path.join(OUT, "map.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(inp, ensure_ascii=False, indent=1))

def score():
    mp = json.load(open(os.path.join(OUT, "map.json"), encoding="utf-8")); out = json.load(open(os.path.join(OUT, "output.json"), encoding="utf-8"))
    rows, sel, ok = [], 0, 0
    for x, m in sorted(mp.items()):
        o = out[x]; top = o["top3"]; yes = str(o["in_list"]).lower() in ("yes", "true")
        strict = bc.STRICT[m["q"]]; top3_ok = any(t in strict for t in top[:3])
        right = (yes and bool(top) and top[0] in strict) if m["truth"] == "ある" else not yes
        if m["case"].endswith("ある"): sel += top3_ok
        ok += right; rows.append({**m, "x": x, "top3": top, "in_list": o["in_list"], "right": right, "note": o.get("note", "")})
        print(f"{m['case']} ({x}): in_list {o['in_list']} top3 {top} -> {'OK' if right else 'NG'}")
    res = {"rows": rows, "select_top3": sel, "distinguish": ok,
           "reading_select": "選べる" if sel >= 3 else "選べない", "reading_distinguish": "見分けられる" if ok >= 8 else "見分けられない" if ok <= 5 else "保留"}
    json.dump(res, open(os.path.join(OUT, "bg.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps({k: res[k] for k in ("select_top3", "distinguish", "reading_select", "reading_distinguish")}, ensure_ascii=False))

if __name__ == "__main__": {"prepare": prepare, "score": score}.get((sys.argv[1:] or [""])[0], lambda: print("Use: stage_bg.py prepare|score"))()
