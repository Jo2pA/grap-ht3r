// node --test test_cite_find.mjs   (2026-11-16, PLAN.md stage AJ) — source numbers and find windows; no network.
import test from "node:test";
import assert from "node:assert/strict";
import { sourceId, resolveSource, findWindows } from "./search_tools.js";

test("source numbers are stable per ref, and S-ids resolve", () => {
	const list = [];
	assert.equal(sourceId("https://a.org/x", false, list, ""), 1);
	assert.equal(sourceId("https://b.org/y", false, list, ""), 2);
	assert.equal(sourceId("https://a.org/x", true, list, ""), 1);
	assert.deepEqual(list.map((s) => s.opened), [true, false]);
	assert.equal(resolveSource("S2", list), "https://b.org/y");
	assert.equal(resolveSource("[s1]", list), "https://a.org/x");
	assert.equal(resolveSource("S9", list), undefined);
	assert.equal(resolveSource("https://c.org", list), null);
});

test("findWindows returns the text around the word, merges overlaps, and says when nothing matches", () => {
	const body = "a".repeat(1000) + " port to listen (default: 9931) " + "b".repeat(1000) + " timeout in seconds (default: 3600) " + "c".repeat(500);
	const r = findWindows(body, "--port|port to listen", 50);
	assert.equal(r.count, 1);
	assert.match(r.text, /port to listen \(default: 9931\)/);
	assert.ok(r.text.length < 400);
	assert.equal(findWindows(body, "DEFAULT", 20).count, 2, "case-insensitive");
	assert.match(findWindows(body, "timeout seconds zzz", 30).text, /timeout in seconds/, "falls back to single words");
	const none = findWindows(body, "nothinglikethis");
	assert.equal(none.count, 0);
	assert.match(none.text, /no match for "nothinglikethis"/);
	assert.equal(findWindows("xx port yy port zz", "port", 400).text.split("---").length, 1, "overlapping windows merge");
});
