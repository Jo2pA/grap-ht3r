#!/usr/bin/env python3
"""段階SW5 の選び方の確かめ（2026-12-19、Claude）: 各書く段の試し（採った物も捨てた物も）を保存記録から作り直し、
回す側の確かめ（既存テスト＋CLI）の判定と J1 の判定が一致するかを数える。モデルは呼ばない。
再実行: cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_sw3/selector_check.py [SW5|HXSW5]
"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); RES = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(RES, "stage_sw2")); sys.path.insert(0, os.path.join(RES, "stage_cav"))
import replay_build as rb, cli_check  # noqa: E402
STAGE = sys.argv[1] if len(sys.argv) > 1 else "SW5"   # 2026-12-19: HXSW5 も見られるように（引数で段階名）
import subprocess
def unit_ok(ws):
    return subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests"], cwd=ws, capture_output=True, timeout=60,
                          env={"PATH": os.environ.get("PATH", ""), "PYTHONDONTWRITEBYTECODE": "1"}).returncode == 0
n = agree = 0
for pre, rep, task, v, run_root, ws in rb.targets(False):
    if pre != STAGE: continue
    for t in v["build_tries"]:
        b = rb.replay(run_root, ws, "build", t["phase"], rb.check_hy.FX["shelf"] if STAGE.startswith("HY") else rb.FX)
        sel = unit_ok(b) and (cli_check.check(b, *cli_check.SHELF) if STAGE.startswith("HY") else cli_check.check(b))["ok"]; j1 = (rb.check_hy.check if STAGE.startswith("HY") else rb.check_hx.check if STAGE.startswith("HX") else rb.check_xr.check)(task, b)["pass"]
        n += 1; agree += sel == j1
        print(f"r{rep} {task} {t['phase']:7} recorded_ok={t['ok']!s:5} replay_selector={sel!s:5} J1={j1!s:5} {'' if sel == j1 else '<-- disagree'}")
print(f"agree {agree}/{n}")
