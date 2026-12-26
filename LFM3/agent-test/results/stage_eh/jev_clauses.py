"""段階EH: 保存した差分（46 種類）を Jev に送り、依頼の節ごとに「差分はこれをしているか」を聞く。LFM3 は動かさない。
同じ (課題, 差分) は 1 回だけ送る。答えは jev_calls.jsonl に残し、score.py で数える（送り直さない）。
再実行: cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_eh/jev_clauses.py（済んだ差分は飛ばす）
"""
import hashlib, json, os, sys, time, urllib.request, urllib.error
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(H)); sys.path.insert(0, ROOT)
import typesafe_key
C = json.load(open(os.path.join(H, "cases.json")))
LOGP = os.path.join(H, "jev_calls.jsonl"); CAP = 50
done = {json.loads(l)["key"] for l in open(LOGP)} if os.path.exists(LOGP) else set()
def qs(cl):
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
key = typesafe_key.load_key()
if not key: sys.exit("no TypeSafe key")
log = open(LOGP, "a", encoding="utf-8"); sent = 0
for c in C["cases"]:
    k = c["id"] + ":" + hashlib.sha256(c["diff"].encode()).hexdigest()[:16]
    if c["empty"] or k in done: continue
    if sent >= CAP: print("cap"); break
    payload = {"model": "jev-latest", "state": {"request": C["requests"][c["id"]], "diff": c["diff"],
               "note": "Files that do not appear in `diff` were not changed."}, "questions": qs(C["clauses"][c["id"]])}
    t = time.time(); err = None; resp = {}
    try:
        resp = json.load(urllib.request.urlopen(urllib.request.Request("https://api.typesafe.ai/v1/systemone", json.dumps(payload, ensure_ascii=False).encode(),
                         {"Content-Type": "application/json", "Authorization": "Bearer " + key}), timeout=60))
    except urllib.error.HTTPError as e: err = f"HTTP {e.code}"
    except Exception as e: err = f"{type(e).__name__}: {str(e)[:200]}"
    log.write(json.dumps({"time": time.strftime("%Y-%m-%d %H:%M:%S"), "key": k, "id": c["id"], "payload": payload, "answers": resp.get("answers"),
                          "usage": resp.get("usage"), "error": err, "sec": round(time.time() - t, 2)}, ensure_ascii=False) + "\n"); log.flush()
    done.add(k); sent += 1; print(k, err or "ok", flush=True)
print("sent", sent)
