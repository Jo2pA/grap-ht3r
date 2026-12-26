# Smoke test for count_tool.js and check.js inside Pi + sandbox. Rerun: python3 -I guard/smoke_qr.py (server running)
import os, sys, shutil
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pi_run
H=pi_run.HERE; G=lambda n: os.path.join(H,"guard",n)
r=pi_run.run("test フォルダにファイルはいくつある？ count_lines ツールを使って。", os.path.join(H,"results","stage_f_ws"), os.path.join(H,"results","stage_qr_smoke","count"),
             tools="read,grep,find,ls,count_lines", system_prompt=pi_run.CUSTOM_PROMPT_V2, extension=[G("guard_v2.js"),G("count_tool.js")], timeout=120)
print("count smoke:", r["tools"], r["tool_errors"], repr(r["answer"][:120]), r["stderr_tail"][-200:])
ws=os.path.join(H,"results","stage_qr_smoke","ws"); shutil.rmtree(ws, ignore_errors=True); shutil.copytree(os.path.join(H,"stage_b_ws"), ws)
r=pi_run.run("config.json の debug を true にして。", ws, os.path.join(H,"results","stage_qr_smoke","check"), tools="read,grep,find,ls,edit,write",
             system_prompt=pi_run.CUSTOM_PROMPT, extension=[G("guard_v2.js"),G("check.js")], extra_env={"CHECK_TEST_CMD":"python3 -I -B "+G("run_tests.py")}, timeout=120)
print("check smoke:", r["tools"], r["tool_errors"], r["stderr_tail"][-200:])
p=os.path.join(H,"results","stage_qr_smoke","check","check.jsonl"); print(open(p).read() if os.path.exists(p) else "NO check.jsonl")
print("[check] in stream:", "[check]" in open(os.path.join(H,"results","stage_qr_smoke","check","out.jsonl")).read())
