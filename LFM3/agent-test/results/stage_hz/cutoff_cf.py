"""段階HZ・HZG の記録から、書き直しの打ち切り（2 回目で受け入れの数が前より増えなければ止める）の反実仮想を数える（2026-12-19、Claude）。モデルは呼ばない。
採る回が変わる件・書く段の回数の減り方を出す。新しく回した結果ではない。
再実行: cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_hz/cutoff_cf.py
"""
import json
rows = []
for pre in ("HXZ", "HYZ", "HXZG", "HYZG"):
    for r in (1, 2, 3):
        for k, v in json.load(open(f"results/stage_ca/{pre}_results_r{r}.json")).items():
            t = v["build_tries"]; used = v["build_phase_used"]
            # 打ち切りの規則: 2 回目まで回したあと、2 回目が既存テスト＋CLI を通り、受け入れの数が 1 回目以下なら止める
            cut = t
            if len(t) >= 3 and t[1]["ok"] and t[1].get("acc_pass", 0) <= t[0].get("acc_pass", 0): cut = t[:2]
            good = [x for x in cut if x["ok"]]
            pick = max(good, key=lambda x: x["acc_pass"])["phase"] if good else cut[-1]["phase"]
            if cut and cut[-1]["ok"] and cut[-1]["acc_pass"] == cut[-1]["acc_total"]: pick = cut[-1]["phase"]
            rows.append((pre, r, k, len(t), len(cut), used, pick, v["pass"]))
changed = [x for x in rows if x[5] != x[6]]
print("runs", len(rows), "builds", sum(x[3] for x in rows), "->", sum(x[4] for x in rows), " pick changed", len(changed))
for x in changed: print("  changed", x)
