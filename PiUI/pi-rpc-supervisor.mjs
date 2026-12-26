import { EventEmitter, once } from "node:events";
import { spawn } from "node:child_process";
import { randomUUID } from "node:crypto";
import { StringDecoder } from "node:string_decoder";
import path from "node:path";

const READ_ONLY_TOOLS = "read,grep,find,ls";
// web_search / web_fetch / wiki_search come from the LFM3 search extension (2026-11-15); they exist only when that extension is passed.
// json_query comes from LFM3/agent-test/guard/json_tool.js (2026-11-18); it exists only when that extension is passed.
const ALLOWED_TOOLS = new Set(["read", "write", "edit", "bash", "grep", "find", "ls", "web_search", "web_fetch", "wiki_search", "wiki_read", "json_query"]);
const MAX_RECORD_BYTES = 8 * 1024 * 1024;

function normalizeTools(tools) {
	if (typeof tools !== "string" || !tools) throw new Error("tools must be a non-empty comma-separated allowlist");
	const names = tools.split(",");
	if (names.some((name) => !name || name.trim() !== name || !ALLOWED_TOOLS.has(name))) {
		throw new Error("tools contains an unsupported or malformed tool name");
	}
	if (new Set(names).size !== names.length) throw new Error("tools must not contain duplicates");
	return names.join(",");
}

export function buildPiArgs({ modelId, provider = "bonsai-mlx", runDir, sessionId, name, tools = READ_ONLY_TOOLS, thinkingLevel = null, extensions = [], systemPrompt = null }) {
	if (!modelId || !runDir || !sessionId) {
		throw new Error("modelId, runDir, and sessionId are required");
	}
	if (thinkingLevel !== null && !new Set(["off", "minimal", "low", "medium", "high", "xhigh", "max"]).has(thinkingLevel)) {
		throw new Error("thinkingLevel must be a supported Pi thinking level");
	}
	const toolAllowlist = normalizeTools(tools);
	const args = [
		"--mode", "rpc",
		"--provider", provider,
		"--model", modelId,
		"--tools", toolAllowlist,
		"--no-mcp",
		"--no-extensions",
		"--no-skills",
		"--session-dir", path.resolve(runDir),
		"--session-id", sessionId,
		"--name", name ?? `Grap:Ht3r ${sessionId}`,
	];
	if (thinkingLevel !== null) args.push("--thinking", thinkingLevel);
	// Explicit extensions still load with --no-extensions (checked 2026-11-15, LFM3/agent-test stage P); only these paths run.
	if (!Array.isArray(extensions) || extensions.some((e) => typeof e !== "string" || !path.isAbsolute(e))) throw new Error("extensions must be absolute paths");
	for (const extension of extensions) args.push("-e", extension);
	if (systemPrompt !== null) {
		if (typeof systemPrompt !== "string" || !systemPrompt.trim()) throw new Error("systemPrompt must be a non-empty string");
		args.push("--system-prompt", systemPrompt);
	}
	return args;
}

/**
 * Owns a single Pi RPC child process. The default is read-only tools without
 * an OS sandbox; a supplied profile launches Pi through sandbox-exec.
 */
