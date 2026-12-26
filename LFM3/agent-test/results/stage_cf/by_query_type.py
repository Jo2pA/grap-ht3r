#!/usr/bin/env python3
# Stage CF, reference breakdown (decided before judging, not part of Q1-Q4): topics by search-term type = number of ASCII key terms in the request (0 / 1 / 2+).
#   cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_cf/by_query_type.py  -> results/stage_cf/by_query_type.json
import json, os
H = os.path.dirname(os.path.abspath(__file__)); T = json.load(open(os.path.join(H, "summary.json"), encoding="utf-8"))["topics"]; out = {}
for i, v in T.items():
    g = out.setdefault(str(min(len(v["key_terms"]), 2)), {"topics": 0, "fetched": 0, "no_text": 0, "missing_key": 0, "d1_other": 0, "passed": 0, "rel": 0, "top": 0, "top_rel": 0, "zero_rel_topics": 0, "ids": []})
    for k in ("fetched", "no_text", "missing_key", "d1_other", "passed", "rel", "top", "top_rel"): g[k] += v[k]
    g["topics"] += 1; g["zero_rel_topics"] += v["rel"] == 0; g["ids"].append(f"{i}:{v['rel']}/{v['passed']}")
for k in sorted(out): g = out[k]; g["rel_per_topic"] = round(g["rel"] / g["topics"], 2); print("key terms", k if k != "2" else "2+", g)
json.dump(out, open(os.path.join(H, "by_query_type.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
