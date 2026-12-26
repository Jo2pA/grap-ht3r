"""段階HZ-0（2026-12-19、Claude（Opus 5.5）が回す前に書いた）: Bonsai が依頼文から書く受け入れのテストの質を測る。
Bonsai（127.0.0.1:8142）を立ててから回す。LFM3 は使わない。
再実行: cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_hz/hz0.py   （書いたテストは runs/<課題>/ に残り、あればそれを使う。--fresh で書き直す）
段階HZ-0b: HZ_PROMPT=v2 python3 -I results/stage_hz/hz0.py（決まりを 2 つ足した版、runs_v2/・hz0_results_v2.json）
"""
import json, os, re, shutil, subprocess, sys, tempfile, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); RES = os.path.dirname(HERE)
for p in ("stage_hx", "stage_hy", "stage_xr", "stage_dy"): sys.path.insert(0, os.path.join(RES, p))
import check_hx, check_hy, validate_hx, validate_hy, check_dy  # noqa: E402
URL, MODEL = "http://127.0.0.1:8142/v1/chat/completions", "/Users/YOU/Desktop/Void/Bonsai25/model"
PROMPT = """あなたはテストを書く役です。小さな Python の{desc} {pkg} に対する次の依頼が正しく行われたかを確かめる、unittest のテストのファイル tests/test_accept.py の全文を書いてください。
決まり:
- 依頼に書かれた動きだけを確かめる。依頼に書かれていない細かい形（エラーの文の言い回しなど）は確かめない。
- 作業フォルダの一番上で python3 -m unittest discover -s tests -p test_accept.py として走らせる。作業フォルダは os.path.dirname(os.path.dirname(os.path.abspath(__file__))) で求める。
- コマンドを試すときは subprocess で [sys.executable, "-m", "{pkg}.cli", ...] を作業フォルダで走らせる。ファイルを書き換えるコマンドは、作業フォルダを一時フォルダに写してから走らせる。
- 標準ライブラリだけを使う。
- 返すのは ```python で始まるコードの塊 1 つだけ。

依頼:
{req}

今のファイル:
{files}
"""
V2 = os.environ.get("HZ_PROMPT", "") == "v2"   # 段階HZ-0b（2026-12-19）: 決まりを 2 つ足す。書いたテストは runs_v2/ に分ける。既定は今までと同じ
V3 = os.environ.get("HZ_PROMPT", "") == "v3"   # 優先 5-a（2026-12-19、ユーザー案）: 確かめる観点を明示する。runs_v3/・hz0_results_v3.json
if V3:
    PROMPT = PROMPT.replace("- 標準ライブラリだけを使う。", "- 標準ライブラリだけを使う。\n- 依頼に関わる範囲で、次の観点をそれぞれ 1 つ以上の関数で確かめる: 正常系／異常系（無い名前・不正な値）／境界値（空・ゼロ・最大）／終了コード（成功で 0、失敗で 0 以外）／副作用（関係のないデータを壊さない）。依頼に関わらない観点は書かない。")
if V2:
    PROMPT = PROMPT.replace("- 標準ライブラリだけを使う。", "- 標準ライブラリだけを使う。\n- 期待する値（平均・合計・文字数・切り詰めた文字列など）は手で数えて書かない。テストの中で、元のデータから Python の式で求める。\n- 依頼が出力の流れ（標準出力か標準エラーか）を書いていないときは、両方をつないだ文字列で確かめる。")
SETS = [("hx", check_hx, validate_hx, "台所の在庫一覧", "pantry"), ("hy", check_hy, validate_hy, "本の一覧", "shelf")]

def ask(prompt):
    body = {"model": MODEL, "messages": [{"role": "user", "content": prompt}], "max_tokens": 3000, "temperature": 0}
    t = time.time()
    with urllib.request.urlopen(urllib.request.Request(URL, json.dumps(body, ensure_ascii=False).encode(), {"Content-Type": "application/json"}), timeout=900) as r:
        out = json.load(r)
    return out["choices"][0]["message"]["content"], round(time.time() - t, 1), out.get("usage")

def code_of(raw):
    m = re.search(r"```(?:python)?\n(.*?)```", raw, re.S)
    return m.group(1) if m else None

def run_accept(ws, code):
    d = os.path.join(tempfile.mkdtemp(), "ws"); shutil.copytree(ws, d, ignore=shutil.ignore_patterns("__pycache__", ".pi"))
    open(os.path.join(d, "tests", "test_accept.py"), "w").write(code)
    r = subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-p", "test_accept.py"], cwd=d, capture_output=True, text=True, timeout=120,
                       env={"PATH": os.environ.get("PATH", ""), "PYTHONDONTWRITEBYTECODE": "1"})
    shutil.rmtree(os.path.dirname(d), ignore_errors=True)
    tail = r.stderr.strip().splitlines()[-1] if r.stderr.strip() else ""
    ran = re.search(r"Ran (\d+) test", r.stderr)
    return {"ok": r.returncode == 0, "tail": tail[:160], "ran": int(ran.group(1)) if ran else 0}

if __name__ == "__main__":
    res = {}
    for name, chk, val, desc, pkg in SETS:
        fx = chk.FX[pkg]
        for tid, task in chk.TASKS.items():
            d = os.path.join(HERE, "runs_v2" if V2 else "runs_v3" if V3 else "runs", tid); os.makedirs(d, exist_ok=True); cp = os.path.join(d, "test_accept.py")
            if "--fresh" in sys.argv or not os.path.exists(cp):
                files = "\n\n".join(f"[{k}]\n{open(v, errors='replace').read()}" for k, v in sorted(check_dy.walk(fx).items()) if k.endswith(".py") or k.endswith(".json"))
                prompt = PROMPT.format(desc=desc, pkg=pkg, req=task["request"], files=files)
                open(os.path.join(d, "prompt.txt"), "w").write(prompt)
                raw, sec, usage = ask(prompt); open(os.path.join(d, "raw.txt"), "w").write(raw)
                code = code_of(raw)
                if code is None: res[tid] = {"error": "no code block", "sec": sec}; print(tid, "no code block", sec, flush=True); continue
                open(cp, "w").write(code); json.dump({"sec": sec, "usage": usage}, open(os.path.join(d, "meta.json"), "w"))
            code = open(cp).read()
            o = run_accept(fx, code); rf = run_accept(os.path.join(os.path.dirname(chk.__file__), "refs", tid), code); b = run_accept(val.ws_from("bad", tid), code)
            usable = (not o["ok"]) and rf["ok"]
            res[tid] = {"usable": usable, "orig_fails": not o["ok"], "ref_passes": rf["ok"], "bad_fails": not b["ok"], "orig": o, "ref": rf, "bad": b}
            print(f"{tid} usable={usable!s:5} orig_fails={not o['ok']!s:5} ref_passes={rf['ok']!s:5} bad_fails={not b['ok']!s:5}  ran={rf['ran']}  ref_tail={rf['tail'][:70] if not rf['ok'] else ''}", flush=True)
    json.dump(res, open(os.path.join(HERE, "hz0_results_v2.json" if V2 else "hz0_results_v3.json" if V3 else "hz0_results.json"), "w"), ensure_ascii=False, indent=1)
    print("usable", sum(1 for v in res.values() if v.get("usable")), "/", len(res))
