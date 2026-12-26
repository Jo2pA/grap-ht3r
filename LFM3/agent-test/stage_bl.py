#!/usr/bin/env python3
# Stage BL (PLAN.md): new requests; task tags only -> d1 ranks -> top 5 -> BK descriptions judged as in BJ -> "ある" or "回す".
#   python3 -I stage_bl.py    -> results/stage_bl/bl.json, d1_calls.jsonl
import json, os, sys, time
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import stage_bb as bb, stage_bj as bj, stage_bk as bk
OUT = os.path.join(H, "results", "stage_bl")
REQ = {"N1": ("文章を読み上げて音声にしてくれるAIはある？", ["TTS", "JapaneseTTS", "RealtimeTTS", "音声合成", "AI音声合成", "SpeechGen", "音声生成"]),
       "N2": ("録音した会議の音声を文字にしてくれるソフトはある？", ["ASR", "SpeechRecognition", "StreamingASR"]),
       "N3": ("ぼやけた低画質の写真をきれいにしてくれるAIはある？", ["高画質化AI", "4K高画質"]),
       "N4": ("3Dモデルに自動で骨を入れて動かせるようにしてくれるツールはある？", ["AutoRig", "RiggingAutomation", "リギング自動化", "自動リギング", "キャラリギング"]),
       "N5": ("曲のミックスやマスタリングを自動でやってくれるソフトはある？", ["マスタリング", "音圧アップ"]),
       "N6": ("手書きの楽譜の写真を、楽譜データに変換できるソフトはある？", []), "N7": ("外国語の動画に、日本語の字幕を自動でつけてくれるツールはある？", []),
       "N8": ("PDFの表をExcelに変換できるツールはある？", []), "N9": ("白黒写真に色を付けてくれるAIはある？", []),
       "N10": ("猫の鳴き声から気持ちを判定するアプリはある？", [])}

def main():
    os.makedirs(OUT, exist_ok=True); ann = bk.load_ann(); tasks = [t for t, e in ann.items() if e.get("kind") == "task"]
    log = open(os.path.join(OUT, "d1_calls.jsonl"), "a", encoding="utf-8"); rows = []; cnt = {"使えた": 0, "見逃し": 0, "誤り": 0, "正しく回した": 0}
    for n, (req, right) in REQ.items():
        t0 = time.monotonic(); ps = []
        for s in range(0, len(tasks), bb.CHUNK):
            p, ms, err = bb.ask(req, tasks[s:s + bb.CHUNK], log); ps += p
        top = [t for t, _ in sorted(zip(tasks, ps), key=lambda x: -(x[1] if x[1] is not None else -1))][:5]
        det = []
        for t in top:
            p = bj.ask(req, t, ann[t], log)
            det.append((t, p, "通る" if all(v >= 0.7 for v in p.values()) else "落ちる" if any(v < 0.3 for v in p.values()) else "未定"))
        passing = [d for d in det if d[2] == "通る"]; pick = max(passing, key=lambda d: d[1]["in"] * d[1]["out"])[0] if passing else None
        verdict = "ある" if pick else "回す"
        out = ("使えた" if pick in right else "誤り") if pick else ("見逃し" if right else "正しく回した")
        cnt[out] += 1; sec = round(time.monotonic() - t0, 1)
        rows.append({"id": n, "request": req, "right": right, "top5": top, "judged": [{"tag": t, "p": {k: round(v, 3) for k, v in p.items()}, "state": s} for t, p, s in det],
                     "verdict": verdict, "pick": pick, "outcome": out, "sec": sec, "right_in_top5": [t for t in right if t in top]})
        print(f"{n} {req} -> {verdict} {pick} [{out}] {sec}s | top5 " + "; ".join(f"{t} in{p['in']:.2f} out{p['out']:.2f} {s}" for t, p, s in det), flush=True)
    read = "設計は成立" if cnt["誤り"] <= 1 and cnt["使えた"] >= 3 else "不成立" if cnt["誤り"] >= 3 else "保留"
    json.dump({"time": bb.now(), "rows": rows, "count": cnt, "reading": read}, open(os.path.join(OUT, "bl.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps({"count": cnt, "reading": read}, ensure_ascii=False))

if __name__ == "__main__": main()
