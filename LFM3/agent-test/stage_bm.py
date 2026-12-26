#!/usr/bin/env python3
# Stage BM (PLAN.md): stage BL's flow, but a passing tag that Opus marked "broad" (results/stage_bm/breadth.json) cannot make "ある".
# New requests N11-N20 are judged; stage BL's saved judgements are re-read with the same rule for reference only (no d1 calls).
#   python3 -I stage_bm.py    -> results/stage_bm/bm.json, d1_calls.jsonl
import json, os, sys, time
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import stage_bb as bb, stage_bj as bj, stage_bk as bk, stage_bl as bl
OUT = os.path.join(H, "results", "stage_bm")
REQ = {"N11": ("動画から3Dモデルを作れるAIはある？", ["VideoTo3D", "フォトグラメトリー", "3DReconstruction"]),
       "N12": ("文章から動画を作ってくれるAIはある？", ["TextToVideo", "動画生成", "AI動画生成", "動画生成AI"]),
       "N13": ("会議の録音で、誰がいつ話したかを分けてくれるツールはある？", ["Diarization"]),
       "N14": ("3Dモデルのポリゴンを自動できれいに作り直してくれるツールはある？", ["自動リトポロジー", "リメッシュ", "QuadRemesher"]),
       "N15": ("文章から曲を作ってくれるAIはある？", ["MusicGeneration", "音楽生成", "音楽生成AI", "DiffusionMusic", "MusicGen", "FastMusicGen", "UnifiedMusicGen", "InspireMusic"]),
       "N16": ("レシートの写真から家計簿をつけてくれるアプリはある？", []), "N17": ("手話の動画を文字にしてくれるAIはある？", []),
       "N18": ("植物の写真から名前を教えてくれるアプリはある？", []), "N19": ("部屋の写真から間取り図を作ってくれるアプリはある？", []),
       "N20": ("英語のメールを丁寧な日本語に訳してくれるAIはある？", [])}

def decide(det, broad, right):
    passing = [d for d in det if d["state"] == "通る" and broad.get(d["tag"]) != "broad"]
    pick = max(passing, key=lambda d: d["p"]["in"] * d["p"]["out"])["tag"] if passing else None
    return pick, (("使えた" if pick in right else "誤り") if pick else ("見逃し" if right else "正しく回した"))

def tally(rows):
    c = {"使えた": 0, "見逃し": 0, "誤り": 0, "正しく回した": 0}
    for r in rows: c[r["outcome"]] += 1
    return c, ("設計は成立" if c["誤り"] <= 1 and c["使えた"] >= 3 else "不成立" if c["誤り"] >= 3 else "保留")

def main():
    os.makedirs(OUT, exist_ok=True)
    broad = {e["tag"]: e["breadth"] for e in json.load(open(os.path.join(OUT, "breadth.json"), encoding="utf-8"))}
    print("broad", sum(v == "broad" for v in broad.values()), "of", len(broad), flush=True)
    ann = bk.load_ann(); tasks = [t for t, e in ann.items() if e.get("kind") == "task"]
    log = open(os.path.join(OUT, "d1_calls.jsonl"), "a", encoding="utf-8"); rows = []
    for n, (req, right) in REQ.items():
        t0 = time.monotonic(); ps = []
        for s in range(0, len(tasks), bb.CHUNK):
            p, ms, err = bb.ask(req, tasks[s:s + bb.CHUNK], log); ps += p
        top = [t for t, _ in sorted(zip(tasks, ps), key=lambda x: -(x[1] if x[1] is not None else -1))][:5]
        det = []
        for t in top:
            p = bj.ask(req, t, ann[t], log)
            det.append({"tag": t, "p": p, "breadth": broad.get(t), "state": "通る" if all(v >= 0.7 for v in p.values()) else "落ちる" if any(v < 0.3 for v in p.values()) else "未定"})
        pick, out = decide(det, broad, right); sec = round(time.monotonic() - t0, 1)
        rows.append({"id": n, "request": req, "right": right, "judged": det, "pick": pick, "outcome": out, "sec": sec})
        print(f"{n} {req} -> {pick} [{out}] {sec}s | " + "; ".join(f"{d['tag']}({d['breadth']}) in{d['p']['in']:.2f} out{d['p']['out']:.2f} {d['state']}" for d in det), flush=True)
    cnt, read = tally(rows)
    ref = []
    for r in json.load(open(os.path.join(bl.OUT, "bl.json"), encoding="utf-8"))["rows"]:
        pick, out = decide(r["judged"], broad, r["right"]); ref.append({"id": r["id"], "pick": pick, "outcome": out})
    rc, _ = tally(ref)
    json.dump({"time": bb.now(), "rows": rows, "count": cnt, "reading": read, "bl_reference": {"rows": ref, "count": rc}},
              open(os.path.join(OUT, "bm.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
    print(json.dumps({"count": cnt, "reading": read, "bl_reference_count": rc}, ensure_ascii=False))
    for r in ref: print("  BL ref", r["id"], r["pick"], r["outcome"])

if __name__ == "__main__": main()
