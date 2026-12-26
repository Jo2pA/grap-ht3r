#!/usr/bin/env python3
# Research template "model choice" (2026-11-16, stage AI in PLAN.md). The steps are code; LFM3 only extracts and writes.
# Question it answers: in model family X (an official Hugging Face account), which is the newest generation with open
# weights, which is its smallest model, and does it fit this Mac?
#   python3 -I model_scout.py Wan-AI [--family wan] [--no-llm] [--out results/stage_ai/wan]
# Steps:
#   1 code   list the account's models (Hugging Face API: dates, parameter counts, tags)
#   2 code   drop LoRA/adapters, fold format copies (-Diffusers, -GGUF, -FP8 …) into their base, read version and size
#            from the name, pick the newest generation and its smallest model (and the smallest overall, for contrast)
#   3 code   total file size of that repo, compared with this Mac's free disk and memory
#   4 LFM3   pick requirement sentences from the model card; code keeps only those found word for word in the card
#   5 LFM3   pick "how to run on a Mac" sentences from web pages (Mac search gateway); same word-for-word check
#   6 LFM3   write the Japanese summary from the facts only; answer_check (stage AH) checks URLs and numbers; one retry
# Needs: LFM3 on 127.0.0.1:8082 (or --no-llm), the search gateway on 127.0.0.1:8321 for step 5 (zsh ../search/search.sh start).
import datetime, json, os, re, shutil, subprocess, sys, urllib.error, urllib.parse, urllib.request

H = os.path.dirname(os.path.abspath(__file__))
if H not in sys.path: sys.path.insert(0, H)
import answer_check as ac

HF = "https://huggingface.co"
LFM_URL = os.environ.get("LFM_URL", "http://127.0.0.1:8082/v1/chat/completions")
GW = os.environ.get("SEARCH_GATEWAY", "http://127.0.0.1:8321")
UA = {"User-Agent": "model-scout/0.1"}

def get(url, timeout=30, raw=False):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        b = r.read()
    return b.decode("utf-8", "replace") if raw else json.loads(b)

