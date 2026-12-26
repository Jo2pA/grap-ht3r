"""HZ の候補コードの作り直し（PREREG_replay.md）。2026-12-19 Claude（Opus 5.5）。モデルは呼ばない。
再実行: python3 -I results/stage_hz/replay_hz.py [--save]   （agent-test から。--save で candidates/ に保存し probe で評価し直す）
出力: results/stage_hz/replay_results.json, replay_summary.txt（--save で candidates/）
"""
import glob, json, os, re, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__)); RES = os.path.dirname(HERE); CA = os.path.join(RES, "stage_ca")
for p in (os.path.join(RES, "stage_dy"), os.path.join(RES, "stage_cav"), os.path.join(RES, "stage_hx"), os.path.join(RES, "stage_hy"), HERE, os.path.join(RES, "stage_xr")):
    sys.path.insert(0, p)
import check_dy, cli_check, check_hx, check_hy, check_xr, hz1  # noqa: E402
WSROOT = os.path.expanduser("~/Desktop/Void/LFM3/dy_ws")
SAVE = "--save" in sys.argv
FXD = {"HXZ": check_xr.FX["pantry"], "HYZ": check_hy.FX["shelf"]}


def snap(root):
    return {k: open(v, "rb").read() for k, v in check_dy.walk(root).items()}


def put(snapd):
    d = os.path.join(tempfile.mkdtemp(), "ws")
    for k, b in snapd.items():
        p = os.path.join(d, k); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, "wb").write(b)
    return d


def apply_patch(text, patch):
    """Pi の edit の結果の details.patch（1 ファイル）を当てる。文脈が合わなければ None。"""
    eol = text.endswith("\n"); lines = text.split("\n")
    if eol: lines = lines[:-1]
    out, pos = [], 0; new_eol = eol; markers = []
    pl = patch.split("\n"); i = 0
    while i < len(pl) and not pl[i].startswith("@@"): i += 1
    last_t = None
    while i < len(pl):
        m = re.match(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", pl[i])
        if not m: i += 1; continue
        a = int(m.group(1)); b = int(m.group(2)) if m.group(2) is not None else 1
        start = a - 1 if b > 0 else a
        if start < pos: return None
        out += lines[pos:start]; pos = start; i += 1
        while i < len(pl) and not pl[i].startswith("@@"):
            s = pl[i]
            if s.startswith("\\"): markers.append(last_t)
            elif s == "" and i == len(pl) - 1: pass
            else:
                t, body = s[:1], s[1:]
                if t in (" ", "-"):
                    if pos >= len(lines) or lines[pos] != body: return None
                    pos += 1
                    if t == " ": out.append(body)
                elif t == "+": out.append(body)
                else: return None
                last_t = t
            i += 1
    out += lines[pos:]
    if markers:
        new_eol = not any(t in ("+", " ") for t in markers)
    return "\n".join(out) + ("\n" if new_eol and out else "")


def replay_attempt(state, sess, files, ws0):
    """成功した edit・write を当てる。その手のファイル以外の変更は戻す。"""
    before = dict(state); cur = dict(state); notes = []
    calls = {}
    for line in open(sess):
        e = json.loads(line); m = e.get("message") or {}
        if m.get("role") == "assistant":
            for c in m.get("content", []):
                if c.get("type") == "toolCall": calls[c["id"]] = c
        elif m.get("role") == "toolResult" and m.get("toolName") in ("edit", "write") and not m.get("isError"):
            c = calls[m["toolCallId"]]; path = c["arguments"].get("path", "")
            rel = os.path.relpath(path, ws0) if os.path.isabs(path) else os.path.normpath(path)
            if rel.startswith(".."): notes.append(f"outside {path}"); continue
            if m["toolName"] == "write":
                cur[rel] = c["arguments"].get("content", "").encode()
            else:
                old = cur.get(rel, b"").decode()
                new = apply_patch(old, (m.get("details") or {}).get("patch", ""))
                if new is None:   # 文脈が合わない: edits の文字列置換で試す
                    new = old
                    for ed in c["arguments"].get("edits", []):
                        if new.count(ed["oldText"]) != 1: notes.append(f"edit mismatch {rel}"); break
                        new = new.replace(ed["oldText"], ed["newText"])
                    notes.append(f"patch fallback {rel}")
                cur[rel] = new.encode()
    walkable = set(check_dy.walk(put(cur)))   # 見えないファイルは数えない
    cur = {k: v for k, v in cur.items() if k in walkable}
    for k in set(before) | set(cur):
        if k not in files and before.get(k) != cur.get(k):
            if k in before: cur[k] = before[k]
            else: cur.pop(k)
    return cur, notes


def prompt_ok(prompt, rel, state):
    head = f"[{rel} のいまの中身]\n"
    i = prompt.find(head)
    if i < 0: return False
    seg = prompt[i + len(head):]
    body = state[rel].decode(errors="replace") if rel in state else "(まだ無い)"
    return seg == body or seg.startswith(body + "\n\n[前の")


def tests(ws):
    t = subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests"], cwd=ws, capture_output=True, text=True, timeout=60,
                       env={"PATH": os.environ.get("PATH", ""), "PYTHONDONTWRITEBYTECODE": "1"})
    return t.returncode == 0


