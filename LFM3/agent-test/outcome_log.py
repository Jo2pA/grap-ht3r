#!/usr/bin/env python3
"""日常利用の成功の記録（PLAN.md 優先 7、ユーザー決定 2026-12-19：4 つを別々に記録し、1 つの点数にまとめない）。

  機械   … テストの合否・関所の判定。ask_lfm.py / multi_step.py が呼び出しの記録に自動で書く。
  効率   … 時間・生成トークン数・再試行の数。同じく自動。トークンはこのファイルの関数で数える。
  人     … 成果物を採ったか。あとで人が付ける（下の mark）。
  実用性 … あとで直しが要ったか。あとで人が付ける（下の mark）。

人の 2 つは呼び出しの記録を書き換えず、results/ask_lfm/outcomes.jsonl に 1 行ずつ足す（同じ id は最後の行が有効）。

  python3 outcome_log.py list                                  # 最近の呼び出しと、付けた印
  python3 outcome_log.py mark <id> --adopted yes --fixed-later no --note "..."
     <id> は list の左端（ask_lfm は time、multi_step は start）。前方一致でよい。
"""
import argparse, glob, json, os, re, sys, time

ASK = os.path.expanduser("~/Desktop/Void/LFM3/agent-test/results/ask_lfm")
LOGS = {"ask_lfm": (os.path.join(ASK, "calls.jsonl"), "time"), "multi_step": (os.path.join(ASK, "multi_calls.jsonl"), "start")}
OUT = os.path.join(ASK, "outcomes.jsonl")
EVAL = re.compile(r"\|\s+eval time =\s+[\d.]+ ms /\s+(\d+) tokens")
PROMPT = re.compile(r"prompt eval time =\s+[\d.]+ ms /\s+(\d+) tokens")


def tokens_from_run_dir(run_dir):
    """PiUI の run の model-calls/*.json に残る usage を足す。読めなければ None。"""
    files = sorted(glob.glob(os.path.join(run_dir or "", "model-calls", "*.json")))
    if not files: return None
    gen = pro = n = 0
    for f in files:
        try: t = json.load(open(f)).get("response_text") or ""
        except Exception: continue
        m = list(re.finditer(r'"usage":\{"completion_tokens":(\d+),"prompt_tokens":(\d+)', t))
        if m: gen += int(m[-1].group(1)); pro += int(m[-1].group(2)); n += 1
    return {"gen_tokens": gen, "prompt_tokens": pro, "model_calls": len(files), "calls_with_usage": n}


def tokens_from_server_log(path):
    """llama-server の記録の eval 行を足す（multi_step は 1 回ごとにサーバーを立てるので、その回の分だけになる）。"""
    try: s = open(path, errors="replace").read()
    except OSError: return None
    return {"gen_tokens": sum(int(x) for x in EVAL.findall(s)), "prompt_tokens": sum(int(x) for x in PROMPT.findall(s)), "requests": len(EVAL.findall(s))}


def load_calls():
    rows = []
    for tool, (path, key) in LOGS.items():
        if not os.path.exists(path): continue
        for line in open(path, encoding="utf-8"):
            try: d = json.loads(line)
            except ValueError: continue
            rows.append((str(d.get(key)), tool, d))
    return sorted(rows, key=lambda r: r[0])


def load_marks():
    marks = {}
    if os.path.exists(OUT):
        for line in open(OUT, encoding="utf-8"):
            try: d = json.loads(line); marks[d["id"]] = d
            except (ValueError, KeyError): continue
    return marks


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    ls = sub.add_parser("list"); ls.add_argument("-n", type=int, default=15)
    mk = sub.add_parser("mark"); mk.add_argument("id")
    mk.add_argument("--adopted", choices=["yes", "no"]); mk.add_argument("--fixed-later", choices=["yes", "no"]); mk.add_argument("--note", default="")
    a = ap.parse_args()
    calls, marks = load_calls(), load_marks()
    if a.cmd == "list":
        for cid, tool, d in calls[-a.n:]:
            m = marks.get(cid, {}); mach = d.get("machine") or {k: d.get(k) for k in ("gate", "status") if d.get(k)}
            print(f"{cid}  {tool:10s} 機械={json.dumps(mach, ensure_ascii=False)}  効率={json.dumps(d.get('efficiency'), ensure_ascii=False)}  "
                  f"人={m.get('adopted', '-')} 実用性(後で直した)={m.get('fixed_later', '-')}  {str(d.get('request'))[:40]!r}")
        return
    hits = [c for c in calls if c[0].startswith(a.id)]
    if len(hits) != 1: sys.exit(f"id {a.id!r} に当たる呼び出しが {len(hits)} 件（1 件に絞って）")
    if a.adopted is None and a.fixed_later is None: sys.exit("--adopted か --fixed-later のどちらかを付けて")
    prev = marks.get(hits[0][0], {})
    rec = {"id": hits[0][0], "tool": hits[0][1], "adopted": a.adopted or prev.get("adopted"), "fixed_later": a.fixed_later or prev.get("fixed_later"),
           "note": a.note or prev.get("note", ""), "marked_at": time.strftime("%Y-%m-%d %H:%M:%S")}
    open(OUT, "a", encoding="utf-8").write(json.dumps(rec, ensure_ascii=False) + "\n"); print(json.dumps(rec, ensure_ascii=False))


if __name__ == "__main__":
    main()
