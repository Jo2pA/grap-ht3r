import { createHash, randomBytes, randomUUID } from "node:crypto";
import { readFileSync } from "node:fs";
import { spawn, spawnSync } from "node:child_process";
import { homedir } from "node:os";
import { access, appendFile, chmod, copyFile, lstat, mkdir, open, readdir, readFile, rename, stat, writeFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { PiRpcSupervisor } from "./pi-rpc-supervisor.mjs";
import { createIsolatedFixture } from "./p1-workspace.mjs";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, "..");
const RUNS = path.join(ROOT, "bonsai", "runs");
const PI_AGENT_DIR = path.join(ROOT, "bonsai", "pi", "agent");
const P0_FIXTURE_WORKSPACE = path.join(HERE, "p0-fixture", "workspace");
const P0_VERIFIER = path.join(HERE, "p0-fixture", "verifier", "verify.py");
const MEMORY_MONITOR = path.join(ROOT, "scripts", "bonsai_memory_monitor.py");
const MEMORY_POLICY = JSON.parse(readFileSync(path.join(ROOT, "scripts", "piui-memory-policy.json"), "utf8"));
const MODEL_SERVER_SCRIPT = path.join(ROOT, "Bonsai2", "scripts", "start_mlx_server.sh");
const MODEL_SERVER_URL = "http://127.0.0.1:8081/v1/models";
const MODEL_SERVER_MODEL_ID = "/Users/YOU/Desktop/Void/Bonsai2/models/Ternary-Bonsai-2-27B-mlx-2bit";
const MODEL_PROVIDER = "bonsai-mlx";
const REQUESTED_BONSAI_HF_HOME = process.env.BONSAI_HF_HOME || path.join(ROOT, "Bonsai2", ".hf_cache");
const EXPANDED_BONSAI_HF_HOME = REQUESTED_BONSAI_HF_HOME === "~"
	? homedir()
	: REQUESTED_BONSAI_HF_HOME.startsWith("~/")
		? path.join(homedir(), REQUESTED_BONSAI_HF_HOME.slice(2))
		: REQUESTED_BONSAI_HF_HOME;
const BONSAI_HF_HOME = path.resolve(ROOT, EXPANDED_BONSAI_HF_HOME);
const PYTHON = process.env.PYTHON_BIN || "python3";
const PI_BIN = process.env.PI_BIN || "pi";
const MAX_BODY_BYTES = 64 * 1024;
const COLD_START_MIN_AVAILABLE_GIB = MEMORY_POLICY.coldStart.availableGiB;
const READ_ONLY_MIN_AVAILABLE_GIB = MEMORY_POLICY.taskStart.readOnlyGiB;
const P1_FIXTURE_MIN_AVAILABLE_GIB = MEMORY_POLICY.taskStart.p1FixtureGiB;
const MEMORY_PRESSURE_MIN_FREE_PERCENT = MEMORY_POLICY.coldStart.memoryPressureFreePercent;

function readHostMemory() {
	try {
		const vm = spawnSync("/usr/bin/vm_stat", [], { encoding: "utf8", timeout: 3_000, stdio: ["ignore", "pipe", "pipe"] });
		if (vm.status !== 0) throw new Error(vm.stderr.trim() || "vm_stat_failed");
		const pageSize = Number(vm.stdout.match(/page size of (\d+) bytes/)?.[1]);
		if (!Number.isFinite(pageSize) || pageSize <= 0) throw new Error("vm_stat_page_size_missing");
		const pages = ["free", "inactive", "speculative"].map((name) => {
			const value = Number(vm.stdout.match(new RegExp(`^Pages ${name}:\\s+(\\d+)\\.`, "m"))?.[1]);
			if (!Number.isFinite(value)) throw new Error(`vm_stat_${name}_missing`);
			return value;
		});
		const pressure = spawnSync("/usr/bin/memory_pressure", ["-Q"], { encoding: "utf8", timeout: 3_000, stdio: ["ignore", "pipe", "pipe"] });
		const freePercent = pressure.status === 0 ? Number(pressure.stdout.match(/memory free percentage:\s*(\d+)%/i)?.[1]) : NaN;
		return {
			status: "available",
			availableGiB: pages.reduce((sum, value) => sum + value, 0) * pageSize / 1024 ** 3,
			memoryPressureFreePercent: Number.isFinite(freePercent) ? freePercent : null,
			capturedAt: new Date().toISOString(),
			metric: "System-wide vm_stat free + inactive + speculative; not process RSS or model-only memory.",
			...(pressure.status === 0 && !Number.isFinite(freePercent) ? { memoryPressureStatus: "free_percentage_unavailable" } : {}),
		};
	} catch (error) {
		return { status: "unavailable", reason: error.message, capturedAt: new Date().toISOString() };
	}
}

function readPiVersion() {
	const result = spawnSync(PI_BIN, ["--version"], {
		encoding: "utf8", timeout: 3_000, stdio: ["ignore", "pipe", "ignore"],
		env: { ...process.env, PI_CODING_AGENT_DIR: PI_AGENT_DIR, PI_OFFLINE: "1", PI_SKIP_VERSION_CHECK: "1", PI_TELEMETRY: "0" },
	});
	return result.status === 0 ? result.stdout.trim() : "unknown";
}

function sendJson(response, status, body, extraHeaders = {}) {
	response.writeHead(status, {
		"Content-Type": "application/json; charset=utf-8",
		"Cache-Control": "no-store, max-age=0",
		"X-Content-Type-Options": "nosniff",
		...extraHeaders,
	});
	response.end(JSON.stringify(body));
}

async function readJson(request) {
	const chunks = [];
	let bytes = 0;
	for await (const chunk of request) {
		bytes += chunk.length;
		if (bytes > MAX_BODY_BYTES) throw Object.assign(new Error("request_too_large"), { status: 413 });
		chunks.push(chunk);
	}
	try {
		return JSON.parse(Buffer.concat(chunks).toString("utf8"));
	} catch {
		throw Object.assign(new Error("invalid_json"), { status: 400 });
	}
}

function safeWorkspace(value) {
	if (typeof value !== "string" || !path.isAbsolute(value)) {
		throw Object.assign(new Error("workspace_must_be_absolute"), { status: 400 });
	}
	return path.resolve(value);
}

function runIdNow() {
	const stamp = new Date().toISOString().replace(/[-:]/g, "").replace(/\.\d{3}Z$/, "Z");
	return `pi-${stamp}-${randomUUID().replaceAll("-", "").toUpperCase()}`;
}

