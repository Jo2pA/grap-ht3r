#!/usr/bin/env python3
# Tendencies of the requests that d1-2B could not settle and handed to Jev (2026-11-16).
# Reads routing_log/routes.jsonl (written by hybrid_router.py) and writes routing_log/report.md.
#   python3 -I analyze_escalations.py                 analyse the log
#   python3 -I analyze_escalations.py --backfill      first add the 109 requests of stages AD/AE (Mac d1) and AF, which have
#                                                     d1 and Jev answers and my labels (source "backfill:…"; run once, skipped if present)
# Features are plain regex checks listed in FEATURES below, so anyone can read and change what is counted.
# Counts describe this log only. A feature that is common among escalated requests is a hypothesis about what confuses d1,
# not a cause; check it on new requests before acting on it. Jev's answers are not ground truth and not training labels.
import collections, datetime, json, os, re, sys

H = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(H, "routing_log", "routes.jsonl")
REPORT = os.path.join(H, "routing_log", "report.md")
BAND = (0.1, 0.9)

# name -> (regex, explanation). Japanese and English. Edit here to count something else.
FEATURES = {
    "question_form": (r"[？?]\s*$|(ますか|ですか|かな|くれる|くれない|もらえる|もらえない|ある|ない)[？?。]?\s*$", "疑問・お願いの形で終わる（〜してくれる？・〜はある？）"),
    "edit_word": (r"直し|変え|変更|追加|足し|消し|削除|書き換|置き換|リネーム|rename|名前を変|修正|更新|上げ|切り替|fix|change|add|remove|delete|update|replace", "編集の言葉を含む"),
    "read_word": (r"教えて|調べ|探し|確認|どこ|どれ|どの|なぜ|説明|一覧|挙げ|見せ|読ん|what|which|where|why|how|list|explain|show|find", "読み取り・質問の言葉を含む"),
    "count_word": (r"いくつ|何個|何件|何本|何行|何回|数え|件数|count|how many", "数える言葉を含む"),
    "should_could": (r"べき|ほうがいい|方がいい|したら|すれば|大丈夫|可能|できる|should|could|would|need to", "提案・可否を問う（〜すべき・〜したほうがいい）"),
    "result_request": (r"ように(して|しといて|したい)|ようにしたい|通るように|動くように|分かりやすく|しておいて|しといて|たい[。]?\s*$", "結果を頼む言い方（〜ようにして・〜しておいて・〜したい）"),
    "english": (r"^[\x00-\x7F]+$", "英語だけ"),
    "names_file": (r"\b[\w./-]+\.(py|js|ts|json|md|txt|toml|yaml|yml|sh|html|css)\b|README|package\.json", "ファイル名を含む"),
}

def load(path=LOG):
    if not os.path.exists(path): return []
    out = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                try: out.append(json.loads(line))
                except ValueError: pass
    return out

def features(text):
    t = str(text)
    hits = {k for k, (rx, _) in FEATURES.items() if re.search(rx, t, re.I)}
    if "edit_word" in hits and "read_word" in hits: hits.add("edit_and_read_words")
    n = len(t)
    hits.add("len_short(<20)" if n < 20 else "len_long(>=60)" if n >= 60 else "len_mid(20-59)")
    return hits

def table(pc, pn):
    if pc >= 0.7: return "edit"
    return "read" if pn <= 0.3 else "count"

