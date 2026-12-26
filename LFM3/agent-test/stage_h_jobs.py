# The 9 jobs of stage H, shared so stage K uses exactly the same questions and workspaces.
import os
import pi_run
H = pi_run.HERE
JOBS = [("E-Q2", os.path.join(H, "stage_b_ws"), "TODO というコメントが書かれているファイルをすべて挙げて。", ["app.py", "utils.py"]),
        ("F-Q6", os.path.join(H, "results", "stage_f_ws"), "test フォルダにテストファイルはいくつある？", ["6"]),
        ("F-Q7", os.path.join(H, "results", "stage_f_ws"), "PiRpcSupervisor で settled を待つタイムアウトの既定値は何分？", ["30"])]
