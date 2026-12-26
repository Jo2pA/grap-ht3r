#!/usr/bin/env python3
"""作業用のファイルを残した回の流れを、保存済みの Pi のセッション記録から抜き出す（モデルは回さない）。
各回: 道具の呼び出しの並び（名前とパス）、余計なファイルを書いた直前のモデルの文、書いたファイルの先頭、そのあと道具の上限で止まったか。
再実行: cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_p0j/leftover_trace.py > results/stage_p0j/leftover_trace_out.txt
"""
import glob, json, os
XR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "stage_xr")
ALLOWED = {t["id"]: set(t["allowed"]) for t in json.load(open(os.path.join(XR, "tasks_xr.json")))["tasks"]}
def sess(run):
    f = sorted(glob.glob(os.path.join(run, "*.jsonl")))
    f = [x for x in f if os.path.basename(x)[:4].isdigit()]
    return f[0] if f else None
for res in sorted(glob.glob(os.path.join(XR, "XR_results_*.json"))):
    tag = os.path.basename(res)[11:-5]
    d = json.load(open(res))
    for tid, v in d.items():
        s = sess(os.path.join(XR, "runs_" + tag, tid, "run"))
        if not s: continue
        calls = []; texts = []; extra = []
        for line in open(s):
            try: e = json.loads(line)
            except Exception: continue
            m = e.get("message") or {}
            if m.get("role") != "assistant": continue
            for c in m.get("content", []) if isinstance(m.get("content"), list) else []:
                if c.get("type") == "text" and c.get("text", "").strip(): texts.append(c["text"].strip())
                if c.get("type") == "toolCall":
                    a = c.get("arguments") or {}; p = a.get("path", "")
                    wsabs = os.path.expanduser(f"~/Desktop/Void/LFM3/dy_ws/XR_{tag}/{tid}/")
                    if p.startswith(wsabs): p = p[len(wsabs):]   # 絶対パスで書いた物は作業フォルダからの相対に直す（2026-12-18 修正）
                    calls.append(f'{c.get("name")}:{p}')
                    if c.get("name") == "write" and p and p not in ALLOWED[tid] and not p.startswith(("pantry/", "tests/")) and p != "items.json":
                        extra.append((len(calls), p, (texts[-1] if texts else "")[:300], (a.get("content") or "")[:300]))
        print(f"{tag:22} {tid} calls={len(calls):2} extra_writes={len(extra)}")
        for n, p, t, body in extra:
            print(f"   #{n} write {p}\n     before: {t!r}\n     body: {body!r}")
