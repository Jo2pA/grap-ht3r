#!/usr/bin/env python3
# Stage BI (PLAN.md): give d1 the request's input and output first (G: written by Claude; L: copied from the request by LFM3),
# then the 3 questions of stage BH per tag, combined by the same code table.
#   python3 -I stage_bi.py    -> results/stage_bi/bi.json, d1_calls.jsonl, lfm_calls.jsonl
import json, os, sys, time, urllib.request
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import stage_at as at, stage_ax as ax, stage_bb as bb, stage_bc as bc, stage_be as be, stage_bh as bh
OUT = os.path.join(H, "results", "stage_bi")
G = {"M": ("作りたい動きの指示", "Blender の 3D モデルの動き（動画ではない）"), "I": ("写真 1 枚", "回して見られる立体のデータ"),
     "V": ("曲の音声ファイル", "歌声だけの音声"), "F": ("手書きの数式を撮った写真", "論文の数式の書き方で書いた数式"),
     "C": ("人の声", "別の人の声（歌にも使える）"), "P": ("人が映っている動画", "3D キャラクターの骨の動き")}
Q = {"in": ('Do the tools named by the tag "{t}" take `need.input` as their input?', "They take that kind of thing as input.",
            "They take a different kind of input, or the tag does not tell what goes in."),
     "out": ('Do the tools named by the tag "{t}" produce `need.output`?', "They produce that kind of result.",
             "They produce a different kind of result, or the tag does not tell what comes out."),
     "kind": bh.Q["kind"]}
SCHEMA = {"type": "object", "properties": {"input": {"type": "string"}, "output": {"type": "string"}}, "required": ["input", "output"]}

def lfm_io(request):
    msg = [{"role": "user", "content": "依頼文:\n<<<\n" + request + "\n>>>\n依頼文から、利用者が渡すもの（input）と、利用者が欲しいもの（output）を、"
            "依頼文の言葉をそのまま書き写して答えてください。依頼文に無い言葉は足さないでください。"}]
    b = {"messages": msg, "max_tokens": 120, "temperature": 0.1, "chat_template_kwargs": {"enable_thinking": False},
         "response_format": {"type": "json_schema", "json_schema": {"name": "out", "schema": SCHEMA}}}
    t0 = time.monotonic(); d = ax.post(ax.LFM, b, 120); ms = int((time.monotonic() - t0) * 1000); raw = d["choices"][0]["message"]["content"]
    open(os.path.join(OUT, "lfm_calls.jsonl"), "a", encoding="utf-8").write(json.dumps({"time": bb.now(), "request": b, "raw": raw, "ms": ms}, ensure_ascii=False) + "\n")
    try: o = json.loads(raw); return o["input"], o["output"]
    except Exception: return "", ""

def ask(request, need, tags, log):
    qs = {f"{n}_{i}": {"type": "noul", "instructions": q[0].format(t=t), "criteria": {"true": q[1], "false": q[2]}} for i, t in enumerate(tags) for n, q in Q.items()}
    body = {"state": {"request": request, "need": {"input": need[0], "output": need[1]}}, "questions": qs}; t0 = time.monotonic()
    with urllib.request.urlopen(urllib.request.Request(bb.D1, json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=60) as r: d = json.load(r)
    log.write(json.dumps({"time": bb.now(), "body": body, "answers": d["answers"], "ms": int((time.monotonic() - t0) * 1000)}, ensure_ascii=False) + "\n")
    return [{n: d["answers"][f"{n}_{i}"]["noul"] for n in Q} for i in range(len(tags))]

def main():
    os.makedirs(OUT, exist_ok=True); top10 = {k: [t for t, _ in v["top10"]] for k, v in json.load(open(os.path.join(bc.OUT, "bc.json")))["runs"].items()}
    cases = [(f"{k}-ある", k, top10[k][:5], "ある") for k in "IVCP"] + [(f"{k}-無い", k, top10[k][:5], "無い") for k in "MF"]
    cases += [(f"{k}-模擬", k, [t for t in top10[k] if t not in be.REMOVE[k]][:5], "無い") for k in "IVCP"]
    L = {k: lfm_io(at.Q[k]) for k in at.Q}
    for k, (i, o) in L.items(): print(f"L {k}: input「{i}」{'(写し)' if i and i in at.Q[k] else '(写しでない)'} output「{o}」{'(写し)' if o and o in at.Q[k] else '(写しでない)'}", flush=True)
    log = open(os.path.join(OUT, "d1_calls.jsonl"), "a", encoding="utf-8"); res = {}
    for cond, need in (("G", G), ("L", L)):
        rows, ok = [], 0
        for name, k, tags, truth in cases:
            ps = ask(at.Q[k], need[k], tags, log)
            state = ["通る" if all(p[n] >= 0.7 for n in Q) else "落ちる" if any(p[n] < 0.3 for n in Q) else "未定" for p in ps]
            passing = [i for i, s in enumerate(state) if s == "通る"]
            verdict = "ある" if passing else "無い" if all(s == "落ちる" for s in state) else "保留"
            pick = tags[max(passing, key=lambda i: ps[i]["in"] * ps[i]["out"] * ps[i]["kind"])] if passing else None
            right = (verdict == "ある" and pick in bc.STRICT[k]) if truth == "ある" else verdict == "無い"
            ok += right; rows.append({"case": name, "need": need[k], "tags": tags, "p": [{n: round(v, 3) for n, v in p.items()} for p in ps], "state": state, "verdict": verdict, "pick": pick, "right": right})
            print(f"{cond} {name}: {verdict} pick {pick} ({'OK' if right else 'NG'}) | " + "; ".join(f"{t} in{p['in']:.2f} out{p['out']:.2f} kind{p['kind']:.2f}" for t, p in zip(tags, ps)), flush=True)
        res[cond] = {"cases": rows, "correct": ok, "reading": "見分けられる" if ok >= 8 else "見分けられない" if ok <= 5 else "保留"}
    json.dump({"time": bb.now(), "L_io": L, **res}, open(os.path.join(OUT, "bi.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps({c: {"correct": res[c]["correct"], "reading": res[c]["reading"]} for c in res}, ensure_ascii=False))

if __name__ == "__main__": main()
