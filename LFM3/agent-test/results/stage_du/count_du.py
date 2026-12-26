# 段階DU: ask-lfm の呼び出しの内訳と、0/n の 95% 上限。再実行: python3 -I results/stage_du/count_du.py（agent-test で）
import json, collections, os
here = os.path.dirname(os.path.abspath(__file__))
rows = [json.loads(l) for l in open(os.path.join(here, "../ask_lfm/calls.jsonl")) if l.strip()]
def src(r):
    s = r.get("source", "")
    return "test" if ("LFM3/agent-test" in s or "/private/tmp" in s) else "other-project"
c = collections.Counter((src(r), r.get("mode", r.get("kind")), r.get("edit_status", r.get("status")), r.get("gate", "-")) for r in rows)
print("ask-lfm calls", len(rows), rows[0]["time"][:10], rows[-1]["time"][:10])
for k, v in sorted(c.items(), key=lambda x: -x[1]): print(v, k)
for n in (85, 24, 40, 10): print("0/%d -> 95%% upper bound %.1f%%" % (n, (1 - 0.05 ** (1 / n)) * 100))