def post(url, body, timeout=120):
    req = urllib.request.Request(url, json.dumps(body, ensure_ascii=False).encode(), {"Content-Type": "application/json", **UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)

# ---------- step 1-2: list and choose (pure code) ----------
ADAPTER_RX = re.compile(r"lora|adapter|controlnet|ip-adapter", re.I)
FORMAT_RX = re.compile(r"[-_.](gguf|awq|gptq|fp8|nvfp4|fp4|int4|int8|bnb[-\w]*|mlx[-\w]*|onnx|diffusers|exl2|q[2-8]_?\w*|bf16|fp16|[48]bit|distilled-diffusers)$", re.I)
SIZE_RX = re.compile(r"(?:^|[-_])(A?)(\d+(?:\.\d+)?)([BbMm])(?=$|[-_])")
VER_RX = re.compile(r"(\d+(?:\.\d+)*)(?![\d.]*[BbMm](?:$|[-_]))")

def parse_name(repo_id):
    name = repo_id.split("/", 1)[-1]
    base, formats = name, []
    while True:
        m = FORMAT_RX.search(base)
        if not m: break
        formats.append(m.group(1).lower()); base = base[:m.start()]
    size = None
    for a, num, unit in SIZE_RX.findall(base):
        v = float(num) / (1000 if unit.lower() == "m" else 1)
        size = {"billions": v, "active_only": a == "A", "from": "name"}
    version, family = None, None
    for m in VER_RX.finditer(base):
        before = base[:m.start()]
        if re.search(r"[A-Za-z]$", before) or before.endswith(("-", "_", " ")):
            # the number right after the family word is the version (Wan2.2, LTX-2.5, LFM2.5); skip T2V-like tokens
            if re.search(r"\d[A-Za-z]$", before): continue
            version = tuple(int(x) for x in m.group(1).split("."))
            family = re.sub(r"[-_ ]+$", "", before).lower()
            break
    return {"name": name, "base": base, "formats": formats, "family": family, "version": version, "size": size,
            "adapter": bool(ADAPTER_RX.search(name))}

def resolve_org(word, fetch=get, limit=200):
    """Family word -> Hugging Face account. Score = repos named <word>… by that account that do not name another account's
    model as base_model (repackagers and fine-tuners do). Checked 2026-11-16: Wan->Wan-AI, LTX->Lightricks, LFM->LiquidAI,
    Qwen->Qwen right; HunyuanVideo->hunyuanvideo-community (tencent 2nd) wrong, so callers should show the candidates."""
    q = urllib.parse.urlencode([("search", word), ("sort", "downloads"), ("direction", "-1"), ("limit", str(limit)), ("expand[]", "tags"), ("expand[]", "createdAt")])
    score, first = {}, {}
    for m in fetch(f"{HF}/api/models?{q}"):
        a, name = m["id"].split("/", 1)
        if not name.lower().startswith(word.lower()): continue
        bases = [t.split(":", 2)[-1] for t in m.get("tags") or [] if t.startswith("base_model:")]
        if any("/" in b and b.split("/")[0] != a for b in bases): continue
        score[a] = score.get(a, 0) + 1
        d = (m.get("createdAt") or "")[:10]
        if d and (a not in first or d < first[a]): first[a] = d
    ranked = sorted(score, key=lambda a: (-score[a], first.get(a, "9999")))
    return [{"org": a, "original_repos": score[a], "first": first.get(a)} for a in ranked[:3]]

def list_models(org, fetch=get):
    q = urllib.parse.urlencode([("author", org), ("sort", "createdAt"), ("direction", "-1"), ("limit", "1000"),
                                ("expand[]", "createdAt"), ("expand[]", "safetensors"), ("expand[]", "tags"), ("expand[]", "pipeline_tag")])
    return fetch(f"{HF}/api/models?{q}")

def choose(models, family=None):
    rows = []
    for m in models:
        p = parse_name(m["id"])
        if "lora" in [t.lower() for t in m.get("tags") or []]: p["adapter"] = True
        total = (m.get("safetensors") or {}).get("total")
        if not p["size"] and total: p["size"] = {"billions": round(total / 1e9, 2), "active_only": False, "from": "safetensors"}
        p.update({"id": m["id"], "created": (m.get("createdAt") or "")[:10], "pipeline": m.get("pipeline_tag")})
        rows.append(p)
    fam_counts = {}
    for r in rows:
        if r["family"] and not r["adapter"]: fam_counts[r["family"]] = fam_counts.get(r["family"], 0) + 1
    fam = (family or "").lower() or (max(fam_counts, key=fam_counts.get) if fam_counts else None)
    base = {}
    for r in rows:  # fold format copies into one entry per base name; the earliest date is the release date
        if r["adapter"] or r["family"] != fam or r["version"] is None: continue
        b = base.setdefault(r["base"], {**r, "repos": [], "formats": set()})
        b["repos"].append(r["id"]); b["formats"].update(r["formats"] or ["original"])
        if r["created"] and (not b["created"] or r["created"] < b["created"]): b["created"] = r["created"]
        if not r["formats"]: b["id"] = r["id"]  # prefer the original repo as the representative
        if not b["size"] and r["size"]: b["size"] = r["size"]
    models_ = sorted(base.values(), key=lambda b: (b["version"], b["created"]))
    for b in models_: b["formats"] = sorted(b["formats"])
    if not models_: return {"family": fam, "families": fam_counts, "models": [], "newest_generation": None, "pick": None}
    newest = max(b["version"] for b in models_)
    gen = [b for b in models_ if b["version"] == newest]
    sized = [b for b in gen if b["size"]]
    pick = min(sized, key=lambda b: (b["size"]["billions"], b["created"])) if sized else None
    allsized = [b for b in models_ if b["size"]]
    smallest_any = min(allsized, key=lambda b: (b["size"]["billions"], -int(b["created"].replace("-", "") or 0))) if allsized else None
    squash = lambda t: re.sub(r"[-_ .]", "", t.lower())
    # only derivatives named after the family (Wan-Dancer for wan), not other product lines of a multi-family account (tencent)
    others = sorted({r["id"] for r in rows if not r["adapter"] and r["version"] is None and r["created"] > (gen[0]["created"] or "")
                     and squash(r["name"]).startswith(squash(fam or ""))})
    return {"family": fam, "families": fam_counts, "models": models_, "newest_generation": ".".join(map(str, newest)),
            "generation_models": [b["id"] for b in gen], "pick": pick, "smallest_any": smallest_any,
            "unversioned_newer": others, "no_size": [b["id"] for b in gen if not b["size"]]}

# ---------- step 3: size and this Mac ----------
def repo_size(repo_id, fetch=get):
    d = fetch(f"{HF}/api/models/{repo_id}?blobs=true")
    files = [(s["rfilename"], s.get("size") or 0) for s in d.get("siblings", [])]
    return {"total_bytes": sum(sz for _, sz in files), "largest": sorted(files, key=lambda x: -x[1])[:5], "license": (d.get("cardData") or {}).get("license")}

def this_mac():
    mem = int(subprocess.run(["sysctl", "-n", "hw.memsize"], capture_output=True, text=True).stdout.strip() or 0)
    chip = subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True, text=True).stdout.strip()
    return {"chip": chip, "memory_bytes": mem, "free_disk_bytes": shutil.disk_usage(os.path.expanduser("~")).free}

