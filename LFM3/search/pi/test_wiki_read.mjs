// node --test test_wiki_read.mjs   (2026-11-16)
// wiki_read opens only .md notes inside the wiki; traversal, absolute paths, symlinks out and other files are refused.
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { wikiRead } from "./search_tools.js";

const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "wikiread-"));
const root = path.join(tmp, "wiki");
fs.mkdirSync(path.join(root, "concepts"), { recursive: true });
fs.writeFileSync(path.join(root, "concepts", "量子化.md"), "# 量子化\n本文");
fs.writeFileSync(path.join(root, "concepts", "notes.txt"), "x");
fs.writeFileSync(path.join(tmp, "secret.md"), "outside");
fs.symlinkSync(path.join(tmp, "secret.md"), path.join(root, "concepts", "link.md"));
test.after(() => fs.rmSync(tmp, { recursive: true, force: true }));

test("opens a note by the path wiki_search shows", () => {
	assert.equal(wikiRead("concepts/量子化.md", 4000, root), "# 量子化\n本文");
	assert.equal(wikiRead("./concepts/量子化.md", 4000, root), "# 量子化\n本文");
	assert.equal(wikiRead("wiki/concepts/量子化.md", 4000, root), "# 量子化\n本文");
});

test("refuses paths outside the wiki and non-notes", () => {
	assert.throws(() => wikiRead("../secret.md", 4000, root), /outside the wiki/);
	assert.throws(() => wikiRead(path.join(tmp, "secret.md"), 4000, root), /as wiki_search shows it/);
	assert.throws(() => wikiRead("~/secret.md", 4000, root), /as wiki_search shows it/);
	assert.throws(() => wikiRead("concepts/link.md", 4000, root), /outside the wiki/);
	assert.throws(() => wikiRead("concepts/notes.txt", 4000, root), /only \.md/);
	assert.throws(() => wikiRead("concepts/なし.md", 4000, root), /no such note/);
});

test("cuts long notes at max_chars", () => {
	fs.writeFileSync(path.join(root, "long.md"), "あ".repeat(500));
	const out = wikiRead("long.md", 300, root);
	assert.ok(out.startsWith("あ".repeat(300)));
	assert.match(out, /cut at 300 of 500/);
});
