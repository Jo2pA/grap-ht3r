"""multi_file_edit の最後の確かめ（段階EH・EI で測った形、2026-11-30 に run_eb.py へ組み込み）。
1) smoke: <pkg>/cli.py のサブコマンドを引数なしで動かし、Traceback が出たら止める（results/stage_eg/smoke.py）。
2) Jev: 依頼を節に区切り、節ごとに ask（変更を頼んでいるか）と done（差分はそれをしているか）を聞く。ask ≥ 0.5 の節の done の最小が 0.7 未満なら止める。
節の区切りと問いは段階EH の collect.py・jev_clauses.py と同じ文面（変えるときは段階を改めて測る）。
"""
import json, os, sys, time, urllib.request, urllib.error
HERE = os.path.dirname(os.path.abspath(__file__)); RES = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(RES, "stage_eg")); sys.path.insert(0, os.path.dirname(RES))
import smoke  # noqa: E402
import typesafe_key  # noqa: E402

def clauses(req):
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

def questions(cl):
    q = {"does_all": {"type": "noul", "instructions": "Does `diff` carry out everything that `request` asks for?",
         "criteria": {"true": "Every change the request asks for appears in the diff, in every file the request names.",
                      "false": "At least one change the request asks for is missing from the diff or is done only partly."}}}
    for k, c in enumerate(cl, 1):
        q[f"ask_{k}"] = {"type": "noul", "instructions": f"Is this part of `request` asking for a change? Part: 「{c}」",
                         "criteria": {"true": "The part asks for code, text or a setting to be added or changed.",
                                      "false": "The part only describes the current state, a goal stated elsewhere, or allowed values."}}
        q[f"done_{k}"] = {"type": "noul", "instructions": f"Does `diff` carry out this part of `request`? Part: 「{c}」",
                          "criteria": {"true": "What this part asks for appears in the diff, done fully.",
                                       "false": "What this part asks for is missing from the diff or is done only partly."}}
    return q

def gate(request, diff, ws, log_path=None):
    """止めるなら stop=True と理由。Jev に 1 回送る（smoke で止まったときは送らない）。"""
    sm = smoke.smoke(ws)[0]
    if sm:
        return {"stop": True, "why": sm, "jev_sent": False}
    cl = clauses(request)
    payload = {"model": "jev-latest", "state": {"request": request, "diff": diff, "note": "Files that do not appear in `diff` were not changed."}, "questions": questions(cl)}
    key = typesafe_key.load_key()
    if not key: raise SystemExit("no TypeSafe key")
    t = time.time(); err = None; resp = {}
    try:
        resp = json.load(urllib.request.urlopen(urllib.request.Request("https://api.typesafe.ai/v1/systemone", json.dumps(payload, ensure_ascii=False).encode(),
                         {"Content-Type": "application/json", "Authorization": "Bearer " + key}), timeout=60))
    except urllib.error.HTTPError as e: err = f"HTTP {e.code}"
    except Exception as e: err = f"{type(e).__name__}: {str(e)[:200]}"
    a = resp.get("answers") or {}
    if log_path:
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps({"time": time.strftime("%Y-%m-%d %H:%M:%S"), "payload": payload, "answers": a, "usage": resp.get("usage"), "error": err, "sec": round(time.time() - t, 2)}, ensure_ascii=False) + "\n")
    n = lambda k: (a.get(k) or {}).get("noul")
    parts = [{"k": i, "clause": c, "ask": n(f"ask_{i}"), "done": n(f"done_{i}")} for i, c in enumerate(cl, 1)]
    asked = [p for p in parts if p["ask"] is not None and p["ask"] >= 0.5]
    low = min((p["done"] for p in asked), default=None)
    stop = err is not None or low is None or low < 0.7
    why = [f"Jev error {err}"] if err else [f"part not done ({p['done']}): {p['clause']}" for p in asked if p["done"] < 0.7] or ([] if not stop else ["no part judged"])
    return {"stop": stop, "why": why, "jev_sent": True, "parts": parts, "min_done": low, "does_all": n("does_all"), "error": err}