export class PiRpcSupervisor extends EventEmitter {
	static async start({
		piBin = "pi",
		workspace,
		modelId,
		provider = "bonsai-mlx",
		runDir,
		sessionId = randomUUID(),
		name,
		tools = READ_ONLY_TOOLS,
		thinkingLevel = null,
		extensions = [],
		systemPrompt = null,
		sandboxProfile = null,
		env = {},
		startupTimeoutMs = 30_000,
		commandTimeoutMs = 30_000,
		settledTimeoutMs = 30 * 60_000,
		shutdownGraceMs = 5_000,
	} = {}) {
		if (!workspace || !modelId || !runDir) {
			throw new Error("workspace, modelId, and runDir are required");
		}
		const cwd = path.resolve(workspace);
		const args = buildPiArgs({ modelId, provider, runDir, sessionId, name, tools, thinkingLevel, extensions, systemPrompt });
		if (sandboxProfile !== null && (typeof sandboxProfile !== "string" || !path.isAbsolute(sandboxProfile))) {
			throw new Error("sandboxProfile must be an absolute path");
		}
		const sandboxed = sandboxProfile !== null;
		const executable = sandboxed ? "/usr/bin/sandbox-exec" : piBin;
		const spawnArgs = sandboxed ? ["-f", sandboxProfile, piBin, ...args] : args;
		const child = spawn(executable, spawnArgs, {
			cwd,
			shell: false,
			detached: sandboxed,
			stdio: ["pipe", "pipe", "pipe"],
			env: {
				...process.env,
				...env,
				PI_OFFLINE: "1",
				PI_TELEMETRY: "0",
			},
		});
		const supervisor = new PiRpcSupervisor(child, {
			cwd, args, executable, spawnArgs, sandboxed, sandboxProfile,
			provider, modelId, sessionId,
			startupTimeoutMs, commandTimeoutMs, settledTimeoutMs, shutdownGraceMs,
		});
		try {
			await supervisor.waitForSpawn();
			const state = await supervisor.command("get_state", {}, { timeoutMs: startupTimeoutMs });
			supervisor.initialState = state.data;
			supervisor.state = "ready";
			supervisor.emit("ready", state.data);
			return supervisor;
		} catch (error) {
			error.shutdown = await supervisor.close();
			throw error;
		}
	}

	constructor(child, options) {
		super();
		this.child = child;
		this.options = options;
		this.state = "starting";
		this.pending = new Map();
		this.decoder = new StringDecoder("utf8");
		this.stdoutBuffer = "";
		this.activePrompt = false;
		this.abortRequested = false;
		this.closed = false;
		this.exitInfo = null;

		child.stdout.on("data", (chunk) => this.consumeStdout(chunk));
		child.stdout.on("error", (error) => this.failProtocol(error));
		child.stdout.on("end", () => {
			const tail = this.decoder.end();
			if (tail) this.stdoutBuffer += tail;
			if (this.stdoutBuffer.length > 0) {
				this.failProtocol(new Error("Pi RPC stdout ended with an unterminated JSONL record"));
			} else if (this.pending.size > 0 || this.activePrompt) {
				this.failProtocol(new Error("Pi RPC stdout ended before the command or agent settled"));
			}
			this.emit("stdout_end");
		});
		child.stderr.on("data", (chunk) => this.emit("stderr", chunk.toString("utf8")));
		child.stderr.on("error", (error) => this.emit("process_error", error));
		child.stdin.on("error", (error) => this.failProtocol(error));
		child.on("error", (error) => {
			this.state = "failed";
			this.rejectPending(error);
			this.emit("process_error", error);
		});
		child.on("exit", (code, signal) => {
			this.closed = true;
			this.exitInfo = { code, signal };
			if (this.state !== "settled" && this.state !== "aborted" && this.state !== "failed") {
				this.state = code === 0 ? "interrupted" : "failed";
			}
			this.rejectPending(new Error(`Pi exited before responding (code=${code}, signal=${signal})`));
			this.emit("process_exit", this.exitInfo);
		});
		child.on("close", (code, signal) => {
			if (this.closed) return;
			this.closed = true;
			this.exitInfo = { code, signal };
			this.state = code === 0 ? "interrupted" : "failed";
			this.rejectPending(new Error(`Pi closed before exiting (code=${code}, signal=${signal})`));
			this.emit("process_exit", this.exitInfo);
		});
	}

	waitForSpawn() {
		return new Promise((resolve, reject) => {
			const timer = setTimeout(() => finish(new Error("Pi process startup timed out")), this.options.startupTimeoutMs);
			const onSpawn = () => finish(null);
			const onError = (error) => finish(error);
			const finish = (error) => {
				clearTimeout(timer);
				this.child.off("spawn", onSpawn);
				this.child.off("error", onError);
				error ? reject(error) : resolve();
			};
			this.child.once("spawn", onSpawn);
			this.child.once("error", onError);
		});
	}

