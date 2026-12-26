#!/usr/bin/env python3
# 段階EC-1（PLAN.md）: multi_file_edit の fits が低いのは問いの形か型の説明か。1 依頼 1 送信、30 件。
#   cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_ec/ec1_jev.py -> results/stage_ec/ec1.json, ec1_calls.jsonl
import copy, json, os, sys, time, urllib.request, urllib.error
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(H)); sys.path.insert(0, ROOT)
import typesafe_key
EB = os.path.join(ROOT, "results", "stage_eb"); DY = os.path.join(ROOT, "results", "stage_dy")
TYPES = json.load(open(os.path.join(EB, "types.json")))["types"]
NEW_MULTI = "Make a separate stated change in each of two or three files named in the request. A change can add new code (a function, a command-line option or subcommand, a field, a setting) or change existing code or text."
old = {t["id"]: t["description"] for t in TYPES}; new = dict(old, multi_file_edit=NEW_MULTI)
gold = json.load(open(os.path.join(EB, "gold_types_dy.json")))["gold"]
reqs = [{"id": t["id"], "gold": gold[t["id"]], "request": t["request"]} for t in json.load(open(os.path.join(DY, "tasks.json")))["tasks"]]
reqs += [{"id": t["id"], "gold": t["type"], "request": t["request"]} for t in json.load(open(os.path.join(EB, "tasks_heldout.json")))["tasks"]]
reqs += json.load(open(os.path.join(H, "requests_ec1.json")))["requests"]
FT = {"true": "This type's description covers everything the request asks for, and the request is the kind of work this type is for.",
      "false": "This type does not cover the request: the request asks for something this type does not do."}
GF = {"true": "One type's description covers everything the request asks for, and the request is the kind of work that type is for.",
      "false": "No single type covers the request: it asks for something that none of the types does."}
Q = {"g_old": {"type": "noul", "instructions": "Can one type in `types` carry out `request` fully, as written?", "criteria": GF},
     "g_new": {"type": "noul", "instructions": "Can one type in `types_v2` carry out `request` fully, as written?", "criteria": GF},
     "which": {"type": "choice", "instructions": "Which type in `types` is for the kind of work `request` asks for?", "criteria": old}}
for k, d in old.items():
    Q["t_old_" + k] = {"type": "noul", "instructions": f"Can the type {k} carry out `request` fully, as written? The type {k}: {d}", "criteria": FT}
Q["t_new_multi_file_edit"] = {"type": "noul", "instructions": f"Can the type multi_file_edit carry out `request` fully, as written? The type multi_file_edit: {NEW_MULTI}", "criteria": FT}
key = typesafe_key.load_key()
if not key: sys.exit("no TypeSafe key")
LOG = open(os.path.join(H, "ec1_calls.jsonl"), "a", encoding="utf-8"); rows = []
for q in reqs:
    payload = {"model": "jev-latest", "state": {"request": q["request"], "types": old, "types_v2": new}, "questions": Q}
    t = time.time(); err = None; resp = {}
    try:
        resp = json.load(urllib.request.urlopen(urllib.request.Request("https://api.typesafe.ai/v1/systemone", json.dumps(payload, ensure_ascii=False).encode(),
                         {"Content-Type": "application/json", "Authorization": "Bearer " + key}), timeout=60))
    except urllib.error.HTTPError as e: err = f"HTTP {e.code}"
    except Exception as e: err = f"{type(e).__name__}: {str(e)[:200]}"
    a = resp.get("answers") or {}
    LOG.write(json.dumps({"time": time.strftime("%Y-%m-%d %H:%M:%S"), "id": q["id"], "payload": payload, "answers": a, "usage": resp.get("usage"), "error": err}, ensure_ascii=False) + "\n"); LOG.flush()
    p = (a.get("which") or {}).get("probabilities") or {}; w = max(p, key=p.get) if p else None
    n = lambda k: (a.get(k) or {}).get("noul")
    r = {"id": q["id"], "gold": q["gold"], "which": w, "g_old": n("g_old"), "g_new": n("g_new"),
         "t_old": n("t_old_" + w) if w else None, "t_new": (n("t_new_multi_file_edit") if w == "multi_file_edit" else n("t_old_" + w)) if w else None,
         "all": {k: n(k) for k in Q if k != "which"}, "error": err, "sec": round(time.time() - t, 2)}
    rows.append(r); print(q["id"], q["gold"], w, {k: r[k] for k in ("g_old", "g_new", "t_old", "t_new")}, err or "", flush=True)
def grp(r):
    if r["gold"] is None: return "nofit"
    if r["gold"] == "multi_file_edit": return "multi_new" if r["id"].startswith("M-") else "multi_old"
    return "other"
S = {}
for form in ("g_old", "g_new", "t_old", "t_new"):
    c = {}
    for g in ("multi_old", "multi_new", "other", "nofit"):
        rs = [r for r in rows if grp(r) == g]
        ok = (lambda r: r[form] is not None and r[form] >= 0.7 and r["which"] == r["gold"]) if g != "nofit" else (lambda r: r[form] is not None and r[form] >= 0.7)
        c[g] = f"{sum(ok(r) for r in rs)}/{len(rs)}"
    ints = {g: int(v.split('/')[0]) for g, v in c.items()}
    c["meets_line"] = ints["multi_new"] >= 3 and ints["multi_old"] >= 3 and ints["other"] >= 15 and ints["nofit"] == 0
    S[form] = c
S["errors"] = sum(1 for r in rows if r["error"]); S["sent"] = len(rows)
print(json.dumps(S, ensure_ascii=False, indent=1))
json.dump({"summary": S, "rows": rows, "new_multi": NEW_MULTI}, open(os.path.join(H, "ec1.json"), "w"), ensure_ascii=False, indent=1)
