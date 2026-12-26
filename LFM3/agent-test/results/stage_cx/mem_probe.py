"""段階CX: Bonsai 2.5（:8142）と LFM3（:8082）を同時に立てたときのメモリを、長い問いで測る小さな実験（2026-12-14、ユーザーの指示）。
前提: 両方のサーバーが起動済み（~/Desktop/Void/Bonsai25/server.sh、~/Desktop/Void/LFM3/server_agent.sh）。ほかの LLM サーバーは止めておく。
測るもの: 各問いのあと、両プロセスの footprint（GPU の分 IOAccelerator を含む）と、システム全体の空き率（memory_pressure -Q）。
止める線: 2 つの footprint の合計が 18 GiB を超えるか、空き率が 15% を下回ったら、その場で止める（サーバーは外で止める）。
再実行: cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_cx/mem_probe.py
"""
import json, os, re, subprocess, sys, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
FX = os.path.expanduser("~/Desktop/Void/LFM3/agent-test/results/stage_ec")
B = ("http://127.0.0.1:8142/v1/chat/completions", "/Users/YOU/Desktop/Void/Bonsai25/model", "Bonsai25/model")
L = ("http://127.0.0.1:8082/v1/chat/completions", "LFM3-1.7B", "LFM3-1.7B-Q4_K_M.gguf")
def pid(pat): return int(subprocess.run(["pgrep", "-f", pat], capture_output=True, text=True).stdout.split()[0])
def fp(p):
    o = subprocess.run(["footprint", "-p", str(p)], capture_output=True, text=True).stdout
    m = re.search(r"Footprint: ([\d.]+) (MB|GB|KB)", o); v = float(m.group(1)); return v / 1024 if m.group(2) == "MB" else v if m.group(2) == "GB" else v / 1048576
def free_pct():
    o = subprocess.run(["memory_pressure", "-Q"], capture_output=True, text=True).stdout
    return int(re.search(r"free percentage: (\d+)%", o).group(1))
# 長い本文: pantry の実ファイルの中身を、番号を付けて繰り返す（問いごとに先頭の番号を変え、会話の保存が別物として溜まるようにする）
src = ""
for root, _, fs in os.walk(os.path.join(FX, "fixture2")):   # pantry の課題の元（check_ec2.FIXTURE）
    for f in sorted(fs):
        if f.endswith((".py", ".json", ".md")) and "__pycache__" not in root:
            src += f"\n### {os.path.join(root, f)}\n" + open(os.path.join(root, f), errors="ignore").read()
def body(nchar, tag): 
    s = f"[資料 {tag}]\n"; k = 0
    while len(s) < nchar: s += f"\n--- 写し {k} ---\n" + src; k += 1
    return s[:nchar] + "\n\n上の資料に出てくる Python のファイル名を 3 つだけ挙げて。"
def ask(server, text, max_tokens=32):
    url, model, _ = server
    b = {"model": model, "messages": [{"role": "user", "content": text}], "max_tokens": max_tokens, "temperature": 0}
    if server is L: b["chat_template_kwargs"] = {"enable_thinking": False}
    t = time.time()
    with urllib.request.urlopen(urllib.request.Request(url, json.dumps(b).encode(), {"Content-Type": "application/json"}), timeout=1800) as r:
        out = json.load(r)
    return round(time.time() - t, 1), out.get("usage", {})
pb, pl = pid(B[2]), pid(L[2])
log = []; OUT = os.path.join(HERE, "mem_probe.json")
def rec(step, sec=None, usage=None):
    e = {"step": step, "time": time.strftime("%H:%M:%S"), "bonsai_gib": round(fp(pb), 2), "lfm3_gib": round(fp(pl), 2), "free_pct": free_pct(), "sec": sec,
         "prompt_tokens": (usage or {}).get("prompt_tokens"), "load1": round(os.getloadavg()[0], 2)}
    e["sum_gib"] = round(e["bonsai_gib"] + e["lfm3_gib"], 2); log.append(e); json.dump(log, open(OUT, "w"), ensure_ascii=False, indent=1)
    print(json.dumps(e, ensure_ascii=False), flush=True)
    if e["sum_gib"] > 18 or e["free_pct"] < 15: print("stop: limit reached", flush=True); sys.exit(2)
if not src: sys.exit("no fixture text found")
rec("baseline")
s, u = ask(L, body(40000, "L1")); rec("lfm3 ~16k", s, u)
for n, tag in [(10000, "B1"), (20000, "B2"), (40000, "B3"), (60000, "B4"), (60000, "B5")]:
    s, u = ask(B, body(n, tag)); rec(f"bonsai {tag} {n}chars", s, u)
s, u = ask(L, body(60000, "L2")); rec("lfm3 ~24k with bonsai loaded", s, u)
time.sleep(30); rec("after 30s idle")