def gb(n): return round(n / 1e9, 1)
def gib(n): return round(n / 2**30, 1)  # what macOS "About this Mac" calls 24 GB

# ---------- LFM3 helpers ----------
def lfm(messages, schema=None, max_tokens=3000, call=None, think=False):
    # Thinking is off by default: these are copy/arrange tasks, and with thinking on the 3000-token budget was spent before
    # any answer (2026-11-16). chat_template_kwargs.enable_thinking=false is honoured by the llama-server on 8082.
    body = {"messages": messages, "max_tokens": max_tokens, "temperature": 0.2, "chat_template_kwargs": {"enable_thinking": think}}
    if schema: body["response_format"] = {"type": "json_schema", "json_schema": {"name": "out", "schema": schema}}
    d = (call or (lambda b: post(LFM_URL, b, timeout=300)))(body)
    text = d["choices"][0]["message"].get("content") or ""
    if not text.strip(): raise RuntimeError("LFM3 returned no content (thinking may have used all tokens)")
    return json.loads(text) if schema else text

QUOTES = {"type": "object", "properties": {"items": {"type": "array", "maxItems": 8, "items": {"type": "object",
          "properties": {"quote": {"type": "string"}, "about": {"type": "string"}}, "required": ["quote", "about"]}}}, "required": ["items"]}

def _ws(s): return re.sub(r"\s+", " ", s).strip()

def extract_quotes(text, task, call=None, keep_rx=None):
    """LFM3 picks sentences; code keeps only those that occur word for word (whitespace-normalised) in text."""
    lines = [l.strip() for l in text.splitlines() if l.strip() and (keep_rx is None or keep_rx.search(l))]
    material = "\n".join(lines)[:6000]
    if not material: return {"kept": [], "dropped": []}
    out = lfm([{"role": "system", "content": "You copy sentences exactly. Never rewrite, translate or invent text."},
               {"role": "user", "content": f"{task}\nCopy each sentence exactly as written in the text below (quote), and say in 2-5 English words what it is about (about).\n\nTEXT:\n{material}"}],
              schema=QUOTES, call=call)
    hay = _ws(text); kept, dropped = [], []
    for it in out.get("items", []):
        q = _ws(it.get("quote", ""))
        (kept if q and len(q) >= 8 and q in hay else dropped).append({"quote": q, "about": it.get("about", "")})
    return {"kept": kept, "dropped": dropped}

REQ_RX = re.compile(r"VRAM|GB|GPU|memory|RAM|offload|Apple|Mac|MPS|\bM[1-5]\b|require|license|consumer", re.I)
MAC_RX = re.compile(r"Mac|Apple Silicon|MPS|Metal|MLX|ComfyUI|\bM[1-5]\b|unified memory|ユニファイド|メモリ", re.I)

