#!/usr/bin/env python3
# ask-lfm (PiUI route, 2026-11-18, LFM3/agent-test/PLAN.md stage BP): hand one task to the local LFM3-1.7B through PiUI.
#   python3 -I ~/.claude/skills/ask-lfm/ask_lfm.py <folder> "<request>"          read-only run (PiUI's LFM3 tools, sandboxed)
#   python3 -I ~/.claude/skills/ask-lfm/ask_lfm.py <folder> "<request>" --edit   lfm3-edit run: PiUI copies the folder into the
#        run and LFM3 edits only the copy; the diff comes back, nothing is applied to the original.
# Starts the PiUI host by hand (node PiUI/server.mjs on a free 127.0.0.1 port; the launcher is never used), takes the per-start
# token from the bootstrap page (kept in memory only, never printed or logged), runs one task, then stops the host.
# Log: ~/Desktop/Void/LFM3/agent-test/results/ask_lfm/calls.jsonl (one line per call); PiUI keeps the full run in bonsai/runs/<run>.
# Stage CS (2026-11-21, PLAN.md stages CR/CS): after an --edit run whose PiUI check is ok, LFM3 reviews the diff 3 times
# (lfm_run.review); any answer that is not YES escalates. An escalated edit is handed to Luna (Codex CLI, ask-luna delegate.py,
# lane "lfm") on a further copy (<run>/luna_ws); --no-luna stops that. The original folder is never changed.
# 2026-12-17 (user request): the handoff now goes to
# Terra (ask-terra delegate.py, gpt-6.1-terra, reasoning low) on <run>/terra_ws. --handoff=luna goes back to Luna (<run>/luna_ws).
# --no-luna (and its alias --no-handoff) still means "no handoff". Record keys: handoff, handoff_exit, handoff_sec, handoff_ws;
# gate is the handoff name ("terra" or "luna") when it exits 0. Calls before this day carry luna_exit/luna_sec/luna_ws and gate "luna".
# Stage CU (2026-11-21): the judge is Jev (TypeSafe API), asked once: noul "does_all" < 0.7 escalates. This sends the request text and
# the unified diff to TypeSafe. LFM3 x3 is the fallback (no key, network failure, unreadable answer, daily cap) and what --local uses.
# The key is read from the Keychain (typesafe_key.load_key) and is never printed, logged or saved.
# Stage CV (2026-11-21, interim until 2026-12-10): both LFM3 x3 and Jev are asked and shown side by side, and Opus (one `claude -p`
# call, no tools) decides pass/escalate. If Opus gives no verdict the stage CU rule decides. From 2026-12-11 the code is back to stage CU.
# Stage KM-Q (2026-12-01, user "入れる"): Jev is asked two questions, one send each: "does_all" and "correct" (nothing in the diff
# contradicts the request). The Jev value is the lower of the two, so it passes only when both are >= 0.7. Measured in
# a separate project (PREREG_KMQ.md, PREREG_KMQ2.md): KM 112 misses 21 -> 13, false 0 -> 0; CR-1 48 unchanged (1, 2).
import datetime, json, os, re, shutil, socket, subprocess, sys, time, urllib.parse, urllib.request
AGENT_TEST = os.path.expanduser("~/Desktop/Void/LFM3/agent-test"); sys.path.insert(0, AGENT_TEST)
DELEGATES = {"terra": os.path.expanduser("~/.claude/skills/ask-terra/delegate.py"), "luna": os.path.expanduser("~/.claude/skills/ask-luna/delegate.py")}
HANDOFF_DEFAULT = "terra"; REVIEW_VOTES = 3
JEV_URL, JEV_MODEL, JEV_MIN, JEV_DAILY_MAX = "https://api.typesafe.ai/v1/systemone", "jev-latest", 0.7, 2000   # user 2026-11-30: 400 -> 2000 a day ("過去の実績から2000回くらいまで許容しても良い")
INTERIM_UNTIL = "2026-12-10"   # stage CV (user, 2026-11-21): until this day (inclusive) Opus decides; from the next day the stage CU rule applies by itself
OPUS_MODEL = "claude-opus-5-5"
OPUS_SYS = 'You judge whether a code change does what a request asks. Output one line of JSON and nothing else: {"verdict": "pass" or "escalate", "reason": "..."}'
JEV_Q = {"does_all": {"type": "noul", "instructions": "Does `diff` carry out everything that `request` asks for?",   # same wording as stage CR-1
                      "criteria": {"true": "Every change the request asks for appears in the diff, in every file the request names.",
                                   "false": "At least one change the request asks for is missing from the diff or is done only partly."}}}
