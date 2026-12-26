// 2026-11-16: saving results into the working folder. Exclusive create (never overwrites), only inside home,
// file names are made safe, and the last exchange of a run is read from events.jsonl.
import test from "node:test";
import assert from "node:assert/strict";
import { Readable } from "node:stream";
import { mkdtemp, readdir, readFile, rm, writeFile, symlink } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";
import { createPiUiApp, resultFileName, saveResultFile, lastExchange } from "../app.mjs";

async function call(app, method, pathname, body) {
	const request = Readable.from(body === undefined ? [] : [Buffer.from(JSON.stringify(body))]);
	request.method = method; request.headers = { "content-type": "application/json" };
	const response = { writeHead(status, headers) { this.statusCode = status; this.headers = headers; }, end(v) { this.body = v; this.writableEnded = true; }, setHeader() {}, on() {} };
	await app.handle(request, response, { pathname });
	return { status: response.statusCode, body: response.body ? JSON.parse(response.body) : null };
}

test("file names are safe and dated", () => {
	const n = resultFileName("../etc/passwd: Wan の\n最小モデル?*", new Date(2026, 10, 16, 9, 5, 7));
	assert.match(n, /^PiUI-20261116-090507-/);
	assert.doesNotMatch(n.slice(5), /[\/\\:*?"<>|\n]/);
	assert.ok(n.endsWith(".md"));
	assert.equal(resultFileName("", new Date(2026, 0, 1)), "PiUI-20260101-000000-result.md");
	assert.equal(resultFileName("web_fetch で https://www.sqlite.org/limits.html を読んで", new Date(2026, 0, 1)), "PiUI-20260101-000000-web_fetch_で_https_www.sqlite.org_limits.md", "no '..md'");
});

test("saving never overwrites and stays inside home", async () => {
	const home = await mkdtemp(path.join(tmpdir(), "piui-home-"));
	const out = await mkdtemp(path.join(tmpdir(), "piui-out-"));
	const ws = path.join(home, "ws"); await import("node:fs/promises").then((f) => f.mkdir(ws));
	const now = new Date(2026, 10, 16, 9, 0, 0);
	try {
		const a = await saveResultFile(ws, "同じ題", "one", { home, now });
		const b = await saveResultFile(ws, "同じ題", "two", { home, now });
		assert.notEqual(a, b);
		assert.match(b, /-2\.md$/);
		assert.equal(await readFile(a, "utf8"), "one");
		await assert.rejects(saveResultFile(out, "x", "y", { home, now }), (e) => e.status === 400, "outside home");
		await symlink(out, path.join(home, "link"));
		await assert.rejects(saveResultFile(path.join(home, "link"), "x", "y", { home, now }), (e) => e.status === 400, "symlink pointing outside home");
		await assert.rejects(saveResultFile("relative/dir", "x", "y", { home, now }), (e) => e.status === 400);
		await assert.rejects(saveResultFile(path.join(home, "nope"), "x", "y", { home, now }), (e) => e.status === 400);
		assert.equal((await readdir(ws)).length, 2);
	} finally { await rm(home, { recursive: true, force: true }); await rm(out, { recursive: true, force: true }); }
});

test("lastExchange takes the last request and its final answer", () => {
	const ev = (msgs) => JSON.stringify({ record: { type: "agent_end", messages: msgs } });
	const text = [ev([{ role: "user", content: [{ type: "text", text: "一つ目" }] }, { role: "assistant", content: [{ type: "text", text: "答え1" }] }]),
		"not json",
		ev([{ role: "user", content: [{ type: "text", text: "二つ目" }] }, { role: "assistant", content: [{ type: "toolCall" }] }, { role: "assistant", content: [{ type: "text", text: "答え2" }] }])].join("\n");
	assert.deepEqual(lastExchange(text), { question: "二つ目", answer: "答え2" });
});

test("save routes refuse without a run or with a bad scout name", async () => {
	const prev = globalThis.fetch; globalThis.fetch = async () => ({ ok: false, status: 500 });
	const app = createPiUiApp({ memoryReader: () => ({ status: "available", availableGiB: 10, memoryPressureFreePercent: 80 }) });
	try {
		assert.equal((await call(app, "POST", "/api/save-answer", {})).status, 409);
		assert.equal((await call(app, "POST", "/api/save-scout", { savedAs: "../../etc/passwd", workspace: "/tmp" })).status, 400);
		assert.equal((await call(app, "POST", "/api/save-scout", { savedAs: "no-such-result", workspace: "/tmp" })).status, 404);
	} finally { await app.close(); globalThis.fetch = prev; }
});