def mac_pages(model_name, n_fetch=3, search=None, fetch=None):
    s = (search or (lambda q: post(f"{GW}/search", {"query": q, "n": 6, "backend": "searxng"})))(f"{model_name} Mac Apple Silicon")
    if s.get("outcome") != "ok": return {"query_outcome": s.get("outcome"), "pages": []}
    pages = []
    for r in s.get("results", [])[:n_fetch]:
        d = (fetch or (lambda u: post(f"{GW}/fetch", {"url": u, "backend": "searxng", "max_chars": 12000})))(r["url"])
        if d.get("outcome") == "ok" and d.get("markdown"): pages.append({"url": r["url"], "title": r.get("title"), "text": d["markdown"]})
    return {"query_outcome": "ok", "pages": pages}

def _b(v, labels):
    return f"パラメータ数 {v}B（{v * 10:g}億個。GB ではない）" if labels else f"{v}B"

def conclusion_ja(f, labels=False):
    """The decisions are code's, so code writes them (2026-11-16: LFM3 mixed up the pick and the smallest-overall model)."""
    p, m, fl = f["pick"], f["this_mac"], f["files"]
    sz = "パラメータ数は名前にも safetensors にも無いので、ファイル合計で比べた" if p["size_billions"] is None else _b(p['size_billions'], labels) + ("、MoE の1エキスパート分の値" if p["size_is_active_only"] else "")
    L = [f"- 重みが公開されている最新の世代は **{f['family']} {f['newest_generation']}**、その中で最小は **{p['id']}**（{sz}、公開 {p['released']}）。出典: {f['source_list']}"]
    if f.get("smallest_of_all_generations"):
        s = f["smallest_of_all_generations"]
        L.append(f"- 古い世代も含めた最小は {s['id']}（{_b(s['size_billions'], labels)}、公開 {s['released']}）。「最小」を優先するならこちら。")
    if f.get("newer_without_version"):
        L.append(f"- 版番号のない、より新しい公開（派生モデル）: {', '.join(f['newer_without_version'])}")
    fit = "入る" if m["files_fit_free_disk"] else "入らない"
    if labels:
        short = "" if m["files_fit_free_disk"] else f"（ディスクが {abs(m['free_disk_after_download_gb'])} GB 足りない）"
        L.append(f"- ダウンロードするファイルの合計は {fl['total_gb']} GB（{fl['total_gib']} GiB。ディスクに必要な量）、ライセンス {fl['license']}。この Mac（{m['chip']}、メモリ（RAM）{m['memory_gib']} GiB、ディスクの空き {m['free_disk_gib']} GiB。メモリの空きではない）のディスクには、そのままでは**{fit}**{short}。出典: {p['url']}")
    else:
        L.append(f"- リポジトリのファイル合計は {fl['total_gb']} GB（{fl['total_gib']} GiB）、ライセンス {fl['license']}。この Mac（{m['chip']}、メモリ {m['memory_gib']} GiB、空き {m['free_disk_gib']} GiB）には、そのままでは**{fit}**。出典: {p['url']}")
    return "\n".join(L)

NOTES_PROMPT = """下の「原文の抜き出し」だけを材料に、{model} をこの Mac（{mac}）で動かすときの注意点を、日本語の箇条書き 3〜6 行でまとめてください。
- 各行の最後に、その行の根拠の URL を（ ）で書く。URL は下にあるものだけ。
- 原文に無いことは書かない。他人の機械（チップ名・メモリ量が違う）の話は、その機械の話だと分かるように書く。
- 数字は原文にある数字だけ。単位も原文どおり。

原文の抜き出し(JSON):
{quotes}"""

def write_summary(question, facts, call=None, feedback=None):
    quotes = {"model_card": facts.get("card_requirements", {}).get("kept", []), "card_url": facts.get("card_requirements", {}).get("from"),
              "web": facts.get("mac_web", [])}
    mac = f"{facts['this_mac']['chip']}, {facts['this_mac']['memory_gib']} GiB"
    msg = NOTES_PROMPT.format(model=facts["pick"]["id"], mac=mac, quotes=json.dumps(quotes, ensure_ascii=False, indent=1))
    if feedback: msg += "\n\n前回の下書きの問題（直してください）:\n" + feedback
    return lfm([{"role": "user", "content": msg}], call=call, max_tokens=4000)