JEV_Q_CORRECT = {"correct": {"type": "noul", "instructions": "Is the code that `diff` adds consistent with `request`, with nothing that contradicts it?",   # stage KM-Q
                 "criteria": {"true": "The libraries, calls, arguments, values, strings and behaviour in the added code match what the request says, and no call is known to fail when run (such as a missing attribute or a missing argument).",
                              "false": "The added code uses a library, call, value or behaviour different from what the request says, or makes a call that is known to fail when run."}}}
EXCL = [".git", "node_modules", "__pycache__", ".venv", ".luna", ".terra", ".pytest_cache"]
HANDOFF_PROMPT = """小さいモデル（LFM3）がこの作業フォルダで次の依頼を実行しましたが、外側の検査で止まったので、あなたに回します。

依頼:
{req}

LFM3 がした変更（差分）:
{diff}

止めた理由:
{why}

作業フォルダは、いま LFM3 の変更後の状態です。依頼どおりになっているかを確かめ、足りないところや依頼にない変更があれば直してください。
依頼どおりなら、ファイルは変えないでください。依頼に関係ないファイルは触らないでください。
最後に、何を直したか（または直さなかったか、その理由）を短く書いてください。"""
PIUI = os.path.expanduser("~/Desktop/Void/PiUI"); LOG = os.path.expanduser("~/Desktop/Void/LFM3/agent-test/results/ask_lfm/calls.jsonl")
TIMEOUT_S = 20 * 60

def up(url):
    try: urllib.request.urlopen(url, timeout=5); return True
    except Exception: return False

def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p

