#!/usr/bin/env python3
# General answer check for a Pi run (2026-11-16, stage AH in PLAN.md). Works for any question: it only asks
# "is what the answer says present in what the agent actually read?". It cannot see what the answer left out.
#   python3 -I answer_check.py <run_dir> [--request TEXT] [--no-d1] [--json out.json]
#     run_dir   a Pi run folder with events.jsonl (PiUI writes them under ~/Desktop/Void/bonsai/runs/)
#     --request pick the request whose text contains TEXT (default: the last one)
#     --no-d1   skip the per-sentence d1-2B check (needs ../d1_server.sh on 127.0.0.1:8084)
# Checks:
#   urls     every URL in the answer: fetched (opened with web_fetch) / seen (only listed in tool output) / unseen (nowhere)
#   numbers  every number in the answer: in a source / only in the user's question / nowhere
#   code     each code block: share of its lines found in the sources
#   claims   each sentence or table row, paired with the closest source window, asked to d1-2B with EMBER's citation
#            question (support / contradict / unclear; contradict at >= 0.6 as in EMBER)
# Sources = all tool results of that request (web pages, search results, wiki notes, files).
import json, os, re, sys, urllib.parse, urllib.request

D1_URL = os.environ.get("D1_URL", "http://127.0.0.1:8084/v1/systemone")
CONTRADICT_AT = 0.6  # EMBER's D1_CONTRADICT_THRESHOLD
CITATION_Q = {"citation": {"type": "choice",
    "instructions": "Given the source text and the claim, which option best describes whether the source supports the claim?",
    "criteria": {"support": "The source supports or is consistent with the claim.",
                 "contradict": "The source contradicts or is inconsistent with the claim.",
                 "unclear": "Cannot determine from the source (insufficient or ambiguous)."}}}  # copied from EMBER ember_d1.py

def _texts(content):
    if isinstance(content, str): return [content]
    return [c.get("text", "") for c in (content or []) if isinstance(c, dict) and c.get("type") == "text"]

def load_run(run_dir, request=None):
    """Return {question, answer, calls:[{name,args}], results:[{name,ref,text}]} for one request of the run."""
    ends = []
    with open(os.path.join(run_dir, "events.jsonl"), encoding="utf-8") as f:
        for line in f:
            try: rec = json.loads(line).get("record", {})
            except ValueError: continue
            if rec.get("type") == "agent_end": ends.append(rec)
    picked = None
    for rec in ends:
        user = next(("".join(_texts(m.get("content"))) for m in rec.get("messages", []) if m.get("role") == "user"), "")
        if user and (request is None or request in user): picked = (user, rec)
    if not picked: raise SystemExit(f"no request found in {run_dir}" + (f" containing {request!r}" if request else ""))
    question, rec = picked
    calls, results, answer, pending = [], [], "", {}
    for m in rec["messages"]:
        if m.get("role") == "assistant":
            for c in m.get("content") or []:
                if c.get("type") == "toolCall":
                    call = {"id": c.get("id"), "name": c.get("name"), "args": c.get("arguments") or {}}
                    calls.append(call); pending[c.get("id")] = call
                elif c.get("type") == "text" and c.get("text", "").strip():
                    answer = c["text"]
        elif m.get("role") == "toolResult":
            call = pending.get(m.get("toolCallId")) or (calls[len(results)] if len(results) < len(calls) else {})
            a = call.get("args", {})
            ref = a.get("url") or a.get("path") or a.get("query") or a.get("pattern") or ""
            results.append({"name": call.get("name") or m.get("toolName"), "ref": str(ref), "text": "\n".join(_texts(m.get("content")))})
    return {"question": question, "answer": answer, "calls": calls, "results": results}

URL_RX = re.compile(r"https?://[^\s)\]>|`'\"、。（）]+")
def _norm_url(u):
    u = u.rstrip(".,;:!?）)」』】")
    try:
        p = urllib.parse.urlsplit(u)
        return urllib.parse.unquote(f"{p.netloc.lower()}{p.path.rstrip('/')}" + (f"?{p.query}" if p.query else ""))
    except ValueError:
        return u

