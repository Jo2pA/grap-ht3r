#!/usr/bin/env python3
# Tests for wiki_frontier.py on a temporary wiki folder (the real wiki is never touched).   python3 -I test_wiki_frontier.py
import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wiki_frontier as wf

class T(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); os.makedirs(os.path.join(self.d, "tags"))
        open(os.path.join(self.d, "tags", "tag-音源分離.md"), "w").write("x")
        open(os.path.join(self.d, "index.md"), "w").write("---\ntype: index\n---\n\n# LLM Wiki Index\n\nintro line.\n\n- old entry\n")
        open(os.path.join(self.d, "log.md"), "w").write("# log\n")
    def e(self, term, src="OpenAlex"): return {"語": term, "出どころ": src, "拾った依頼": "声を変えたい", "d1": "0.9", "検索件数": "40"}
    def test_add_update_skip(self):
        self.assertEqual(wf.register([self.e("voice conversion"), self.e("音源分離")], self.d), (1, 0, 1))
        self.assertEqual(wf.register([self.e("Voice Conversion")], self.d), (0, 1, 0))
        rows = wf.parse(open(os.path.join(self.d, wf.PAGE)).read().split(wf.BEGIN)[1].split(wf.END)[0])
        self.assertEqual([(r["語"], r["回数"], r["状態"]) for r in rows], [("voice conversion", "2", "未検証")])
    def test_keeps_text_outside_markers(self):
        wf.register([self.e("a b")], self.d); p = os.path.join(self.d, wf.PAGE)
        t = open(p).read().replace("## Open Questions", "人のメモ\n\n## Open Questions"); open(p, "w").write(t)
        wf.register([self.e("c d")], self.d); self.assertIn("人のメモ", open(p).read())
    def test_pipe_escaped(self):
        wf.register([self.e("x|y")], self.d); self.assertIn("x／y", open(os.path.join(self.d, wf.PAGE)).read())
    def test_no_markers_refuses(self):
        open(os.path.join(self.d, wf.PAGE), "w").write("hand written page")
        with self.assertRaises(SystemExit): wf.register([self.e("z")], self.d)
        self.assertEqual(open(os.path.join(self.d, wf.PAGE)).read(), "hand written page")
    def test_index_once_and_log_appends(self):
        self.assertTrue(wf.ensure_index(self.d)); self.assertFalse(wf.ensure_index(self.d))
        t = open(os.path.join(self.d, "index.md")).read(); self.assertIn("- old entry", t); self.assertEqual(t.count("[[未開拓リスト]]"), 1)
        wf.append_log(["one"], self.d); wf.append_log(["two"], self.d); t = open(os.path.join(self.d, "log.md")).read()
        self.assertTrue(t.startswith("# log\n")); self.assertIn("- one", t); self.assertIn("- two", t)

if __name__ == "__main__": unittest.main()