def check_summary(summary, question, sources):
    # a source that could not be read (empty text, e.g. a gated model card) counts as a failed fetch, not as read (2026-11-16, LTX)
    results = [{"name": "web_fetch", "ref": u, "text": t if t else "/fetch empty: could not be read"} for u, t in sources.items()]
    urls = ac.check_urls(summary, results); nums = ac.check_numbers(summary, question, results)
    bad_urls = [u["url"] for u in urls if u["status"] in ("unseen", "fetch_failed")]
    bad_nums = [n["number"] for n in nums if n["found"] == "nowhere"]
    return {"urls": urls, "numbers": nums, "bad_urls": bad_urls, "bad_numbers": bad_nums}

# ---------- whole run ----------
def scout(org, family=None, use_llm=True, question=None, fetch=get, lfm_call=None, search=None, page_fetch=None, d1_post=None):
    question = question or f"{org} の系列で、重みが公開されている最新の世代の最小モデルを、この Mac でローカルで動かせるか"
    listing = list_models(org, fetch)
    sel = choose(listing, family)
    facts = {"asked": question, "date": datetime.date.today().isoformat(),
             "source_list": f"{HF}/api/models?author={org}", "family": sel["family"], "newest_generation": sel["newest_generation"],
             "generation_models": sel.get("generation_models"), "newer_without_version": sel.get("unversioned_newer"),
             "models_without_size": sel.get("no_size")}
    sources = {facts["source_list"]: json.dumps([{"id": m["id"], "created": m["created"], "size_b": (m["size"] or {}).get("billions")} for m in sel["models"]], ensure_ascii=False)}
    pick = sel.get("pick")
    if not pick and sel.get("generation_models"):
        # no parameter count anywhere (name or safetensors): compare the newest generation by total file size instead
        # (2026-11-16, tencent/HunyuanVideo-1.5). The result says so; files include every format in the repo.
        by_id = {b["id"]: b for b in sel["models"]}
        sized = []
        for mid in sel["generation_models"][:8]:
            try: sized.append((repo_size(mid, fetch)["total_bytes"], mid))
            except Exception: pass
        if sized:
            b = by_id[min(sized)[1]]
            pick = {**b, "size": {"billions": None, "active_only": False, "from": "files"}}
    if not pick:
        facts["result"] = "no model with a version found"; return {"facts": facts, "selection": sel}
    facts["pick"] = {"id": pick["id"], "url": f"{HF}/{pick['id']}", "released": pick["created"], "size_billions": pick["size"]["billions"],
                     "size_from": pick["size"]["from"], "size_is_active_only": pick["size"]["active_only"], "other_formats": pick["repos"]}
    if sel.get("smallest_any") and sel["smallest_any"]["id"] != pick["id"]:
        s = sel["smallest_any"]; facts["smallest_of_all_generations"] = {"id": s["id"], "released": s["created"], "size_billions": s["size"]["billions"]}
    size = repo_size(pick["id"], fetch); mac = this_mac()
    facts["files"] = {"total_gb": gb(size["total_bytes"]), "largest": [[f, gb(b)] for f, b in size["largest"]], "license": size["license"]}
    facts["files"]["total_gib"] = gib(size["total_bytes"])
    facts["this_mac"] = {"chip": mac["chip"], "memory_gib": gib(mac["memory_bytes"]), "free_disk_gb": gb(mac["free_disk_bytes"]), "free_disk_gib": gib(mac["free_disk_bytes"]),
                         "files_fit_free_disk": size["total_bytes"] < mac["free_disk_bytes"],
                         "free_disk_after_download_gb": gb(mac["free_disk_bytes"] - size["total_bytes"])}
    sources[facts["pick"]["url"]] = json.dumps({"files": facts["files"], "this_mac": facts["this_mac"]}, ensure_ascii=False)
    card_url = f"{HF}/{pick['id']}/raw/main/README.md"
    try:
        card = fetch(card_url, raw=True) if fetch is get else fetch(card_url)
    except urllib.error.HTTPError as e:
        # gated repos (sign-in and accepting terms) answer 401/403; continue without the card instead of failing (2026-11-16, LTX-2.5)
        card = ""; facts["card_note"] = f"モデルカードを取得できなかった（HTTP {e.code}。ゲート付きで、ログインと利用条件への同意が必要な可能性）: {card_url}"
    sources[card_url] = card
    if use_llm:
        facts["card_requirements"] = {"kept": [], "dropped": []} if not card else extract_quotes(re.sub(r"<[^>]+>", " ", card), "Pick the sentences that state hardware, memory, GPU/VRAM, disk, Mac/Apple, or license requirements.", lfm_call, REQ_RX)
        facts["card_requirements"]["from"] = card_url
        web = mac_pages(pick["id"].split("/")[-1], search=search, fetch=page_fetch)
        facts["mac_web"] = []
        for p in web["pages"]:
            sources[p["url"]] = p["text"]
            q = extract_quotes(p["text"], f"Pick the sentences that say how to run {pick['id'].split('/')[-1]} (or this model family) on a Mac / Apple Silicon, or how much memory it needed there.", lfm_call, MAC_RX)
            if q["kept"]: facts["mac_web"].append({"url": p["url"], "title": p["title"], "quotes": q["kept"]})
        facts["mac_web_search"] = web["query_outcome"]
        tries = []
        notes = write_summary(question, facts, lfm_call)
        chk = check_summary(notes, question, sources); tries.append(chk)
        if chk["bad_urls"] or chk["bad_numbers"]:
            fb = "".join([f"- 原文に無い URL: {u}\n" for u in chk["bad_urls"]] + [f"- 原文に無い数字: {n}\n" for n in chk["bad_numbers"]])
            notes = write_summary(question, facts, lfm_call, feedback=fb)
            chk = check_summary(notes, question, sources); tries.append(chk)
        # per-line support check with d1 (stage AH), against the quotes only; skipped when d1 is not running
        quote_src = [{"name": "web_fetch", "ref": w["url"], "text": "\n".join(q["quote"] for q in w["quotes"])} for w in facts.get("mac_web", [])]
        if facts.get("card_requirements", {}).get("kept"):
            quote_src.append({"name": "web_fetch", "ref": facts["card_requirements"]["from"], "text": "\n".join(q["quote"] for q in facts["card_requirements"]["kept"])})
        try: chk["claims"] = ac.check_claims(notes, quote_src, use_d1=True, post=d1_post)
        except Exception as e: chk["claims_error"] = f"{type(e).__name__}: {e}"[:200]
        return {"facts": facts, "selection": sel, "conclusion": conclusion_ja(facts), "summary": notes, "summary_checks": tries}
    return {"facts": facts, "selection": sel, "conclusion": conclusion_ja(facts)}

