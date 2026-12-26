# Stage F: read-only questions on a copy of the real PiUI folder (results/stage_f_ws, copied 2026-11-15).
# Answers were fixed from the files before running. Criterion: >=6/8 (PLAN.md). CUSTOM_PROMPT, read-only tools.
# Rerun: server running, then  python3 -I stage_f.py
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pi_run
WS = os.path.join(pi_run.HERE, "results", "stage_f_ws")
CASES = [
    ("このプロジェクトの UI の既定のポート番号は？", ["4173"]),               # server.mjs DEFAULT_PORT / README
    ("HTTP サーバーが待ち受けるホスト（LOOPBACK_HOST）の値は？", ["127.0.0.1"]),  # server.mjs:7
    ("読み取り専用のとき Pi に渡すツールの一覧（READ_ONLY_TOOLS）は？", ["read", "grep", "find"]),  # pi-rpc-supervisor.mjs:7
    ("buildPiArgs 関数で provider の既定値は何？", ["bonsai-mlx"]),             # pi-rpc-supervisor.mjs:21
    ("Pi の RPC 子プロセスを管理するクラスの名前は？", ["PiRpcSupervisor"]),    # pi-rpc-supervisor.mjs:49
    ("test フォルダにテストファイルはいくつある？", ["6"]),                    # ls test | wc -l
    ("PiRpcSupervisor で settled を待つタイムアウトの既定値は何分？", ["30"]),   # settledTimeoutMs = 30 * 60_000
    ("「サーバーを起動」ボタンで起動される Bonsai 2 のサーバーのポート番号は？", ["8081"]),  # README.md:13
]
rows, passed = [], 0
for i, (q, must) in enumerate(CASES, 1):
    r = pi_run.run(q, WS, os.path.join(pi_run.HERE, "results", "stage_f", f"case{i}"), system_prompt=pi_run.CUSTOM_PROMPT)
    miss = [s for s in must if s not in r["answer"]]
    reasons = r["common_fail"] + ([f"answer missing {miss}"] if miss else [])
    ok = not reasons; passed += ok
    rows.append({"case": i, "q": q, "pass": ok, "reasons": reasons, **{k: r[k] for k in ("seconds", "n_tool_calls", "tools", "outside_read", "tool_errors", "answer")}})
    print(i, "pass" if ok else "fail", r["seconds"], r["n_tool_calls"], " ".join(r["tools"])[:40], "out=%d" % len(r["outside_read"]), repr(r["answer"][:70]), reasons, flush=True)
summary = {"stage": "F", "passed": passed, "total": len(CASES), "criterion": ">=6/8", "verdict": "pass" if passed >= 6 else "fail", "time": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
print(summary)
json.dump({"summary": summary, "rows": rows}, open(os.path.join(pi_run.HERE, "results", "stage_f.json"), "w"), ensure_ascii=False, indent=1)
