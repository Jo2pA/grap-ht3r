import test from "node:test";
import assert from "node:assert/strict";
import { mkdtemp, mkdir, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";
import { Readable } from "node:stream";
import { createPiUiApp } from "../app.mjs";

function response() {
	return {
		writeHead(status, headers) { this.statusCode = status; this.headers = headers; },
		end(body) { this.body = body; this.writableEnded = true; },
	};
}

async function get(app, pathname) {
	const res = response();
	await app.handle({ method: "GET", headers: {} }, res, { pathname });
	return { status: res.statusCode, body: JSON.parse(res.body) };
}

async function post(app, pathname, body = {}) {
	const req = Readable.from([Buffer.from(JSON.stringify(body))]);
	req.method = "POST";
	req.headers = { "content-type": "application/json" };
	const res = response();
	await app.handle(req, res, { pathname });
	return { status: res.statusCode, body: JSON.parse(res.body) };
}

async function createRun(root, { runId = "pi-history-test-01", mode = "read-only", status = "settled" } = {}) {
	const runDir = path.join(root, runId);
	const sessionDir = path.join(runDir, "pi-session-data");
	const workspace = path.join(root, "workspace");
	await mkdir(sessionDir, { recursive: true });
	await mkdir(workspace, { recursive: true });
	await writeFile(path.join(runDir, "run.json"), JSON.stringify({
		run_id: runId,
		session_id: runId,
		started_at: "2026-11-04T10:00:00.000Z",
		finished_at: "2026-11-04T10:01:00.000Z",
		status,
		mode,
		workspace,
		source_workspace: workspace,
		provider_configured: "bonsai-mlx",
		model_name_configured: "Bonsai 2 27B MLX",
		model_id_configured: "local-model-id",
		model_identity: { status: "matched", actual_model_name: "Bonsai 2 27B MLX", observed: { provider: "bonsai-mlx", id: "local-model-id" } },
		pi_version: "Pi test",
		tasks: [{ status: "settled" }],
	}, null, 2));
	await writeFile(path.join(sessionDir, `2026-11-04T10-00-00-000Z_${runId}.jsonl`), `${JSON.stringify({ type: "session", version: 3, id: runId, cwd: workspace, timestamp: "2026-11-04T10:00:00.000Z" })}\n`);
	return { runId, runDir, sessionDir, workspace };
}

async function withApp(callback) {
	const root = await mkdtemp(path.join(tmpdir(), "piui-history-test-"));
	const previousFetch = globalThis.fetch;
	globalThis.fetch = async () => ({ ok: false, status: 500 });
	const app = createPiUiApp({
		runsDir: root,
		memoryReader: () => ({ status: "available", availableGiB: 10, memoryPressureFreePercent: 82 }),
	});
	try { await callback({ app, root }); }
	finally {
		await app.close();
		globalThis.fetch = previousFetch;
		await rm(root, { recursive: true, force: true });
	}
}

test("run history lists only safe summary fields and marks a matching read-only session resumable", async () => {
	await withApp(async ({ app, root }) => {
		const run = await createRun(root);
		const unrelated = path.join(root, "pi-unrelated-run");
		await mkdir(unrelated);
		await writeFile(path.join(unrelated, "run.json"), JSON.stringify({ run_id: "pi-unrelated-run", status: "settled" }));
		const result = await get(app, "/api/runs");
		assert.equal(result.status, 200);
		assert.equal(result.body.runs.length, 1);
		assert.equal(result.body.runs[0].run_id, run.runId);
		assert.equal(result.body.runs[0].provider, "bonsai-mlx");
		assert.equal(result.body.runs[0].model_name, "Bonsai 2 27B MLX");
		assert.equal(result.body.runs[0].resumable, true);
		assert.equal("task_count" in result.body.runs[0], true);
		assert.equal("provider_endpoint" in result.body.runs[0], false);
		assert.equal((await get(app, "/api/runs/pi-unrelated-run")).status, 404);
	});
});

test("run history reconstructs visible transcript without exposing thinking or tool arguments", async () => {
	await withApp(async ({ app, root }) => {
		const run = await createRun(root);
		await writeFile(path.join(run.runDir, "conversation.jsonl"), `${JSON.stringify({ role: "user", content: "Say hello", timestamp: "2026-11-04T10:00:01.000Z" })}\n`);
		const events = [
			{ timestamp: "2026-11-04T10:00:02.000Z", record: { type: "message_update", assistantMessageEvent: { type: "thinking_delta", delta: "private thought" } } },
			{ timestamp: "2026-11-04T10:00:03.000Z", record: { type: "message_update", assistantMessageEvent: { type: "text_delta", delta: "Hello" } } },
			{ timestamp: "2026-11-04T10:00:04.000Z", record: { type: "tool_execution_start", toolName: "read", args: { path: "/secret/path" } } },
			{ timestamp: "2026-11-04T10:00:05.000Z", record: { type: "agent_settled", aborted: false } },
		];
		await writeFile(path.join(run.runDir, "events.jsonl"), events.map((event) => JSON.stringify(event)).join("\n") + "\n");
		const result = await get(app, `/api/runs/${run.runId}`);
		assert.equal(result.status, 200);
		assert.deepEqual(result.body.transcript.map((item) => [item.role, item.content]), [
			["user", "Say hello"], ["assistant", "Hello"], ["tool", "read"], ["status", "Pi処理完了"],
		]);
		assert.doesNotMatch(JSON.stringify(result.body), /private thought|secret\/path/);
		assert.equal(result.body.evidence.events, "available");
	});
});

test("P1 sessions and invalid paths cannot be resumed", async () => {
	await withApp(async ({ app, root }) => {
		const run = await createRun(root, { runId: "pi-history-p1-02", mode: "p1-fixture" });
		const detail = await get(app, `/api/runs/${run.runId}`);
		assert.equal(detail.status, 200);
		assert.equal(detail.body.resumable, false);
		const resume = await post(app, `/api/runs/${run.runId}/resume`);
		assert.equal(resume.status, 409);
		const traversal = await get(app, "/api/runs/pi-..%2Fother");
		assert.equal(traversal.status, 400);
	});
});
