"""HZD-0（データの棚卸し）と HZ-P の P0（時間の内訳）。2026-12-19 Claude（Opus 5.5）。モデルは呼ばない。読むだけ。
再実行: python3 -I results/stage_hz/hzd0_p0.py   （agent-test から。HZG は P0_SET=g を付ける）
出力: results/stage_hz/hzd0_inventory.csv, p0_steps.csv, p0_summary.json
"""
import csv, glob, json, os, re, statistics as st
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
CA = os.path.join(HERE, "..", "stage_ca")
WS = os.path.expanduser("~/Desktop/Void/LFM3/dy_ws")
ts = lambda s: datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()

# ---- 1. 棚卸し（24 回） ----
inv, steps_rows = [], []
G = os.environ.get("P0_SET", "") == "g"   # 優先 2（2026-12-19 21:1x）: P0_SET=g で HZG の記録を読む。出力の名前に _g を付ける。既定は今までと同じ
SFX = "_g" if G else ""
for pre, rdir, ws in ((("HXZG", "runs_hg", "HXZG_r"), ("HYZG", "runs_yg", "HYZG_r")) if G else (("HXZ", "runs_hz", "HXZ_r"), ("HYZ", "runs_yz", "HYZ_r"))):
    for r in (1, 2, 3):
        res = json.load(open(os.path.join(CA, f"{pre}_results_r{r}.json")))
        for tid, v in res.items():
            d = os.path.join(CA, f"{rdir}{r}", tid)
            bt = v.get("build_tries", [])
            sessions = glob.glob(os.path.join(d, "*", "*", "run", "2026-*.jsonl"))
            stepdirs = glob.glob(os.path.join(d, "*", "*", "run"))
            slog = json.load(open(os.path.join(d, "steps_log.json")))
            inv.append(dict(
                set=pre, r=r, task=tid, passed=v["pass"], tests_ok=v["tests_ok"], probe_ok=v["probe_ok"],
                n_build_tries=len(bt), tries_ok="".join("1" if t["ok"] else "0" for t in bt),
                acc_per_try="/".join(f"{t.get('acc_pass')}of{t.get('acc_total')}" for t in bt),
                phase_used=v.get("build_phase_used"), n_fix_steps=len(v.get("fix_steps") or []),
                failed_steps=";".join(v.get("failed_steps", [])), n_step_runs=v.get("n_step_runs"),
                steps_log_len=len(slog), step_dirs=len(stepdirs), session_files=len(sessions),
                diff_txt=os.path.exists(os.path.join(d, "diff.txt")), check_json=os.path.exists(os.path.join(d, "check.json")),
                final_ws=os.path.isdir(os.path.join(WS, f"{ws}{r}", tid)),
                total_sec=v["total_sec"], fix_plan_sec=v.get("fix_sec", 0)))
            # ---- 2. 段ごとの時間（会話の記録の時刻から） ----
            for sj in sorted(sessions):
                phase, sub = sj.split(os.sep)[-4], sj.split(os.sep)[-3]
                prev = None; llm = tool = 0.0; tin = tout = tcache = 0; nreq = 0; first = last = None
                for line in open(sj):
                    e = json.loads(line); t = ts(e["timestamp"]) if "timestamp" in e else None
                    if t is None: continue
                    first = first or t; last = t
                    m = e.get("message") or {}
                    if e.get("type") == "message" and m.get("role") == "assistant":
                        llm += t - prev; nreq += 1
                        u = m.get("usage") or {}; tin += u.get("input", 0); tout += u.get("output", 0); tcache += u.get("cacheRead", 0)
                    elif e.get("type") == "message" and m.get("role") == "toolResult":
                        tool += t - prev
                    if e.get("type") == "message": prev = t
                k, a = int(sub.split("_")[0]), int(sub.split("_a")[1])
                rec = next((s for s in slog if s["phase"] == phase and s["k"] == k and s["attempt"] == a), None)
                steps_rows.append(dict(set=pre, r=r, task=tid, phase=phase, step=sub, step_sec=rec["sec"] if rec else None,
                                       span_sec=round(last - first, 1), llm_sec=round(llm, 1), tool_sec=round(tool, 1),
                                       n_req=nreq, in_tok=tin, cache_tok=tcache, out_tok=tout, ok=rec["ok"] if rec else None))

