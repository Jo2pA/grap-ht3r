#!/usr/bin/env python3
# LFM3 writes a Markdown summary of given Markdown files (2026-11-16). The output is LFM3's text, unedited; the check
# (URLs and numbers against the inputs, and each line against the inputs with d1-2B if it is running) goes to a separate file.
#   python3 -I lfm_summarize.py --out OUT.md IN1.md [IN2.md ...]
#   writes OUT.md (LFM3's text) and OUT.check.md (answer_check-style marks)
import json, os, sys, urllib.request
H = os.path.dirname(os.path.abspath(__file__))
if H not in sys.path: sys.path.insert(0, H)
import answer_check as ac

LFM_URL = os.environ.get("LFM_URL", "http://127.0.0.1:8082/v1/chat/completions")
PROMPT = """下の「調査結果」（複数）を材料に、日本語の Markdown 文書を 1 つ書いてください。題は「モデル選びの調査まとめ（{date}）」。
- 調査結果に無いことは書かない。数字・モデル名・URL は調査結果のとおりに写す。
- 構成: 概要（3 行以内）/ 系列ごとの結果（選んだモデル・サイズ・この Mac に入るか・注意点）/ 共通して言えること / 未確認のこと / 出典
- 「裏付けなし」と印が付いている内容は使わない。
- 英語の原文は日本語で要約する。

調査結果:
{docs}"""

def call(body):
    req = urllib.request.Request(LFM_URL, json.dumps(body, ensure_ascii=False).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        return json.load(r)

def main(out, inputs):
    docs = "\n\n".join(f"=== {os.path.basename(p)} ===\n{open(p, encoding='utf-8').read()}" for p in inputs)
    date = __import__("datetime").date.today().isoformat()
    body = {"messages": [{"role": "user", "content": PROMPT.format(date=date, docs=docs)}], "max_tokens": 4000, "temperature": 0.2,
            "chat_template_kwargs": {"enable_thinking": False}}
    d = call(body)
    text = d["choices"][0]["message"].get("content") or ""
    if not text.strip(): raise SystemExit("LFM3 returned no text")
    open(out, "w", encoding="utf-8").write(text if text.endswith("\n") else text + "\n")
    # check against the inputs (they are the only sources)
    results = [{"name": "web_fetch", "ref": p, "text": open(p, encoding="utf-8").read()} for p in inputs]
    try:
        urllib.request.urlopen("http://127.0.0.1:8084/health", timeout=1); use_d1 = True
    except Exception:
        use_d1 = False
    urls = ac.check_urls(text, results); nums = ac.check_numbers(text, "", results); claims = ac.check_claims(text, results, use_d1=use_d1)
    L = [f"# 検査（{os.path.basename(out)}、LFM3 の文は直していない）", "",
         f"入力: {', '.join(os.path.basename(p) for p in inputs)}", f"LFM3: {d.get('model')}・出力 {d.get('usage', {}).get('completion_tokens')} トークン・考える部分なし", "",
         f"- URL {len(urls)} 件のうち入力に無いもの: " + (", ".join(u['url'] for u in urls if u['status'] not in ('fetched', 'seen')) or "なし"),
         f"- 数字 {len(nums)} 件のうち入力に無いもの: " + (", ".join(n['number'] for n in nums if n['found'] != 'source') or "なし")]
    if use_d1:
        bad = [c for c in claims if c["status"] != "supported"]
        L += [f"- 文 {len(claims)} 件のうち入力で裏付けられないもの {len(bad)} 件（d1-2B、EMBER と同じ問い）:"] + [f"  - {c['claim']}" for c in bad]
    else:
        L.append("- 文ごとの裏付けは未検査（d1-2B が動いていない）")
    open(out[:-3] + ".check.md", "w", encoding="utf-8").write("\n".join(L) + "\n")
    print("\n".join(L))

if __name__ == "__main__":
    a = sys.argv[1:]
    if "--out" not in a or len(a) < 3: print("Use: lfm_summarize.py --out OUT.md IN1.md [IN2.md ...]"); sys.exit(2)
    i = a.index("--out"); out = a[i + 1]; ins = a[:i] + a[i + 2:]
    main(out, ins)