	consumeStdout(chunk) {
		this.stdoutBuffer += this.decoder.write(chunk);
		if (Buffer.byteLength(this.stdoutBuffer, "utf8") > MAX_RECORD_BYTES && !this.stdoutBuffer.includes("\n")) {
			this.failProtocol(new Error(`Pi RPC record exceeded ${MAX_RECORD_BYTES} bytes`));
			return;
		}

		let newlineIndex;
		while ((newlineIndex = this.stdoutBuffer.indexOf("\n")) !== -1) {
			let line = this.stdoutBuffer.slice(0, newlineIndex);
			this.stdoutBuffer = this.stdoutBuffer.slice(newlineIndex + 1);
			if (line.endsWith("\r")) line = line.slice(0, -1);
			if (Buffer.byteLength(line, "utf8") > MAX_RECORD_BYTES) {
				this.failProtocol(new Error("Pi RPC record exceeded the size limit"), line);
				return;
			}
			if (!line) continue;
			try {
				this.consumeRecord(JSON.parse(line));
			} catch (error) {
				this.failProtocol(error, line);
				return;
			}
		}
	}

	failProtocol(error, line) {
		this.state = "failed";
		this.stdoutBuffer = "";
		this.emit("protocol_error", { ...(line === undefined ? {} : { line }), error });
		this.rejectPending(error);
		if (!this.closed) this.child.kill("SIGTERM");
	}

	consumeRecord(record) {
		if (!record || typeof record !== "object" || Array.isArray(record)) {
			throw new Error("Pi RPC record must be a JSON object");
		}
		if (record.type === "response" && typeof record.id === "string") {
			const pending = this.pending.get(record.id);
			if (pending) {
				this.pending.delete(record.id);
				clearTimeout(pending.timer);
				if (record.success) pending.resolve(record);
				else pending.reject(new Error(record.error ?? `Pi RPC ${record.command ?? "command"} failed`));
			}
		}
		if (record.type === "agent_settled") {
			this.state = this.abortRequested ? "aborted" : "settled";
			this.activePrompt = false;
			this.abortRequested = false;
		}
		this.emit("record", record);
		if (record.type) this.emit(record.type, record);
	}

	async command(type, fields = {}, { timeoutMs = this.options.commandTimeoutMs } = {}) {
		if (this.closed || this.child.stdin.destroyed) throw new Error("Pi RPC process is closed");
		const id = `piui-${randomUUID()}`;
		const payload = JSON.stringify({ ...fields, id, type }) + "\n";
		const response = new Promise((resolve, reject) => {
			const timer = setTimeout(() => {
				this.pending.delete(id);
				reject(new Error(`Pi RPC ${type} command timed out after ${timeoutMs}ms`));
			}, timeoutMs);
			this.pending.set(id, { resolve, reject, timer });
		});
		try {
			if (!this.child.stdin.write(payload)) await once(this.child.stdin, "drain");
		} catch (error) {
			const pending = this.pending.get(id);
			if (pending) {
				clearTimeout(pending.timer);
				this.pending.delete(id);
				pending.reject(error);
			}
		}
		return response;
	}

	async prompt(message, { timeoutMs = this.options.settledTimeoutMs } = {}) {
		if (this.activePrompt) throw new Error("A Pi prompt is already active");
		if (!["ready", "settled", "aborted"].includes(this.state)) {
			throw new Error(`Pi RPC is not ready for a prompt (state=${this.state})`);
		}
		if (typeof message !== "string" || !message.trim()) throw new Error("Prompt must be a non-empty string");
		this.activePrompt = true;
		this.state = "running";
		const settledWaiter = this.waitForSettled(timeoutMs);
		try {
			const response = await this.command("prompt", { message });
			const disposition = response.data?.disposition;
			if (disposition === "handled") {
				this.activePrompt = false;
				this.state = "ready";
				settledWaiter.cancel();
				return { response, settled: null, handled: true };
			}
			const settled = await settledWaiter.promise;
			return { response, settled, handled: false };
		} catch (error) {
			this.activePrompt = false;
			settledWaiter.cancel();
			if (!this.closed) this.state = "failed";
			throw error;
		}
	}

