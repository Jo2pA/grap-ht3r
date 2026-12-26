// 2026-11-15: LFM3 is the default model; Bonsai 2 stays selectable. All checks are model-free (fetch is stubbed; no server or Pi is spawned).
import test from "node:test";
import assert from "node:assert/strict";
import { Readable } from "node:stream";
import { createPiUiApp, MODEL_CHOICES, DEFAULT_MODEL_KEY } from "../app.mjs";
import { buildPiArgs } from "../pi-rpc-supervisor.mjs";

const reader = (gib, free = 82) => () => ({ status: "available", availableGiB: gib, memoryPressureFreePercent: free });
async function call(app, method, pathname, body) {
	const request = Readable.from(body === undefined ? [] : [Buffer.from(JSON.stringify(body))]);
	request.method = method; request.headers = { "content-type": "application/json" };
	const response = { writeHead(status, headers) { this.statusCode = status; this.headers = headers; }, end(v) { this.body = v; this.writableEnded = true; }, setHeader() {}, on() {} };
	await app.handle(request, response, { pathname });
	return { status: response.statusCode, body: response.body ? JSON.parse(response.body) : null };
}
function withStubbedFetch(fn) {
	return async () => {
		const prev = globalThis.fetch; globalThis.fetch = async () => ({ ok: false, status: 500 });
		try { await fn(); } finally { globalThis.fetch = prev; }
	};
}

test("LFM3 is the default and Bonsai 2 is still offered", withStubbedFetch(async () => {
	assert.equal(DEFAULT_MODEL_KEY, "lfm3");
	const app = createPiUiApp({ memoryReader: reader(10) });
	try {
		const s = await call(app, "GET", "/api/state");
		assert.equal(s.body.selectedModel, "lfm3");
		assert.deepEqual(s.body.modelServer.choices.map((c) => c.key).sort(), ["bonsai", "bonsai25", "lfm25", "lfm3", "minicpm5"]);
		assert.equal(s.body.modelServer.port, "8082");
	} finally { await app.close(); }
}));

test("switching to Bonsai 2 restores its port and thresholds", withStubbedFetch(async () => {
	const app = createPiUiApp({ memoryReader: reader(10) });
	try {
		const r = await call(app, "POST", "/api/model", { model: "bonsai" });
		assert.equal(r.status, 200);
		assert.equal(r.body.selectedModel, "bonsai");
		assert.equal(r.body.modelServer.port, "8081");
		assert.equal(r.body.modelServer.policy.coldStart.availableGiB, 13.5);
		assert.equal((await call(app, "POST", "/api/model", { model: "nope" })).status, 400);
	} finally { await app.close(); }
}));

test("LFM3 cold start is held below its own provisional threshold, not Bonsai's", withStubbedFetch(async () => {
	const low = createPiUiApp({ memoryReader: reader(2.9) });
	try {
		const r = await call(low, "POST", "/api/model-server/start", {});
		assert.equal(r.status, 503);
		assert.match(r.body.error, /LFM3の冷間起動を保留/);
	} finally { await low.close(); }
}));

test("P1 fixture is refused for LFM3 before any run is created", withStubbedFetch(async () => {
	const app = createPiUiApp({ memoryReader: reader(20) });
	try {
		const r = await call(app, "POST", "/api/start", { workspace: new URL("../p0-fixture/workspace", import.meta.url).pathname, mode: "p1-fixture" });
		assert.equal(r.status, 400);
		assert.match(r.body.error, /Bonsai 2でだけ/);
	} finally { await app.close(); }
}));

test("Pi args carry the LFM3 extensions, tools and prompt only when given", () => {
	const m = MODEL_CHOICES.lfm3;
	const args = buildPiArgs({ modelId: m.modelId, provider: m.provider, runDir: "/tmp/x", sessionId: "s", tools: ["read", "grep", "find", "ls", ...m.extraReadOnlyTools].join(","), extensions: m.extensions, systemPrompt: m.systemPrompt });
	assert.ok(args.includes("--no-extensions"));
	assert.deepEqual(args.filter((a, i) => args[i - 1] === "-e"), m.extensions);
	assert.ok(args.includes("--system-prompt"));
	const bonsai = buildPiArgs({ modelId: "x", runDir: "/tmp/x", sessionId: "s" });
	assert.ok(!bonsai.includes("-e") && !bonsai.includes("--system-prompt"));
	assert.throws(() => buildPiArgs({ modelId: "x", runDir: "/tmp/x", sessionId: "s", extensions: ["relative.js"] }));
});

