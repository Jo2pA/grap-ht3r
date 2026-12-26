#!/usr/bin/env python3
# Stage DR (2026-12-16): compare the old and new DATE_RX of answer_check.py on synthetic cases and on every saved answer.
# No model is called. Rerun from LFM3/agent-test:
#   python3 -I results/stage_dr/compare_date_rx.py > results/stage_dr/compare_out.txt
import glob, json, os, re, sys
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(H))
sys.path.insert(0, ROOT)
import answer_check as AC
OLD = re.compile(r"\d{4}年\d{1,2}月(?:\d{1,2}日)?|\d{4}[-/]\d{1,2}(?:[-/]\d{1,2})?")
NEW = AC.DATE_RX
print("NEW =", NEW.pattern)

print("\n== line 1: synthetic cases")
keep = ["2026-03-19", "2026/3/19", "2026-10", "2026年3月19日", "日付は2026-03-19。", "2026/12/16 20:55"]
drop = ["RTX 3090/4090", "RTX 2080/3090", "1920/1080", "3090/40"]
ok1 = True
for s in keep:
    o, n = OLD.findall(s), NEW.findall(s); good = bool(n) and n == o
    ok1 &= good; print(f"keep {s!r}: old={o} new={n} {'OK' if good else 'NG'}")
for s in drop:
    n = NEW.findall(s); good = not n
    ok1 &= good; print(f"drop {s!r}: old={OLD.findall(s)} new={n} {'OK' if good else 'NG'}")
print("line 1:", "pass" if ok1 else "FAIL")

print("\n== line 2: every request of every saved run (~/Desktop/Void/bonsai/runs/*/events.jsonl)")
RUNS = os.path.expanduser("~/Desktop/Void/bonsai/runs")
n_ans = 0; lost = {}; gained = {}
for ev in sorted(glob.glob(os.path.join(RUNS, "*", "events.jsonl"))):
    run = os.path.dirname(ev)
    asks = []
    for line in open(ev, encoding="utf-8"):
        try: rec = json.loads(line).get("record", {})
        except ValueError: continue
        if rec.get("type") != "agent_end": continue
        msgs = rec.get("messages", [])
        user = next(("".join(AC._texts(m.get("content"))) for m in msgs if m.get("role") == "user"), "")
        ans = ""
        for m in msgs:
            if m.get("role") == "assistant":
                for c in m.get("content") or []:
                    if c.get("type") == "text" and c.get("text", "").strip(): ans = c["text"]
        if ans: asks.append(ans)
    for ans in asks:
        n_ans += 1
        prose = re.sub(r"```.*?```", " ", ans, flags=re.S)
        o, n = set(OLD.findall(prose)), set(NEW.findall(prose))
        for x in o - n: lost.setdefault(x, []).append(os.path.basename(run)[:19])
        for x in n - o: gained.setdefault(x, []).append(os.path.basename(run)[:19])
print("answers scanned:", n_ans)
print("only old matched (must all be non-dates; judged by hand):")
for x, rs in sorted(lost.items()): print(f"  {x!r}  x{len(rs)}  e.g. {rs[0]}")
print("only new matched (must be 0):", len(gained))
for x, rs in sorted(gained.items()): print(f"  {x!r}  x{len(rs)}  e.g. {rs[0]}")

print("\n== line 3: the Qwen essay run")
q = os.path.join(RUNS, "pi-20261216T114634Z-B518489C3AFF4EFE906F0E9864F8D20B")
r = AC.check(q, request="論考を書いて", use_d1=False)  # the rethink prompts also contain the essay title, and load_run takes the last match
flagged = [n for n in r["numbers"] if n["found"] != "source"]
print("numbers flagged:", flagged)
print("3090/4090 as found:", [n for n in r["numbers"] if n["number"] in ("3090", "4090")])
ok3 = not any(n["number"] in ("3090/40", "90") for n in flagged) and all(n["found"] == "source" for n in r["numbers"] if n["number"] in ("3090", "4090"))
print("line 3:", "pass" if ok3 else "FAIL")

print("\n== top 3 handed to 'rethink' (same order as PiUI index.html rethinkPrompt)")
order = ["url_unseen", "url_seen_not_opened", "url_fetch_failed", "number_not_in_sources", "code_not_in_sources", "claims_contradicted", "claims_unverified"]
f = r["flags"]; items = []
for k in order:
    xs = f.get(k) or []
    if k == "number_not_in_sources": xs = [n["number"] for n in r["numbers"] if n["found"] != "source"]
    items += [str(x) for x in xs]
for i, x in enumerate(items[:3], 1): print(f"  {i}. {x}")
print("summary:", r["summary"])