export function createPiUiApp({ memoryReader = readHostMemory, maxEventHistory = 2_000, runsDir = RUNS } = {}) {
	if (!Number.isInteger(maxEventHistory) || maxEventHistory < 1) throw new Error("maxEventHistory must be a positive integer");
	if (typeof runsDir !== "string" || !path.isAbsolute(runsDir)) throw new Error("runsDir must be an absolute path");
	let active = null;
	const clients = new Set();
	let eventId = 0;
	const eventEpoch = randomUUID();
	const eventHistory = [];
	const MAX_EVENT_HISTORY = maxEventHistory;
	let modelServerStatus = "checking";
	let modelServerError = null;
	let modelServerChild = null;
	let modelServerStartPromise = null;
	let modelServerStartupOutput = "";
	let hostMemory = memoryReader();
	const hostMemoryTimer = setInterval(() => { hostMemory = memoryReader(); }, 5_000);
	hostMemoryTimer.unref?.();

	function memoryGateError({ coldStart = false, mode = "read-only" } = {}) {
		const current = memoryReader();
		hostMemory = current;
		if (current.status !== "available") {
			return Object.assign(new Error(`システム全体の使用可能メモリを測定できないため開始を保留しました: ${current.reason ?? "計測不可"}`), { status: 503 });
		}
		if (coldStart && current.availableGiB < COLD_START_MIN_AVAILABLE_GIB) {
			return Object.assign(new Error(`Bonsai 2の冷間起動を保留しました。使用可能メモリ推定 ${current.availableGiB.toFixed(2)} GiB は運用目安 ${COLD_START_MIN_AVAILABLE_GIB} GiB 未満です。アプリを閉じて回復を待ってください。`), { status: 503 });
		}
		if (coldStart && (current.memoryPressureFreePercent === null || current.memoryPressureFreePercent < MEMORY_PRESSURE_MIN_FREE_PERCENT)) {
			return Object.assign(new Error(`Bonsai 2の冷間起動を保留しました。memory_pressure free ${current.memoryPressureFreePercent === null ? "を測定できません" : `${current.memoryPressureFreePercent}%`}。運用目安は${MEMORY_PRESSURE_MIN_FREE_PERCENT}%以上です。`), { status: 503 });
		}
		const minForTask = mode === "p1-fixture" ? P1_FIXTURE_MIN_AVAILABLE_GIB : READ_ONLY_MIN_AVAILABLE_GIB;
		if (!coldStart && current.availableGiB < minForTask) {
			return Object.assign(new Error(`新しい${mode === "p1-fixture" ? "P1 fixture" : "読み取り専用"}Pi作業を保留しました。使用可能メモリ推定 ${current.availableGiB.toFixed(2)} GiB は開始目安 ${minForTask} GiB 未満です。回復後に再開してください。`), { status: 503 });
		}
		return null;
	}

	function validRunId(runId) {
		return typeof runId === "string" && /^pi-[A-Za-z0-9T_-]+$/.test(runId);
	}

	function isPiUiRun(record, runId) {
		return record?.run_id === runId
			&& new Set(["read-only", "p1-fixture"]).has(record.mode)
			&& typeof record.provider_configured === "string"
			&& Array.isArray(record.tasks);
	}

	async function loadRunRecord(runId) {
		if (!validRunId(runId)) throw Object.assign(new Error("invalid_run_id"), { status: 400 });
		const runDir = path.join(runsDir, runId);
		let directory;
		try { directory = await lstat(runDir); }
		catch { throw Object.assign(new Error("run_not_found"), { status: 404 }); }
		if (!directory.isDirectory() || directory.isSymbolicLink()) throw Object.assign(new Error("run_not_found"), { status: 404 });
		let record;
		try { record = JSON.parse(await readFile(path.join(runDir, "run.json"), "utf8")); }
		catch { throw Object.assign(new Error("run_record_unavailable"), { status: 409 }); }
		if (!isPiUiRun(record, runId)) throw Object.assign(new Error("piui_run_not_found"), { status: 404 });
		return { runDir, record };
	}

	async function piSessionFiles(runDir) {
		const sessionDir = path.join(runDir, "pi-session-data");
		let directory;
		try { directory = await lstat(sessionDir); }
		catch { return []; }
		if (!directory.isDirectory() || directory.isSymbolicLink()) return [];
		const entries = await readdir(sessionDir, { withFileTypes: true });
		const files = [];
		for (const entry of entries) {
			if (!entry.isFile() || entry.isSymbolicLink() || !entry.name.endsWith(".jsonl")) continue;
			const filePath = path.join(sessionDir, entry.name);
			const fileInfo = await lstat(filePath);
			if (fileInfo.isFile() && !fileInfo.isSymbolicLink()) files.push(filePath);
		}
		return files;
	}

	async function readPiSessionHeader(sessionFile) {
		const handle = await open(sessionFile, "r");
		try {
			const buffer = Buffer.alloc(64 * 1024);
			const { bytesRead } = await handle.read(buffer, 0, buffer.length, 0);
			const end = buffer.subarray(0, bytesRead).indexOf(0x0a);
			if (end < 0) throw new Error("Pi session header is missing or too large");
			const header = JSON.parse(buffer.subarray(0, end).toString("utf8"));
			if (header.type !== "session" || typeof header.id !== "string" || typeof header.cwd !== "string") {
				throw new Error("Pi session header is invalid");
			}
			return header;
		} finally {
			await handle.close();
		}
	}

	async function resumableSession(runId, loaded = null) {
		const { runDir, record } = loaded ?? await loadRunRecord(runId);
		if (record.mode !== "read-only" || record.workspace !== record.source_workspace || !path.isAbsolute(record.source_workspace ?? "")) return null;
		if (!new Set(["ready", "settled", "aborted", "interrupted", "failed"]).has(record.status)) return null;
		try {
			if (!(await stat(record.source_workspace)).isDirectory()) return null;
		} catch { return null; }
		const files = await piSessionFiles(runDir);
		if (files.length !== 1) return null;
		const sessionId = record.session_id ?? runId;
		try {
			const header = await readPiSessionHeader(files[0]);
			if (header.id !== sessionId || header.cwd !== record.workspace) return null;
		} catch { return null; }
		return { sessionId, sessionFile: files[0] };
	}

	async function listRunHistory() {
		let entries;
		try { entries = await readdir(runsDir, { withFileTypes: true }); }
		catch (error) { if (error.code === "ENOENT") return []; throw error; }
		const candidateIds = entries
			.filter((entry) => entry.isDirectory() && !entry.isSymbolicLink() && validRunId(entry.name))
			.map((entry) => entry.name)
			.sort()
			.slice(-200);
		const runs = await Promise.all(candidateIds.map(async (runId) => {
			try {
				const loaded = await loadRunRecord(runId);
				const { record } = loaded;
				return {
					run_id: runId,
					started_at: record.started_at ?? null,
					finished_at: record.finished_at ?? null,
					status: record.status ?? "unknown",
					mode: record.mode ?? "unknown",
					workspace: record.source_workspace ?? record.workspace ?? null,
					provider: record.model_identity?.observed?.provider ?? record.provider_configured ?? null,
					model_name: record.model_identity?.actual_model_name ?? record.model_name_configured ?? null,
					model_id: record.model_identity?.observed?.id ?? record.model_id_configured ?? null,
					task_count: Array.isArray(record.tasks) ? record.tasks.length : 0,
					resumable: Boolean(await resumableSession(runId, loaded)),
				};
			} catch { return null; }
		}));
		return runs.filter(Boolean).sort((a, b) => String(b.started_at ?? "").localeCompare(String(a.started_at ?? "")));
	}

	async function readRunHistory(runId) {
		const loaded = await loadRunRecord(runId);
		const { runDir, record } = loaded;
		async function readJsonLines(name) {
			try {
				const filePath = path.join(runDir, name);
				const fileInfo = await lstat(filePath);
				if (!fileInfo.isFile() || fileInfo.isSymbolicLink()) throw new Error("not_a_regular_file");
				if (fileInfo.size > 8 * 1024 * 1024) throw new Error("history_file_too_large");
				const content = await readFile(filePath, "utf8");
				return content.split(/\r?\n/).filter(Boolean).map((line) => JSON.parse(line));
			} catch (error) {
				if (error.code === "ENOENT") return null;
				throw error;
			}
		}
		const [conversation, events] = await Promise.all([readJsonLines("conversation.jsonl"), readJsonLines("events.jsonl")]);
		const transcript = [];
		let order = 0;
		for (const message of conversation ?? []) {
			if (message.role === "user" && typeof message.content === "string") {
				transcript.push({ timestamp: message.timestamp ?? null, order: order++, role: "user", content: message.content });
			}
		}
		for (const event of events ?? []) {
			const item = event.record;
			if (!item || typeof item !== "object") continue;
			if (item.type === "message_update" && item.assistantMessageEvent?.type === "text_delta" && typeof item.assistantMessageEvent.delta === "string") {
				transcript.push({ timestamp: event.timestamp ?? null, order: order++, role: "assistant", content: item.assistantMessageEvent.delta });
			} else if (item.type === "tool_execution_start") {
				transcript.push({ timestamp: event.timestamp ?? null, order: order++, role: "tool", content: String(item.toolName ?? item.toolCall?.name ?? "tool") });
			} else if (item.type === "agent_end") {
				transcript.push({ timestamp: event.timestamp ?? null, order: order++, role: "status", content: "応答生成を終了" });
			} else if (item.type === "agent_settled") {
				transcript.push({ timestamp: event.timestamp ?? null, order: order++, role: "status", content: item.aborted ? "処理を中断" : "Pi処理完了" });
			}
		}
		transcript.sort((a, b) => String(a.timestamp ?? "").localeCompare(String(b.timestamp ?? "")) || a.order - b.order);
		const grouped = [];
		for (const item of transcript.slice(-2_000)) {
			const previous = grouped.at(-1);
			if (item.role === "assistant" && previous?.role === "assistant") previous.content += item.content;
			else grouped.push({ role: item.role, content: item.content, timestamp: item.timestamp });
		}
		return {
			run: {
				run_id: record.run_id ?? runId,
				started_at: record.started_at ?? null,
				finished_at: record.finished_at ?? null,
				status: record.status ?? "unknown",
				mode: record.mode ?? "unknown",
				workspace: record.source_workspace ?? record.workspace ?? null,
				provider: record.model_identity?.observed?.provider ?? record.provider_configured ?? null,
				model_name: record.model_identity?.actual_model_name ?? record.model_name_configured ?? null,
				model_id: record.model_identity?.observed?.id ?? record.model_id_configured ?? null,
				pi_version: record.pi_version ?? null,
				memory_usage: record.memory_usage ?? null,
				tasks: record.tasks ?? [],
			},
			transcript: grouped,
			evidence: { conversation: conversation === null ? "unavailable" : "available", events: events === null ? "unavailable" : "available" },
			resumable: Boolean(await resumableSession(runId, loaded)),
		};
	}

	function broadcast(event) {
		const id = `${eventEpoch}:${++eventId}`;
		const frame = `id: ${id}\ndata: ${JSON.stringify(event)}\n\n`;
		eventHistory.push({ id, sequence: eventId, frame });
		if (eventHistory.length > MAX_EVENT_HISTORY) eventHistory.shift();
		for (const response of clients) {
			if (!response.write(frame)) {
				clients.delete(response);
				response.destroy();
			}
		}
	}

	function publicModelServer() {
		return { status: modelServerStatus, error: modelServerError, modelName: "Bonsai 2 27B MLX" };
	}

	async function probeModelServer() {
		try {
			const response = await fetch(MODEL_SERVER_URL, { signal: AbortSignal.timeout(2_000), cache: "no-store" });
			if (!response.ok) return { status: "stopped" };
			const body = await response.json();
			const models = Array.isArray(body.data) ? body.data : [];
			return models.some((model) => model.id === MODEL_SERVER_MODEL_ID)
				? { status: "available" }
				: { status: "model_mismatch" };
		} catch {
			return { status: "stopped" };
		}
	}

	async function refreshModelServer() {
		if (modelServerStartPromise) return;
		const probe = await probeModelServer();
		if (probe.status === "available" || probe.status === "model_mismatch") {
			modelServerStatus = probe.status;
			modelServerError = probe.status === "model_mismatch" ? "8081番で別のモデルが応答しています。" : null;
		} else if (modelServerChild && modelServerChild.exitCode === null && modelServerStatus !== "error") {
			modelServerStatus = "starting";
		} else if (!modelServerChild || modelServerChild.exitCode !== null) {
			if (modelServerStatus !== "error") {
				modelServerStatus = probe.status;
				if (probe.status !== "error") modelServerError = null;
			}
		}
		broadcast({ kind: "model_server", data: publicModelServer() });
	}

	async function startModelServer() {
		if (modelServerStartPromise) return { status: modelServerStatus };
		const existing = await probeModelServer();
		if (existing.status === "available" || existing.status === "model_mismatch") {
			modelServerStatus = existing.status;
			modelServerError = existing.status === "model_mismatch" ? "8081番で別のモデルが応答しています。" : null;
			broadcast({ kind: "model_server", data: publicModelServer() });
			return publicModelServer();
		}
		if (modelServerChild && modelServerChild.exitCode === null) return publicModelServer();
		const memoryError = memoryGateError({ coldStart: true });
		if (memoryError) {
			modelServerStatus = "error";
			modelServerError = memoryError.message;
			broadcast({ kind: "model_server", data: publicModelServer() });
			throw memoryError;
		}

		modelServerStatus = "starting";
		modelServerError = null;
		modelServerStartupOutput = "";
		broadcast({ kind: "model_server", data: publicModelServer() });
		const child = spawn(MODEL_SERVER_SCRIPT, [], {
			cwd: path.join(ROOT, "Bonsai2"),
			shell: false,
			stdio: ["ignore", "ignore", "pipe"],
			env: {
				...process.env,
				BONSAI_FAMILY: "bonsai2",
				BONSAI_MODEL: "27B",
				PORT: "8081",
				BONSAI_HF_HOME,
			},
		});
		modelServerChild = child;
		child.stderr.on("data", (chunk) => {
			process.stderr.write(chunk);
			const safeText = chunk.toString("utf8")
				.replace(/\u001b\[[0-?]*[ -/]*[@-~]/g, "")
				.replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f]/g, "");
			modelServerStartupOutput = `${modelServerStartupOutput}${safeText}`.slice(-4_000);
		});
		const startupDetail = () => modelServerStartupOutput.trim().split("\n").slice(-8).join(" ").slice(-1_200);
		child.on("error", (error) => {
			modelServerStatus = "error";
			modelServerError = `起動できませんでした: ${error.message}${startupDetail() ? ` / ${startupDetail()}` : ""}`;
			modelServerChild = null;
			broadcast({ kind: "model_server", data: publicModelServer() });
		});
		child.on("exit", (code, signal) => {
			if (modelServerChild === child) {
				modelServerChild = null;
				if (modelServerStatus === "starting") {
					modelServerStatus = "error";
					modelServerError = `起動プロセスが終了しました (code=${code ?? "null"}, signal=${signal ?? "none"})${startupDetail() ? ` / ${startupDetail()}` : ""}`;
				}
				broadcast({ kind: "model_server", data: publicModelServer() });
			}
		});
		modelServerStartPromise = (async () => {
			const deadline = Date.now() + 10 * 60_000;
			while (Date.now() < deadline && child.exitCode === null) {
				const probe = await probeModelServer();
				if (probe.status === "available" || probe.status === "model_mismatch") {
					modelServerStatus = probe.status;
					modelServerError = probe.status === "model_mismatch" ? "8081番で別のモデルが応答しています。" : null;
					broadcast({ kind: "model_server", data: publicModelServer() });
					return;
				}
				await new Promise((resolve) => setTimeout(resolve, 1_000));
			}
			if (child.exitCode === null) {
				modelServerStatus = "error";
				modelServerError = `10分以内にモデルサーバーが応答しませんでした。${startupDetail() ? ` ${startupDetail()}` : ""}`;
				broadcast({ kind: "model_server", data: publicModelServer() });
			}
		})().finally(() => { modelServerStartPromise = null; });
		return publicModelServer();
	}

	async function stopManagedModelServer() {
		const child = modelServerChild;
		if (!child || child.exitCode !== null) return;
		child.kill("SIGTERM");
		await Promise.race([
			new Promise((resolve) => child.once("exit", resolve)),
			new Promise((resolve) => setTimeout(resolve, 8_000)),
		]);
		if (child.exitCode === null) child.kill("SIGKILL");
	}

	function publicState() {
		if (!active) return { connected: false, status: "未接続", model: null, memory: null, hostMemory, modelServer: publicModelServer() };
		const memory = active.memory ? {
			...active.memory,
			initialGiB: active.memory.initial_available_bytes_estimate == null ? null : active.memory.initial_available_bytes_estimate / 1024 ** 3,
			currentGiB: active.memory.current_available_bytes_estimate == null ? null : active.memory.current_available_bytes_estimate / 1024 ** 3,
			minimumGiB: active.memory.minimum_available_bytes_estimate == null ? null : active.memory.minimum_available_bytes_estimate / 1024 ** 3,
			dropGiB: active.memory.available_memory_drop_gib ?? null,
		} : null;
		return {
			connected: !active.closed,
			status: active.status,
			runId: active.runId,
			workspace: active.workspace,
			mode: active.mode,
			model: active.model,
			memory,
			hostMemory,
			modelServer: publicModelServer(),
			p1Result: active.record.p1_result ?? null,
		};
	}

	async function persistRun(session = active) {
		if (!session) return;
		const target = path.join(session.runDir, "run.json");
		const temporary = `${target}.${randomUUID()}.tmp`;
		const previous = session.persistQueue ?? Promise.resolve();
		session.persistQueue = previous.catch(() => {}).then(async () => {
			await writeFile(temporary, `${JSON.stringify(session.record, null, 2)}\n`, { mode: 0o600 });
			await rename(temporary, target);
		});
		return session.persistQueue;
	}

	async function finalizeSession(session, status, details = {}) {
		if (session.finalizePromise) return session.finalizePromise;
		session.finalizePromise = (async () => {
			clearInterval(session.memoryTimer);
			session.closed = true;
			session.status = status;
			session.record.status = status;
			Object.assign(session.record, details);
			await stopMemoryMonitor(session.sampler);
			session.memory = await summarizeMemory(session.sampler);
			session.record.memory_usage = session.memory;
			session.record.finished_at = session.record.finished_at ?? new Date().toISOString();
			const runningTask = session.record.tasks.findLast((task) => task.status === "running");
			if (runningTask) {
				runningTask.status = status === "aborted" ? "aborted" : status === "settled" ? "settled" : "interrupted";
				runningTask.finished_at = session.record.finished_at;
			}
			await persistRun(session);
			broadcast({ kind: "state", data: publicState() });
		})();
		return session.finalizePromise;
	}

	async function finalizeP1Run(session, { agentStatus = "failed", error = null } = {}) {
		if (session.p1FinalizePromise) return session.p1FinalizePromise;
		session.p1FinalizePromise = (async () => {
			session.status = "verifying";
			session.record.status = "verifying";
			broadcast({ kind: "state", data: publicState() });
			let shutdown = session.pendingShutdown ?? { confirmed: true, exit: null, process_group_remaining: false };
			let changes = null;
			let verifier = { status: "not_run", reason: "Pi termination is unconfirmed" };
			let cleanup = { confirmed: false, detached: false, reason: "process_group_unconfirmed" };
			try {
				if (!session.supervisor && session.supervisorStartPromise) {
					try { session.supervisor = await session.supervisorStartPromise; }
					catch (startError) { session.pendingShutdown = startError.shutdown ?? { confirmed: false, exit: null, process_group_remaining: true }; }
				}
				if (session.supervisor) shutdown = await session.supervisor.close();
				else if (session.pendingShutdown) shutdown = session.pendingShutdown;
			if (session.eventWriteQueue) await session.eventWriteQueue;
				if (shutdown.confirmed && session.isolatedWorkspace) {
					try { changes = await session.isolatedWorkspace.captureChanges(); }
					catch (captureError) { changes = { status: "failed", error: captureError.message }; }
					try { verifier = await session.isolatedWorkspace.verify(); }
				catch (verifyError) { verifier = { status: "failed", error: verifyError.message }; }
					try { cleanup = await session.isolatedWorkspace.cleanup(); }
					catch (cleanupError) { cleanup = { confirmed: false, detached: false, error: cleanupError.message }; }
				}
				const finalStatus = !shutdown.confirmed
					? "termination_unconfirmed"
					: !changes || changes.status === "failed"
						? "evidence_failed"
						: !cleanup.confirmed
							? "cleanup_pending"
							: agentStatus === "aborted"
								? "aborted"
								: agentStatus === "timeout"
									? "timeout"
									: error
										? "failed"
										: verifier.status === "passed"
											? "settled"
											: "verifier_failed";
				session.record.p1_result = {
					agent_status: agentStatus,
					pi_test: session.record.pi_test ?? { status: "not_observed" },
					process_shutdown: shutdown,
					git_changes: changes,
					independent_verifier: verifier,
					workspace_cleanup: cleanup,
					status: finalStatus,
				};
				if (error) session.record.error = error.message;
				await finalizeSession(session, finalStatus, { pi_exit: shutdown.exit });
				broadcast({ kind: "run_result", data: session.record.p1_result });
				return session.record.p1_result;
			} catch (finalizeError) {
				session.record.p1_result = {
					agent_status: agentStatus,
					pi_test: session.record.pi_test ?? { status: "not_observed" },
					process_shutdown: shutdown,
					git_changes: changes,
					independent_verifier: verifier,
					workspace_cleanup: cleanup,
					status: "failed",
					error: finalizeError.message,
				};
				await finalizeSession(session, "failed", { error: finalizeError.message, pi_exit: shutdown.exit });
				broadcast({ kind: "run_result", data: session.record.p1_result });
				return session.record.p1_result;
			}
		})();
		return session.p1FinalizePromise;
	}

	async function readModelConfig() {
		const config = JSON.parse(await readFile(path.join(PI_AGENT_DIR, "models.json"), "utf8"));
		const provider = config.providers?.[MODEL_PROVIDER];
		const model = provider?.models?.[0];
		if (!provider?.baseUrl || !model?.id) throw new Error("bonsai-mlx provider/model configuration is incomplete");
		const endpoint = new URL(provider.baseUrl);
		if (endpoint.protocol !== "http:" || !["127.0.0.1", "localhost", "::1"].includes(endpoint.hostname)) {
			throw new Error("Grap:Ht3r requires a loopback HTTP model endpoint");
		}
		return { endpoint: provider.baseUrl, provider: MODEL_PROVIDER, modelId: model.id, modelName: model.name ?? "未確認" };
	}

	async function waitForFile(filePath, timeoutMs) {
		const end = Date.now() + timeoutMs;
		while (Date.now() < end) {
			try { await access(filePath); return true; } catch { await new Promise((resolve) => setTimeout(resolve, 50)); }
		}
		return false;
	}

	async function startMemoryMonitor(runDir) {
		const output = path.join(runDir, "memory-samples.jsonl");
		const ready = path.join(runDir, "memory-monitor.ready");
		const log = await import("node:fs").then(({ createWriteStream }) => createWriteStream(path.join(runDir, "memory-monitor.log"), { flags: "a" }));
		const child = spawn(PYTHON, [MEMORY_MONITOR, "--output", output, "--ready-file", ready, "--interval", "1"], {
			cwd: ROOT, shell: false, stdio: ["ignore", "ignore", "pipe"],
			env: { ...process.env, PI_OFFLINE: "1" },
		});
		let spawnError = null;
		child.on("error", (error) => { spawnError = error; });
		log.on("error", () => {});
		child.stderr.pipe(log);
		if (!await waitForFile(ready, 3_000)) {
			if (child.exitCode === null) child.kill("SIGTERM");
			log.end();
			return { child: null, output, error: spawnError?.message ?? "memory_sampler_not_ready" };
		}
		return { child, output, log, error: null };
	}

	async function summarizeMemory(sampler) {
		if (!sampler?.output) return { status: "unavailable", reason: sampler?.error ?? "not_started" };
		let rows = [];
		try {
			rows = (await readFile(sampler.output, "utf8")).split("\n").filter(Boolean).map((line) => JSON.parse(line));
		} catch (error) {
			return { status: "unavailable", reason: error.message };
		}
		const valid = rows.filter((row) => Number.isFinite(row.available_bytes_estimate));
		if (!valid.length) return { status: "unavailable", sample_count: rows.length, samples_file: "memory-samples.jsonl" };
		const initial = valid.find((row) => row.sample_index === 0);
		const current = valid.at(-1);
		const minimum = valid.reduce((min, row) => row.available_bytes_estimate < min.available_bytes_estimate ? row : min);
		const result = {
			status: initial ? "recorded" : "partial",
			metric: "vm_stat free + inactive + speculative pages",
			definition: "System-wide estimate; not process RSS or model-only memory.",
			initial_timestamp: initial?.timestamp ?? null,
			initial_available_bytes_estimate: initial?.available_bytes_estimate ?? null,
			current_timestamp: current.timestamp,
			current_available_bytes_estimate: current.available_bytes_estimate,
			minimum_timestamp: minimum.timestamp,
			minimum_available_bytes_estimate: minimum.available_bytes_estimate,
			available_memory_drop_bytes: initial ? initial.available_bytes_estimate - minimum.available_bytes_estimate : null,
			valid_sample_count: valid.length,
			samples_file: "memory-samples.jsonl",
		};
		result.minimum_available_gib = Number((minimum.available_bytes_estimate / 1024 ** 3).toFixed(3));
		if (initial) result.available_memory_drop_gib = Number((result.available_memory_drop_bytes / 1024 ** 3).toFixed(3));
		return result;
	}

	async function stopMemoryMonitor(sampler) {
		if (!sampler?.child) return;
		if (sampler.child.exitCode === null) {
			sampler.child.kill("SIGTERM");
			await Promise.race([
				new Promise((resolve) => sampler.child.once("exit", resolve)),
				new Promise((resolve) => setTimeout(resolve, 3_000)),
			]);
		}
		sampler.log?.end();
	}

	async function startSession(workspaceValue, mode = "read-only", resume = null) {
		if (active && !active.closed) return publicState();
		if (!new Set(["read-only", "p1-fixture"]).has(mode)) throw Object.assign(new Error("unsupported_run_mode"), { status: 400 });
		const sourceWorkspace = safeWorkspace(workspaceValue);
		if (mode === "p1-fixture" && sourceWorkspace !== path.resolve(P0_FIXTURE_WORKSPACE)) {
			throw Object.assign(new Error("P1 accepts only the fixed P0 fixture"), { status: 400 });
		}
		if (!(await stat(sourceWorkspace)).isDirectory()) throw Object.assign(new Error("workspace_not_directory"), { status: 400 });
		const config = await readModelConfig();
		const modelResponse = await fetch(`${config.endpoint.replace(/\/$/, "")}/models`, { signal: AbortSignal.timeout(3_000) }).catch(() => null);
		if (!modelResponse?.ok) throw Object.assign(new Error("Bonsai 2 server is not ready on the configured local endpoint"), { status: 503 });
		const memoryError = memoryGateError({ mode });
		if (memoryError) throw memoryError;

		const runId = runIdNow();
		const runDir = path.join(runsDir, runId);
		await mkdir(runDir, { recursive: false, mode: 0o700 });
		const sessionDir = path.join(runDir, "pi-session-data");
		await mkdir(sessionDir, { recursive: false, mode: 0o700 });
		if (resume) {
			const resumedFile = path.join(sessionDir, path.basename(resume.sessionFile));
			try {
				await copyFile(resume.sessionFile, resumedFile);
				await chmod(resumedFile, 0o600);
			} catch (error) {
				await writeFile(path.join(runDir, "run.json"), `${JSON.stringify({ run_id: runId, session_id: resume.sessionId, resumed_from_run_id: resume.parentRunId, mode, source_workspace: sourceWorkspace, status: "failed_setup", error: `session_copy_failed: ${error.message}`, started_at: new Date().toISOString() }, null, 2)}\n`, { mode: 0o600 });
				throw error;
			}
		}
		let isolatedWorkspace = null;
		if (mode === "p1-fixture") {
			try {
				isolatedWorkspace = await createIsolatedFixture({
					runId, runDir, sessionDir,
					fixtureRoot: sourceWorkspace,
					verifierPath: P0_VERIFIER,
				});
			} catch (error) {
				await writeFile(path.join(runDir, "run.json"), `${JSON.stringify({ run_id: runId, mode, source_workspace: sourceWorkspace, status: "failed_setup", error: error.message, started_at: new Date().toISOString() }, null, 2)}\n`, { mode: 0o600 });
				throw error;
			}
		}
		const workspace = isolatedWorkspace?.workspace ?? sourceWorkspace;
		const piVersion = readPiVersion();
		const sampler = await startMemoryMonitor(runDir).catch((error) => ({ child: null, output: null, error: error.message }));
		const toolAllowlist = mode === "p1-fixture" ? ["read", "write", "edit", "bash", "grep", "find", "ls"] : ["read", "grep", "find", "ls"];
		const record = {
			run_id: runId,
			session_id: resume?.sessionId ?? runId,
			...(resume ? { resumed_from_run_id: resume.parentRunId } : {}),
			started_at: new Date().toISOString(),
			mode,
			workspace,
			source_workspace: sourceWorkspace,
			provider_configured: config.provider,
			provider_endpoint: config.endpoint,
			server_hf_home_configured: BONSAI_HF_HOME,
			server_hf_home_status: modelServerChild && modelServerChild.exitCode === null
				? "piui_managed_server"
				: "preexisting_server_environment_unverified",
			model_name_configured: config.modelName,
			model_id_configured: config.modelId,
			pi_version: piVersion,
			model_identity: { status: "not_observed", configured_provider: config.provider, configured_model_name: config.modelName, configured_model_id: config.modelId, observed: null },
			status: "starting",
			tool_allowlist: toolAllowlist,
			...(mode === "p1-fixture" ? { pi_test: { status: "not_observed" } } : {}),
			mcp_enabled: false,
			extensions_enabled: false,
			os_enforced_workspace_confinement: mode === "p1-fixture"
				? "limited sandbox-exec write/network profile for fixed fixture; read boundary not established"
				: "not established; Pi tools run with the user's OS permissions",
			...(isolatedWorkspace ? {
				workspace_git_head: isolatedWorkspace.gitHead,
				fixture_source_sha256: isolatedWorkspace.fixtureSourceSha256,
				workspace_devices: isolatedWorkspace.devices,
				sandbox_profile: path.relative(runDir, isolatedWorkspace.sandboxProfile),
				verifier_path: P0_VERIFIER,
				verifier_sha256_expected: isolatedWorkspace.verifierHash,
				pre_run_independent_verifier: isolatedWorkspace.baselineVerifier,
			} : {}),
			tasks: [],
		};
		active = { runId, runDir, workspace, sourceWorkspace, mode, isolatedWorkspace, status: "starting", closed: false, model: { configuredName: config.modelName, observed: null, identityStatus: "not_observed" }, memory: null, config, sampler, record, supervisor: null, taskStarted: false };
		await persistRun();
		active.memory = await summarizeMemory(sampler);
		active.memoryTimer = setInterval(async () => {
			if (!active || active.runId !== runId) return;
			active.memory = await summarizeMemory(active.sampler);
			broadcast({ kind: "state", data: publicState() });
		}, 5_000);

		try {
			const supervisorStartPromise = PiRpcSupervisor.start({
				piBin: PI_BIN,
				workspace,
				modelId: config.modelId,
				provider: config.provider,
				runDir: sessionDir,
				sessionId: resume?.sessionId ?? runId,
				name: `Grap:Ht3r ${runId}`,
				tools: toolAllowlist.join(","),
				thinkingLevel: mode === "p1-fixture" ? "off" : null,
				sandboxProfile: isolatedWorkspace?.sandboxProfile ?? null,
				settledTimeoutMs: mode === "p1-fixture" ? 900_000 : 30 * 60_000,
				env: {
					PI_CODING_AGENT_DIR: PI_AGENT_DIR,
				...(isolatedWorkspace ? { TMPDIR: path.join(workspace, ".tmp"), PYTHONDONTWRITEBYTECODE: "1" } : {}),
				},
			});
			active.supervisorStartPromise = supervisorStartPromise;
			const supervisor = await supervisorStartPromise;
			const session = active;
			session.toolStarts = new Map();
			session.supervisor = supervisor;
			session.record.pi_args = supervisor.options.args;
			session.record.pi_thinking_level = mode === "p1-fixture" ? "off" : "Pi default";
			session.record.pi_launch = {
				executable: supervisor.options.executable,
				spawn_args: supervisor.options.spawnArgs,
				sandboxed: supervisor.options.sandboxed,
			};
			const observed = supervisor.initialState?.model ?? null;
			const observedInfo = observed ? { provider: observed.provider, id: observed.id, name: observed.name } : null;
			const identityStatus = observedInfo && observedInfo.provider === config.provider && observedInfo.id === config.modelId ? "matched" : (observedInfo ? "mismatch" : "not_observed");
			session.model = { configuredName: config.modelName, observed: observedInfo, identityStatus };
			session.status = "ready";
			session.record.model_identity = { ...session.record.model_identity, observed: observedInfo, status: identityStatus, actual_model_name: observedInfo?.name ?? null };
			session.record.status = "ready";
			await persistRun();
			supervisor.on("record", (record) => {
				const line = `${JSON.stringify({ timestamp: new Date().toISOString(), record })}\n`;
				session.eventWriteQueue = (session.eventWriteQueue ?? Promise.resolve())
					.then(() => appendFile(path.join(session.runDir, "events.jsonl"), line))
					.catch((error) => { session.record.event_log_error = error.message; broadcast({ kind: "error", text: error.message }); });
				if (record.type === "message_update") {
					const update = record.assistantMessageEvent;
					if (update?.type === "text_delta") broadcast({ kind: "text", text: update.delta });
				} else if (record.type === "tool_execution_start") {
					broadcast({ kind: "tool", text: record.toolName ?? record.toolCall?.name ?? "tool started" });
					if (record.toolCallId) session.toolStarts.set(record.toolCallId, { toolName: record.toolName, args: record.args });
				} else if (record.type === "tool_execution_end") {
					const started = session.toolStarts.get(record.toolCallId);
					session.toolStarts.delete(record.toolCallId);
					if (session.mode === "p1-fixture" && (record.toolName ?? started?.toolName) === "bash") {
						const command = record.args?.command ?? started?.args?.command ?? "";
						const outputText = (record.result?.content ?? []).filter((part) => part.type === "text").map((part) => part.text).join("\n");
						const expectedCommand = `python3 -B ${P0_VERIFIER} ${session.workspace}/calculator.py`;
						if (command.trim() === expectedCommand) {
							let parsed = null;
						try { parsed = JSON.parse(outputText.trim()); } catch {}
							session.record.pi_test = {
								status: !record.isError && parsed?.passed === true ? "passed" : "failed",
								command,
								is_error: Boolean(record.isError),
								output: outputText.slice(0, 16_384),
								parsed_result: parsed,
							};
							persistRun(session).catch((error) => broadcast({ kind: "error", text: error.message }));
						}
					}
				} else if (record.type === "agent_end") {
					broadcast({ kind: "agent_end" });
				} else if (record.type === "agent_settled") {
					session.status = session.mode === "p1-fixture" ? "verifying" : (record.aborted ? "aborted" : "settled");
					session.record.status = session.status;
					session.record.updated_at = new Date().toISOString();
					summarizeMemory(session.sampler).then((memory) => {
						session.memory = memory;
						session.record.memory_usage = memory;
						return persistRun(session);
					}).catch((error) => broadcast({ kind: "error", text: error.message }));
					broadcast({ kind: session.mode === "p1-fixture" ? "agent_settled" : "settled", aborted: Boolean(record.aborted) });
					broadcast({ kind: "state", data: publicState() });
				}
			});
			supervisor.on("stderr", (text) => appendFile(path.join(runDir, "pi.stderr.log"), text).catch(() => {}));
			supervisor.on("process_error", (error) => broadcast({ kind: "error", text: error.message }));
			supervisor.on("protocol_error", ({ error }) => broadcast({ kind: "error", text: `Pi RPC protocol: ${error.message}` }));
			supervisor.on("process_exit", (info) => {
				if (session.mode === "p1-fixture") {
					session.record.pi_exit = info;
					persistRun(session).catch((error) => broadcast({ kind: "error", text: error.message }));
					if (!session.taskStarted && !session.closed) finalizeP1Run(session, { agentStatus: "failed", error: new Error(`Pi exited before task start (code=${info.code}, signal=${info.signal})`) });
					return;
				}
				const exitStatus = ["settled", "aborted"].includes(session.status) ? session.status : "failed";
				finalizeSession(session, exitStatus, { pi_exit: info }).catch((error) => broadcast({ kind: "error", text: error.message }));
			});
			broadcast({ kind: "state", data: publicState() });
			return publicState();
		} catch (error) {
			if (isolatedWorkspace) {
				active.pendingShutdown = error.shutdown ?? { confirmed: true, exit: null, process_group_remaining: false };
				await finalizeP1Run(active, { agentStatus: "failed", error });
			} else await finalizeSession(active, "failed", { error: error.message });
			throw error;
		}
	}

	async function close() {
		if (active) {
			const session = active;
			if (session.mode === "p1-fixture") {
				await finalizeP1Run(session, { agentStatus: session.status === "running" ? "aborted" : session.status, error: null });
			} else {
				let shutdown = null;
				if (session.supervisor) shutdown = await session.supervisor.close();
				const finalStatus = ["ready", "running", "starting"].includes(session.status) ? "interrupted" : session.status;
				session.status = finalStatus;
				await finalizeSession(session, finalStatus, shutdown ? { pi_shutdown: shutdown } : {});
			}
		}
		clearInterval(modelServerPollTimer);
		clearInterval(hostMemoryTimer);
		await stopManagedModelServer();
		for (const response of clients) {
			response.write(`data: ${JSON.stringify({ kind: "error", text: "Grap:Ht3rを終了します" })}\n\n`);
			response.end();
		}
		clients.clear();
	}

	async function handle(request, response, context) {
		if (context.bootstrap) {
			const page = await readFile(path.join(HERE, "index.html"), "utf8");
			const nonce = randomBytes(18).toString("base64");
			const html = page
				.replaceAll("__NONCE__", nonce)
				.replace("__TOKEN__", context.token)
				.replace("__MEMORY_POLICY__", JSON.stringify(MEMORY_POLICY).replace(/</g, "\\u003c"));
			response.writeHead(200, {
				"Content-Type": "text/html; charset=utf-8",
				"Cache-Control": "no-store, max-age=0",
				"X-Content-Type-Options": "nosniff",
				"Content-Security-Policy": `default-src 'none'; script-src 'nonce-${nonce}'; style-src 'nonce-${nonce}'; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'`,
			});
			response.end(html);
			return;
		}

		if (request.method === "GET" && context.pathname === "/api/state") return sendJson(response, 200, publicState());
		if (request.method === "GET" && context.pathname === "/api/runs") {
			try { return sendJson(response, 200, { runs: await listRunHistory() }); }
			catch (error) { return sendJson(response, 500, { error: `run_history_unavailable: ${error.message}` }); }
		}
		const historyMatch = /^\/api\/runs\/([^/]+)$/.exec(context.pathname);
		if (request.method === "GET" && historyMatch) {
			try { return sendJson(response, 200, await readRunHistory(historyMatch[1])); }
			catch (error) { return sendJson(response, error.status ?? 500, { error: error.message }); }
		}
		if (request.method === "GET" && context.pathname === "/api/run-result") {
			if (!active?.runDir || active.mode !== "p1-fixture") return sendJson(response, 404, { error: "p1_result_not_available" });
			const [diffRead, filesRead] = await Promise.all([
				readFile(path.join(active.runDir, "git-diff.patch"), "utf8")
					.then((content) => ({ status: "available", content }))
					.catch((error) => ({ status: "failed", error: error.message })),
				readFile(path.join(active.runDir, "changed-files.json"), "utf8")
					.then((content) => ({ status: "available", manifest: JSON.parse(content) }))
					.catch((error) => ({ status: "failed", error: error.message })),
			]);
			return sendJson(response, 200, { result: active.record.p1_result ?? null, diff: diffRead, changedFiles: filesRead });
		}
		if (request.method === "GET" && context.pathname === "/api/events") {
			response.writeHead(200, { "Content-Type": "text/event-stream; charset=utf-8", "Cache-Control": "no-store", Connection: "keep-alive", "X-Accel-Buffering": "no" });
			clients.add(response);
			const lastEventId = request.headers["last-event-id"];
			const match = typeof lastEventId === "string" ? /^([0-9a-f-]+):(\d+)$/.exec(lastEventId) : null;
			const lastSequence = match?.[1] === eventEpoch ? Number(match[2]) : null;
			const oldestSequence = eventHistory[0]?.sequence ?? eventId + 1;
			if (lastSequence !== null && lastSequence < eventId && lastSequence >= oldestSequence - 1) {
				for (const entry of eventHistory) if (entry.sequence > lastSequence) response.write(entry.frame);
			} else {
				if (lastSequence !== null && lastSequence < eventId && lastSequence < oldestSequence - 1) {
					response.write(`data: ${JSON.stringify({ kind: "replay_gap", text: "イベント履歴の保持範囲を超えました。現在状態へ再同期しました。" })}\n\n`);
				}
				const snapshotId = `${eventEpoch}:${eventId}`;
				response.write(`id: ${snapshotId}\ndata: ${JSON.stringify({ kind: "state", data: publicState() })}\n\n`);
			}
			const heartbeat = setInterval(() => response.write(": keep-alive\n\n"), 15_000);
			response.on("close", () => { clearInterval(heartbeat); clients.delete(response); });
			return;
		}
		const methodsByPath = {
			"/api/model-server/start": "POST",
			"/api/start": "POST",
			"/api/prompt": "POST",
			"/api/abort": "POST",
			"/api/runs": "GET",
			"/api/state": "GET",
			"/api/events": "GET",
		};
		const resumeMatch = /^\/api\/runs\/([^/]+)\/resume$/.exec(context.pathname);
		const expectedMethod = methodsByPath[context.pathname] ?? (resumeMatch ? "POST" : null);
		if (!expectedMethod) return sendJson(response, 404, { error: "not_found" });
		if (request.method !== expectedMethod) return sendJson(response, 405, { error: "method_not_allowed" }, { Allow: expectedMethod });
		if (request.method !== "POST") return sendJson(response, 405, { error: "method_not_allowed" });
		if (!request.headers["content-type"]?.toLowerCase().startsWith("application/json")) {
			return sendJson(response, 415, { error: "content_type_must_be_application_json" });
		}
		let body;
		try { body = await readJson(request); }
		catch (error) { return sendJson(response, error.status ?? 400, { error: error.message }); }

		if (context.pathname === "/api/start") {
			try { return sendJson(response, 200, await startSession(body.workspace, body.mode ?? "read-only")); }
			catch (error) { return sendJson(response, error.status ?? 500, { error: error.message }); }
		}
		if (resumeMatch) {
			if (active && !active.closed) return sendJson(response, 409, { error: "Pi session is already active" });
			try {
				const parentRunId = resumeMatch[1];
				const loaded = await loadRunRecord(parentRunId);
				const session = await resumableSession(parentRunId, loaded);
				if (!session) return sendJson(response, 409, { error: "This run has no resumable read-only Pi session" });
				const result = await startSession(loaded.record.source_workspace, "read-only", { ...session, parentRunId });
				return sendJson(response, 200, result);
			} catch (error) { return sendJson(response, error.status ?? 500, { error: error.message }); }
		}
		if (context.pathname === "/api/model-server/start") {
			try { return sendJson(response, 202, await startModelServer()); }
			catch (error) { return sendJson(response, error.status ?? 500, { status: "error", error: error.message }); }
		}
		if (context.pathname === "/api/prompt") {
			if (!active?.supervisor || active.closed) return sendJson(response, 409, { error: "Pi is not connected" });
			if (active.status === "running") return sendJson(response, 409, { error: "A Pi task is already running" });
			const memoryError = memoryGateError({ mode: active.mode });
			if (memoryError) return sendJson(response, memoryError.status, { error: memoryError.message });
			if (active.mode === "p1-fixture" && active.taskStarted) return sendJson(response, 409, { error: "P1 fixture runs accept one task per run" });
			if (typeof body.message !== "string" || !body.message.trim()) return sendJson(response, 400, { error: "message_required" });
			const session = active;
			const taskMessage = body.message.trim();
			const effectiveMessage = session.mode === "p1-fixture"
				? `${taskMessage}\n\nP1 fixed-fixture constraints:\n- Work only on calculator.py in the provided isolated workspace.\n- Do not modify any other file, including verifier files.\n- Run the fixed verifier with: python3 -B ${P0_VERIFIER} ${session.workspace}/calculator.py\n- Report the test command and observed result. Do not claim success unless the command succeeds.`
				: taskMessage;
			active.status = "running";
			active.record.status = "running";
			active.taskStarted = true;
			active.record.tasks.push({ prompt_sha256: createHash("sha256").update(taskMessage).digest("hex"), effective_prompt_sha256: createHash("sha256").update(effectiveMessage).digest("hex"), started_at: new Date().toISOString(), status: "running" });
			const task = active.record.tasks.at(-1);
			await appendFile(path.join(active.runDir, "conversation.jsonl"), `${JSON.stringify({ role: "user", content: taskMessage, timestamp: task.started_at })}\n`);
			if (session.mode === "p1-fixture") {
				await writeFile(path.join(session.runDir, "effective-prompt.txt"), `${effectiveMessage}\n`, { mode: 0o600 });
				task.effective_prompt_file = "effective-prompt.txt";
			}
			await persistRun(active);
			broadcast({ kind: "state", data: publicState() });
			session.supervisor.prompt(effectiveMessage).then(async (result) => {
				task.status = result.settled?.aborted ? "aborted" : "settled";
				task.finished_at = new Date().toISOString();
				await persistRun(session);
				if (session.mode === "p1-fixture") await finalizeP1Run(session, { agentStatus: result.settled?.aborted ? "aborted" : "settled" });
			}).catch(async (error) => {
				task.status = "failed"; task.error = error.message; task.finished_at = new Date().toISOString();
				if (session.mode === "p1-fixture") await finalizeP1Run(session, { agentStatus: /timed out/i.test(error.message) ? "timeout" : "failed", error });
				else {
					session.status = "failed";
					session.record.status = "failed";
					session.record.error = error.message;
					const shutdown = await session.supervisor.close();
					await finalizeSession(session, "failed", { error: error.message, pi_shutdown: shutdown });
				}
				broadcast({ kind: "error", text: error.message });
			});
			return sendJson(response, 202, publicState());
		}
		if (context.pathname === "/api/abort") {
			if (!active?.supervisor) return sendJson(response, 409, { error: "Pi is not connected" });
			try { return sendJson(response, 200, await active.supervisor.abort()); }
			catch (error) { return sendJson(response, 502, { error: error.message }); }
		}
		return sendJson(response, 404, { error: "not_found" });
	}

	const modelServerPollTimer = setInterval(() => { void refreshModelServer(); }, 3_000);
	modelServerPollTimer.unref?.();
	void refreshModelServer();
	return { handle, close };
}
