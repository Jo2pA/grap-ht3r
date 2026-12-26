import test from "node:test";
import assert from "node:assert/strict";
import { Readable } from "node:stream";
import { createPiUiApp } from "../app.mjs";

function response() {
	return {
		chunks: [],
		writeHead(status, headers) { this.statusCode = status; this.headers = headers; },
		write(chunk) { this.chunks.push(chunk); return true; },
		end(body) { if (body) this.chunks.push(body); this.writableEnded = true; this.closeListener?.(); },
		on(event, listener) { if (event === "close") this.closeListener = listener; return this; },
	};
}

async function openEvents(app, lastEventId) {
	const res = response();
	await app.handle({ method: "GET", headers: lastEventId ? { "last-event-id": lastEventId } : {} }, res, { pathname: "/api/events" });
	return res;
}

async function requestStart(app) {
	const req = Readable.from([Buffer.from("{}")]);
	req.method = "POST";
	req.headers = { "content-type": "application/json" };
	const res = {
		writeHead(status, headers) { this.statusCode = status; this.headers = headers; },
		end(body) { this.body = body; this.writableEnded = true; },
	};
	await app.handle(req, res, { pathname: "/api/model-server/start" });
	return res;
}

function memoryReader() {
	return () => ({ status: "available", availableGiB: 10, memoryPressureFreePercent: 82, capturedAt: new Date().toISOString() });
}

test("reconnection replays events newer than the browser cursor", async () => {
	const previousFetch = globalThis.fetch;
	globalThis.fetch = async () => ({ ok: false, status: 500 });
	const app = createPiUiApp({ defaultModel: "bonsai", memoryReader: memoryReader() });
	try {
		await new Promise((resolve) => setTimeout(resolve, 10));
		const first = await openEvents(app);
		const cursor = first.chunks.join("").match(/^id: (.+)$/m)?.[1];
		assert.ok(cursor, "initial state event has an SSE id");

		const rejectedStart = await requestStart(app);
		assert.equal(rejectedStart.statusCode, 503, "low-memory guard avoids spawning MLX");

		const resumed = await openEvents(app, cursor);
		const replay = resumed.chunks.join("");
		assert.match(replay, /"kind":"model_server"/);
		assert.match(replay, /"status":"error"/);
		assert.doesNotMatch(replay, /"kind":"state"/, "valid cursor receives only later events");
	} finally {
		await app.close();
		globalThis.fetch = previousFetch;
	}
});

test("reconnection past the retained history emits a gap and current state", async () => {
	const previousFetch = globalThis.fetch;
	globalThis.fetch = async () => ({ ok: false, status: 500 });
	const app = createPiUiApp({ defaultModel: "bonsai", memoryReader: memoryReader(), maxEventHistory: 1 });
	try {
		await new Promise((resolve) => setTimeout(resolve, 10));
		const first = await openEvents(app);
		const cursor = first.chunks.join("").match(/^id: (.+)$/m)?.[1];
		assert.ok(cursor, "initial state event has an SSE id");

		assert.equal((await requestStart(app)).statusCode, 503);
		assert.equal((await requestStart(app)).statusCode, 503);

		const resumed = await openEvents(app, cursor);
		const replay = resumed.chunks.join("");
		assert.match(replay, /"kind":"replay_gap"/);
		assert.match(replay, /"kind":"state"/);
		assert.match(replay, /"modelServer":\{"status":"error"/);
	} finally {
		await app.close();
		globalThis.fetch = previousFetch;
	}
});
