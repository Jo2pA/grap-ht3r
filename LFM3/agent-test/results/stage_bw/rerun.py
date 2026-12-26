#!/usr/bin/env python3
# Stage BW (PLAN.md): re-run only the sentence step on the pages saved in stage BU, with a batch size and a cap.
#   cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_bw/rerun.py W1 1 0 T1 T2 T3 N1 N2     (W1: batch 1, no cap)
#   cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_bw/rerun.py W2 1 40 T1 T2 T3 N1 N2    (W2: batch 1, cap 40)
#     -> results/stage_bw/<label>/<id>/{run.json, sources.md, pages -> stage_bu pages, d1_calls.jsonl}
# Search, fetch, page filter and names are taken from stage BU unchanged.
import datetime, json, os, sys, time
H = os.path.dirname(os.path.abspath(__file__)); AT = os.path.dirname(os.path.dirname(H)); sys.path.insert(0, AT)
import research_pipeline_v2 as v
LABEL = sys.argv[1]; v.SENT_BATCH = int(sys.argv[2]); v.SENT_CAP = int(sys.argv[3]) or None
for i in sys.argv[4:]:
    src = os.path.join(AT, "results", "stage_bu", i); out = os.path.join(H, LABEL, i); os.makedirs(out, exist_ok=True)
    if not os.path.exists(os.path.join(out, "pages")): os.symlink(os.path.join(src, "pages"), os.path.join(out, "pages"))
    v.D1LOG = open(os.path.join(out, "d1_calls.jsonl"), "a", encoding="utf-8"); t0 = time.monotonic()
    run = json.load(open(os.path.join(src, "run.json"), encoding="utf-8")); req = run["request"]
    for p in run["pages"]:
        if p.get("out") is not None: continue
        text = open(os.path.join(src, "pages", f"{p['n']:02d}.txt"), encoding="utf-8").read()
        c = v.sentences(text); p["sentences_bu"] = p["sentences"]; p["candidates"] = len(c); p["sentences"] = v.top_sentences(req, c)
        print(i, p["n"], len(p["sentences"]), p["url"][:70], flush=True)
    kept = [p for p in run["pages"] if p.get("out") is None and (p["names"] or p["sentences"])]
    md = [f"# 出典の一覧: {req}", "", f"- 作成: {datetime.datetime.now().astimezone().strftime('%Y-%m-%d %H:%M %Z')}（段階BU のページで文の段だけ回し直し、段階BW " + LABEL + "）",
          "- **これは出典の一覧です。結論・比較・ベストプラクティスは書いていません。** 名前と文はページからそのまま写したもので、ページに文字どおりあることをコードで確かめています。",
          f"- 検索語: {', '.join(run['queries'])}（Wiki のタグ: {run['tag'] or 'なし'}、候補 {run.get('candidates')} 件から上位 {len(run['pages'])} 件を取得）", ""]
    for k, p in enumerate(kept, 1):
        md += [f"## {k}. {p['title']}", "", f"- URL: {p['url']}"]
        if p["names"]: md.append("- 名前: " + "、".join(p["names"]))
        for s in p["sentences"]: md.append(f"- 「{v.norm(s)}」")
        md.append("")
    rest = [p for p in run["pages"] if p not in kept]
    if rest: md += ["## 読んだが載せなかったページ", ""] + [f"- {p['title']} — {p['url']}（{p.get('out') or '名前も文も残らず'}）" for p in rest] + [""]
    open(os.path.join(out, "sources.md"), "w", encoding="utf-8").write("\n".join(md))
    run["stage_bw_sec"] = round(time.monotonic() - t0, 1); json.dump(run, open(os.path.join(out, "run.json"), "w"), ensure_ascii=False, indent=1)
    print(i, "done", len(kept), "kept", run["stage_bw_sec"], "s", flush=True)
