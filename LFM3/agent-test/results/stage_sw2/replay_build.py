#!/usr/bin/env python3
"""段階SW2c の補助（2026-12-18、Claude（Opus 5.5）が書いた。Terra が使えなくなったため）。モデルもサーバーも呼ばない。
目的: 「分ける→書く→直す」の各件で、書く段（build）が終わった時点の作業フォルダを、保存済みの Pi のセッション記録から作り直し、
J1（check_xr.check）で判定する。直す段（fix）が、通っていた物を壊したかを数える。
作り方: 元のフォルダ（stage_ec/fixture2）の一時コピーに、steps_log.json の順で ok=True の試しについて、そのセッション記録の
成功した write / edit のうち、手の対象ファイルへの物だけを順に当てる（それ以外は run_dy_d.keep_only で戻されているため）。
検算: build と fix を全部当てた結果が、実際の最終の作業フォルダと一致した件だけを信用する。
再実行: cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_sw2/replay_build.py [--all] > results/stage_sw2/replay_build_out.txt
"""
import filecmp, glob, json, os, shutil, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); RES = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(RES, "stage_xr")); sys.path.insert(0, os.path.join(RES, "stage_dy"))
import check_xr, check_dy  # noqa: E402
sys.path.insert(0, os.path.join(RES, "stage_hx")); import check_hx  # noqa: E402
sys.path.insert(0, os.path.join(RES, "stage_hy")); import check_hy  # noqa: E402
CA = os.path.join(RES, "stage_ca"); DY = os.path.expanduser("~/Desktop/Void/LFM3/dy_ws"); FX = check_xr.FX["pantry"]


class Mismatch(Exception):
    pass


def session_file(run_dir):
    f = [x for x in sorted(glob.glob(os.path.join(run_dir, "*.jsonl"))) if os.path.basename(x)[:4].isdigit()]
    return f[0] if f else None


def writes(sess):
    """成功した write/edit を順に返す: (name, args)。"""
    calls, ok = [], {}
    for line in open(sess):
        try: e = json.loads(line)
        except Exception: continue
        m = e.get("message") or {}
        if m.get("role") == "assistant" and isinstance(m.get("content"), list):
            for c in m["content"]:
                if c.get("type") == "toolCall" and c.get("name") in ("write", "edit"): calls.append(c)
        if m.get("role") == "toolResult": ok[m.get("toolCallId")] = not m.get("isError")
    return [(c["name"], c.get("arguments") or {}) for c in calls if ok.get(c.get("id"))]


def rel(p, ws_abs):
    return p[len(ws_abs):].lstrip("/") if p.startswith(ws_abs) else p.lstrip("./") if p.startswith("./") else p


def apply(w, name, a, target, ws_abs):
    p = rel(a.get("path", ""), ws_abs)
    if p != target: return
    full = os.path.join(w, p)
    if name == "write":
        os.makedirs(os.path.dirname(full), exist_ok=True); open(full, "w").write(a.get("content", "")); return
    edits = a.get("edits") or [{"oldText": a.get("oldText"), "newText": a.get("newText")}]
    s = open(full).read()
    for ed in edits:
        old, new = ed.get("oldText"), ed.get("newText")
        if old is None or old not in s: raise Mismatch(f"edit oldText not found in {p}")
        s = s.replace(old, new if new is not None else "", 1)
    open(full, "w").write(s)


def replay(run_root, ws_abs, upto, used="build", fx=FX):   # fx: 段階HY は shelf の fixture   # used: 段階SW5 で採った書く段（build / build2 / build3）。ほかの書く段の試しは元に戻されているので当てない
    w = os.path.join(tempfile.mkdtemp(), "ws"); shutil.copytree(fx, w, ignore=shutil.ignore_patterns("__pycache__"))
    for s in json.load(open(os.path.join(run_root, "steps_log.json"))):
        if not s["ok"] or (s["phase"].startswith("build") and s["phase"] != used) or (upto == "build" and s["phase"] != used): continue
        sess = session_file(os.path.join(run_root, s["phase"], f"{s['k']:02d}_a{s['attempt']}", "run"))
        if not sess: raise Mismatch(f"no session for {s['phase']} {s['k']} a{s['attempt']}")
        for name, a in writes(sess): apply(w, name, a, s["file"], ws_abs)
    return w