def check_urls(answer, results):
    failed_text = lambda t: t.startswith(("/fetch ", "web_fetch error"))
    fetched = {_norm_url(r["ref"]) for r in results if r["name"] == "web_fetch" and r["ref"] and not failed_text(r["text"])}
    failed = {_norm_url(r["ref"]) for r in results if r["name"] == "web_fetch" and r["ref"] and failed_text(r["text"])}
    seen_text = "\n".join(r["text"] for r in results)
    seen = {_norm_url(u) for u in URL_RX.findall(seen_text)}
    out = []
    for u in dict.fromkeys(URL_RX.findall(answer)):
        n = _norm_url(u)
        out.append({"url": u, "status": "fetched" if n in fetched else "seen" if n in seen else "fetch_failed" if n in failed else "unseen"})
    return out

# 2026-12-16 (stage DR): the numeric form must be a whole token with month 1-12 / day 1-31; the old \d{4}[-/]\d{1,2}
# read "RTX 3090/4090" as the date "3090/40" and left "90" behind. The 年月日 form is unchanged.
DATE_RX = re.compile(r"\d{4}年\d{1,2}月(?:\d{1,2}日)?|(?<!\d)\d{4}[-/](?:0?[1-9]|1[0-2])(?:[-/](?:0?[1-9]|[12]\d|3[01]))?(?!\d)")  # "August 2026" vs "2026年8月" is not matched across languages
NUM_RX = re.compile(r"(?<![\w.])(\d+(?:[.,]\d+)?)(?![\w.]*\d)")
MD_LINK_RX = re.compile(r"\[([^\]]*)\]\([^)\s]*\)")
def check_numbers(answer, question, results):
    body = "\n".join(r["text"] for r in results)
    # 2026-12-15: fetched pages are Markdown, so "[1537年](url)[3月17日](url)" must also be read as "1537年3月17日".
    body += "\n" + MD_LINK_RX.sub(r"\1", body)
    prose = re.sub(r"```.*?```", " ", answer, flags=re.S)
    # Dates are one token (2026-03-19, 2026/3/19, 2026年3月19日), so "03" is not checked on its own.
    dates = DATE_RX.findall(prose); prose = DATE_RX.sub(" ", prose)
    out = []
    for n in list(dict.fromkeys(dates)) + list(dict.fromkeys(NUM_RX.findall(prose))):
        if len(n) == 1: continue  # list numbering and small counts are too common to mean anything
        pat = re.compile(r"(?<![\d.])" + re.escape(n) + r"(?![\d])")
        where = "source" if pat.search(body) else "question" if pat.search(question) else "nowhere"
        out.append({"number": n, "found": where})
    return out

def check_code(answer, results):
    body = "\n".join(r["text"] for r in results)
    out = []
    for block in re.findall(r"```[^\n]*\n(.*?)```", answer, flags=re.S):
        lines = [l.strip() for l in block.splitlines() if len(l.strip()) >= 12]
        if not lines: continue
        hit = sum(1 for l in lines if l in body)
        out.append({"lines": len(lines), "found": hit, "first": lines[0][:80]})
    return out

def claims_of(answer):
    text = re.sub(r"```.*?```", " ", answer, flags=re.S)
    out = []
    for line in text.splitlines():
        line = line.strip()
        if not line or re.fullmatch(r"[|\-: ]+|-{3,}|#+.*|>\s*", line): continue
        if line.startswith("|"):  # table row -> one claim
            cells = [c.strip(" *") for c in line.strip("|").split("|")]
            s = " / ".join(c for c in cells if c)
            parts = [s]
        else:
            s = re.sub(r"^[-*>\d.)\s]+", "", line)
            parts = [p for p in re.split(r"(?<=[。！？!?])\s*", s) if p]
        for p in parts:
            p = re.sub(r"[*_`#]", "", p).strip()
            # a line that is only a URL or a "(URL: …)" citation is not a claim; the URL check covers it (2026-11-16)
            words = re.sub(r"[\s()（）:：\[\]]|URL|出典|source", "", URL_RX.sub("", p), flags=re.I)
            if len(p) >= 12 and len(words) >= 6: out.append(p)
    return out

def _bigrams(s):
    s = re.sub(r"\s+", "", s.lower()); return {s[i:i + 2] for i in range(len(s) - 1)}

