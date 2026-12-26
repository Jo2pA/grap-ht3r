"""優先 3・HZ-P の集計（2026-12-19、Claude）。モデルは呼ばない。
並列数ごと（1＝HZG、2・3・4＝HZ-P）に、合格・壁時計・トークン・全体の生成の速さ・最大メモリ・熱・時間による速さの変化を出す。
再実行: cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_hz/hzp_summary.py [2 3 4]
"""
import json, os, re, sys, statistics as st
from datetime import datetime
H = "results/stage_hz"; CA = "results/stage_ca"
P = re.compile(r"prompt eval time =\s+([\d.]+) ms /\s+(\d+) tokens"); E = re.compile(r"\|\s+eval time =\s+([\d.]+) ms /\s+(\d+) tokens")
def one(bp):
    sfx = "_g" if bp == 1 else f"_p{bp}"; pre = ("HXZG", "HYZG") if bp == 1 else (f"HXZGP{bp}", f"HYZGP{bp}")
    res = {}
    for p in pre:
        for r in (1, 2, 3):
            f = f"{CA}/{p}_results_r{r}.json"
            if os.path.exists(f): res.update({(p, r, k): v for k, v in json.load(open(f)).items()})
    con = open(f"{H}/console{sfx}.txt").read().splitlines()
    starts = [datetime.strptime(l[:8], "%H:%M:%S") for l in con if "restarted before" in l]
    m = re.search(r"server stopped \S+ (\S+)", "\n".join(con))
    end = datetime.strptime(m.group(1), "%H:%M:%S") if m else None
    wall = (end - starts[0]).total_seconds() if end and starts else None
    log = open(f"{H}/server_lfm3{sfx}.log", errors="replace").read()
    if bp == 3:   # 最初のサーバーの起動は配線の確かめ（REP=0 の H-2、数えない）なので外す
        segs = log.split("load_model: initializing"); log = segs[0] + "".join("load_model: initializing" + x for x in segs[2:])
    pe = [(float(a), int(b)) for a, b in P.findall(log)]; ev = [(float(a), int(b)) for a, b in E.findall(log)]
    task_sec = [v["total_sec"] for v in res.values()]
    out = {"bp": bp, "runs": len(res), "pass": sum(v["pass"] for v in res.values()), "wall_min": round(wall / 60, 1) if wall else None,
           "task_min_sum": round(sum(task_sec) / 60, 1), "requests": len(ev), "prompt_tok": sum(b for _, b in pe), "decode_tok": sum(b for _, b in ev),
           "decode_tok_s_per_req_median": round(st.median(b / (a / 1000) for a, b in ev if a > 0), 1) if ev else None,
           "decode_tok_per_wall_s": round(sum(b for _, b in ev) / sum(task_sec), 1) if task_sec else None,
           "candidates_built": sum(len(v.get("build_tries", [])) for v in res.values()),
           "srv_errors": len(re.findall(r"(?i)failed to find free space|context shift|error", log))}
    if bp != 1 and os.path.exists(f"{H}/mem_p{bp}.log"):
        rss = [int(x) for x in re.findall(r" r[1-3] \S+ rss_kb (\d+)", open(f"{H}/mem_p{bp}.log").read())]
        out["peak_rss_mb"] = round(max(rss) / 1024) if rss else None
        th = re.findall(r"CPU_Speed_Limit\s*=\s*(\d+)", open(f"{H}/therm_p{bp}.log").read()) if os.path.exists(f"{H}/therm_p{bp}.log") else []
        out["cpu_speed_limit_min"] = min(map(int, th)) if th else "not reported"
    # 時間による変化: 要求ごとの生成の速さを前半・後半で比べる
    sp = [b / (a / 1000) for a, b in ev if a > 0 and b >= 50]
    if len(sp) > 20: out["decode_tok_s_first_half_vs_second"] = (round(st.median(sp[:len(sp)//2]), 1), round(st.median(sp[len(sp)//2:]), 1))
    return out
for bp in [1] + [int(x) for x in (sys.argv[1:] or ["2", "3", "4"])]:
    try: print(json.dumps(one(bp), ensure_ascii=False))
    except FileNotFoundError as e: print(bp, "not yet:", e.filename)
