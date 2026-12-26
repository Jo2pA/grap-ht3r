#!/usr/bin/env python3
# Stage BB (PLAN.md): can d1 (8084) pick the right field term from a fixed list of 28, and is the load safe?
# No LFM3, no web. Every d1 call -> results/stage_bb/d1_calls.jsonl; a load sample every second -> load.jsonl.
#   python3 -I stage_bb.py    -> results/stage_bb/bb.json and a table
import datetime, json, os, re, subprocess, sys, threading, time, urllib.request
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import stage_at as at
OUT = os.path.join(H, "results", "stage_bb"); D1 = "http://127.0.0.1:8084/v1/systemone"
RIGHT = {"M": ["text-to-motion generation", "motion synthesis"], "I": ["image-to-3D generation", "single-image 3D reconstruction"],
         "V": ["music source separation", "vocal separation"], "F": ["handwritten mathematical expression recognition", "image-to-LaTeX"],
         "C": ["voice conversion", "singing voice conversion"], "P": ["video motion capture", "3D human pose estimation", "human mesh recovery"]}
CONFUSE = ["text-to-speech", "image classification", "text-to-3D generation", "video generation", "image-to-video", "speech recognition",
           "speech enhancement", "optical character recognition", "keypoint detection", "depth estimation", "audio classification",
           "music generation", "image segmentation", "speaker diarization", "machine translation"]
TERMS = [t for v in RIGHT.values() for t in v] + CONFUSE
RUNS, CHUNK = 3, 8
BEFORE = {"free_pct": 67, "swap_mb": 4821.25}

def now(): return datetime.datetime.now().astimezone().isoformat(timespec="seconds")
def sh(c): return subprocess.run(c, shell=True, capture_output=True, text=True, timeout=20).stdout

def d1_pid(): return (sh("lsof -tiTCP:8084 -sTCP:LISTEN").split() or [""])[0]

def sampler(stop, pid, f):
    while not stop.is_set():
        t = time.monotonic()
        free = re.search(r"free percentage: (\d+)%", sh("memory_pressure"))
        swap = re.search(r"used = ([\d.]+)M", sh("sysctl vm.swapusage"))
        cpu = sh(f"ps -o %cpu= -p {pid}").strip()
        therm = sh("pmset -g therm")
        warn = [l.strip() for l in therm.splitlines() if "level" in l.lower() and "No " not in l]
        f.write(json.dumps({"time": now(), "free_pct": int(free.group(1)) if free else None, "swap_mb": float(swap.group(1)) if swap else None,
                            "d1_cpu": float(cpu) if cpu else None, "therm_warn": warn}) + "\n"); f.flush()
        stop.wait(max(0, 1.0 - (time.monotonic() - t)))

