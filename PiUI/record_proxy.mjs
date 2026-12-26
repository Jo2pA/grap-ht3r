// 2026-12-15: recording relay between Pi and the LFM3 server (user: "PiUI が最後の回答を書く直前に LFM3 へ何を渡したか、
// 1 回分だけ再生できる形で残す"). Pi's lfm3-local baseUrl points here (127.0.0.1:8083); every request is passed to the
// model server (127.0.0.1:8082) unchanged and streamed back. Each POST .../chat/completions is saved as
// <runDir>/model-calls/NNNN.json: the request body exactly as Pi sent it (system prompt, tool definitions, message order,
// generation settings), the raw response text (SSE when streamed) and timings. Headers are never saved.
// Replay one saved call: python3 -I scripts/replay_model_call.py <file>.
import http from "node:http";
import { mkdir, writeFile } from "node:fs/promises";
import path from "node:path";

const LOOPBACK = "127.0.0.1";

export function createRecordProxy({ listenPort = 8083, targetPort = 8082, targetHost = LOOPBACK } = {}) {
	let runDir = null;
	let seq = 0;
	const server = http.createServer((req, res) => {
		const chunks = [];
		req.on("data", (c) => chunks.push(c));
		req.on("end", () => {
			const body = Buffer.concat(chunks);
			const started = Date.now();
			const record = req.method === "POST" && /\/chat\/completions$/.test(req.url.split("?")[0]) && runDir ? { dir: runDir, n: ++seq } : null;
			const headers = { ...req.headers, host: `${targetHost}:${targetPort}` };
			const upstream = http.request({ host: targetHost, port: targetPort, method: req.method, path: req.url, headers }, (up) => {
				let firstByte = null;
				const out = [];
				res.writeHead(up.statusCode ?? 502, up.headers);
				up.on("data", (c) => { if (firstByte === null) firstByte = Date.now() - started; if (record) out.push(c); res.write(c); });
				up.on("end", () => {
					res.end();
					if (record) void save(record, body, up.statusCode, Buffer.concat(out).toString("utf8"), started, firstByte, null);
				});
				up.on("error", (error) => { res.destroy(error); if (record) void save(record, body, up.statusCode, Buffer.concat(out).toString("utf8"), started, firstByte, error.message); });
			});
			upstream.on("error", (error) => {
				if (!res.headersSent) { res.writeHead(502, { "content-type": "application/json" }); res.end(JSON.stringify({ error: "model_server_unreachable" })); } else res.destroy();
				if (record) void save(record, body, null, "", started, null, error.message);
			});
			res.on("close", () => { if (!res.writableFinished) upstream.destroy(); });  // Pi aborted: stop the model request too
			upstream.end(body);
		});
	});

	async function save({ dir, n }, body, status, responseText, started, firstByteMs, error) {
		let request;
		try { request = JSON.parse(body.toString("utf8")); } catch { request = { unparsed: body.toString("utf8") }; }
		const entry = {
			seq: n, started_at: new Date(started).toISOString(), first_byte_ms: firstByteMs, total_ms: Date.now() - started,
			status, error, target: `${targetHost}:${targetPort}`, note: "headers are not saved",
			request, response_text: responseText,
		};
		try {
			const out = path.join(dir, "model-calls");
			await mkdir(out, { recursive: true, mode: 0o700 });
			await writeFile(path.join(out, `${String(n).padStart(4, "0")}.json`), `${JSON.stringify(entry, null, 1)}\n`, { mode: 0o600, flag: "wx" });
		} catch (e) { console.error(`record proxy: could not save call ${n}: ${e.message}`); }
	}

	return {
		port: String(listenPort),
		setRunDir(dir) { runDir = dir; seq = 0; },
		listen() {
			return new Promise((resolve, reject) => {
				server.once("error", reject);
				server.listen(listenPort, LOOPBACK, () => { server.off("error", reject); resolve(server.address()); });
			});
		},
		close() { return new Promise((resolve) => { if (!server.listening) return resolve(); server.closeAllConnections?.(); server.close(() => resolve()); }); },
	};
}
