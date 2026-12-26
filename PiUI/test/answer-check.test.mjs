// 2026-11-16: "答えを検査" — the route refuses without a finished run, and runAnswerCheck runs the real
// LFM3/agent-test/answer_check.py on a small fixture run (no d1, no network) and saves its result in the run folder.
import test from "node:test";
import assert from "node:assert/strict";
import { Readable } from "node:stream";
import { mkdtemp, readdir, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";
import { createPiUiApp, runAnswerCheck } from "../app.mjs";

async function call(app, method, pathname, body) {
	const request = Readable.from(body === undefined ? [] : [Buffer.from(JSON.stringify(body))]);
	request.method = method; request.headers = { "content-type": "application/json" };
	const response = { writeHead(status, headers) { this.statusCode = status; this.headers = headers; }, end(v) { this.body = v; this.writableEnded = true; }, setHeader() {}, on() {} };
	await app.handle(request, response, { pathname });
	return { status: response.statusCode, body: response.body ? JSON.parse(response.body) : null };
}

test("answer check is refused before any run exists", async () => {
	const prev = globalThis.fetch; globalThis.fetch = async () => ({ ok: false, status: 500 });
	let called = false;
	const app = createPiUiApp({ memoryReader: () => ({ status: "available", availableGiB: 10, memoryPressureFreePercent: 80 }), answerChecker: async () => { called = true; return {}; } });
	try {
		const r = await call(app, "POST", "/api/answer-check", {});
		assert.equal(r.status, 409);
		assert.equal(called, false);
	} finally { await app.close(); globalThis.fetch = prev; }
});

test("runAnswerCheck marks an unseen URL and a number only in the question, and saves the result", async () => {
	const dir = await mkdtemp(path.join(tmpdir(), "piui-check-"));
	const end = { type: "agent_end", messages: [
		{ role: "user", content: [{ type: "text", text: "空きディスク17GBで動く？" }] },
		{ role: "assistant", content: [{ type: "toolCall", id: "c1", name: "web_fetch", arguments: { url: "https://example.org/model" } }] },
		{ role: "toolResult", toolCallId: "c1", toolName: "web_fetch", content: [{ type: "text", text: "The model needs 8.19 GB VRAM." }] },
		{ role: "assistant", content: [{ type: "text", text: "必要なのは 8.19 GB です。17GB で動きます。詳しくは https://example.org/model と https://made-up.example/x を見てください。" }] },
	] };
	await writeFile(path.join(dir, "events.jsonl"), JSON.stringify({ timestamp: "t", record: end }) + "\n");
	try {
		const r = await runAnswerCheck(dir, { d1Check: async () => false });
		assert.equal(r.d1Used, false);
		assert.deepEqual(r.flags.url_unseen, ["https://made-up.example/x"]);
		assert.deepEqual(r.numbers.map((n) => [n.number, n.found]), [["8.19", "source"], ["17", "question"]]);
		assert.ok((await readdir(dir)).includes(r.savedAs));
	} finally { await rm(dir, { recursive: true, force: true }); }
});