def backfill(path=LOG):
    """Add stages AD (Mac d1, 85) + AE (Jev, same 85) and AF (fresh2, 24) as log records. Idempotent by (source, request)."""
    have = {(r.get("source"), r.get("request")) for r in load(path)}
    ad = {r["request"]: r for r in json.load(open(os.path.join(H, "results", "stage_ad_mac.json"), encoding="utf-8"))["rows"]}
    ae = {r["request"]: r for r in json.load(open(os.path.join(H, "results", "stage_ae.json"), encoding="utf-8"))["rows"]}
    af = json.load(open(os.path.join(H, "results", "stage_af.json"), encoding="utf-8"))
    recs = []
    for q, d in ad.items():
        j = ae.get(q)
        jpc = j["p_change"] if j else None; jpn = j["p_count"] if j else None
        recs.append(("backfill:stage_ad_mac+ae", q, d.get("label"), d["p_change"], d["p_count"], d.get("choice"), jpc, jpn, d.get("group")))
    for q, raw in af["raw"].items():
        lab = next((r["label"] for r in af["rows"] if r["request"] == q), None)
        dd, jj = raw["d1"], raw.get("jev")
        recs.append(("backfill:stage_af", q, lab, dd["changes_files"]["noul"], dd["counts"]["noul"], dd["route"]["choice"],
                     jj["changes_files"]["noul"] if jj else None, jj["counts"]["noul"] if jj else None, "fresh2"))
    added = 0
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        for src, q, lab, pc, pn, ch, jpc, jpn, grp in recs:
            if (src, q) in have: continue
            esc = BAND[0] < pc < BAND[1]
            jd = table(jpc, jpn) if jpc is not None else None
            d1d = table(pc, pn)
            r = {"time": "2026-11-15", "source": src, "group": grp, "request": q, "label": lab,
                 "d1": {"p_change": pc, "p_count": pn, "choice": ch}, "d1_decision": d1d, "escalated": esc,
                 # In the experiments Jev was asked about every request; here its answer only counts where the rule would have asked.
                 "jev_sent": esc and jd is not None, "jev": {"p_change": jpc, "p_count": jpn} if jpc is not None else None,
                 "jev_decision": jd, "final": jd if esc and jd else d1d, "final_by": "jev" if esc and jd else "d1"}
            f.write(json.dumps(r, ensure_ascii=False) + "\n"); added += 1
    return added

def pct(a, b): return f"{100 * a / b:.0f}%" if b else "—"

