#!/usr/bin/env python3
"""Bonsai 2.5 27B MLX smoke test (pre-registered in README.md). No server: loads the pack's own loader.
Rerun: cd ~/Desktop/Void/Bonsai25 && .venv/bin/python smoke.py   -> smoke_results.json
Thinking off, temperature 0, one try each."""
import json, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
PACK = HERE / "model"
sys.path.insert(0, str(PACK / "runtime"))

import mlx.core as mx
from mlx_vlm import generate
from mlx_vlm.prompt_utils import apply_chat_template
from vision_artifact import chat_config, load_vl_model

CASES = [
    ("nt_fact", "日本の首都は？一語で答えて。", 32),
    ("nt_math", "17×23 は？数字だけで答えて。", 32),
    ("nt_json", 'キー "name"（文字列）と "age"（整数）を持つ JSON を1つだけ出して。説明やコードブロックは不要。', 64),
    ("nt_speed", "ローカルで言語モデルを動かす利点を、200字程度の日本語で説明して。", 400),
]

def judge(cid, text):
    if cid == "nt_fact": return "東京" in text
    if cid == "nt_math": return "391" in text
    if cid == "nt_json":
        s = text.strip()
        if s.startswith("```"):
            s = s.strip("`").split("\n", 1)[-1]
        try:
            d = json.loads(s[s.index("{"): s.rindex("}") + 1])
        except Exception:
            return False
        return isinstance(d.get("name"), str) and isinstance(d.get("age"), int) and not isinstance(d.get("age"), bool)
    return None

def main():
    t0 = time.time()
    model, processor, config = load_vl_model(PACK)
    load_s = round(time.time() - t0, 1)
    out = {"model": "prism-ml/Ternary-Bonsai-2.5-27B-mlx-2bit", "load_s": load_s, "cases": []}
    print("loaded", load_s, "s", flush=True)
    for cid, q, mt in CASES:
        prompt = apply_chat_template(processor, chat_config(config), q, num_images=0, enable_thinking=False)
        t = time.time()
        r = generate(model, processor, prompt, max_tokens=mt, temperature=0, verbose=False)
        text = r if isinstance(r, str) else r.text
        rec = {"id": cid, "question": q, "answer": text, "pass": judge(cid, text), "sec": round(time.time() - t, 1)}
        for k in ("prompt_tokens", "generation_tokens", "prompt_tps", "generation_tps", "peak_memory"):
            if hasattr(r, k): rec[k] = getattr(r, k)
        out["cases"].append(rec)
        print(cid, rec["pass"], rec.get("generation_tps"), repr(text[:80]), flush=True)
    out["mx_peak_memory_gb"] = round(mx.get_peak_memory() / 1e9, 2)
    (HERE / "smoke_results.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print("peak GB", out["mx_peak_memory_gb"])

if __name__ == "__main__":
    main()