	waitForSettled(timeoutMs = this.options.settledTimeoutMs) {
		let onSettled;
		let onExit;
		let onStdoutEnd;
		let onProtocolError;
		let timer;
		let done = false;
		let resolvePromise;
		let rejectPromise;
		const cleanup = () => {
			clearTimeout(timer);
			this.off("agent_settled", onSettled);
			this.off("process_exit", onExit);
			this.off("stdout_end", onStdoutEnd);
			this.off("protocol_error", onProtocolError);
		};
		const promise = new Promise((resolve, reject) => {
			resolvePromise = resolve;
			rejectPromise = reject;
		});
		const finish = (callback, value) => {
			if (done) return;
			done = true;
			cleanup();
			callback(value);
		};
		onSettled = (record) => finish(resolvePromise, record);
		onExit = (info) => finish(rejectPromise, new Error(`Pi exited before agent_settled (code=${info.code}, signal=${info.signal})`));
		onStdoutEnd = () => finish(rejectPromise, new Error("Pi RPC stdout ended before agent_settled"));
		onProtocolError = ({ error }) => finish(rejectPromise, error);
		this.once("agent_settled", onSettled);
		this.once("process_exit", onExit);
		this.once("stdout_end", onStdoutEnd);
		this.once("protocol_error", onProtocolError);
		timer = setTimeout(() => finish(rejectPromise, new Error(`Pi run did not settle within ${timeoutMs}ms`)), timeoutMs);
		return {
			promise,
			cancel: () => finish(resolvePromise, null),
		};
	}

	async abort() {
		if (!this.activePrompt) return { requested: false, state: this.state };
		this.abortRequested = true;
		this.state = "abort_requested";
		const response = await this.command("abort");
		return { requested: true, confirmedStopped: false, response };
	}

	rejectPending(error) {
		for (const [id, pending] of this.pending) {
			clearTimeout(pending.timer);
			pending.reject(error);
			this.pending.delete(id);
		}
	}

	async close() {
		if (!this.closed) {
			this.child.stdin.end();
			await this.waitForExit(this.options.shutdownGraceMs);
		}
		if (!this.closed || this.processGroupAlive()) {
			this.signalProcess("SIGTERM");
			await Promise.all([
				this.waitForExit(this.options.shutdownGraceMs),
				this.waitForProcessGroupExit(this.options.shutdownGraceMs),
			]);
		}
		if (!this.closed || this.processGroupAlive()) {
			this.signalProcess("SIGKILL");
			await Promise.all([this.waitForExit(2_000), this.waitForProcessGroupExit(2_000)]);
		}
		const groupAlive = this.processGroupAlive();
		const confirmed = this.closed && !groupAlive;
		this.state = confirmed ? "closed" : "termination_unconfirmed";
		return { exit: this.exitInfo, confirmed, process_group_remaining: groupAlive };
	}

	signalProcess(signal) {
		try {
			if (this.options.sandboxed && Number.isInteger(this.child.pid)) process.kill(-this.child.pid, signal);
			else if (!this.closed) this.child.kill(signal);
		} catch (error) {
			if (error.code !== "ESRCH") throw error;
		}
	}

	processGroupAlive() {
		if (!this.options.sandboxed || !Number.isInteger(this.child.pid)) return !this.closed;
		try {
			process.kill(-this.child.pid, 0);
			return true;
		} catch (error) {
			if (error.code === "ESRCH") return false;
			return true;
		}
	}

	waitForProcessGroupExit(timeoutMs) {
		if (!this.options.sandboxed || !this.processGroupAlive()) return Promise.resolve();
		return new Promise((resolve) => {
			const deadline = Date.now() + timeoutMs;
			const poll = () => {
				if (!this.processGroupAlive() || Date.now() >= deadline) return resolve();
				setTimeout(poll, 50);
			};
			poll();
		});
	}

	waitForExit(timeoutMs) {
		if (this.closed) return Promise.resolve(this.exitInfo);
		return new Promise((resolve) => {
			let finished = false;
			const finish = () => {
				if (finished) return;
				finished = true;
				clearTimeout(timer);
				this.off("process_exit", onExit);
				resolve(this.exitInfo);
			};
			const onExit = () => finish();
			const timer = setTimeout(finish, timeoutMs);
			this.once("process_exit", onExit);
			if (this.closed) finish();
		});
	}
}