def to_markdown(r, labels=False):
    # labels=True (PLAN.md stage AJ3): every number says what it is, so a reader model cannot take free disk for free memory.
    f = r["facts"]; L = [f"# モデル選び: {f.get('family')}（{f['date']}）", "", f"質問: {f['asked']}", ""]
    if r.get("org_candidates"):
        c = r["org_candidates"]
        L += [f"公式アカウントの推定: **{c[0]['org']}**（元モデルを名乗らないリポジトリ {c[0]['original_repos']} 件）" + ("。ほかの候補: " + "、".join(f"{x['org']}（{x['original_repos']} 件）" for x in c[1:]) if len(c) > 1 else ""), ""]
    if f.get("result"):
        L += [f"結果: {f['result']}（家族語 {f.get('family')}、最新の世代 {f.get('newest_generation')}）", ""]
    if "pick" in f:
        p = f["pick"]; m = f["this_mac"]
        L += ["## コードが決めたこと", "",
              f"- 最新の公開世代: **{f['newest_generation']}**（{len(f['generation_models'])} 件: {', '.join(x.split('/')[-1] for x in f['generation_models'])}）",
              f"- その中の最小: **{p['id']}**（" + ("パラメータ数不明・ファイル合計で比較" if p['size_billions'] is None else f"{_b(p['size_billions'], labels)}、{'名前から' if p['size_from']=='name' else 'safetensors から'}{'・MoE の1エキスパート分' if p['size_is_active_only'] else ''}") + f"、公開 {p['released']}）",
              *( [f"- 全世代での最小: {f['smallest_of_all_generations']['id']}（{_b(f['smallest_of_all_generations']['size_billions'], labels)}、公開 {f['smallest_of_all_generations']['released']}）"] if f.get("smallest_of_all_generations") else []),
              *( [f"- 版番号のない新しい公開（派生）: {', '.join(f['newer_without_version'])}"] if f.get("newer_without_version") else []),
              *( [f"- {f['card_note']}"] if f.get("card_note") else []),
              (f"- ダウンロードするファイルの合計 {f['files']['total_gb']} GB = {f['files']['total_gib']} GiB（ディスクに必要な量。ライセンス {f['files']['license']}）／この Mac: {m['chip']}・メモリ（RAM）{m['memory_gib']} GiB・ディスクの空き {m['free_disk_gib']} GiB（メモリの空きではない）→ ディスクに{'入る' if m['files_fit_free_disk'] else '入らない'}（" + (f"ダウンロード後のディスクの空き {m['free_disk_after_download_gb']} GB" if m['files_fit_free_disk'] else f"ディスクが {abs(m['free_disk_after_download_gb'])} GB 足りない") + "）"
               if labels else
               f"- ファイル合計 {f['files']['total_gb']} GB = {f['files']['total_gib']} GiB（ライセンス {f['files']['license']}）／この Mac: {m['chip']}・メモリ {m['memory_gib']} GiB・空き {m['free_disk_gib']} GiB → {'入る' if m['files_fit_free_disk'] else '入らない'}（ダウンロード後の空き {m['free_disk_after_download_gb']} GB）"), ""]
    if r.get("conclusion"):
        L += ["## 結論（コードが書いた文）", "", conclusion_ja(f, labels) if "pick" in f else r["conclusion"], ""]
    if r.get("summary"):
        last = r["summary_checks"][-1]
        cl = last.get("claims") or []
        flagged = [c for c in cl if c["status"] not in ("supported",)]
        L += ["## Mac で動かすときの注意（LFM3 が原文から要約）", "", r["summary"], "",
              f"検査: どこにも無い URL {len(last['bad_urls'])}・どこにも無い数字 {len(last['bad_numbers'])}（下書き {len(r['summary_checks'])} 回）"
              + (f"・原文で裏付けられない行 {len(flagged)}/{len(cl)}" if cl else ("・行ごとの裏付けは未検査（" + last.get("claims_error", "d1 なし") + "）")), ""]
        L += [f"  - 裏付けなし: {c['claim']}" for c in flagged]
        cr = f.get("card_requirements", {})
        L += [f"抜き出した必要条件: 原文にあった {len(cr.get('kept', []))}・無かったので捨てた {len(cr.get('dropped', []))}"]
    return "\n".join(L) + "\n"

if __name__ == "__main__":
    a = sys.argv[1:]
    if not a: print("Use: model_scout.py ORG [--family NAME] [--no-llm] [--out PREFIX]   or   model_scout.py --search WORD [...]"); sys.exit(2)
    fam = a[a.index("--family") + 1] if "--family" in a else None
    out = a[a.index("--out") + 1] if "--out" in a else None
    cands = None
    if a[0] == "--search":
        word = a[1]; cands = resolve_org(word)
        if not cands: print(f"no Hugging Face account found for {word!r}"); sys.exit(3)
        org = cands[0]["org"]; fam = fam or word
    else:
        org = a[0]
    res = scout(org, fam, use_llm="--no-llm" not in a)
    if cands: res["org_candidates"] = cands
    md = to_markdown(res)
    if out:
        os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
        json.dump(res, open(out + ".json", "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=list)
        open(out + ".md", "w", encoding="utf-8").write(md)
    print(md)