def run_phase(d, phase, start, steps_log, ws0):
    state = dict(start); a_bad = []; notes = []
    for sub in sorted(os.listdir(os.path.join(d, phase))):
        k, a = int(sub.split("_")[0]), int(sub.split("_a")[1])
        rec = next(s for s in steps_log if s["phase"] == phase and s["k"] == k and s["attempt"] == a)
        prompt = open(os.path.join(d, phase, sub, "prompt.txt")).read()
        if not prompt_ok(prompt, rec["file"], state): a_bad.append(f"{phase}/{sub}")
        sess = glob.glob(os.path.join(d, phase, sub, "run", "2026-*.jsonl"))
        new, n = replay_attempt(state, sess[0], [rec["file"]], ws0) if sess else (dict(state), ["no session"])
        notes += n
        if rec["ok"]: state = new
    t_end = max((os.path.getmtime(p) for p in glob.glob(os.path.join(d, phase, "*", "run", "out.jsonl"))), default=None)
    return state, a_bad, notes, t_end


def evaluate(snapd, pre, tid):
    ws = put(snapd)
    try:
        t = tests(ws)
        c = cli_check.check(ws, *cli_check.SHELF)["ok"] if pre == "HYZ" else cli_check.check(ws)["ok"]
        acc, n = hz1.per_test(ws, open(os.path.join(HERE, "runs", tid, "test_accept.py")).read())
        return {"tests_ok": t, "cli_ok": c, "acc": acc}, ws
    except Exception as e:
        return {"error": repr(e)}, ws


def strip_hdr(t):
    return [l for l in t.splitlines() if not l.startswith(("diff ", "--- ", "+++ "))]


def main():
    out = {}
    for pre, rdir, wsn in (("HXZ", "runs_hz", "HXZ_r"), ("HYZ", "runs_yz", "HYZ_r")):
        fx = FXD[pre]; orig = snap(fx)
        for r in (1, 2, 3):
            res = json.load(open(os.path.join(CA, f"{pre}_results_r{r}.json")))
            for tid, v in res.items():
                d = os.path.join(CA, f"{rdir}{r}", tid); ws0 = os.path.join(WSROOT, f"{wsn}{r}", tid)
                slog = json.load(open(os.path.join(d, "steps_log.json")))
                cand = {}; A = []; notes = []; B = []
                for bt in v["build_tries"]:
                    st, bad, n, t_end = run_phase(d, bt["phase"], orig, slog, ws0); A += bad; notes += n
                    ev, wsdir = evaluate(st, pre, tid)
                    want = {"tests_ok": bt["tests_ok"], "cli_ok": bt["cli_ok"], "acc": bt.get("acc")}
                    if ev != want: B.append({"phase": bt["phase"], "got": ev, "want": want})
                    cand[bt["phase"]] = (st, ev, t_end, wsdir)
                fin = cand[v["build_phase_used"]][0]
                if os.path.isdir(os.path.join(d, "fix")):
                    fin, bad, n, t_fix = run_phase(d, "fix", fin, slog, ws0); A += bad; notes += n
                C = fin == snap(ws0)
                fd = put(fin)
                dd = subprocess.run(["diff", "-ruN", "-x", "__pycache__", "-x", ".pi", fx, fd], capture_output=True, text=True).stdout
                D = strip_hdr(dd) == strip_hdr(open(os.path.join(d, "diff.txt")).read())
                ok = not A and not B and C and D
                key = f"{pre}_r{r}_{tid}"
                out[key] = {"ok": ok, "A_bad": A, "B_bad": B, "C": C, "D": D, "notes": sorted(set(notes)), "n_cand": len(cand)}
                print(key, "OK" if ok else "NG", "A", len(A), "B", len(B), "C", C, "D", D, sorted(set(notes))[:3], flush=True)
                if SAVE and ok:
                    base = os.path.join(HERE, "candidates", key)
                    shutil.rmtree(base, ignore_errors=True)
                    meta = {"task": tid, "set": pre, "r": r, "phase_used": v["build_phase_used"], "final_pass": v["pass"], "tries": []}
                    for ph, (st, ev, t_end, wsdir) in list(cand.items()) + [("final", (fin, None, None, fd))]:
                        for k2, b in st.items():
                            if orig.get(k2) != b:
                                p = os.path.join(base, ph, k2); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, "wb").write(b)
                        pr = (check_hx if pre == "HXZ" else check_hy).check(tid, wsdir)
                        meta["tries"].append({"phase": ph, "ended_mtime": t_end, "eval": ev, "probe_pass": pr["pass"], "probe_ok": pr["probe_ok"],
                                              "tests_ok_probe": pr["tests_ok"], "probe_err": (pr.get("probe_err") or "")[:300]})
                    json.dump(meta, open(os.path.join(base, "meta.json"), "w"), ensure_ascii=False, indent=1)
    json.dump(out, open(os.path.join(HERE, "replay_results.json"), "w"), ensure_ascii=False, indent=1)
    n_ok = sum(x["ok"] for x in out.values())
    s = f"replay: {n_ok}/{len(out)} runs reproduced (A,B,C,D all match)\n" + "\n".join(f"{k} {'OK' if x['ok'] else 'NG'} {x}" for k, x in out.items() if not x["ok"])
    open(os.path.join(HERE, "replay_summary.txt"), "w").write(s + "\n"); print(s)


if __name__ == "__main__":
    main()