# ---- 3. サーバーの記録（全要求の読み込み／生成の内訳） ----
P = re.compile(r"prompt eval time =\s+([\d.]+) ms /\s+(\d+) tokens")
E = re.compile(r"\|\s+eval time =\s+([\d.]+) ms /\s+(\d+) tokens")
pe = [(float(a), int(b)) for a, b in P.findall(open(os.path.join(HERE, f"server_lfm3{SFX}.log")).read())]
ev = [(float(a), int(b)) for a, b in E.findall(open(os.path.join(HERE, f"server_lfm3{SFX}.log")).read())]
loads = len(re.findall(r"restarted before", open(os.path.join(HERE, f"console{SFX}.txt")).read()))

# ---- 4. 課題 1 件の壁時計の内訳 ----
con = open(os.path.join(HERE, f"console{SFX}.txt")).read().splitlines()
starts = [datetime.strptime(l[:8], "%H:%M:%S") for l in con if "restarted before" in l]
end = datetime.strptime(re.search(r"server stopped \S+ (\S+)", "\n".join(con)).group(1), "%H:%M:%S")
wall = (end - starts[0]).total_seconds()
task_sum = sum(x["total_sec"] for x in inv)
step_sum = sum(s["step_sec"] or 0 for s in steps_rows)
span_sum = sum(s["span_sec"] for s in steps_rows)
llm_sum = sum(s["llm_sec"] for s in steps_rows); tool_sum = sum(s["tool_sec"] for s in steps_rows)
fixplan_sum = sum(x["fix_plan_sec"] for x in inv)
pe_ms = sum(a for a, _ in pe); ev_ms = sum(a for a, _ in ev)
summ = dict(
    runs=len(inv), passed=sum(x["passed"] for x in inv), step_runs=len(steps_rows),
    wall_sec=wall, task_total_sec=round(task_sum, 1), between_tasks_sec=round(wall - task_sum, 1),
    step_sec=round(step_sum, 1), session_span_sec=round(span_sum, 1), llm_wait_sec=round(llm_sum, 1), tool_sec=round(tool_sum, 1),
    fix_plan_sec=round(fixplan_sum, 1),
    checks_and_other_sec=round(task_sum - step_sum - fixplan_sum, 1),
    step_outside_session_sec=round(step_sum - span_sum, 1),
    server=dict(requests=len(pe), prompt_eval_sec=round(pe_ms / 1000, 1), prompt_tok=sum(b for _, b in pe),
                decode_sec=round(ev_ms / 1000, 1), decode_tok=sum(b for _, b in ev),
                prefill_tok_s=round(sum(b for _, b in pe) / (pe_ms / 1000), 1), decode_tok_s=round(sum(b for _, b in ev) / (ev_ms / 1000), 1),
                decode_tok_s_median=round(st.median(b / (a / 1000) for a, b in ev if a > 0), 1)),
    restarts=loads,
    per_task_sec=dict(median=st.median(x["total_sec"] for x in inv), min=min(x["total_sec"] for x in inv), max=max(x["total_sec"] for x in inv)),
)
for name, rows in ((f"hzd0_inventory{SFX}.csv", inv), (f"p0_steps{SFX}.csv", steps_rows)):
    with open(os.path.join(HERE, name), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
json.dump(summ, open(os.path.join(HERE, f"p0_summary{SFX}.json"), "w"), ensure_ascii=False, indent=1)
print(json.dumps(summ, ensure_ascii=False, indent=1))
