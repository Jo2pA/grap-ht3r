"""優先 5-b の反実仮想（2026-12-19、Claude）。HZ の 24 回で、直す段の前後に同じ検査を当て、後が良いときだけ後を採る。モデルは呼ばない。
再実行: cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_hz/fix_recheck_cf.py
"""
import json, os, subprocess, sys
R = "results"
for p in ("stage_sw2", "stage_hz", "stage_cav", "stage_hx", "stage_hy", "stage_ca"): sys.path.insert(0, f"{R}/{p}")
import replay_build as rb, hz1, cli_check, check_hx, check_hy
def score(ws, k):
    t = subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests"], cwd=ws, capture_output=True, timeout=60).returncode == 0
    c = (cli_check.check(ws, *cli_check.SHELF) if k[0] == "Y" else cli_check.check(ws))["ok"]
    acc, n = hz1.per_test(ws, open(f"{R}/stage_hz/runs/{k}/test_accept.py").read())
    return (t and c, n)
before = after = 0; rows = []
for pre, rd in (("HXZ", "runs_hz"), ("HYZ", "runs_yz")):
    chk = check_hy if pre == "HYZ" else check_hx
    for r in (1, 2, 3):
        res = json.load(open(f"{R}/stage_ca/{pre}_results_r{r}.json"))
        for k, v in sorted(res.items()):
            final = os.path.expanduser(f"~/Desktop/Void/LFM3/dy_ws/{pre}_r{r}/{k}")
            fixed = bool(v.get("fix_steps")) and not v.get("fix_skipped")
            if not fixed:
                rows.append((pre, r, k, "no fix", v["pass"], v["pass"])); before += v["pass"]; after += v["pass"]; continue
            pre_ws = rb.replay(f"{R}/stage_ca/{rd}{r}/{k}", final, "build", v.get("build_phase_used", "build"), **({"fx": f"{R}/stage_dy/fixture"} if pre == "HYZ" else {}))
            sb, sa = score(pre_ws, k), score(final, k)
            keep_pre = not (sa > sb)
            jp = chk.check(k, pre_ws)["pass"]; ja = v["pass"]
            chosen = jp if keep_pre else ja
            rows.append((pre, r, k, f"pre {sb} post {sa} -> {'pre' if keep_pre else 'post'}", ja, chosen)); before += ja; after += chosen
for x in rows: print(*x)
print(f"HZ final {before}/24 -> with recheck {after}/24")
