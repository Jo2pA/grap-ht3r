# python3 -I test_answer_writer.py   (2026-11-16, PLAN.md stage AN) — LFM3 is a stub; no network.
import json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import answer_writer as aw

def test_materials_skip_bad_and_size_by_key():
    rs = [{"name": "web_search", "ref": "q", "text": "[guard] blocked: x"}, {"name": "web_fetch", "ref": "u1", "text": "/fetch http_error: 404"},
          {"name": "web_fetch", "ref": "u2", "text": "K" * 9000}, {"name": "web_fetch", "ref": "u3", "text": "O" * 9000}]
    m = aw.materials(rs, {"K" * 120})
    assert [x["ref"] for x in m] == ["u2", "u3"] and m[0]["key"] and len(m[0]["text"]) == 6000 and len(m[1]["text"]) == 1500

def test_total_cap():
    rs = [{"name": "f", "ref": str(i), "text": "x" * 1500} for i in range(20)]
    m = aw.materials(rs, set()); assert sum(len(x["text"]) for x in m) == 16000

def test_key_heads_and_write_with_stub():
    d = tempfile.mkdtemp()
    with open(os.path.join(d, "d1stop.jsonl"), "w") as f:
        f.write(json.dumps({"ev": "judge", "head": "AAA", "p": {"0": 0.9}}) + "\n" + json.dumps({"ev": "judge", "head": "BBB", "p": {"0": 0.2}}) + "\n")
    assert aw.key_heads(d) == {"AAA"}
    seen = {}
    def call(body): seen.update(body); return {"choices": [{"message": {"content": "答え [S1]"}}]}
    out = aw.write(d, request="Q?", call=call)
    assert out["answer"] == "答え [S1]" and "tools" not in seen and seen["chat_template_kwargs"]["enable_thinking"] is False
    assert os.path.exists(os.path.join(d, "writer.json"))

if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("ok", k)
