// expandSearch (stage BO): zero_results -> [], other failures still throw.  node test_expand_search.mjs
import assert from "node:assert/strict";
import { expandSearch } from "./search_tools.js";
const fake = (outcome) => async () => { if (outcome !== "ok") throw new Error(`/search ${outcome}: x`); return { results: [{ title: "t", url: "u", content: "c" }] }; };
assert.deepEqual(await expandSearch(fake("ok"))("q", 3), [{ title: "t", url: "u", snippet: "c" }]);
assert.deepEqual(await expandSearch(fake("zero_results"))("q", 3), []);
await assert.rejects(expandSearch(fake("timeout"))("q", 3), /timeout/);
await assert.rejects(expandSearch(fake("rate_limited"))("q", 3), /rate_limited/);
console.log("expandSearch tests: ok");
