// Unit tests for pickTag / widen3 (stage BN) with a fake d1 and a fake search.  node test_widen3.mjs
import assert from "node:assert/strict";
import { pickTag, widen3 } from "./search_expand.js";
const IDX = [
	{ tag: "音源分離", input: "曲の音声1本", output: "楽器ごとの音声", gloss: "", breadth: "specific", english: "music source separation" },
	{ tag: "AI検索", input: "質問の文章", output: "答え", gloss: "", breadth: "broad", english: "ai search" },
	{ tag: "Blender道具", input: "", output: "", gloss: "", breadth: "specific", english: "" },
	{ tag: "画像認識", input: "画像", output: "ラベル", gloss: "", breadth: "specific", english: "image recognition" }];
// fake d1: rank by a table; io answers by a table keyed by tag name
const fakeAsk = (rank, io) => async (state, qs) => Object.fromEntries(Object.keys(qs).map((k) => {
	if (state.tag) { const v = io[state.tag.name] || [0.1, 0.1]; return [k, { noul: k === "in" ? v[0] : v[1] }]; }
	if (state.results) return [k, { noul: 0.5 }];
	const tag = qs[k].instructions.match(/"(.+?)"/)[1]; return [k, { noul: rank[tag] ?? 0.1 }];
}));
const R = (url) => ({ title: url, url, snippet: "" });
const mk = () => { const searched = [], logs = []; return { searched, logs, search: async (q) => { searched.push(q); return [R("u-" + q)]; }, log: (r) => logs.push(r) }; };
const fb = (calls) => async (args) => { calls.push(args.request); return { results: [], terms: [], queries: ["fallback"] }; };
// (a) a specific tag passes -> 3 searches with its English name, no fallback
{ const t = mk(), calls = [];
  const w = await widen3({ request: "曲から歌声だけ", query: "歌声 取り出す", search: t.search, index: IDX, log: t.log, fallback: fb(calls),
	ask: fakeAsk({ "音源分離": 0.9, "AI検索": 0.8 }, { "音源分離": [0.95, 0.9], "AI検索": [0.9, 0.9] }) });
  assert.equal(w.tag, "音源分離"); assert.deepEqual(t.searched, ["歌声 取り出す", "music source separation", "music source separation github"]);
  assert.equal(calls.length, 0); assert.deepEqual(t.logs.map((l) => l.step), ["tag", "search", "search", "search", "rank"]); }
// (b) only a broad tag passes -> fallback
{ const t = mk(), calls = [];
  const w = await widen3({ request: "猫の気持ち", query: "q", search: t.search, index: IDX, log: t.log, fallback: fb(calls),
	ask: fakeAsk({ "AI検索": 0.9 }, { "AI検索": [0.9, 0.9], "画像認識": [0.5, 0.5] }) });
  assert.deepEqual(w.queries, ["fallback"]); assert.equal(calls.length, 1); assert.equal(t.logs.at(-1).reason, "no specific tag"); }
// (c) everything fails -> fallback; a passing tag without an English name also falls back
{ const t = mk(), calls = [];
  await widen3({ request: "x", query: "q", search: t.search, index: IDX, log: t.log, fallback: fb(calls), ask: fakeAsk({}, {}) });
  assert.equal(calls.length, 1); assert.equal(t.searched.length, 0);
  const t2 = mk();
  await widen3({ request: "x", query: "q", search: t2.search, index: IDX, log: t2.log, fallback: fb(calls), ask: fakeAsk({ "Blender道具": 0.9 }, { "Blender道具": [0.9, 0.9] }) });
  assert.equal(calls.length, 2); assert.match(t2.logs.at(-1).reason, /no English name/); }
// (d) d1 throws -> fallback, reason logged
{ const t = mk(), calls = [];
  await widen3({ request: "x", query: "q", search: t.search, index: IDX, log: t.log, fallback: fb(calls), ask: async () => { throw new Error("d1 down"); } });
  assert.equal(calls.length, 1); assert.equal(t.logs[0].step, "tag_error"); assert.match(t.logs[0].error, /d1 down/); }
// pickTag: an "unsure" value (0.5) neither passes nor fails; missing numbers are unsure
{ const p = await pickTag("x", IDX, fakeAsk({ "画像認識": 0.9 }, { "画像認識": [0.5, 0.9] })); assert.equal(p, null); }
console.log("widen3 tests: ok");
