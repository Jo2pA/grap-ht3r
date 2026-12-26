#!/usr/bin/env python3
"""段階CP: LFM3 (127.0.0.1:8082) からトークンごとのベクトルを取り出せるかを確かめる。
読み取りだけ。サーバーの設定は変えない。
再実行: cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_cp/probe_token_vectors.py
"""
import json, time, urllib.request, urllib.error, pathlib
BASE = "http://127.0.0.1:8082"
OUT = pathlib.Path(__file__).parent / "probe_token_vectors.jsonl"
TEXT = "牛乳を買うタスクを買い物リストに追加して"

def call(path, body):
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    t = time.time()
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            status, raw = r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        status, raw = e.code, e.read().decode()
    except Exception as e:
        status, raw = None, repr(e)
    return status, raw, round(time.time() - t, 2)

def shape(raw):
    try:
        d = json.loads(raw)
    except Exception:
        return None
    # /embedding (pooling none) は [{"index":0,"embedding":[[...],[...]]}] を返す
    try:
        if isinstance(d, list):
            e = d[0]["embedding"]
        else:
            e = d["data"][0]["embedding"]
        if e and isinstance(e[0], list):
            return {"rows": len(e), "dim": len(e[0])}
        return {"rows": 1, "dim": len(e)}
    except Exception:
        return None

probes = [
    ("/embedding", {"content": TEXT}),
    ("/v1/embeddings", {"input": TEXT, "model": "LFM3-1.7B"}),
    ("/tokenize", {"content": TEXT}),
]
with OUT.open("a") as f:
    for path, body in probes:
        status, raw, sec = call(path, body)
        rec = {"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "path": path, "body": body,
               "status": status, "sec": sec, "shape": shape(raw), "raw_head": raw[:300]}
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        print(path, status, sec, rec["shape"], raw[:200].replace("\n", " "))
