#!/usr/bin/env python3
# Stage CD (PLAN.md): research_pipeline_v2.py up to d1's page choice only (search -> fetch -> key-term check -> page_choice). No gate, no names, no sentences, no LFM3.
#   cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_cd/run_pages.py C1 C2 ...   -> results/stage_cd/<id>/{run.json, pages/NN.txt, d1_calls.jsonl, widen.jsonl}
# Needs: d1 127.0.0.1:8084, search gateway 127.0.0.1:8321.
import datetime, json, os, subprocess, sys, time
H = os.path.dirname(os.path.abspath(__file__)); AT = os.path.dirname(os.path.dirname(H)); sys.path.insert(0, AT)
import research_pipeline_v2 as v
REQ = {"C1": "TailscaleごしにSambaの共有フォルダをiPhoneから使う設定方法を調べて", "C2": "Ollamaのnum_ctxを増やす方法について書いてる記事集めて",
       "C3": "Blenderのジオメトリノードで建物を自動生成する方法調べて", "C4": "ポッドキャストの音量をラウドネス基準に揃える方法について調べて、まとめてmdにして",
       "C5": "Whisperで日本語の文字起こしの精度を上げる方法調べて", "C6": "ObsidianでLLMに読ませるWikiを作るやり方について書いてる記事いくつか集めて",
       "C7": "MLXでLoRAファインチューニングしてる人の設定例探して。使ってる引数を拾ってきて", "C8": "Macのストレージの空き容量を増やす方法調べて"}
last = {}; _d1 = v.d1
def d1(state, questions): a = _d1(state, questions); last["a"] = a; return a
v.d1 = d1
for i in sys.argv[1:]:
    request = REQ[i]; out = os.path.join(H, i); os.makedirs(os.path.join(out, "pages"), exist_ok=True); t0 = time.monotonic()
    v.D1LOG = open(os.path.join(out, "d1_calls.jsonl"), "a", encoding="utf-8")
    run = {"request": request, "started": datetime.datetime.now().astimezone().isoformat(timespec="seconds")}
    q0, keys = v.to_query(request), v.key_terms(request)
    extra = [" ".join(keys)] if keys and " ".join(keys).lower() != q0.lower() else []
    extra += [" ".join(keys) + " github"] if keys else []
    run["query"], run["key_terms"] = q0, keys
    p = subprocess.run(["node", os.path.join(AT, "widen_cli_v2.mjs"), json.dumps({"request": request, "query": q0, "extra": extra, "top": v.TOP, "log": os.path.join(out, "widen.jsonl")}, ensure_ascii=False)],
                       capture_output=True, text=True, timeout=1200, cwd=AT)
    if p.returncode != 0: print(i, "widen failed:", p.stderr[-500:], flush=True); continue
    w = json.loads(p.stdout.strip().splitlines()[-1]); run["tag"], run["queries"], run["candidates"] = w["tag"], w["queries"], w.get("candidates"); run["search_sec"] = round(time.monotonic() - t0, 1); pages = []
    for n, r in enumerate(w["results"], 1):
        pg = {"n": n, "title": r["title"], "url": r["url"], "search_p": r.get("p")}
        try: f = v.post(v.GW, {"url": r["url"], "backend": "searxng", "max_chars": v.CHARS}, 90); text = str(f.get("markdown") or ""); pg["fetch"] = f.get("outcome")
        except Exception as e: text = ""; pg["fetch"] = "error: " + str(e)[:100]
        open(os.path.join(out, "pages", f"{n:02d}.txt"), "w", encoding="utf-8").write(text); pg["chars"] = len(text)
        if len(text) < 200: pg["out"] = "no text"; pages.append(pg); continue
        missing = [k for k in keys if not v.in_text(k, text) and k.lower() not in (r["title"] or "").lower()]
        if missing: pg["out"] = "missing " + ", ".join(missing); pages.append(pg); continue
        pg["page_choice"] = v.page_choice(request, r["title"] or "", text); pg["p_explains"] = ((last["a"].get("page") or {}).get("probabilities") or {}).get("explains_request")
        pg["out"] = None if pg["page_choice"] == "explains_request" else "d1: other topic"; pages.append(pg)
    run["sec"] = round(time.monotonic() - t0, 1); run["pages"] = pages
    json.dump(run, open(os.path.join(out, "run.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(i, "done", len(pages), "pages", sum(p["out"] is None for p in pages), "passed", run["search_sec"], "s search", run["sec"], "s total", flush=True)  # no probabilities printed: results are read after judging
