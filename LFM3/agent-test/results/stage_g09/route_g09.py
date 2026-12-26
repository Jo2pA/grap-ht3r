"""段階G09-0 の集計（2026-12-19、Claude）。LFM3 だけの結果を、既存テスト＋段階HZ の受け入れテストで振り分け、落ちた件は HZG の結果を使う。
再実行: cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_g09/route_g09.py
"""
import json, os, subprocess, sys
R = "results"; sys.path.insert(0, f"{R}/stage_hz"); sys.path.insert(0, f"{R}/stage_ca")
import hz1
tot_l = tot_route = tot_hzg = 0; p_route = p_hzg = p_l = v_l = 0; rows = []
for ts, pre in (("hx", "HXZG"), ("hy", "HYZG")):
    for r in (1, 2, 3):
        L = json.load(open(f"{R}/stage_xr/XR_results_{ts}_lfm3_r{r}.json")); G = json.load(open(f"{R}/stage_ca/{pre}_results_r{r}.json"))
        for k in sorted(G):
            ws = os.path.expanduser(f"~/Desktop/Void/LFM3/dy_ws/XR_{ts}_lfm3_r{r}/{k}")
            t = subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests"], cwd=ws, capture_output=True, timeout=60).returncode == 0
            acc, n = hz1.per_test(ws, open(f"{R}/stage_hz/runs/{k}/test_accept.py").read())
            v = t and acc and n == len(acc); l = L[k]; g = G[k]
            tot_l += l["sec"]; tot_hzg += g["total_sec"]; tot_route += l["sec"] + (0 if v else g["total_sec"])
            fp = l["pass"] if v else g["pass"]; p_route += fp; p_hzg += g["pass"]; p_l += l["pass"]; v_l += v
            rows.append((ts, r, k, l["pass"], t, f"{n}/{len(acc)}", v, g["pass"], fp, l["sec"]))
for x in rows: print(*x)
print(f"LFM3 alone J1 {p_l}/24  V-pass {v_l}/24")
print(f"route pass {p_route}/24 vs HZG {p_hzg}/24; minutes route {tot_route/60:.0f} vs HZG {tot_hzg/60:.0f} ratio {tot_route/tot_hzg:.2f}; LFM3-alone minutes {tot_l/60:.0f}")
