import test from "node:test";
import assert from "node:assert/strict";
import { Readable } from "node:stream";
import { createPiUiApp } from "../app.mjs";

const MODEL_ID = "/Users/YOU/Desktop/Void/Bonsai2/models/Ternary-Bonsai-2-27B-mlx-2bit";
const FIXTURE_WORKSPACE = new URL("../p0-fixture/workspace", import.meta.url).pathname;

async function post(app, pathname, body) {
	const request = Readable.from([Buffer.from(JSON.stringify(body))]);
	request.method = "POST";
	request.headers = { "content-type": "application/json" };
	const response = {
		writeHead(status, headers) { this.statusCode = status; this.headers = headers; },
		end(value) { this.body = value; this.writableEnded = true; },
	};
	await app.handle(request, response, { pathname });
	return { status: response.statusCode, body: JSON.parse(response.body) };
}

function memoryReader(availableGiB, memoryPressureFreePercent = 82) {
	return () => ({ status: "available", availableGiB, memoryPressureFreePercent, capturedAt: new Date().toISOString() });
}

test("cold start is rejected below the observed-drop reserve", async () => {
	const previousFetch = globalThis.fetch;
	globalThis.fetch = async () => ({ ok: false, status: 500 });
	const app = createPiUiApp({ defaultModel: "bonsai", memoryReader: memoryReader(13.49) });
	try {
		const result = await post(app, "/api/model-server/start", {});
		assert.equal(result.status, 503);
		assert.match(result.body.error, /13\.5 GiB/);
	} finally {
		await app.close();
		globalThis.fetch = previousFetch;
	}
});

test("cold start fails closed when memory pressure is unavailable", async () => {
	const previousFetch = globalThis.fetch;
	globalThis.fetch = async () => ({ ok: false, status: 500 });
	const app = createPiUiApp({ defaultModel: "bonsai", memoryReader: memoryReader(20, null) });
	try {
		const result = await post(app, "/api/model-server/start", {});
		assert.equal(result.status, 503);
		assert.match(result.body.error, /測定できません/);
	} finally {
		await app.close();
		globalThis.fetch = previousFetch;
	}
});

test("read-only Pi session is rejected below its memory threshold before spawning Pi", async () => {
	const previousFetch = globalThis.fetch;
	globalThis.fetch = async () => ({ ok: true, json: async () => ({ data: [{ id: MODEL_ID }] }) });
	const app = createPiUiApp({ defaultModel: "bonsai", memoryReader: memoryReader(7.49) });
	try {
		const result = await post(app, "/api/start", { workspace: new URL("..", import.meta.url).pathname, mode: "read-only" });
		assert.equal(result.status, 503);
		assert.match(result.body.error, /7\.5 GiB/);
	} finally {
		await app.close();
		globalThis.fetch = previousFetch;
	}
});

test("P1 fixture session is rejected below its higher memory threshold before creating a run", async () => {
	const previousFetch = globalThis.fetch;
	globalThis.fetch = async () => ({ ok: true, json: async () => ({ data: [{ id: MODEL_ID }] }) });
	const app = createPiUiApp({ defaultModel: "bonsai", memoryReader: memoryReader(12.49) });
	try {
		const result = await post(app, "/api/start", { workspace: FIXTURE_WORKSPACE, mode: "p1-fixture" });
		assert.equal(result.status, 503);
		assert.match(result.body.error, /12\.5 GiB/);
	} finally {
		await app.close();
		globalThis.fetch = previousFetch;
	}
});
