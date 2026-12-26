#!/usr/bin/env python3
# python3 -I test_model_scout.py   (2026-11-16) — name parsing and choice on a made-up account; no network, no LFM3.
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import model_scout as ms

def m(i, created, tags=(), total=None):
    return {"id": i, "createdAt": created + "T00:00:00Z", "tags": list(tags), "safetensors": {"total": total} if total else None}

ACCOUNT = [
    m("Acme/Foo3.1-Edit-LoRA", "2026-09-01", ["lora"]),          # adapter: ignored
    m("Acme/Foo3.1-8B-GGUF", "2026-08-02"),                       # format copy of Foo3.1-8B
    m("Acme/Foo3.1-8B", "2026-08-01"),
    m("Acme/Foo3.1-A30B", "2026-08-01"),                          # MoE, 30B active per expert by name
    m("Acme/Foo3.1-Tiny", "2026-08-03", total=2_400_000_000),     # size only from safetensors
    m("Acme/Foo3-0.5B", "2026-01-01"),
    m("Acme/Foo3-4B-Diffusers", "2026-01-02"),
    m("Acme/Foo-Dancer-14B", "2026-10-01"),                       # derivative without a version
    m("Acme/Bar1-1B", "2026-11-01"),                              # another family, fewer repos
]

class T(unittest.TestCase):
    def test_parse(self):
        p = ms.parse_name("Wan-AI/Wan2.1-T2V-1.3B")
        self.assertEqual((p["family"], p["version"], p["size"]["billions"]), ("wan", (2, 1), 1.3))
        p = ms.parse_name("Lightricks/LTX-2.5-22b-IC-LoRA-Deblur"); self.assertEqual((p["family"], p["version"], p["adapter"]), ("ltx", (2, 5), True))
        p = ms.parse_name("LiquidAI/LFM2-VL-450M"); self.assertEqual((p["family"], p["version"], p["size"]["billions"]), ("lfm", (2,), 0.45))
        p = ms.parse_name("Wan-AI/Wan2.2-T2V-A14B-Diffusers"); self.assertEqual((p["base"], p["formats"], p["size"]["active_only"]), ("Wan2.2-T2V-A14B", ["diffusers"], True))
        self.assertIsNone(ms.parse_name("Wan-AI/Wan-Dancer-14B")["version"])

    def test_choose_newest_generation_smallest(self):
        c = ms.choose(ACCOUNT)
        self.assertEqual(c["family"], "foo")
        self.assertEqual(c["newest_generation"], "3.1")
        self.assertEqual(c["pick"]["id"], "Acme/Foo3.1-Tiny")       # 2.4B from safetensors < 8B < 30B
        self.assertEqual(c["smallest_any"]["id"], "Acme/Foo3-0.5B")
        self.assertIn("Acme/Foo-Dancer-14B", c["unversioned_newer"])
        eight = next(b for b in c["models"] if b["base"] == "Foo3.1-8B")
        self.assertEqual((eight["id"], eight["created"], eight["formats"]), ("Acme/Foo3.1-8B", "2026-08-01", ["gguf", "original"]))
        self.assertNotIn("Acme/Foo3.1-Edit-LoRA", [r for b in c["models"] for r in b["repos"]])

    def test_family_option(self):
        self.assertEqual(ms.choose(ACCOUNT, "bar")["pick"]["id"], "Acme/Bar1-1B")

    def test_quotes_must_exist_word_for_word(self):
        text = "The model needs 8.19 GB VRAM on an RTX 4090.\nIt runs on Mac."
        fake = lambda body: {"choices": [{"message": {"content": '{"items":[{"quote":"The model needs 8.19 GB VRAM on an RTX 4090.","about":"vram"},{"quote":"It needs 4 GB on Mac.","about":"mac"}]}'}}]}
        q = ms.extract_quotes(text, "pick", call=fake)
        self.assertEqual([x["quote"] for x in q["kept"]], ["The model needs 8.19 GB VRAM on an RTX 4090."])
        self.assertEqual(len(q["dropped"]), 1)

    def test_summary_check_flags_made_up_url_and_number(self):
        src = {"https://huggingface.co/Acme/Foo3.1-Tiny": '{"files": {"total_gb": 4.8}}'}
        c = ms.check_summary("合計 4.8 GB、9.9 GB 必要。https://huggingface.co/Acme/Foo3.1-Tiny と https://made.up/", "q", src)
        self.assertEqual((c["bad_urls"], c["bad_numbers"]), (["https://made.up/"], ["9.9"]))

    def test_unreadable_source_url_is_flagged(self):
        c = ms.check_summary("ゲートの向こう: https://huggingface.co/Acme/Gated/raw/main/README.md", "q", {"https://huggingface.co/Acme/Gated/raw/main/README.md": ""})
        self.assertEqual(c["bad_urls"], ["https://huggingface.co/Acme/Gated/raw/main/README.md"])

    def test_resolve_org_skips_repackagers(self):
        listing = [
            {"id": "Repack/Foo3-8B-GGUF", "tags": ["base_model:Acme/Foo3-8B"], "createdAt": "2026-02-01"},
            {"id": "Repack/Foo3-1B-GGUF", "tags": ["base_model:quantized:Acme/Foo3-1B"], "createdAt": "2026-02-01"},
            {"id": "Repack/Foo3-4B-GGUF", "tags": ["base_model:Acme/Foo3-4B"], "createdAt": "2026-02-01"},
            {"id": "Acme/Foo3-8B", "tags": [], "createdAt": "2026-01-01"},
            {"id": "Acme/Foo3-8B-GGUF", "tags": ["base_model:Acme/Foo3-8B"], "createdAt": "2026-01-02"},
            {"id": "Other/Bar-Foo3", "tags": [], "createdAt": "2026-01-01"},     # name does not start with the word
        ]
        c = ms.resolve_org("foo", fetch=lambda url: listing)
        self.assertEqual([x["org"] for x in c], ["Acme"])
        self.assertEqual(c[0]["original_repos"], 2)

    def test_unknown_size_falls_back_to_file_size(self):
        listing = [{"id": "Acme/Vid2.0", "createdAt": "2026-03-01"}, {"id": "Acme/Vid2.0-Lite", "createdAt": "2026-03-02"}, {"id": "Acme/Vid1.0", "createdAt": "2025-01-01"}]
        sizes = {"Acme/Vid2.0": 9e9, "Acme/Vid2.0-Lite": 3e9}
        def fetch(url, raw=False):
            if "/api/models?" in url: return listing
            if "?blobs=true" in url:
                mid = url.split("/api/models/")[1].split("?")[0]
                return {"siblings": [{"rfilename": "w.safetensors", "size": sizes[mid]}], "cardData": {"license": "mit"}}
            return "card"
        r = ms.scout("Acme", "vid", use_llm=False, fetch=fetch)
        self.assertEqual(r["facts"]["pick"]["id"], "Acme/Vid2.0-Lite")
        self.assertIsNone(r["facts"]["pick"]["size_billions"])
        self.assertIn("ファイル合計で比べた", r["conclusion"])

if __name__ == "__main__":
    unittest.main(verbosity=1)