def best_window(claim, results, size=600, step=300):
    cb = _bigrams(claim); best = (0.0, "", "")
    for r in results:
        t = r["text"]
        for i in range(0, max(1, len(t) - size // 2), step):
            w = t[i:i + size]
            if not w.strip(): continue
            score = len(cb & _bigrams(w)) / (len(cb) or 1)
            if score > best[0]: best = (score, w, r["ref"])
    return best

def ask_d1(source, claim, post=None):
    payload = {"state": f"Source text (citation):\n{source}\n\nClaim to verify against the source:\n{claim}", "questions": CITATION_Q}
    if post: return post(payload)
    req = urllib.request.Request(D1_URL, json.dumps(payload, ensure_ascii=False).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        a = json.load(resp)["answers"]["citation"]
    return {"choice": a.get("choice"), "probabilities": a.get("probabilities") or {}}

def check_claims(answer, results, use_d1=True, post=None):
    out = []
    for c in claims_of(answer):
        score, window, ref = best_window(c, results)
        row = {"claim": c, "overlap": round(score, 2), "source_ref": ref}
        if not window:
            row["status"] = "no_source"
        elif use_d1:
            j = ask_d1(window, c, post)
            p = j["probabilities"]
            row.update({"d1": j["choice"], "p_support": round(p.get("support", 0), 2), "p_contradict": round(p.get("contradict", 0), 2)})
            row["status"] = "contradicted" if p.get("contradict", 0) >= CONTRADICT_AT else "supported" if j["choice"] == "support" else "unverified"
        else:
            row["status"] = "not_checked"
        out.append(row)
    return out

def check(run_dir, request=None, use_d1=True, post=None):
    run = load_run(run_dir, request)
    r = {"run": os.path.basename(run_dir.rstrip("/")), "question": run["question"],
         "tools": [c["name"] for c in run["calls"]],
         "urls": check_urls(run["answer"], run["results"]),
         "numbers": check_numbers(run["answer"], run["question"], run["results"]),
         "code": check_code(run["answer"], run["results"]),
         "claims": check_claims(run["answer"], run["results"], use_d1, post)}
    r["flags"] = {
        "url_unseen": [u["url"] for u in r["urls"] if u["status"] == "unseen"],
        "url_seen_not_opened": [u["url"] for u in r["urls"] if u["status"] == "seen"],
        "url_fetch_failed": [u["url"] for u in r["urls"] if u["status"] == "fetch_failed"],
        "number_not_in_sources": [n["number"] for n in r["numbers"] if n["found"] != "source"],
        "code_not_in_sources": [c["first"] for c in r["code"] if c["found"] < c["lines"] / 2],
        "claims_unverified": [c["claim"] for c in r["claims"] if c["status"] in ("unverified", "no_source")],
        "claims_contradicted": [c["claim"] for c in r["claims"] if c["status"] == "contradicted"],
    }
    n = len(r["claims"]); bad = len(r["flags"]["claims_unverified"]) + len(r["flags"]["claims_contradicted"])
    r["summary"] = {"claims": n, "claims_flagged": bad, "urls": len(r["urls"]), "urls_unseen": len(r["flags"]["url_unseen"]),
                    "numbers": len(r["numbers"]), "numbers_flagged": len(r["flags"]["number_not_in_sources"])}
    return r

def to_markdown(r):
    L = [f"## 答えの検査（{r['run']}）", "", f"依頼: {r['question'][:120]}", "",
         f"文 {r['summary']['claims']} のうち印 {r['summary']['claims_flagged']}・URL {r['summary']['urls']} のうちどこにも無い {r['summary']['urls_unseen']}・数字 {r['summary']['numbers']} のうち出典に無い {r['summary']['numbers_flagged']}", ""]
    f = r["flags"]
    for key, title in (("url_unseen", "開いても検索結果にも無い URL"), ("url_seen_not_opened", "検索結果に出ただけで開いていない URL"), ("url_fetch_failed", "開こうとして失敗した URL"),
                       ("number_not_in_sources", "出典に無い数字"), ("code_not_in_sources", "出典に無いコード"),
                       ("claims_contradicted", "出典と食い違う文"), ("claims_unverified", "出典で裏付けられない文")):
        if f[key]:
            L.append(f"**{title}**")
            if key == "number_not_in_sources":
                L += [f"- {n['number']}（{'質問にだけある' if n['found'] == 'question' else 'どこにも無い'}）" for n in r["numbers"] if n["found"] != "source"]
            else:
                L += [f"- {x}" for x in f[key]]
            L.append("")
    return "\n".join(L)

if __name__ == "__main__":
    a = sys.argv[1:]
    if not a: print(__doc__ or "Use: answer_check.py <run_dir> [--request TEXT] [--no-d1] [--json out]"); sys.exit(2)
    req = a[a.index("--request") + 1] if "--request" in a else None
    out = a[a.index("--json") + 1] if "--json" in a else None
    res = check(a[0], req, use_d1="--no-d1" not in a)
    if out: json.dump(res, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(to_markdown(res))
