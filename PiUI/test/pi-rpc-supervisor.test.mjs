import test from "node:test";
import assert from "node:assert/strict";
import { EventEmitter } from "node:events";
import { PassThrough, Writable } from "node:stream";
import { buildPiArgs, PiRpcSupervisor } from "../pi-rpc-supervisor.mjs";

function fakeChild() {
	const child = new EventEmitter();
	const writes = [];
	const kills = [];
	child.stdout = new PassThrough();
	child.stderr = new PassThrough();
	child.stdin = new Writable({ write(chunk, _encoding, callback) { writes.push(chunk.toString("utf8")); callback(); } });
	child.pid = 1234;
	child.kill = (signal) => {
		kills.push(signal);
		child.emit("exit", 143, signal);
		return true;
	};
	child.finish = (code = 0, signal = null) => {
		child.emit("exit", code, signal);
		child.stdout.destroy();
		child.stderr.destroy();
		if (!child.stdin.destroyed) child.stdin.end();
	};
	return { child, writes, kills };
}

function supervisorFor(child, options = {}) {
	return new PiRpcSupervisor(child, {
		cwd: "/tmp/workspace",
		args: [],
		executable: "pi",
		spawnArgs: [],
		sandboxed: false,
		sandboxProfile: null,
		provider: "bonsai-mlx",
		modelId: "bonsai-model",
		sessionId: "test-session",
		commandTimeoutMs: 500,
		settledTimeoutMs: 1_000,
		shutdownGraceMs: 10,
		...options,
	});
}

async function waitFor(predicate) {
	for (let attempt = 0; attempt < 50; attempt += 1) {
		if (predicate()) return;
		await new Promise((resolve) => setTimeout(resolve, 2));
	}
	assert.fail("Pi RPC fixture did not reach the expected state");
}

test("Pi RPC stays running after agent_end and settles only on agent_settled", async () => {
	const { child, writes } = fakeChild();
	const supervisor = supervisorFor(child);
	supervisor.state = "ready";
	const prompt = "line one\u2028line two\u2029end";
	let receivedText;
	supervisor.once("message_update", (record) => { receivedText = record.text; });
	const resultPromise = supervisor.prompt(prompt);
	await waitFor(() => writes.length === 1);
	const command = JSON.parse(writes[0]);
	assert.equal(command.type, "prompt");
	assert.equal(command.message, prompt);
	child.stdout.write(`${JSON.stringify({ type: "response", id: command.id, success: true, data: { disposition: "accepted" } })}\n`);
	child.stdout.write(`${JSON.stringify({ type: "agent_end" })}\n`);
	assert.equal(supervisor.state, "running");

	const unicodeEvent = Buffer.from(`${JSON.stringify({ type: "message_update", text: prompt })}\n`);
	const separator = unicodeEvent.indexOf(Buffer.from("\u2028"));
	child.stdout.write(unicodeEvent.subarray(0, separator + 1));
	child.stdout.write(unicodeEvent.subarray(separator + 1));
	assert.equal(receivedText, prompt, "a UTF-8 code point split across chunks is preserved");

	child.stdout.write(`${JSON.stringify({ type: "agent_settled", aborted: false })}\n`);
	const result = await resultPromise;
	assert.equal(result.settled.type, "agent_settled");
	assert.equal(supervisor.state, "settled");
	child.finish();
});

test("malformed JSON rejects pending RPC commands and terminates the Pi process", async () => {
	const { child, writes, kills } = fakeChild();
	const supervisor = supervisorFor(child, { commandTimeoutMs: 5_000 });
	const protocolErrors = [];
	supervisor.on("protocol_error", (event) => protocolErrors.push(event));
	const command = supervisor.command("get_state");
	await waitFor(() => writes.length === 1);
	child.stdout.write("{not-json}\n");
	await assert.rejects(command, /JSON/);
	assert.equal(protocolErrors.length, 1);
	assert.equal(kills[0], "SIGTERM");
	assert.equal(supervisor.state, "failed");
	child.finish(143, "SIGTERM");
});

test("stdout EOF before agent_settled rejects the active prompt immediately", async () => {
	const { child, writes, kills } = fakeChild();
	const supervisor = supervisorFor(child, { settledTimeoutMs: 5_000 });
	supervisor.state = "ready";
	const prompt = supervisor.prompt("finish this task");
	await waitFor(() => writes.length === 1);
	const command = JSON.parse(writes[0]);
	child.stdout.write(`${JSON.stringify({ type: "response", id: command.id, success: true, data: { disposition: "accepted" } })}\n`);
	child.stdout.end();
	await assert.rejects(prompt, /stdout ended before the command or agent settled/);
	assert.equal(supervisor.state, "failed");
	assert.equal(kills[0], "SIGTERM");
	child.finish(143, "SIGTERM");
});

test("stdout stream errors reject the active prompt and stop Pi", async () => {
	const { child, writes, kills } = fakeChild();
	const supervisor = supervisorFor(child, { settledTimeoutMs: 5_000 });
	supervisor.state = "ready";
	const prompt = supervisor.prompt("finish this task");
	await waitFor(() => writes.length === 1);
	const command = JSON.parse(writes[0]);
	child.stdout.write(`${JSON.stringify({ type: "response", id: command.id, success: true, data: { disposition: "accepted" } })}\n`);
	child.stdout.emit("error", new Error("synthetic stdout failure"));
	await assert.rejects(prompt, /synthetic stdout failure/);
	assert.equal(supervisor.state, "failed");
	assert.equal(kills[0], "SIGTERM");
	child.finish(143, "SIGTERM");
});

test("default Pi tools remain read-only", () => {
	const args = buildPiArgs({ modelId: "bonsai-model", runDir: "/tmp/run", sessionId: "session" });
	const toolIndex = args.indexOf("--tools");
	assert.equal(args[toolIndex + 1], "read,grep,find,ls");
	assert.equal(args.includes("bash"), false);
	assert.equal(args.includes("write"), false);
});
