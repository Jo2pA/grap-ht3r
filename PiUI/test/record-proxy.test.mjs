// 2026-12-15: record_proxy.mjs passes model calls through unchanged and saves POST .../chat/completions per run, without headers.
import assert from "node:assert/strict";
import http from "node:http";
import { mkdtemp, readdir, readFile } from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { createRecordProxy } from "../record_proxy.mjs";

const SSE = 'data: {"choices":[{"delta":{"content":"山崎"}}]}\n\ndata: [DONE]\n\n';
async function upstream() {
	const seen = [];
	const server = http.createServer((req, res) => {
		const b = []; req.on("data", (c) => b.push(c));
		req.on("end", () => {
			seen.push({ method: req.method, url: req.url, auth: req.headers.authorization, body: Buffer.concat(b).toString() });
			if (req.url.endsWith("/models")) { res.writeHead(200, { "content-type": "application/json" }); return res.end('{"data":[{"id":"LFM3-1.7B"}]}'); }
			res.writeHead(200, { "content-type": "text/event-stream" }); res.write(SSE.slice(0, 20)); setTimeout(() => res.end(SSE.slice(20)), 20);
		});
	});
	await new Promise((r) => server.listen(0, "127.0.0.1", r));
	return { server, port: server.address().port, seen };
}
async function freePort() { const s = http.createServer(); await new Promise((r) => s.listen(0, "127.0.0.1", r)); const p = s.address().port; await new Promise((r) => s.close(r)); return p; }
async function post(port, pathName, body, headers = {}) {
	return new Promise((resolve, reject) => {
		const req = http.request({ host: "127.0.0.1", port, method: body ? "POST" : "GET", path: pathName, headers: { "content-type": "application/json", ...headers } }, (res) => {
			const b = []; res.on("data", (c) => b.push(c)); res.on("end", () => resolve({ status: res.statusCode, text: Buffer.concat(b).toString() }));
		});
		req.on("error", reject); req.end(body ?? undefined);
	});
}
const waitFor = async (fn) => { for (let i = 0; i < 100; i++) { if (await fn()) return; await new Promise((r) => setTimeout(r, 20)); } throw new Error("timeout"); };

test("relay passes calls through unchanged and saves chat completions of the current run without headers", async () => {
	const up = await upstream(); const listenPort = await freePort();
	const proxy = createRecordProxy({ listenPort, targetPort: up.port });
	await proxy.listen();
	try {
		const body = JSON.stringify({ model: "LFM3-1.7B", stream: true, max_tokens: 6144, messages: [{ role: "system", content: "S" }, { role: "user", content: "豊臣秀吉について教えて" }], tools: [{ type: "function", function: { name: "web_fetch" } }] });
		// No run yet: passed through, not saved.
		assert.equal((await post(listenPort, "/v1/chat/completions", body)).text, SSE);
		const runDir = await mkdtemp(path.join(os.tmpdir(), "rec-"));
		proxy.setRunDir(runDir);
		assert.equal((await post(listenPort, "/v1/models")).status, 200);
		const r = await post(listenPort, "/v1/chat/completions", body, { authorization: "Bearer local-no-auth" });
		assert.equal(r.status, 200); assert.equal(r.text, SSE);
		assert.equal(up.seen.at(-1).body, body, "model server gets the exact body");
		assert.equal(up.seen.at(-1).auth, "Bearer local-no-auth", "headers are passed through");
		await waitFor(async () => (await readdir(path.join(runDir, "model-calls")).catch(() => [])).length === 1);
		assert.deepEqual(await readdir(path.join(runDir, "model-calls")), ["0001.json"], "only the chat call is saved");
		const raw = await readFile(path.join(runDir, "model-calls", "0001.json"), "utf8"); const saved = JSON.parse(raw);
		assert.deepEqual(saved.request, JSON.parse(body));
		assert.equal(saved.response_text, SSE); assert.equal(saved.status, 200); assert.equal(saved.seq, 1);
		assert.ok(saved.total_ms >= 0 && saved.first_byte_ms >= 0);
		assert.doesNotMatch(raw, /local-no-auth|authorization/i, "headers are never saved");
	} finally { await proxy.close(); await new Promise((r) => up.server.close(r)); }
});

test("relay answers 502 when the model server is down", async () => {
	const listenPort = await freePort(); const dead = await freePort();
	const proxy = createRecordProxy({ listenPort, targetPort: dead });
	await proxy.listen();
	try { assert.equal((await post(listenPort, "/v1/models")).status, 502); } finally { await proxy.close(); }
});
