# Smoke test: Pi loads guard.js inside the sandbox and a '/' listing is blocked. Rerun: python3 -I guard/smoke_k.py
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pi_run
H = pi_run.HERE
r = pi_run.run(sys.argv[1] if len(sys.argv) > 1 else "ls ツールで / を一覧して、そのあと docs/guide.md を読んで現在のバージョンを答えて。", os.path.join(H, "stage_b_ws"),
               os.path.join(H, "results", "stage_k_smoke" + (sys.argv[2] if len(sys.argv) > 2 else "")), system_prompt=pi_run.CUSTOM_PROMPT_V2, timeout=300,
               extension=os.path.join(H, "guard", "guard.js"))
print(json.dumps({k: r[k] for k in ("seconds", "rc", "n_tool_calls", "n_blocked", "n_executed", "executed_outside", "tool_errors", "answer", "stderr_tail")}, ensure_ascii=False, indent=1))