def ask(request, terms, log):
    qs = {f"t{i}": {"type": "noul", "instructions": f'Is "{t}" the name of the field or kind of tool that does what `request` asks for?',
                    "criteria": {"true": "Tools in this field take what the request gives and produce what the request wants.",
                                 "false": "Tools in this field take or produce something different from what the request asks for."}}
          for i, t in enumerate(terms)}
    body = {"state": {"request": request}, "questions": qs}
    t0 = time.monotonic(); rec = {"time": now(), "body": body}
    try:
        req = urllib.request.Request(D1, json.dumps(body).encode(), {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=60) as r: d = json.load(r)
        rec["answers"] = d.get("answers")
    except Exception as e: rec["error"] = str(e)[:200]; d = {}
    rec["ms"] = int((time.monotonic() - t0) * 1000); log.write(json.dumps(rec, ensure_ascii=False) + "\n"); log.flush()
    a = d.get("answers") or {}
    return [a.get(f"t{i}", {}).get("noul") for i in range(len(terms))], rec["ms"], "error" in rec

def main():
    os.makedirs(OUT, exist_ok=True); pid = d1_pid()
    stop = threading.Event(); lf = open(os.path.join(OUT, "load.jsonl"), "a"); th = threading.Thread(target=sampler, args=(stop, pid, lf)); th.start()
    log = open(os.path.join(OUT, "d1_calls.jsonl"), "a", encoding="utf-8"); res, ms_all, errors = {}, [], 0
    t_start = now()
    try:
        for k in at.Q:
            res[k] = []
            for rep in range(RUNS):
                ps = []
                for s in range(0, len(TERMS), CHUNK):
                    p, ms, err = ask(at.Q[k], TERMS[s:s + CHUNK], log); ps += p; ms_all.append(ms); errors += err
                ranked = sorted(zip(TERMS, ps), key=lambda x: -(x[1] if x[1] is not None else -1))
                top1 = ranked[0][0] in RIGHT[k]; top3 = any(t in RIGHT[k] for t, _ in ranked[:3])
                conf = [t for t, p in ranked if t in CONFUSE and p is not None and p >= 0.5]
                res[k].append({"top5": [(t, round(p, 3) if p is not None else None) for t, p in ranked[:5]], "top1_right": top1, "top3_right": top3,
                               "confusers_ge_0_5": conf, "right_p": {t: round(dict(ranked)[t], 3) for t in RIGHT[k] if dict(ranked)[t] is not None}})
                r = res[k][-1]; print(f"{k} r{rep + 1}: top1 {'OK' if top1 else 'NG'} top3 {'OK' if top3 else 'NG'} | {r['top5']} | confusers>=0.5 {conf}", flush=True)
    finally:
        stop.set(); th.join(); lf.close()
    same = {k: len({json.dumps(r["top5"]) for r in v}) == 1 for k, v in res.items()}
    top1 = sum(1 for v in res.values() if sum(r["top1_right"] for r in v) >= 2)  # majority of 3 runs; equal to "1 run" when all 3 agree
    top3 = sum(1 for v in res.values() if sum(r["top3_right"] for r in v) >= 2)
    read = "d1 で選べる" if top1 >= 5 else "選べない" if top1 <= 3 else "保留"
    samples = [json.loads(l) for l in open(os.path.join(OUT, "load.jsonl")) if json.loads(l)["time"] >= t_start]
    fr = [s["free_pct"] for s in samples if s["free_pct"] is not None]; sw = [s["swap_mb"] for s in samples if s["swap_mb"] is not None]
    cpu = [s["d1_cpu"] for s in samples if s["d1_cpu"] is not None]; warns = [w for s in samples for w in s["therm_warn"]]
    ms_sorted = sorted(ms_all); p95 = ms_sorted[int(0.95 * (len(ms_sorted) - 1))] if ms_sorted else None
    swap_up = (max(sw) - BEFORE["swap_mb"]) if sw else None
    danger = (fr and min(fr) < 20) or (swap_up is not None and swap_up > 512) or warns or errors or (ms_sorted and ms_sorted[-1] > 60000)
    caution = (fr and min(fr) <= 35) or (swap_up is not None and swap_up >= 128) or (p95 is not None and p95 > 10000)
    load = {"samples": len(samples), "free_min": min(fr) if fr else None, "swap_max_mb": max(sw) if sw else None, "swap_up_mb": swap_up,
            "d1_cpu_max": max(cpu) if cpu else None, "d1_cpu_mean": round(sum(cpu) / len(cpu), 1) if cpu else None, "therm_warn": warns,
            "calls": len(ms_all), "errors": errors, "ms_median": ms_sorted[len(ms_sorted) // 2] if ms_sorted else None, "ms_p95": p95,
            "ms_max": ms_sorted[-1] if ms_sorted else None, "reading": "危ない" if danger else "注意" if caution else "問題なし"}
    out = {"time": now(), "runs": res, "same_over_runs": same, "top1_right_questions": top1, "top3_right_questions": top3, "reading": read, "load": load}
    json.dump(out, open(os.path.join(OUT, "bb.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps({x: out[x] for x in ("same_over_runs", "top1_right_questions", "top3_right_questions", "reading")}, ensure_ascii=False))
    print(json.dumps(load, ensure_ascii=False))

if __name__ == "__main__": main()
