// node --test test_guard_d1stop.mjs   (2026-11-16, PLAN.md stage AM) — d1 is a stub; no network.
import test from "node:test";
import assert from "node:assert/strict";
import { makeD1Stop, requirementsFor } from "./guard_d1stop.js";

const txt = (t) => [{ type: "text", text: t }];
// stub d1: a part is covered when the result text contains its keyword
const stub = (keys) => async ({ questions, state }) => Object.fromEntries(Object.keys(questions).map((k) => [k, { noul: state.result.includes(keys[Number(k.slice(4))]) ? 0.9 : 0.1 }]));

test("requirements: table match, else the request itself", () => {
	const table = JSON.stringify([{ match: "Wan", items: ["model name", "disk"] }]);
	assert.deepEqual(requirementsFor("Wan を調べて", table), ["model name", "disk"]);
	assert.deepEqual(requirementsFor("GGUF は何か。", table), ["GGUF は何か。"]);
});

test("stops once every part is covered: note added, later calls blocked (not terminated), runaway stop after 3", async () => {
	const g = makeD1Stop({ cwd: process.cwd(), prompt: "q", items: ["name", "disk"], ask: stub(["TI2V-5B", "34.2 GB"]) });
	assert.equal(g.onToolCall("web_search", { query: "a" }), undefined);
	assert.equal(await g.onToolResult(txt("Wan2.2 TI2V-5B is the small one"), false), undefined, "one part only");
	assert.equal(g.onToolCall("web_fetch", { url: "u1" }), undefined);
	const r = await g.onToolResult(txt("total 34.2 GB"), false);
	assert.match(r.content.at(-1).text, /write the final answer now/);
	assert.equal(g.enough, true);
	const b1 = g.onToolCall("web_fetch", { url: "u2" });
	assert.equal(b1.block, true); assert.equal(Boolean(b1.terminate), false); assert.match(b1.reason, /enough/);
	assert.equal(Boolean(g.onToolCall("web_fetch", { url: "u3" }).terminate), false);
	assert.equal(g.onToolCall("web_fetch", { url: "u4" }).terminate, true, "third blocked call in a row ends the run");
});

test("budget blocks instead of terminating; errors and guard messages are not judged", async () => {
	let asked = 0;
	const g = makeD1Stop({ cwd: process.cwd(), prompt: "q", items: ["x"], budget: 2, ask: async () => { asked += 1; return { part0: { noul: 0.1 } }; } });
	g.onToolCall("a", { i: 1 }); g.onToolCall("a", { i: 2 });
	const over = g.onToolCall("a", { i: 3 });
	assert.equal(over.block, true); assert.match(over.reason, /limit: 2/); assert.equal(Boolean(over.terminate), false);
	await g.onToolResult(txt("[guard] blocked: ..."), false);
	await g.onToolResult(txt("/fetch http_error: HTTP 404"), false);
	await g.onToolResult(txt("ok text"), true);
	assert.equal(asked, 0);
});

test("a repeated call is blocked every time but never ends the run by itself; d1 failure falls back to the budget", async () => {
	const g = makeD1Stop({ cwd: process.cwd(), prompt: "q", items: ["x"], ask: async () => { throw new Error("down"); } });
	assert.equal(g.onToolCall("find", { pattern: "p" }), undefined);
	const r2 = g.onToolCall("find", { pattern: "p" });
	assert.equal(r2.block, true); assert.equal(Boolean(r2.terminate), false);
	assert.equal(g.onToolCall("ls", {}), undefined, "an allowed call resets the in-a-row count");
	assert.equal(await g.onToolResult(txt("something"), false), undefined);
	assert.equal(g.enough, false);
});

test("handoff (stage AN): after enough, the next tool call ends the run at once; judge log carries the result number", async () => {
	const fs = await import("node:fs"); const os = await import("node:os"); const path = await import("node:path");
	const log = path.join(fs.mkdtempSync(path.join(os.tmpdir(), "d1h-")), "l.jsonl");
	const g = makeD1Stop({ cwd: process.cwd(), prompt: "q", items: ["name"], handoff: true, log, ask: stub(["TI2V-5B"]) });
	g.onToolCall("web_search", { query: "a" }); await g.onToolResult(txt("nothing"), false);
	g.onToolCall("web_fetch", { url: "u" }); await g.onToolResult(txt("TI2V-5B"), false);
	assert.equal(g.enough, true);
	assert.equal(g.onToolCall("web_fetch", { url: "u2" }).terminate, true);
	const judges = fs.readFileSync(log, "utf8").trim().split("\n").map(JSON.parse).filter((r) => r.ev === "judge");
	assert.deepEqual(judges.map((r) => r.result), [1, 2]);
});

test("handoff: over budget also ends the run at once; without handoff it only blocks", async () => {
	const h = makeD1Stop({ cwd: process.cwd(), prompt: "q", items: ["x"], budget: 1, handoff: true, ask: async () => ({ part0: { noul: 0.1 } }) });
	h.onToolCall("a", { i: 1 }); assert.equal(h.onToolCall("a", { i: 2 }).terminate, true);
	const n = makeD1Stop({ cwd: process.cwd(), prompt: "q", items: ["x"], budget: 1, ask: async () => ({ part0: { noul: 0.1 } }) });
	n.onToolCall("a", { i: 1 }); assert.equal(Boolean(n.onToolCall("a", { i: 2 }).terminate), false);
});

test("judgeTools (stage AQ): results of other tools are not judged", async () => {
	let asked = 0;
	const g = makeD1Stop({ cwd: process.cwd(), prompt: "q", items: ["name"], judgeTools: ["web_fetch"], ask: async () => { asked += 1; return { part0: { noul: 0.9 } }; } });
	await g.onToolResult(txt("TI2V-5B snippet"), false, "web_search");
	assert.equal(asked, 0); assert.equal(g.enough, false);
	await g.onToolResult(txt("TI2V-5B page"), false, "web_fetch");
	assert.equal(asked, 1); assert.equal(g.enough, true);
});
