#!/usr/bin/env python3
# Register terms picked from lists outside the LLM Wiki (OpenAlex keywords, GitHub topics, ...) in wiki/未開拓リスト.md
# (user 2026-11-18 request).
# Only the block between the two markers is rewritten; the text around it is left as it is. A term that already has a wiki
# tag page is not registered (it is not outside the wiki). Same (term, source) again -> count + 1 and the last date updated.
# Writes go through a temp file + rename. log.md gets one appended section per call of append_log(); nothing is deleted.
#   python3 -I wiki_frontier.py from-bf    registers stage BF's chosen keywords (results/stage_bf/bf.json)
import datetime, json, os, re, sys, tempfile
WIKI = os.environ.get("LLM_WIKI_DIR", os.path.expanduser("~/Documents/wiki"))
PAGE = "未開拓リスト.md"; BEGIN, END = "<!-- frontier:begin -->", "<!-- frontier:end -->"
COLS = ["語", "出どころ", "拾った依頼", "d1", "検索件数", "初回", "最終", "回数", "状態"]

def today(): return datetime.date.today().isoformat()

def skeleton():
    return (f"---\ntype: frontier\nstatus: active\ncreated: {today()}\nupdated: {today()}\n---\n\n# 未開拓リスト\n\n"
            "Wiki のタグや概念ページに無く、外の一覧（OpenAlex のキーワード、GitHub のトピックなど）から検索のために拾った語。\n"
            "コード（`~/Desktop/Void/LFM3/agent-test/wiki_frontier.py`）が下の表を書き足す。状態はすべて「未検証」から始まる。"
            "語が正しい分野名か、Wiki のどこへ寄せるかは人が決める（AGENTS.md の Hashtag Workflow と同じく、昇格は別に判断）。\n\n"
            f"## 一覧\n\n{BEGIN}\n{END}\n\n## Open Questions\n\n- 昇格・削除の判断はまだ誰もしていない。\n")

def _esc(s): return str(s).replace("|", "／").replace("\n", " ").strip()

def parse(block):
    rows = []
    for line in block.splitlines():
        if not line.startswith("|") or line.startswith("| 語") or set(line) <= set("|- "): continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) == len(COLS): rows.append(dict(zip(COLS, cells)))
    return rows

def render(rows):
    out = ["| " + " | ".join(COLS) + " |", "|" + "---|" * len(COLS)]
    out += ["| " + " | ".join(_esc(r[c]) for c in COLS) + " |" for r in rows]
    return "\n".join(out)

def tag_names(wiki):
    d = os.path.join(wiki, "tags")
    return {f[4:-3].lower() for f in os.listdir(d) if f.startswith("tag-") and f.endswith(".md")} if os.path.isdir(d) else set()

def _write(path, text):
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), prefix=".frontier-"); os.close(fd)
    open(tmp, "w", encoding="utf-8").write(text); os.replace(tmp, path)

def register(entries, wiki=WIKI):
    """entries: [{"語", "出どころ", "拾った依頼", "d1", "検索件数"}]. Returns (added, updated, skipped_as_tag)."""
    path = os.path.join(wiki, PAGE); text = open(path, encoding="utf-8").read() if os.path.exists(path) else skeleton()
    if BEGIN not in text or END not in text: raise SystemExit(f"{path}: markers missing; not touching the page")
    head, rest = text.split(BEGIN, 1); block, tail = rest.split(END, 1)
    rows = parse(block); key = {(r["語"].lower(), r["出どころ"]): r for r in rows}; tags = tag_names(wiki)
    added = updated = skipped = 0
    for e in entries:
        term = _esc(e["語"])
        if term.lower().replace(" ", "") in {t.replace(" ", "") for t in tags}: skipped += 1; continue
        k = (term.lower(), _esc(e["出どころ"]))
        if k in key:
            r = key[k]; r["最終"] = today(); r["回数"] = str(int(r["回数"] or 0) + 1); r["d1"] = _esc(e.get("d1", r["d1"])); r["検索件数"] = _esc(e.get("検索件数", r["検索件数"])); updated += 1
        else:
            r = {"語": term, "出どころ": _esc(e["出どころ"]), "拾った依頼": _esc(e.get("拾った依頼", ""))[:60], "d1": _esc(e.get("d1", "")),
                 "検索件数": _esc(e.get("検索件数", "")), "初回": today(), "最終": today(), "回数": "1", "状態": "未検証"}
            rows.append(r); key[k] = r; added += 1
    head = re.sub(r"(?m)^updated: .*$", f"updated: {today()}", head, count=1)
    _write(path, head + BEGIN + "\n" + render(rows) + "\n" + END + tail)
    return added, updated, skipped

def append_log(lines, wiki=WIKI):
    path = os.path.join(wiki, "log.md")
    with open(path, "a", encoding="utf-8") as f: f.write(f"\n## {today()} - 未開拓リストへの登録\n\n" + "\n".join(f"- {l}" for l in lines) + "\n")

def ensure_index(wiki=WIKI):
    path = os.path.join(wiki, "index.md"); text = open(path, encoding="utf-8").read()
    if "[[未開拓リスト]]" in text: return False
    line = f"- [[未開拓リスト]] — Wiki のタグに無く、外の一覧（OpenAlex 等）から検索のために拾った語。コードが書き足し、状態は未検証から始まる（{today()} 新設）。\n"
    m = re.search(r"(?m)^# LLM Wiki Index\n\n.*?\n\n", text, re.S)
    pos = m.end() if m else len(text)
    _write(path, text[:pos] + line + "\n" + text[pos:]); return True

def from_bf():
    H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); import stage_at as at
    bf = json.load(open(os.path.join(H, "results", "stage_bf", "bf.json"), encoding="utf-8"))
    entries = []
    for k, r in bf["runs"].items():
        kp = dict(r["keywords_top5"])
        for kw in r["chosen"]:
            entries.append({"語": kw, "出どころ": f"OpenAlex キーワード（{r['field']} > {r['subfield']}）", "拾った依頼": at.Q[k],
                            "d1": f"{kp.get(kw, ''):.3f}" if kw in kp else "", "検索件数": str(r["cands"])})
    a, u, s = register(entries); new_index = ensure_index()
    append_log([f"段階BF（LFM3 agent-test/PLAN.md）で d1 が OpenAlex から選んだキーワード {len(entries)} 語を [[未開拓リスト]] に登録: 追加 {a}・更新 {u}・Wiki のタグにあるので除外 {s}。",
                "状態はすべて未検証。M・F・V・P の語は依頼と合わない分野へ降りた結果を含む（PLAN.md 段階BF の表）。",
                f"index.md に行を足した: {'はい' if new_index else 'いいえ（既にあった）'}。box 側は未反映。コミットなし。"])
    print(json.dumps({"entries": len(entries), "added": a, "updated": u, "skipped_as_tag": s, "index_line_added": new_index}, ensure_ascii=False))

if __name__ == "__main__":
    {"from-bf": from_bf}.get((sys.argv[1:] or [""])[0], lambda: print("Use: wiki_frontier.py from-bf"))()
