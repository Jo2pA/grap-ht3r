"""陰性対照: 当てる編集を壊したとき、replay_hz の照合 A・B・C が外れることを確かめる。再実行: python3 -I results/stage_hz/replay_control.py"""
import json, os, sys
sys.argv = [sys.argv[0]]; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import replay_hz as R
d = os.path.join(R.CA, "runs_hz1", "H-1"); ws0 = os.path.join(R.WSROOT, "HXZ_r1", "H-1")
v = json.load(open(os.path.join(R.CA, "HXZ_results_r1.json")))["H-1"]; slog = json.load(open(os.path.join(d, "steps_log.json")))
orig = R.snap(R.FXD["HXZ"])
real = R.apply_patch
for name, fake in (("real", real), ("drop_last_line", lambda t, p: (lambda n: None if n is None else n[: n.rstrip("\n").rfind("\n") + 1])(real(t, p)))):
    R.apply_patch = fake
    st, bad, notes, _ = R.run_phase(d, "build2", orig, slog, ws0)
    ev, _ = R.evaluate(st, "HXZ", "H-1")
    fin, bad2, _, _ = R.run_phase(d, "fix", st, slog, ws0)
    print(name, "A_bad", len(bad) + len(bad2), "B_match", ev == {"tests_ok": True, "cli_ok": True, "acc": v["build_tries"][1]["acc"]}, "C", fin == R.snap(ws0))
