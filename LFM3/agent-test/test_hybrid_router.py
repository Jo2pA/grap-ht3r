#!/usr/bin/env python3
# python3 -I test_hybrid_router.py   (2026-11-16) — no network: d1 and Jev are replaced by stubs, the log goes to a temp file.
import json, os, sys, tempfile, unittest, urllib.error
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import hybrid_router as hr
import analyze_escalations as ae

def answers(pc, pn, choice="read"):
    return {"answers": {"changes_files": {"noul": pc}, "counts": {"noul": pn}, "route": {"choice": choice, "probabilities": {choice: 0.9}}}, "model": "stub"}

class T(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(); self.log = os.path.join(self.dir, "routes.jsonl"); self.jev_calls = []
    def jev(self, pc, pn=0.0):
        def post(payload):
            self.jev_calls.append(payload); return answers(pc, pn, "edit"), 5
        return post
    def run_route(self, d1pc, d1pn=0.0, jev=None, **kw):
        return hr.route("依頼", log_path=self.log, d1_post=lambda p: (answers(d1pc, d1pn), 3), jev_post=jev, key_loader=lambda: "k", **kw)

    def test_confident_d1_is_not_escalated(self):
        for pc, want in ((0.95, "edit"), (0.05, "read")):
            r = self.run_route(pc, jev=self.jev(0.5))
            self.assertFalse(r["escalated"]); self.assertEqual(r["final"], want); self.assertEqual(r["final_by"], "d1")
        self.assertEqual(self.jev_calls, [])

    def test_unsure_d1_goes_to_jev_and_jev_decides(self):
        r = self.run_route(0.35, jev=self.jev(0.9))
        self.assertTrue(r["escalated"]); self.assertTrue(r["jev_sent"]); self.assertEqual((r["d1_decision"], r["final"], r["final_by"]), ("read", "edit", "jev"))
        self.assertEqual(self.jev_calls[0]["model"], "jev-latest")
        self.assertEqual(len(ae.load(self.log)), 1, "every route is logged")

    def test_band_edges_are_not_escalated(self):
        self.assertFalse(self.run_route(0.1)["escalated"]); self.assertFalse(self.run_route(0.9)["escalated"])

    def test_failed_jev_call_is_an_error_not_an_answer(self):
        def boom(p): raise urllib.error.URLError("down")
        r = self.run_route(0.5, jev=boom)
        self.assertEqual((r["final"], r["final_by"], r["jev_decision"]), ("read", "d1", None)); self.assertIn("URLError", r["jev_error"])

    def test_no_jev_and_daily_cap(self):
        r = self.run_route(0.5, jev=self.jev(0.9), use_jev=False)
        self.assertTrue(r["escalated"]); self.assertFalse(r["jev_sent"]); self.assertEqual(self.jev_calls, [])
        old = hr.JEV_DAILY_MAX; hr.JEV_DAILY_MAX = 1
        try:
            self.run_route(0.5, jev=self.jev(0.9)); r = self.run_route(0.5, jev=self.jev(0.9))
            self.assertIn("daily cap", r["jev_error"]); self.assertEqual(len(self.jev_calls), 1)
        finally: hr.JEV_DAILY_MAX = old

    def test_gate_follow_up_changes_and_is_logged(self):
        calls = []
        def d1(p):
            calls.append(p)
            if "f_G1" in p["questions"]: return {"answers": {"f_G1": {"noul": 0.05}}}, 2
            return answers(0.0, 0.95, "count"), 3
        r = hr.route("config.jsonのキーっていくつある？", log_path=self.log, d1_post=d1, key_loader=lambda: "k")
        self.assertEqual((r["d1_decision"], r["final"], r["final_by"]), ("count", "read", "d1+gate"))
        self.assertEqual(r["gate"]["hits"], ["G1"]); self.assertTrue(r["gate"]["changed"])
        logged = json.loads(open(self.log).read().splitlines()[-1]); self.assertEqual(logged["gate"]["after"], "read")

    def test_gate_failure_keeps_decision(self):
        def d1(p):
            if "f_G1" in p["questions"]: raise urllib.error.URLError("down")
            return answers(0.0, 0.95, "count"), 3
        r = hr.route("config.jsonのキーっていくつある？", log_path=self.log, d1_post=d1, key_loader=lambda: "k")
        self.assertEqual(r["final"], "count"); self.assertIn("URLError", r["gate"]["error"])

    def test_report_from_log(self):
        self.run_route(0.35, jev=self.jev(0.9)); self.run_route(0.95)
        rep = ae.analyse(ae.load(self.log))
        self.assertIn("| live | 2 | 1 | 50% |", rep); self.assertIn("read → edit", rep)

    def test_features(self):
        self.assertIn("result_request", ae.features("このテスト、失敗してるから通るようにして。"))
        self.assertIn("should_could", ae.features("TODO を消すべき場所を挙げて。"))
        self.assertIn("english", ae.features("Make the tests pass."))
        self.assertIn("edit_and_read_words", ae.features("どのファイルを直せばポートを変えられる？"))

if __name__ == "__main__":
    unittest.main(verbosity=1)
