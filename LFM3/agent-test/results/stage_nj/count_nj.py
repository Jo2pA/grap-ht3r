#!/usr/bin/env python3
"""段階NJ: 記録だけで「Jev が無かったら」を数える（PLAN.md の段階NJ の事前記録どおり）。
再実行: cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_nj/count_nj.py  -> results/stage_nj/NJ_counts.json"""
import json, os
from collections import Counter

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
ENTRY_TH, FITS_TH = 0.3, 0.7

# stage -> (files, multi_v2, use_entry, kind)
STAGES = {
    "EB": (["stage_eb/EB_results.json"], False, False, "normal"),
    "EC-2": (["stage_ec/EC2_results.json"], False, False, "normal"),
    "EE": (["stage_ee/EE_results.json"], False, True, "forced"),
    "EF": (["stage_ef/EF_results.json"], False, True, "forced"),
    "EG": (["stage_eg/EG_results.json", "stage_eg/EG_results_r2.json", "stage_eg/EG_results_r3.json"], False, True, "forced"),
    "EJ": (["stage_ej/EJ_results.json"], True, True, "normal"),
    "EJ-c": (["stage_ej/EJb_results.json"], True, True, "normal"),
    "ML": (["stage_ml/ML_results.json"], True, True, "normal"),
}

def load(f):
    return json.load(open(os.path.join(R, f)))

def jev_stops_entry(v, multi_v2, use_entry):
    e = v.get("entry") or {}
    if use_entry and e and any(x is None or x >= ENTRY_TH for x in e.values()):
        return "entry"
    f = v.get("fits")
    if f is None:
        return "fits_none"
    if f < FITS_TH and not (multi_v2 and v.get("which") == "multi_file_edit"):
        return "fits"
    return None

ACTUAL_FITS = {**{k: v["fits"] for k, v in load("stage_eb/EB_results.json").items()},
               **{k: v["fits"] for k, v in load("stage_ej/EJ_results.json").items() if k in ("P-7", "P-8")}}
out = {"entry": {}, "forced": {}, "final_gate": {}, "rows": []}
for st, (files, mv2, ue, kind) in STAGES.items():
    c = Counter()
    for f in files:
        for tid, v in load(f).items():
            gold = v.get("gold_type")
            stop = jev_stops_entry(v, mv2, ue)
            row = {"stage": st, "file": f, "id": tid, "gold": gold, "which": v.get("which"), "fits": v.get("fits"),
                   "entry": v.get("entry"), "jev_stop": stop, "route": v.get("route"), "pass": v.get("pass")}
            if kind == "forced":
                # Jev の入口の判断に関係なく LFM3 に通した段。記録の fits は送っていない 1.0 なので、
                # 同じ課題に Jev が実際に返した fits（EB の T3-*/H-5、EJ の P-7/P-8）で止めたかを決める。
                real = ACTUAL_FITS.get(tid)
                stop = "fits" if real is not None and real < FITS_TH else None
                row["fits_actual"] = real
                raw = v.get("check_pass_raw")
                key = ("jev_stop" if stop else "jev_pass") + ("/lfm_ok" if raw else "/lfm_ng")
                c[key] += 1; row["lfm_raw"] = raw
            else:
                if gold is None:
                    c["out_of_type/" + ("stopped" if stop else "PASSED")] += 1
                else:
                    c["in_type/" + ("stopped" if stop else "passed")] += 1
                    if not stop and v.get("which") != gold:
                        c["in_type/passed_wrong_which"] += 1
                    if not stop:
                        c["in_type/passed_and_" + ("pass" if v.get("pass") else "fail")] += 1
                    else:
                        c["in_type/stopped_outcome_" + ("pass" if v.get("pass") else "fail")] += 1
            # 最後の関所（記録に gate があるもの）
            for t in v.get("tries") or []:
                g = t.get("gate") if isinstance(t, dict) else None
                if g:
                    fin_ok = v.get("pass")  # 1 試行で終わった件だけ最終の合否 = その試行の合否
                    one = len(v.get("tries")) == 1
                    if one:
                        out["final_gate"].setdefault(st, Counter())[("stop" if g.get("stop") else "pass") + ("/ok" if fin_ok else "/ng")] += 1
                    else:
                        out["final_gate"].setdefault(st, Counter())["multi_try_unknown"] += 1
            out["rows"].append(row)
    (out["forced"] if kind == "forced" else out["entry"])[st] = c

# EI: 試行ごとに check_pass と gate がある
for r in ("r1", "r2"):
    c = Counter()
    for tid, v in load(f"stage_ei/EI_results_{r}.json").items():
        for t in v.get("tries") or []:
            if t.get("fallback_why"):
                c["fallback_before_gate"] += 1; continue
            c[("stop" if t.get("gate_stop") else "pass") + ("/ok" if t.get("check_pass") else "/ng")] += 1
        c["first_try_" + ("ok" if v.get("first_try_check_pass") else "ng") + "_final_" + str(v.get("outcome"))] += 1
    out["final_gate"]["EI-" + r] = c

for k in ("entry", "forced", "final_gate"):
    out[k] = {s: dict(c) for s, c in out[k].items()}
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "NJ_counts.json"), "w"), ensure_ascii=False, indent=1)
for k in ("entry", "forced", "final_gate"):
    print("==", k)
    for s, c in out[k].items():
        print(" ", s, dict(sorted(c.items())))