def analyse(recs):
    L = []
    esc = [r for r in recs if r.get("escalated")]
    rest = [r for r in recs if not r.get("escalated")]
    L.append(f"# d1 から Jev へ回した依頼の傾向\n\n作成 {datetime.datetime.now().astimezone().isoformat(timespec='minutes')}・記録 `routing_log/routes.jsonl`・`python3 -I analyze_escalations.py` で作り直せる\n")
    L.append("数はこの記録の中だけのもの。特徴の偏りは「d1 を迷わせる型」の仮説であって原因ではない。Jev の答えは正解でも学習用ラベルでもない。\n")
    by_src = collections.Counter(r.get("source", "?") for r in recs); by_src_e = collections.Counter(r.get("source", "?") for r in esc)
    L.append("## 1. どれだけ回したか\n\n| 出どころ | 依頼 | Jev へ | 割合 |\n|---|---|---|---|")
    for s, n in sorted(by_src.items()): L.append(f"| {s} | {n} | {by_src_e[s]} | {pct(by_src_e[s], n)} |")
    L.append(f"| **合計** | **{len(recs)}** | **{len(esc)}** | **{pct(len(esc), len(recs))}** |\n")
    if not esc:
        L.append("Jev へ回した依頼はまだない。"); return "\n".join(L)
    # 2. how d1 and Jev differed on the escalated ones
    flips = collections.Counter((r.get("d1_decision"), r.get("jev_decision") or "（未送信・失敗）") for r in esc)
    L.append("## 2. 回した依頼で、d1 の表の判断と Jev の判断\n\n| d1 → Jev | 件数 |\n|---|---|")
    for (a, b), n in flips.most_common(): L.append(f"| {a} → {b} | {n} |")
    buckets = collections.Counter(f"{int(r['d1']['p_change'] * 10) / 10:.1f}" for r in esc)
    L.append("\nd1 の P(変更) の分布（0.1 刻み）: " + "、".join(f"{k}台 {v}" for k, v in sorted(buckets.items())) + "\n")
    # 3. features: escalated vs not
    fe = collections.Counter(f for r in esc for f in features(r["request"]))
    fr = collections.Counter(f for r in rest for f in features(r["request"]))
    names = sorted(set(fe) | set(fr), key=lambda k: -(fe[k] / len(esc) - (fr[k] / len(rest) if rest else 0)))
    desc = {k: v[1] for k, v in FEATURES.items()}; desc["edit_and_read_words"] = "編集の言葉と読み取りの言葉を両方含む"
    L.append("## 3. 言い回しの特徴（回した依頼 と 回さなかった依頼）\n\n倍率 = 回した側の割合 ÷ 回さなかった側の割合。件数が少ないので、倍率より件数と例を見る。\n")
    L.append("| 特徴 | 回した | 回さなかった | 倍率 | 例（回した依頼） |\n|---|---|---|---|---|")
    for k in names:
        a, b = fe[k] / len(esc), (fr[k] / len(rest) if rest else 0)
        ratio = f"{a / b:.1f}" if b else ("∞" if a else "—")
        ex = " / ".join(r["request"][:28] for r in esc if k in features(r["request"]))[:90]
        L.append(f"| {desc.get(k, k)} | {fe[k]}（{pct(fe[k], len(esc))}） | {fr[k]}（{pct(fr[k], len(rest))}） | {ratio} | {ex} |")
    # 4. with labels: who was right on escalated, and the blind spot (confident d1 errors that were never escalated)
    lab = [r for r in recs if r.get("label") in ("edit", "read", "count")]
    if lab:
        le = [r for r in lab if r.get("escalated")]
        L.append(f"\n## 4. 正解つきの依頼（{len(lab)} 件、正解は人が書いたもの）\n")
        if le:
            ok = lambda r, k: r.get(k) == r["label"]
            L.append(f"回した {len(le)} 件: d1 の表が正しい {sum(ok(r, 'd1_decision') for r in le)}、Jev が正しい {sum(ok(r, 'jev_decision') for r in le)}、"
                     f"両方誤り {sum(not ok(r, 'd1_decision') and not ok(r, 'jev_decision') for r in le)}、Jev で直った {sum(ok(r, 'jev_decision') and not ok(r, 'd1_decision') for r in le)}、Jev で悪化 {sum(ok(r, 'd1_decision') and not ok(r, 'jev_decision') for r in le)}")
        danger = [r for r in lab if r["label"] != "edit" and r.get("final") == "edit"]
        missed = [r for r in lab if r["label"] == "edit" and r.get("final") != "edit"]
        blind = [r for r in lab if not r.get("escalated") and r.get("d1_decision") != r["label"]]
        L.append(f"\n最終の判断: 危険側（読み取りを編集に） {len(danger)} 件、編集の取りこぼし {len(missed)} 件。")
        L.append(f"\n**回さなかったのに d1 が誤ったもの（死角、{len(blind)} 件）** — d1 が自信を持って誤るので、この仕組みでは拾えない:\n")
        for r in blind: L.append(f"- 正解 {r['label']} / d1 {r['d1_decision']}（P(変更) {r['d1']['p_change']:.2f}）: {r['request']}")
    # 5. all escalated requests, for reading
    L.append(f"\n## 5. 回した依頼の一覧（{len(esc)} 件）\n\n| d1 P(変更) | d1 | Jev | 正解 | 依頼 |\n|---|---|---|---|---|")
    for r in sorted(esc, key=lambda r: r["d1"]["p_change"]):
        L.append(f"| {r['d1']['p_change']:.2f} | {r.get('d1_decision')} | {r.get('jev_decision') or '—'} | {r.get('label') or '—'} | {r['request'][:70]} |")
    return "\n".join(L) + "\n"

if __name__ == "__main__":
    if "--backfill" in sys.argv:
        print(f"backfill: {backfill()} records added")
    recs = load()
    rep = analyse(recs)
    os.makedirs(os.path.dirname(REPORT), exist_ok=True)
    open(REPORT, "w", encoding="utf-8").write(rep)
    print(f"{len(recs)} records, {sum(1 for r in recs if r.get('escalated'))} escalated -> {REPORT}")
