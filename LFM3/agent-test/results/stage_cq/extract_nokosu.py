#!/usr/bin/env python3
# Stage CQ (PLAN.md): pull the verbatim utterances of the "残す" group from stage CO (layer 1, machine only, no LLM).
# Reuses stage CO's filter and regexes by executing count_request_types.py up to the point where `req` exists (no file writes).
#   cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_cq/extract_nokosu.py  -> results/stage_cq/nokosu_utterances.json
import json, os
H = os.path.dirname(os.path.abspath(__file__)); CO = os.path.join(os.path.dirname(H), "stage_co", "count_request_types.py")
src = open(CO, encoding="utf-8").read(); src = src[: src.index("top = sorted")]  # stop before any output is written
g = {"__file__": CO}; exec(compile(src, CO, "exec"), g)
TYS = ["文書化する", "ドキュメント化する", "記録する", "記載する", "追記する", "残して", "スキル化する", "書いて", "Wiki化する", "反映する", "更新する"]  # = stage CO GROUPS["残す（文書・記録・スキル）"]
rows = [r for r in g["req"] if set(r["types"]) & set(TYS)]
rows.sort(key=lambda r: r["ts"])
out = [{"id": f"N{i+1:03d}", **r} for i, r in enumerate(rows)]
json.dump(out, open(os.path.join(H, "nokosu_utterances.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(len(out), "utterances;", sum(not r["needs_context"] for r in out), "without pointing words;", len({r["project"] for r in out}), "projects")
