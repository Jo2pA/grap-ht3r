#!/usr/bin/env python3
# Stage BC (PLAN.md): the term list = LLM Wiki tag names (2022, read only). (B) does a character-bigram filter keep the right
# tag in the top 40? (C) does d1 (8084) rank the right tag in the top 3 when it judges all 2022? Load is sampled every second
# and the run stops itself on the "danger" line. Right tags were fixed in PLAN.md before d1 ran.
#   python3 -I stage_bc.py    -> results/stage_bc/bc.json, d1_calls.jsonl, load.jsonl
import json, os, re, subprocess, sys, threading, time
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import stage_at as at, stage_bb as bb
OUT = os.path.join(H, "results", "stage_bc")
TAGS = [l.strip() for l in open(os.path.join(OUT, "tags_all.txt"), encoding="utf-8") if l.strip()]
STRICT = {"M": [], "I": ["ImageTo3D", "2Dto3D", "3DReconstruction"], "V": ["StemSeparation", "VocalSeparation", "音源分離"], "F": [],
          "C": ["ボイスチェンジ"], "P": ["3Dポーズ推定", "VideoPose3D", "骨格推定", "モーションキャプチャ"]}
BROAD = {"I": ["3D生成", "AI3D生成", "AI3D", "AIGenerated3D", "3Dアセット生成"], "C": ["VoiceCloning", "VoiceAI"], "M": ["アニメーション"]}
TOPN = 40

def grams(s):
    s = re.sub(r"[^0-9a-z぀-ヿ一-鿿]", "", s.lower()); return {s[i:i + 2] for i in range(len(s) - 1)}

def narrow(request):
    rq = grams(request)
    return sorted(TAGS, key=lambda t: -len(grams(t) & rq))[:TOPN]  # stable sort: ties keep the file order

def now_load():
    free = re.search(r"free percentage: (\d+)%", bb.sh("memory_pressure")); swap = re.search(r"used = ([\d.]+)M", bb.sh("sysctl vm.swapusage"))
    return {"free_pct": int(free.group(1)), "swap_mb": float(swap.group(1))}

def main():
    os.makedirs(OUT, exist_ok=True); before = now_load(); print("before", before, flush=True)
    pid = bb.d1_pid(); stop = threading.Event(); lf = open(os.path.join(OUT, "load.jsonl"), "a")
    th = threading.Thread(target=bb.sampler, args=(stop, pid, lf)); th.start(); t_start = bb.now()
    log = open(os.path.join(OUT, "d1_calls.jsonl"), "a", encoding="utf-8"); res, ms_all, errors, halted = {}, [], 0, None
    def danger_now():
        try: s = json.loads(open(os.path.join(OUT, "load.jsonl")).read().splitlines()[-1])
        except Exception: return None
        if s["free_pct"] is not None and s["free_pct"] < 20: return f"free {s['free_pct']}%"
        if s["swap_mb"] is not None and s["swap_mb"] - before["swap_mb"] > 512: return f"swap +{s['swap_mb'] - before['swap_mb']:.0f} MB"
        if s["therm_warn"]: return f"warn {s['therm_warn']}"
        return None
    try:
        for k in at.Q:
            nar = narrow(at.Q[k]); ps = []
            for s in range(0, len(TAGS), bb.CHUNK):
                p, ms, err = bb.ask(at.Q[k], TAGS[s:s + bb.CHUNK], log); ps += p; ms_all.append(ms); errors += err
                halted = danger_now() or ("call error" if err else None) or ("call > 60 s" if ms > 60000 else None)
                if halted: break
            if halted: print("HALT", k, halted, flush=True); break
            ranked = sorted(zip(TAGS, ps), key=lambda x: -(x[1] if x[1] is not None else -1)); pos = {t: i + 1 for i, (t, _) in enumerate(ranked)}
            r = {"narrow_top40_strict": [t for t in STRICT[k] if t in nar], "narrow_top10": nar[:10],
                 "top10": [(t, round(p, 3)) for t, p in ranked[:10]], "rank_strict": {t: pos[t] for t in STRICT[k]},
                 "rank_broad": {t: pos[t] for t in BROAD.get(k, [])}, "ge_0_9": sum(1 for _, p in ranked if p is not None and p >= 0.9),
                 "top3_strict": any(pos[t] <= 3 for t in STRICT[k]), "top1_strict": any(pos[t] == 1 for t in STRICT[k])}
            res[k] = r
            print(f"== {k}: narrow40 keeps {r['narrow_top40_strict']} | d1 top10 {r['top10']}", flush=True)
            print(f"   strict ranks {r['rank_strict']} broad {r['rank_broad']} | >=0.9: {r['ge_0_9']}", flush=True)
    finally:
        stop.set(); th.join(); lf.close()
    has = [k for k in STRICT if STRICT[k] and k in res]
    keep = sum(1 for k in has if res[k]["narrow_top40_strict"]); top3 = sum(1 for k in has if res[k]["top3_strict"])
    read_b = "機械的な絞り込みで残る" if keep >= 3 else "残らない"
    read_c = None if halted else ("Wiki のタグから d1 で選べる" if top3 >= 3 else "選べない" if top3 <= 1 else "保留")
    samples = [json.loads(l) for l in open(os.path.join(OUT, "load.jsonl")) if json.loads(l)["time"] >= t_start]
    fr = [s["free_pct"] for s in samples if s["free_pct"] is not None]; sw = [s["swap_mb"] for s in samples if s["swap_mb"] is not None]
    cpu = [s["d1_cpu"] for s in samples if s["d1_cpu"] is not None]; warns = [w for s in samples for w in s["therm_warn"]]
    ms = sorted(ms_all); p95 = ms[int(0.95 * (len(ms) - 1))] if ms else None; up = max(sw) - before["swap_mb"] if sw else None
    danger = bool(halted) or (fr and min(fr) < 20) or (up is not None and up > 512) or bool(warns) or errors > 0 or (ms and ms[-1] > 60000)
    caution = (fr and min(fr) <= 35) or (up is not None and up >= 128) or (p95 is not None and p95 > 10000)
    load = {"before": before, "samples": len(samples), "free_min": min(fr) if fr else None, "swap_up_mb": up, "d1_cpu_mean": round(sum(cpu) / len(cpu), 1) if cpu else None,
            "d1_cpu_max": max(cpu) if cpu else None, "therm_warn": warns, "calls": len(ms), "errors": errors, "ms_median": ms[len(ms) // 2] if ms else None,
            "ms_p95": p95, "ms_max": ms[-1] if ms else None, "total_s": round(sum(ms) / 1000, 1), "halted": halted,
            "reading": "危ない" if danger else "注意" if caution else "問題なし"}
    out = {"time": bb.now(), "runs": res, "with_tag": has, "narrow_keep": keep, "top3_strict": top3, "reading_B": read_b, "reading_C": read_c, "load": load}
    json.dump(out, open(os.path.join(OUT, "bc.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps({x: out[x] for x in ("narrow_keep", "top3_strict", "reading_B", "reading_C")}, ensure_ascii=False)); print(json.dumps(load, ensure_ascii=False))

if __name__ == "__main__": main()
