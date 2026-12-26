# Runs every test_* function in tests/test_*.py of the current directory (same logic as stage_g.run_tests).
# Used by guard/check.js after each edit. Run: python3 -I -B guard/run_tests.py   (cwd = workspace)
import sys, importlib.util, glob, os
sys.path.insert(0, "src"); n = 0
for f in sorted(glob.glob("tests/test_*.py")):
    s = importlib.util.spec_from_file_location(os.path.basename(f)[:-3], f); m = importlib.util.module_from_spec(s); s.loader.exec_module(m)
    for k in dir(m):
        if k.startswith("test_"): getattr(m, k)(); n += 1
print(f"{n} tests passed")