test("LFM3 offers wiki_read and its prompt sends wiki paths to it (2026-11-16)", () => {
	const lfm3 = MODEL_CHOICES.lfm3;
	assert.deepEqual(lfm3.extraReadOnlyTools, ["web_search", "web_fetch", "wiki_search", "wiki_read", "json_query"]);  // json_query added 2026-11-18
	assert.match(lfm3.systemPrompt, /Open them with wiki_read/);
	const args = buildPiArgs({ modelId: lfm3.modelId, provider: lfm3.provider, runDir: "/tmp/x", sessionId: "s", tools: ["read", "grep", "find", "ls", ...lfm3.extraReadOnlyTools].join(","), extensions: lfm3.extensions, systemPrompt: lfm3.systemPrompt });
	assert.ok(args.some((a) => a.includes("wiki_read")), "wiki_read passes the supervisor's tool allowlist");
	assert.throws(() => buildPiArgs({ modelId: "x", runDir: "/tmp/x", sessionId: "s", tools: "read,wiki_write" }), "unknown tools are still refused");
	assert.equal(MODEL_CHOICES.bonsai.extraReadOnlyTools.length, 0);
});

test("LFM2.5 8B uses its own port, provider and the same tools, guard and sandbox as LFM3 (2026-11-16)", () => {
	const a = MODEL_CHOICES.lfm25, b = MODEL_CHOICES.lfm3;
	assert.equal(a.port, "8085"); assert.equal(a.provider, "lfm25-local"); assert.equal(a.modelId, "LFM2.5-8B-A1B");
	// 2026-11-18: LFM3 alone got json_query (user request "PiUI の LFM3 に付けて"); everything else is still shared.
	assert.deepEqual(a.extraReadOnlyTools, b.extraReadOnlyTools.filter((t) => t !== "json_query")); assert.deepEqual(a.extensions, b.extensions.filter((e) => !e.endsWith("json_tool.js")));
	assert.equal(a.sandboxed, true); assert.equal(a.p1Allowed, false);
	assert.match(a.serverScript, /server_lfm25_8b\.sh$/);
});

test("MiniCPM5 uses its own port, provider and the same tools, guard and sandbox as LFM3; editing stays LFM3-only (2026-12-11)", () => {
	const a = MODEL_CHOICES.minicpm5, b = MODEL_CHOICES.lfm3;
	assert.equal(a.port, "8141"); assert.equal(a.provider, "minicpm5-local"); assert.match(a.modelId, /\/MiniCPM5\/model$/);
	assert.deepEqual(a.extraReadOnlyTools, b.extraReadOnlyTools); assert.deepEqual(a.extensions, b.extensions);
	assert.equal(a.sandboxed, true); assert.equal(a.p1Allowed, false);
	assert.match(a.serverScript, /MiniCPM5\/server\.sh$/);
	assert.ok(a.memoryPolicy.coldStart.availableGiB >= 10, "cold start asks for at least the measured 10 GB peak");
});

test("Bonsai 2.5 uses its own port and server script, the LFM3 tools and sandbox, read-only only (2026-12-11)", () => {
	const a = MODEL_CHOICES.bonsai25, b = MODEL_CHOICES.lfm3;
	assert.equal(a.port, "8142"); assert.equal(a.provider, "bonsai25-local"); assert.match(a.modelId, /\/Bonsai25\/model$/);
	assert.deepEqual(a.extraReadOnlyTools, b.extraReadOnlyTools); assert.deepEqual(a.extensions, b.extensions);
	assert.equal(a.sandboxed, true); assert.equal(a.p1Allowed, false);
	assert.match(a.serverScript, /Bonsai25\/server\.sh$/);
	assert.notEqual(a.provider, MODEL_CHOICES.bonsai.provider, "Bonsai 2 keeps its own entry");
});