def same(a, b):
    wa, wb = check_dy.walk(a), check_dy.walk(b)
    diff = [k for k in sorted(set(wa) | set(wb)) if k not in wa or k not in wb or not filecmp.cmp(wa[k], wb[k], shallow=False)]
    return diff


def targets(all_):
    out = []
    groups = [("SW2c", "u"), ("SW3", "v"), ("SW4", "w"), ("SW5", "x"), ("HXSW5", "hx"), ("HYSW5", "yx"), ("HXZ", "hz"), ("HYZ", "yz"), ("HXZG", "hg"), ("HYZG", "yg")] + ([("CA", "r"), ("CAG", "g")] if all_ else [])   # SW3 を 2026-12-19 に足した
    for pre, t in groups:
        for rj in sorted(glob.glob(os.path.join(CA, f"{pre}_results_r*.json"))):
            rep = rj.rsplit("_r", 1)[1][:-5]
            if pre == "CA" and rep == "0": continue
            for task, v in json.load(open(rj)).items():
                out.append((pre, rep, task, v, os.path.join(CA, f"runs_{t}{rep}", task), os.path.join(DY, f"{pre}_r{rep}", task)))
    return out


if __name__ == "__main__":
    rows = []
    for pre, rep, task, v, run_root, ws in targets("--all" in sys.argv):
        r = {"stage": pre, "rep": rep, "task": task, "final_pass": v["pass"], "fix_ran": bool(v.get("fix_steps")) and not v.get("fix_skipped")}
        if not os.path.exists(os.path.join(run_root, "steps_log.json")):
            r["note"] = "no steps_log (split failed?)"; rows.append(r); continue
        try:
            used = v.get("build_phase_used", "build"); fx = check_hy.FX["shelf"] if pre.startswith("HY") else FX; full = replay(run_root, ws, "all", used, fx); d = same(full, ws)
            r["replay_match"] = not d; r["mismatch_files"] = d
            if not d:
                b = replay(run_root, ws, "build", used, fx); j = (check_hy.check if pre.startswith("HY") else check_hx.check if pre.startswith("HX") else check_xr.check)(task, b)   # 段階HX（2026-12-19）は check_hx
                r["build_pass"] = j["pass"]; r["build_probe_err"] = (j.get("probe_err") or "")[:120]
        except Mismatch as e:
            r["replay_match"] = False; r["note"] = str(e)
        rows.append(r)
    for r in rows:
        print(f"{r['stage']:4} r{r['rep']} {r['task']}  final={'P' if r['final_pass'] else 'F'}  fix_ran={r['fix_ran']!s:5}  "
              f"match={r.get('replay_match')!s:5}  build_only={'-' if 'build_pass' not in r else 'P' if r['build_pass'] else 'F'}  "
              f"{r.get('note', '')}{','.join(r.get('mismatch_files', []))}  {r.get('build_probe_err', '')[:70]}")
    for pre in sorted({r["stage"] for r in rows}):
        rs = [r for r in rows if r["stage"] == pre]; m = [r for r in rs if r.get("replay_match")]
        print(f"\n{pre}: n={len(rs)} final_pass={sum(r['final_pass'] for r in rs)}  replay_match={len(m)}  "
              f"among matched: final_pass={sum(r['final_pass'] for r in m)} build_only_pass={sum(bool(r.get('build_pass')) for r in m)}  "
              f"fix_broke(build P -> final F)={sum(1 for r in m if r.get('build_pass') and not r['final_pass'])}  "
              f"fix_saved(build F -> final P)={sum(1 for r in m if r.get('build_pass') is False and r['final_pass'])}")
    json.dump(rows, open(os.path.join(HERE, "replay_build_out.json"), "w"), ensure_ascii=False, indent=1)