class Host:
    def __init__(self):
        self.port = free_port(); self.base = f"http://127.0.0.1:{self.port}"
        self.proc = subprocess.Popen(["node", os.path.join(PIUI, "server.mjs")], cwd=PIUI, env=dict(os.environ, PORT=str(self.port)),
                                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        line = self.proc.stdout.readline()
        if "listening" not in line: self.stop(); raise SystemExit("PiUI host did not start: " + line.strip()[:200])
        page = urllib.request.urlopen(self.base + "/", timeout=10).read().decode()
        m = re.search(r'window\.PIUI_TOKEN = "([A-Za-z0-9_-]{20,})"', page)
        if not m: self.stop(); raise SystemExit("no token on the PiUI page")
        self._token = m.group(1)
    def call(self, method, path, body=None, timeout=60):
        h = {"x-piui-token": self._token, "Content-Type": "application/json"}
        if method != "GET": h["Origin"] = self.base
        req = urllib.request.Request(self.base + path, data=None if body is None else json.dumps(body).encode(), method=method, headers=h)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r: return r.status, json.loads(r.read() or b"null")
        except urllib.error.HTTPError as e: return e.code, json.loads(e.read() or b"null")
    def stop(self):
        if self.proc.poll() is None:
            self.proc.terminate()
            try: self.proc.wait(20)
            except subprocess.TimeoutExpired: self.proc.kill()

def answer_of(history):
    tr = sorted(history.get("transcript", []), key=lambda x: x.get("order", 0)); last_user = max((i for i, x in enumerate(tr) if x["role"] == "user"), default=-1)
    return "".join(x["content"] for x in tr[last_user + 1:] if x["role"] == "assistant").strip()

def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]; edit = "--edit" in sys.argv[1:]; use_luna = not ({"--no-luna", "--no-handoff"} & set(sys.argv[1:])); local = "--local" in sys.argv[1:]
    handoff = next((a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--handoff=")), HANDOFF_DEFAULT)
    if handoff not in DELEGATES: raise SystemExit(f"--handoff must be one of {sorted(DELEGATES)}")
    if len(args) != 2: raise SystemExit('use: ask_lfm.py <folder> "<request>" [--edit [--no-luna|--no-handoff] [--handoff=terra|luna] [--local]]')
    folder, request = os.path.abspath(os.path.expanduser(args[0])), args[1]
    if not os.path.isdir(folder): raise SystemExit(f"not a folder: {folder}")
    if not up("http://127.0.0.1:8082/v1/models"): raise SystemExit("LFM3 (8082) is not running. Start: ~/Desktop/Void/LFM3/server_agent.sh (one LLM server at a time)")
    t = datetime.datetime.now().astimezone(); t0 = time.monotonic(); rec = {"time": t.isoformat(timespec="seconds"), "route": "piui", "source": folder, "request": request, "mode": "lfm3-edit" if edit else "read-only"}
    host = Host(); out = {}
    try:
        st, body = host.call("POST", "/api/model", {"model": "lfm3"})
        if st != 200: raise RuntimeError(f"model select {st}: {body}")
        st, body = host.call("POST", "/api/start", {"workspace": folder, "mode": rec["mode"]}, timeout=180)
        if st != 200 or not body.get("connected"): raise RuntimeError(f"start {st}: {body.get('error') if isinstance(body, dict) else body}")
        run_id = body["runId"]; rec["run_id"] = run_id
        for _ in range(90):  # Pi connects in the background
            st, s = host.call("GET", "/api/state")
            if s.get("status") in ("ready", "settled"): break
            if s.get("status") in ("failed", "interrupted"): raise RuntimeError(f"Pi did not connect: {s.get('status')}")
            time.sleep(2)
        st, body = host.call("POST", "/api/prompt", {"message": request})
        if st != 202: raise RuntimeError(f"prompt {st}: {body}")
        while True:
            time.sleep(3); st, s = host.call("GET", "/api/state")
            if s.get("status") in ("settled", "aborted", "failed", "interrupted", "ready"): break
            if time.monotonic() - t0 > TIMEOUT_S: host.call("POST", "/api/abort", {}); raise RuntimeError("timed out")
        rec["status"] = s.get("status")
        st, hist = host.call("GET", f"/api/runs/{run_id}")
        out["answer"] = answer_of(hist) if st == 200 else None
        if edit:
            st, d = host.call("GET", "/api/edit-diff?" + urllib.parse.urlencode({"run_id": run_id}))
            if st != 200: raise RuntimeError(f"edit-diff {st}: {d}")
            rec["edit_status"], rec["edit_reason"], rec["changed"] = d["status"], d["reason"], d["changed"]; out["diff"] = d["diff"]
    except Exception as e:
        rec["error"] = str(e)[:300]
    finally:
        host.stop()
    if rec.get("run_id"): rec["run_dir"] = os.path.join(os.path.dirname(PIUI), "bonsai", "runs", rec["run_id"])
    if edit: gate_and_handoff(rec, out, folder, request, use_luna, local, handoff)
    rec["sec"] = round(time.monotonic() - t0, 1)
    # 優先 7（PLAN.md）の 4 つの記録のうち、自動で取れる 2 つ。人・実用性は agent-test/outcome_log.py mark で後から付ける
    try:
        sys.path.insert(0, os.path.expanduser("~/Desktop/Void/LFM3/agent-test")); import outcome_log
        rec["machine"] = {k: rec.get(k) for k in ("status", "edit_status", "gate") if rec.get(k) is not None}
        rec["efficiency"] = {"sec": rec["sec"], "lfm3": outcome_log.tokens_from_run_dir(rec.get("run_dir")), "handoff": rec.get("handoff")}
    except Exception as e:
        rec["efficiency_error"] = str(e)[:200]
    os.makedirs(os.path.dirname(LOG), exist_ok=True); open(LOG, "a", encoding="utf-8").write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(json.dumps({**rec, "answer": out.get("answer")}, ensure_ascii=False, indent=1))
    if edit: print("---- LFM3 diff (copy vs original; the original is untouched) ----\n" + (out.get("diff") or "(none)"))
    if out.get("handoff_diff") is not None: print(f"---- {rec.get('handoff')} diff ({rec.get('handoff')}_ws vs original; use this one when gate is {rec.get('handoff')}) ----\n" + (out["handoff_diff"] or "(no change from the original)"))
    if rec.get("error"): sys.exit(1)

def jev_today():
    # Jev sends today: this skill's log plus hybrid_router's log (the user's cap is per day, over both).
    n = 0; today = datetime.date.today().isoformat()
    if os.path.exists(LOG):
        for line in open(LOG, encoding="utf-8"):
            try: r = json.loads(line)
            except ValueError: continue
            if r.get("jev_sent") and str(r.get("time", "")).startswith(today): n += r.get("jev_sends", 1)
    try:
        import hybrid_router; n += hybrid_router.jev_calls_today()
    except Exception: pass
    return n

def interim_active():
    # Stage CV: until INTERIM_UNTIL (inclusive) Opus decides, seeing LFM3 x3 and Jev side by side. ASK_LFM_TODAY is for tests only.
    return (os.environ.get("ASK_LFM_TODAY") or datetime.date.today().isoformat()) <= INTERIM_UNTIL

def ask_jev(request, diff, rec, local=False, url=JEV_URL, key=None):
    # Returns (p, None) or (None, why Jev gave no answer). Sends the request text and the diff to TypeSafe unless --local.
    if local: return None, "--local"
    if key is None:
        import typesafe_key; key = typesafe_key.load_key()
    if not key: return None, "no TypeSafe key"
    if jev_today() >= JEV_DAILY_MAX: return None, f"daily cap {JEV_DAILY_MAX}"
    # Stage KM-Q: two sends, one question each (as measured). The returned p is the lower of the two; both values go into rec.
    ps = {}
    for qs in (JEV_Q, JEV_Q_CORRECT):
        name = next(iter(qs))
        payload = {"model": JEV_MODEL, "state": {"request": request, "diff": diff[:6000], "note": "Files that do not appear in `diff` were not changed."}, "questions": qs}
        rec["jev_sent"] = True; rec["jev_sends"] = rec.get("jev_sends", 0) + 1
        try:
            req = urllib.request.Request(url, json.dumps(payload, ensure_ascii=False).encode(), {"Content-Type": "application/json", "Authorization": "Bearer " + key})
            p = (json.load(urllib.request.urlopen(req, timeout=60)).get("answers") or {}).get(name, {}).get("noul")
        except urllib.error.HTTPError as e: del key; return None, f"Jev HTTP {e.code}"
        except Exception as e: del key; return None, f"Jev call failed: {type(e).__name__}"
        if not isinstance(p, (int, float)): del key; return None, "Jev answer not readable"
        ps[name] = p; rec["jev_" + name] = round(p, 3)
    del key
    return min(ps.values()), None

def ask_lfm3(request, diff, rec):
    import lfm_run
    votes = [lfm_run.review(request, diff) for _ in range(REVIEW_VOTES)]
    rec["review_votes"] = [v[0] for v in votes]; rec["review_texts"] = [v[1][:200] for v in votes]
    return votes

def lfm3_why(votes):
    if all(v[0] is True for v in votes): return None
    return f"差分の確認（LFM3 に {REVIEW_VOTES} 回たずねた）で YES でない答えがあった: " + " / ".join((v[1] or "（空の答え）")[:200] for v in votes)

def jev_why(p):
    return None if p >= JEV_MIN else f"Jev の判定: 「差分は依頼が頼むことを全部しているか」と「依頼と食い違っていないか」の低い方が {p:.2f}（{JEV_MIN} 未満）"

def ask_opus(request, diff, votes, p, rec, opus_bin=None):
    # Returns ("pass" | "escalate", reason) or (None, why Opus gave no verdict). One `claude -p` call: no tools, no settings, no session kept.
    import tempfile
    opus_bin = opus_bin or shutil.which("claude") or os.path.expanduser("~/.local/bin/claude")
    lfm = "\n".join(f"  {i + 1}) " + ("YES" if v[0] is True else "NO" if v[0] is False else "(no readable YES/NO)") + (" — " + v[1][:200] if v[1] and v[1].strip().upper() != "YES" else "") for i, v in enumerate(votes))
    jev = f"{p:.2f}" if p is not None else "(not asked)"
    prompt = (f"Request:\n{request}\n\nChange (unified diff; files that do not appear were not changed):\n{diff[:6000]}\n\n"
              "Two other checkers looked at the same change. Both can be wrong, so decide from the request and the diff yourself.\n"
              f"- LFM3 (a small local model), asked 3 times whether the change does exactly what the request asks:\n{lfm}\n"
              f"- Jev (the lower of two probabilities: that the diff carries out everything the request asks, and that nothing in it contradicts the request; below {JEV_MIN} it would stop the change): {jev}\n\n"
              'Answer "pass" only if the diff does everything the request asks and nothing that goes against it. Otherwise answer "escalate". Write the reason in Japanese, in one sentence.')
    t = time.monotonic(); cwd = tempfile.mkdtemp(prefix="ask_lfm_opus_")   # an empty folder, so no project instructions are picked up; removed below
    try:
        r = subprocess.run([opus_bin, "-p", "--model", OPUS_MODEL, "--tools", "", "--setting-sources", "", "--no-session-persistence", "--system-prompt", OPUS_SYS, "--output-format", "json"],
                           input=prompt, capture_output=True, text=True, timeout=180, cwd=cwd)
        d = json.loads(r.stdout); txt = d.get("result") or ""
        if d.get("is_error") or OPUS_MODEL not in (d.get("modelUsage") or {OPUS_MODEL: 1}): return None, "Opus call returned an error or another model"
        m = re.search(r'\{[^{}]*"verdict"[^{}]*\}', txt); v = json.loads(m.group(0)) if m else {}
    except Exception as e:
        return None, f"Opus call failed: {type(e).__name__}"
    finally:
        rec["opus_sec"] = round(time.monotonic() - t, 1); shutil.rmtree(cwd, ignore_errors=True)
    if v.get("verdict") not in ("pass", "escalate"): return None, "Opus answer not readable"
    return v["verdict"], str(v.get("reason", ""))[:300]

def judge(request, diff, rec, local=False, url=JEV_URL, key=None, opus_bin=None):
    # Returns None when the edit passes, or the reason to escalate.
    # Until INTERIM_UNTIL (stage CV): LFM3 x3 and Jev are both asked and shown, and Opus decides. If Opus gives no verdict, the stage CU rule decides.
    # After that (stage CU): Jev once; LFM3 x3 when Jev cannot answer or --local.
    if interim_active():
        p, jev_fail = ask_jev(request, diff, rec, local, url, key)
        if jev_fail: rec["jev_skipped"] = jev_fail
        votes = ask_lfm3(request, diff, rec)
        verdict, reason = ask_opus(request, diff, votes, p, rec, opus_bin)
        if verdict:
            rec["judge"] = "opus"; rec["opus_verdict"] = verdict; rec["opus_reason"] = reason
            return None if verdict == "pass" else "Opus の判定: " + reason
        rec["opus_fallback"] = reason
        if p is not None: rec["judge"] = "jev"; return jev_why(p)
        rec["judge"] = "lfm3"; rec["judge_fallback"] = jev_fail; return lfm3_why(votes)
    p, jev_fail = ask_jev(request, diff, rec, local, url, key)
    if p is not None: rec["judge"] = "jev"; return jev_why(p)
    rec["judge"] = "lfm3"; rec["judge_fallback"] = jev_fail
    return lfm3_why(ask_lfm3(request, diff, rec))

def gate_and_handoff(rec, out, folder, request, use_luna, local=False, handoff=HANDOFF_DEFAULT):
    # 1. why to escalate: PiUI check, run state, or the judge (stage CU: Jev once; LFM3 x3 as the fallback).
    why = None
    if rec.get("error"): why = "実行のエラー: " + rec["error"]
    elif rec.get("status") != "settled": why = f"run が終わらなかった（{rec.get('status')}）"
    elif rec.get("edit_status") != "ok": why = "PiUI の検査: " + str(rec.get("edit_reason"))
    elif not (out.get("diff") or "").strip(): why = "差分が無い"
    else:
        import lfm_run   # the judge gets the diff in the form it was measured with (stages Y/Z/CR): a unified diff of original vs PiUI's copy
        ud = lfm_run.unified(lfm_run.snapshot(folder), lfm_run.snapshot(os.path.join(rec.get("run_dir") or "", "ws"))) if rec.get("run_dir") else ""
        why = judge(request, ud or out["diff"], rec, local)
    if why is None: rec["gate"] = "lfm_ok"; return
    rec["gate"] = "escalate"; rec["escalate_reason"] = why[:500]
    ws = os.path.join(rec.get("run_dir") or "", "ws")
    if not use_luna or not rec.get("run_dir") or not os.path.isdir(ws): return
    # 2. hand the LFM3 result to Terra (default) or Luna on a further copy; the PiUI copy and the original stay as they are.
    run_dir = rec["run_dir"]; rec["handoff"] = handoff; hws = os.path.join(run_dir, f"{handoff}_ws"); shutil.rmtree(hws, ignore_errors=True); shutil.copytree(ws, hws, symlinks=True)
    prompt = HANDOFF_PROMPT.format(req=request, diff=(out.get("diff") or "(なし)")[:6000], why=why)
    open(os.path.join(run_dir, f"{handoff}_prompt.txt"), "w", encoding="utf-8").write(prompt)
    t = time.monotonic()
    try:
        p = subprocess.run([sys.executable, DELEGATES[handoff], "--new", "--lane", "lfm", "--dir", hws, prompt], capture_output=True, text=True, timeout=1800, stdin=subprocess.DEVNULL)
        rec["handoff_exit"] = p.returncode; open(os.path.join(run_dir, f"{handoff}_stdout.txt"), "w", encoding="utf-8").write(p.stdout + "\n--- stderr ---\n" + p.stderr)
    except subprocess.TimeoutExpired:
        rec["handoff_exit"] = "timeout"
    rec["handoff_sec"] = round(time.monotonic() - t, 1)
    # Codex's own bookkeeping (worklog, .luna/ board, .terra/) is moved out of the copy, but only when the original folder has no such file.
    meta = os.path.join(run_dir, f"{handoff}_meta"); os.makedirs(meta, exist_ok=True)
    for rel in (".luna", ".terra", "LUNA_WORKLOG.md", os.path.join("docs", "agent", "codex_worklog.md")):
        if os.path.exists(os.path.join(hws, rel)) and not os.path.exists(os.path.join(folder, rel)):
            shutil.move(os.path.join(hws, rel), os.path.join(meta, rel.replace(os.sep, "__")))
    for d in (os.path.join(hws, "docs", "agent"), os.path.join(hws, "docs")):
        if os.path.isdir(d) and not os.listdir(d) and not os.path.exists(os.path.join(folder, os.path.relpath(d, hws))): os.rmdir(d)
    cmd = ["diff", "-ru"] + sum((["-x", x] for x in EXCL), []) + [folder, hws]
    out["handoff_diff"] = subprocess.run(cmd, capture_output=True, text=True).stdout
    open(os.path.join(run_dir, f"{handoff}_diff.txt"), "w", encoding="utf-8").write(out["handoff_diff"])
    rec["handoff_ws"] = hws
    if rec["handoff_exit"] == 0: rec["gate"] = handoff

if __name__ == "__main__": main()
