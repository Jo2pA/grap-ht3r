// node --test test_guard_piui.mjs   (2026-11-16)
// guard_piui.js: the 12-call budget and the repeat check reset at each user request; within one request they still apply.
import test from "node:test";
import assert from "node:assert/strict";
import guardPiui from "./guard_piui.js";
import guardV2 from "./guard_v2.js";

function load(ext) {
	const handlers = {};
	ext({ on: (name, fn) => { handlers[name] = fn; } });
	return {
		start: () => handlers.before_agent_start?.({}),
		call: (input) => handlers.tool_call({ toolName: "wiki_search", input }, { cwd: process.cwd() }),
	};
}
const blocked = (r) => Boolean(r && r.block);

test("guard_piui: a new request gets a fresh budget", async () => {
	const g = load(guardPiui);
	await g.start();
	for (let i = 0; i < 12; i++) assert.equal(blocked(await g.call({ query: "q" + i })), false, `call ${i + 1}`);
	assert.equal(blocked(await g.call({ query: "q12" })), true, "13th call in one request is stopped");
	await g.start();
	assert.equal(blocked(await g.call({ query: "llama.cpp" })), false, "first call of the next request runs");
});

test("guard_piui: the same call is allowed again in the next request, still blocked within one", async () => {
	const g = load(guardPiui);
	await g.start();
	assert.equal(blocked(await g.call({ query: "量子化" })), false);
	assert.equal(blocked(await g.call({ query: "量子化" })), true);
	await g.start();
	assert.equal(blocked(await g.call({ query: "量子化" })), false);
});

test("guard_v2 is unchanged: its budget spans the whole process", async () => {
	const g = load(guardV2);
	for (let i = 0; i < 12; i++) await g.call({ query: "v" + i });
	await g.start(); // guard_v2 has no handler for this
	assert.equal(blocked(await g.call({ query: "after" })), true);
});
