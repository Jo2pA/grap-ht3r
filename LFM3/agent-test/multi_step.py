#!/usr/bin/env python3
"""多段の書き換えを LFM3 1 台に回す道具（段階MS、2026-12-19、Claude（Opus 5.5））。PLAN.md の段階HZ・HZG の形をそのまま使う:
  1. Bonsai（:8142）だけを立て、依頼を手に分ける（run_ca.bonsai）・受け入れテスト tests/test_accept.py を書かせる（hz0）。止める。
  2. LFM3（:8082）だけを立て、写しの上で手を 1 つずつ書く（run_ca.do_steps）。既存テストか受け入れテストが落ちたら書き直す（3 回まで）。
     全部は通らなければ、既存テストを通った回のうち受け入れテストの通った数が最も多い回を採る。直す段は回さない（段階HZG）。止める。
  3. 差分（diff.txt）と結果（result.json）を出す。元のフォルダは書き換えない。
範囲: tests/ に unittest がある小さな Python の CLI のフォルダで、変えてよいファイルを --allow で書く（試したのは pantry・shelf の 8 課題、23/24）。
受け入れテストは写しの外に置き、LFM3 には見せない。サーバーは同時に 1 つ（d1 は別）。自分が立てたサーバーだけを止める。
使い方:
  python3 -I ~/Desktop/Void/LFM3/agent-test/multi_step.py <folder> "<依頼>" --allow pantry/store.py,pantry/cli.py --desc "台所の在庫一覧" --pkg pantry
結果: ~/Desktop/Void/LFM3/dy_ws/MS_<日時>/（ws・diff.txt・result.json）、手ごとの記録は results/ask_lfm/ms_runs/<日時>/、1 回 1 行 results/ask_lfm/multi_calls.jsonl。
"""
import argparse, json, os, shutil, signal, subprocess, sys, time, urllib.request
ROOT = os.path.dirname(os.path.abspath(__file__)); RES = os.path.join(ROOT, "results")
for k in ("PLANNER", "FIXGATE", "REP", "PLAN_THINK", "PLAN_SCHEMA", "SPLIT_FROM", "CLI_SIGNAL", "BUILD_TRIES", "TASKSET", "SPLIT_ONLY", "ACCEPT", "FIX_SKIP_OK"): os.environ.pop(k, None)
for p in ("stage_ca", "stage_hz", "stage_hx", "stage_hy"): sys.path.insert(0, os.path.join(RES, p))
import run_ca, hz0, hz1  # noqa: E402  （run_ca は既定の設定＝分ける役は Bonsai :8142 で読み込む）
BONSAI_SH = os.path.expanduser("~/Desktop/Void/Bonsai25/server.sh"); LFM3_SH = os.path.expanduser("~/Desktop/Void/LFM3/server_agent.sh")
IGNORE = shutil.ignore_patterns(".git", "node_modules", "__pycache__", ".venv", ".pi", ".luna", ".terra")

def busy(port):
    return subprocess.run(["lsof", "-nP", f"-iTCP:{port}", "-sTCP:LISTEN"], capture_output=True).returncode == 0

def start(sh, log, url):
    p = subprocess.Popen([sh], stdout=open(log, "a"), stderr=subprocess.STDOUT, start_new_session=True)
    for _ in range(300):
        try:
            urllib.request.urlopen(url, timeout=3).read(); return p
        except Exception:
            if p.poll() is not None: raise SystemExit(f"server exited: {sh} (see {log})")
            time.sleep(2)
    stop(p); raise SystemExit(f"server did not come up: {sh}")

