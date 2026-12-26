// node --test test_normalize_url.mjs   (2026-11-16)
// web_fetch percent-encodes Japanese in URLs before sending them to the gateway (which fails on raw non-ASCII).
import test from "node:test";
import assert from "node:assert/strict";
import { normalizeUrl } from "./search_tools.js";

test("Japanese in the path and query is percent-encoded", () => {
	assert.equal(normalizeUrl("https://ja.wikipedia.org/wiki/量子化"), "https://ja.wikipedia.org/wiki/%E9%87%8F%E5%AD%90%E5%8C%96");
	assert.equal(normalizeUrl(" https://example.com/search?q=量子化 "), "https://example.com/search?q=%E9%87%8F%E5%AD%90%E5%8C%96");
});

test("already encoded URLs stay the same, Japanese hosts become punycode", () => {
	const enc = "https://ja.wikipedia.org/wiki/%E9%87%8F%E5%AD%90%E5%8C%96";
	assert.equal(normalizeUrl(enc), enc);
	assert.equal(normalizeUrl("https://日本語.jp/"), "https://xn--wgv71a119e.jp/");
});

test("non-http(s) and broken URLs are refused before reaching the gateway", () => {
	assert.throws(() => normalizeUrl("file:///etc/passwd"), /only http and https/);
	assert.throws(() => normalizeUrl("javascript:alert(1)"), /only http and https/);
	assert.throws(() => normalizeUrl("量子化"), /not a valid URL/);
	assert.throws(() => normalizeUrl(""), /not a valid URL/);
});
