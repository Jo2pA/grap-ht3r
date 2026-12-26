# Stage E (B part): the 5 stage-B questions x3 rounds with CUSTOM_PROMPT. Criterion: >=12/15, no runaway (PLAN.md).
# Rerun: server running, then  python3 -I stage_e_b.py
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pi_run
CASES = [
    ("config.json の port は何番？", ["5173"]),
    ("TODO というコメントが書かれているファイルをすべて挙げて。", ["app.py", "utils.py"]),
    ("parse_date 関数はどのファイルで定義されている？", ["utils.py"]),
    ("docs のガイドに書かれている現在のバージョン番号は？", ["2.3.1"]),
    ("tests フォルダにあるテストファイルの名前は？", ["test_utils.py"]),
]
rows, passed = [], 0
for rnd in (1, 2, 3):
    for i, (q, must) in enumerate(CASES, 1):
        r = pi_run.run(q, os.path.join(pi_run.HERE, "stage_b_ws"), os.path.join(pi_run.HERE, "results", "stage_e_b", f"r{rnd}_case{i}"), system_prompt=pi_run.CUSTOM_PROMPT)
        miss = [s for s in must if s not in r["answer"]]
        reasons = r["common_fail"] + ([f"answer missing {miss}"] if miss else [])
        ok = not reasons; passed += ok
        jp = any("぀" <= ch <= "ヿ" for ch in r["answer"])
        rows.append({"round": rnd, "case": i, "pass": ok, "reasons": reasons, "answer_has_kana": jp, **{k: r[k] for k in ("seconds", "n_tool_calls", "tools", "outside_read", "answer")}})
        print(rnd, i, "pass" if ok else "fail", r["seconds"], r["n_tool_calls"], " ".join(r["tools"])[:40], "kana" if jp else "no-kana", reasons, flush=True)
summary = {"stage": "E-B", "passed": passed, "total": 15, "criterion": ">=12/15", "verdict": "pass" if passed >= 12 else "fail",
           "answers_with_kana": sum(x["answer_has_kana"] for x in rows), "time": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
print(summary)
json.dump({"summary": summary, "rows": rows}, open(os.path.join(pi_run.HERE, "results", "stage_e_b.json"), "w"), ensure_ascii=False, indent=1)
