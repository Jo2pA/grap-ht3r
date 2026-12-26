#!/usr/bin/env python3
# python3 -I test_answer_check.py   (2026-11-16) — answer_check.py on small fixture runs, no d1 (claims use a stub), no network.
import json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import answer_check as ac

def run_dir(question, calls_results, answer):
    msgs = [{"role": "user", "content": [{"type": "text", "text": question}]}]
    for i, (name, args, text) in enumerate(calls_results):
        msgs.append({"role": "assistant", "content": [{"type": "toolCall", "id": f"c{i}", "name": name, "arguments": args}]})
        msgs.append({"role": "toolResult", "toolCallId": f"c{i}", "toolName": name, "content": [{"type": "text", "text": text}]})
    msgs.append({"role": "assistant", "content": [{"type": "text", "text": answer}]})
    d = tempfile.mkdtemp()
    with open(os.path.join(d, "events.jsonl"), "w", encoding="utf-8") as f:
        f.write(json.dumps({"record": {"type": "agent_end", "messages": msgs}}, ensure_ascii=False) + "\n")
    return d

PAGE = "Wan2.1-T2V-1.3B requires only 8.19 GB VRAM. Released 2025-02-25. See https://github.com/Wan-Video/Wan2.1 for code."

class T(unittest.TestCase):
    def test_urls_fetched_seen_unseen(self):
        d = run_dir("q", [("web_fetch", {"url": "https://huggingface.co/Wan-AI/Wan2.1-T2V-1.3B"}, PAGE)],
                    "見て: https://huggingface.co/Wan-AI/Wan2.1-T2V-1.3B 、 https://github.com/Wan-Video/Wan2.1 、 https://made.up/x")
        r = ac.check(d, use_d1=False)
        self.assertEqual([u["status"] for u in r["urls"]], ["fetched", "seen", "unseen"])

    def test_numbers_and_dates(self):
        d = run_dir("空き17GBで動く？", [("web_fetch", {"url": "https://e.org"}, PAGE)], "8.19 GB 必要。17GB で動く。2025-02-25 公開。2026-03-19 にも更新。99 件。")
        found = {n["number"]: n["found"] for n in ac.check(d, use_d1=False)["numbers"]}
        self.assertEqual(found, {"2025-02-25": "source", "2026-03-19": "nowhere", "8.19": "source", "17": "question", "99": "nowhere"})

    def test_dates_split_by_markdown_links(self):
        # 2026-12-15: Wikipedia via web_fetch writes "[1537年](url)[3月17日](url)"; the joined date must count as found.
        page = "（[ユリウス暦](https://ja.wikipedia.org/wiki/ユリウス暦)[1537年](https://ja.wikipedia.org/wiki/1537年)[3月17日](https://ja.wikipedia.org/wiki/3月17日)）"
        d = run_dir("q", [("web_fetch", {"url": "https://ja.wikipedia.org/wiki/x"}, page)], "1537年3月17日に生まれ、1537年3月27日ではない。")
        found = {n["number"]: n["found"] for n in ac.check(d, use_d1=False)["numbers"]}
        self.assertEqual(found, {"1537年3月17日": "source", "1537年3月27日": "nowhere"})

    def test_failed_fetch_is_not_a_source_of_urls(self):
        d = run_dir("q", [("web_fetch", {"url": "https://x.org/a"}, "/fetch connection_error: boom")], "https://x.org/a を読んだ。")
        self.assertEqual(ac.check(d, use_d1=False)["urls"][0]["status"], "fetch_failed")

    def test_claims_use_d1_answer_and_contradict_threshold(self):
        d = run_dir("q", [("web_fetch", {"url": "https://e.org"}, PAGE)], "Wan2.1-T2V-1.3B は 8.19 GB VRAM で動きます。\nT2V は Temporal Video の略です。")
        answers = iter([{"choice": "support", "probabilities": {"support": 0.9}}, {"choice": "contradict", "probabilities": {"contradict": 0.7}}])
        r = ac.check(d, post=lambda p: next(answers))
        self.assertEqual([c["status"] for c in r["claims"]], ["supported", "contradicted"])
        self.assertEqual(len(r["flags"]["claims_contradicted"]), 1)

    def test_code_block_copied_from_source_is_not_flagged(self):
        d = run_dir("q", [("web_fetch", {"url": "https://e.org"}, "pipe = DiffusionPipeline.from_pretrained(\"x\")\nimage = pipe(prompt).images[0]")],
                    "```python\npipe = DiffusionPipeline.from_pretrained(\"x\")\nimage = pipe(prompt).images[0]\n```")
        self.assertEqual(ac.check(d, use_d1=False)["flags"]["code_not_in_sources"], [])

    def test_url_only_lines_are_not_claims(self):
        self.assertEqual(ac.claims_of("- RTX 4090 で問題なく動作する。  \n  (URL: https://e.org/a)\n出典: https://e.org/b\n[link](https://e.org/c)"), ["RTX 4090 で問題なく動作する。"])

if __name__ == "__main__":
    unittest.main(verbosity=1)