def stop(p):
    if p is None or p.poll() is not None: return
    try:
        os.killpg(p.pid, signal.SIGTERM); p.wait(timeout=10)
    except Exception:
        try: os.killpg(p.pid, signal.SIGKILL)
        except Exception: pass

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("folder"); ap.add_argument("request")
    ap.add_argument("--allow", required=True, help="変えてよいファイル（作業フォルダからの相対パス、カンマ区切り）")
    ap.add_argument("--desc", default="プログラム", help="題材の説明（例: 台所の在庫一覧）"); ap.add_argument("--pkg", required=True, help="python -m <pkg>.cli の pkg")
    a = ap.parse_args()
    src = os.path.abspath(a.folder); allowed = [x.strip() for x in a.allow.split(",") if x.strip()]
    if not os.path.isdir(os.path.join(src, "tests")): raise SystemExit("tests/ がありません（範囲の外）")
    for port in (8082, 8142):
        if busy(port): raise SystemExit(f"port {port} は使われています（サーバーは同時に 1 つ）")
    if os.getloadavg()[0] > 8: raise SystemExit("負荷が 8 を超えています")
    stamp = time.strftime("%Y%m%d_%H%M%S")
    top = os.path.expanduser(f"~/Desktop/Void/LFM3/dy_ws/MS_{stamp}"); ws = os.path.join(top, "ws")
    d = os.path.join(RES, "ask_lfm", "ms_runs", stamp)   # Pi の砂場は作業フォルダと agent-test/results にしか書けない（2026-12-19 の配線の確かめで EPERM）
    os.makedirs(d); shutil.copytree(src, ws, ignore=IGNORE)
    name = f"{a.desc} {a.pkg}"
    split_t, step_t = (t.replace("台所の在庫一覧 pantry", name).replace("pantry/…py", f"{a.pkg}/…py") for t in (run_ca.SPLIT, run_ca.STEP))
    run_ca.STEP = step_t; task = {"id": "ms", "request": a.request, "allowed": allowed}
    orig = run_ca.run_dy_d.snap(ws)
    files = "\n\n".join(f"[{k}]\n{v.decode(errors='replace')}" for k, v in sorted(orig.items()) if k.endswith(".py") or k.endswith(".json"))
    rec = {"folder": src, "request": a.request, "allowed": allowed, "top": top, "runs": d, "steps": [], "failed_steps": [], "start": time.strftime("%Y-%m-%d %H:%M:%S")}
    t0 = time.time(); p = None
    try:
        print("bonsai: start", flush=True); p = start(BONSAI_SH, os.path.join(top, "server_bonsai.log"), "http://127.0.0.1:8142/v1/models")
        steps, err, sec, rec["split_usage"] = run_ca.bonsai(split_t.format(allowed=", ".join(allowed), n=run_ca.MAX_SPLIT, req=a.request, files=files), d, "split")
        rec["split_err"] = err or run_ca.check_steps(steps, allowed, run_ca.MAX_SPLIT); rec["split_steps"] = steps; print(f"  split {sec}s {rec['split_err'] or str(len(steps)) + ' steps'}", flush=True)
        if not rec["split_err"]:
            raw, sec2, rec["accept_usage"] = hz0.ask(hz0.PROMPT.format(desc=a.desc, pkg=a.pkg, req=a.request, files=files)); open(os.path.join(d, "accept_raw.txt"), "w").write(raw)
            acc_code = hz0.code_of(raw); rec["accept_ok"] = acc_code is not None; print(f"  accept tests {sec2}s {'ok' if acc_code else 'no code'}", flush=True)
            if acc_code: open(os.path.join(top, "test_accept.py"), "w").write(acc_code)
    finally:
        stop(p); p = None; print("bonsai: stopped", flush=True)
    if not rec["split_err"]:
        try:
            print("lfm3: start", flush=True); p = start(LFM3_SH, os.path.join(top, "server_lfm3.log"), "http://127.0.0.1:8082/health")
            kept = []; history = []
            for bt in (1, 2, 3):
                phase = "build" if bt == 1 else f"build{bt}"
                if bt > 1: run_ca.run_dy_d.restore(ws, orig); history.clear()
                run_ca.do_steps(task, steps, ws, d, phase, rec, history)
                ok, out = run_ca.tests(ws)
                acc, nacc = hz1.per_test(ws, acc_code) if acc_code else ({}, 0)
                kept.append({"phase": phase, "tests_ok": ok, "acc_pass": nacc, "acc_total": len(acc), "snap": run_ca.run_dy_d.snap(ws), "tests_tail": out[-400:]})
                print(f"  {phase}: tests {ok} accept {nacc}/{len(acc)}", flush=True)
                if ok and acc and nacc == len(acc): break
            good = [k for k in kept if k["tests_ok"]]
            pick = (kept[-1] if kept[-1]["tests_ok"] and kept[-1]["acc_total"] and kept[-1]["acc_pass"] == kept[-1]["acc_total"]
                    else max(good, key=lambda k: k["acc_pass"]) if good else kept[-1])
            run_ca.run_dy_d.restore(ws, pick["snap"])
            rec["tries"] = [{k: v for k, v in x.items() if k != "snap"} for x in kept]; rec["picked"] = pick["phase"]
            rec["status"] = ("ok" if pick["tests_ok"] and pick["acc_total"] and pick["acc_pass"] == pick["acc_total"]
                             else "review" if pick["tests_ok"] else "escalate")
        finally:
            stop(p); print("lfm3: stopped", flush=True)
    else:
        rec["status"] = "escalate"
    rec["changed"] = sorted(k for k in set(orig) | set(run_ca.run_dy_d.snap(ws)) if orig.get(k) != run_ca.run_dy_d.snap(ws).get(k))
    rec["outside_allowed"] = [k for k in rec["changed"] if k not in allowed]
    if rec["outside_allowed"]: rec["status"] = "escalate"
    open(os.path.join(top, "diff.txt"), "w").write(subprocess.run(["diff", "-ruN", "-x", "__pycache__", "-x", ".pi", src, ws], capture_output=True, text=True).stdout)
    rec["total_sec"] = round(time.time() - t0, 1); steps_log = rec.pop("steps")
    # 優先 7 の 4 つの記録のうち、自動で取れる 2 つ（人・実用性は outcome_log.py mark で後から付ける）
    import outcome_log
    tr = rec.get("tries") or []; pk = next((t for t in tr if t["phase"] == rec.get("picked")), {})
    rec["machine"] = {"status": rec.get("status"), "tests_ok": pk.get("tests_ok"), "accept": f"{pk.get('acc_pass')}/{pk.get('acc_total')}" if pk else None}
    rec["efficiency"] = {"sec": rec["total_sec"], "retries": max(len(tr) - 1, 0), "lfm3": outcome_log.tokens_from_server_log(os.path.join(top, "server_lfm3.log")),
                         "bonsai_split": rec.get("split_usage"), "bonsai_accept": rec.get("accept_usage")}
    json.dump(steps_log, open(os.path.join(d, "steps_log.json"), "w"), ensure_ascii=False, indent=1)
    json.dump(rec, open(os.path.join(top, "result.json"), "w"), ensure_ascii=False, indent=1)
    os.makedirs(os.path.join(RES, "ask_lfm"), exist_ok=True)
    with open(os.path.join(RES, "ask_lfm", "multi_calls.jsonl"), "a") as f:
        f.write(json.dumps({k: rec.get(k) for k in ("start", "folder", "request", "allowed", "status", "picked", "changed", "outside_allowed", "total_sec", "top", "machine", "efficiency")}, ensure_ascii=False) + "\n")
    print(json.dumps({k: rec.get(k) for k in ("status", "picked", "changed", "outside_allowed", "total_sec", "top")}, ensure_ascii=False))
    print("元のフォルダは変えていません。差分:", os.path.join(top, "diff.txt"))

if __name__ == "__main__":
    main()
