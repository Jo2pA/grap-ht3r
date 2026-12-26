import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import vm from "node:vm";

const HTML_PATH = new URL("../index.html", import.meta.url);
const MEMORY_POLICY = JSON.parse(await readFile(new URL("../../scripts/piui-memory-policy.json", import.meta.url), "utf8"));

class Element {
	constructor(id = "") {
		this.id = id;
		this.children = [];
		this.listeners = {};
		this.textContent = "";
		this.value = "";
		this.disabled = false;
		this.readOnly = false;
		this.hidden = false;
		this.scrollHeight = 0;
	}
	append(...children) { this.children.push(...children); }
	replaceChildren(...children) { this.children = [...children]; }
	addEventListener(name, listener) { this.listeners[name] = listener; }
}

async function loadUi(runResult, eventFrames = [], fetchOverride = null) {
	const html = await readFile(HTML_PATH, "utf8");
	const scripts = [...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)];
	assert.equal(scripts.length, 2, "one bootstrap script and one application script");
	const elements = new Map();
	const document = {
		getElementById(id) {
			if (!elements.has(id)) elements.set(id, new Element(id));
			return elements.get(id);
		},
		createElement(tag) { return new Element(tag); },
	};
	const initialState = {
		connected: false,
		status: "未接続",
		mode: "read-only",
		workspace: "/workspace/read-only",
		hostMemory: { status: "available", availableGiB: 14, memoryPressureFreePercent: 82 },
		modelServer: { status: "stopped" },
	};
	const eventRequests = [];
	const fetch = async (url, options = {}) => {
		const overridden = await fetchOverride?.(url, options);
		if (overridden) return overridden;
		if (url === "/api/state") return { ok: true, json: async () => initialState };
		if (url === "/api/runs") return { ok: true, json: async () => ({ runs: [] }) };
		if (url === "/api/events") {
			eventRequests.push(options);
			return { ok: true, body: new Response(eventFrames.shift() ?? "").body };
		}
		if (url === "/api/run-result") return { ok: true, json: async () => runResult };
		throw new Error(`Unexpected UI test request: ${url}`);
	};
	const context = vm.createContext({
		document,
		window: { PIUI_TOKEN: "test-token", PIUI_MEMORY_POLICY: MEMORY_POLICY },
		sessionStorage: {
			values: new Map(),
			getItem(key) { return this.values.get(key) ?? null; },
			setItem(key, value) { this.values.set(key, value); },
		},
		fetch,
		Response,
		TextDecoder,
		console,
		setTimeout: () => 1,
		setInterval: () => 1,
		clearTimeout() {},
		clearInterval() {},
	});
	vm.runInContext(scripts[1][1], context, { filename: "PiUI/index.html#client-script" });
	await new Promise((resolve) => setImmediate(resolve));
	return { context, elements, eventRequests };
}

async function waitFor(predicate) {
	for (let attempt = 0; attempt < 30; attempt += 1) {
		if (predicate()) return;
		await new Promise((resolve) => setTimeout(resolve, 5));
	}
	assert.fail("UI event did not arrive before the test deadline");
}

test("UI reflects server mode/workspace and does not imply verifier pass on settled", async () => {
	const { context, elements } = await loadUi({
		result: {
			status: "settled",
			agent_status: "settled",
			pi_test: { status: "not_run" },
			process_shutdown: { confirmed: true },
			independent_verifier: { status: "not_run" },
			workspace_cleanup: { confirmed: true },
		},
		changedFiles: { status: "failed", error: "manifest missing" },
		diff: { status: "failed", error: "diff missing" },
	});
	context.showState({
		connected: true,
		status: "ready",
		mode: "p1-fixture",
		workspace: "/scratch/run-1",
		model: { configuredName: "Bonsai 2 27B MLX", observed: { name: "Bonsai 2 27B MLX", provider: "bonsai-mlx", id: "model-id" }, identityStatus: "matched" },
		modelServer: { status: "available" },
		hostMemory: { status: "available", availableGiB: 14, memoryPressureFreePercent: 82 },
	});
	assert.equal(elements.get("mode").value, "p1-fixture");
	assert.equal(elements.get("mode").disabled, true);
	assert.equal(elements.get("workspace").value, "/scratch/run-1");
	assert.equal(elements.get("workspace").readOnly, true);

	await context.showResult({
		status: "settled",
		agent_status: "settled",
		pi_test: { status: "not_run" },
		process_shutdown: { confirmed: true },
		independent_verifier: { status: "not_run" },
		workspace_cleanup: { confirmed: true },
	});
	assert.match(elements.get("resultSummary").textContent, /Pi処理完了/);
	assert.match(elements.get("resultSummary").textContent, /独立Verifier: 未実行/);
	assert.match(elements.get("changedFiles").textContent, /変更一覧の取得失敗: manifest missing/);
	assert.match(elements.get("diff").textContent, /Git差分の取得失敗: diff missing/);
});

test("UI labels a verified empty diff as empty, distinct from evidence failure", async () => {
	const { context, elements } = await loadUi({
		result: {
			status: "verifier_failed",
			agent_status: "settled",
			pi_test: { status: "passed" },
			process_shutdown: { confirmed: true },
			independent_verifier: { status: "failed" },
			workspace_cleanup: { confirmed: true },
		},
		changedFiles: { status: "available", manifest: { git_status: [] } },
		diff: { status: "available", content: "" },
	});
	await context.showResult({
		status: "verifier_failed",
		agent_status: "settled",
		pi_test: { status: "passed" },
		process_shutdown: { confirmed: true },
		independent_verifier: { status: "failed" },
		workspace_cleanup: { confirmed: true },
	});
	assert.match(elements.get("resultSummary").textContent, /独立Verifier: 失敗/);
	assert.match(elements.get("resultSummary").textContent, /最終状態: 独立Verifier不合格/);
	assert.match(elements.get("changedFiles").textContent, /変更ファイルなし（証拠取得済み）/);
	assert.equal(elements.get("diff").textContent, "差分なし（証拠取得済み）");
});

test("UI displays a saved read-only Pi session and enables resume only when eligible", async () => {
	const runId="pi-history-ui-01";
	const transcript={
		run:{run_id:runId,started_at:"2026-11-04T10:00:00Z",status:"settled",mode:"read-only",provider:"bonsai-mlx",model_name:"Bonsai 2 27B MLX",model_id:"model-id",tasks:[{status:"settled"}]},
		transcript:[{role:"user",content:"質問"},{role:"assistant",content:"保存された回答"}],
		evidence:{conversation:"available",events:"available"},
		resumable:true,
	};
	const {context,elements}=await loadUi(null,[],async(url)=>{
		if(url==="/api/runs") return {ok:true,json:async()=>({runs:[{run_id:runId,started_at:transcript.run.started_at,status:"settled",mode:"read-only",provider:"bonsai-mlx",model_name:"Bonsai 2 27B MLX",resumable:true}]})};
		if(url===`/api/runs/${runId}`) return {ok:true,json:async()=>transcript};
		if(url==="/api/state") return {ok:true,json:async()=>({connected:false,status:"未接続",mode:"read-only",workspace:"/workspace",hostMemory:{status:"available",availableGiB:14,memoryPressureFreePercent:82},modelServer:{status:"available"}})};
		return null;
	});
	await waitFor(()=>elements.get("historyMeta").textContent.includes(runId));
	assert.match(elements.get("historyMeta").textContent,/bonsai-mlx \/ Bonsai 2 27B MLX/);
	// Assistant answers are rendered as Markdown (innerHTML); other rows stay plain text.
	assert.deepEqual(elements.get("historyTranscript").children.map(row=>row.children.map(child=>child.className==="md"?child.innerHTML:child.textContent).join("")),["あなた質問","Bonsai<p>保存された回答</p>"]);
	assert.equal(elements.get("historyResume").disabled,false);
	context.showState({connected:false,status:"未接続",mode:"read-only",workspace:"/workspace",hostMemory:{status:"available",availableGiB:7.49,memoryPressureFreePercent:82},modelServer:{status:"available"}});
	assert.equal(elements.get("historyResume").disabled,true,"the server-side memory threshold must still gate resume");
});

test("UI reconnects with its last event id after an event stream closes", async () => {
	const firstEvent = `id: test-epoch:1\ndata: ${JSON.stringify({ kind: "text", text: "途中の応答" })}\n\n`;
	const secondEvent = `id: test-epoch:2\ndata: ${JSON.stringify({ kind: "settled", aborted: false })}\n\n`;
	const { context, elements, eventRequests } = await loadUi(null, [firstEvent, secondEvent]);
	await waitFor(() => eventRequests.length === 1);
	await new Promise((resolve) => setTimeout(resolve, 10));
	assert.equal(context.sessionStorage.getItem("piui-last-event-id"), "test-epoch:1", `status=${elements.get("status").textContent}; messages=${elements.get("messages").children.map((row) => row.children.map((child) => child.textContent).join("")).join(" | ")}`);
	await new Promise((resolve) => setTimeout(resolve, 5));
	await context.connectEvents();
	await waitFor(() => context.sessionStorage.getItem("piui-last-event-id") === "test-epoch:2");
	assert.equal(eventRequests.length, 2);
	assert.equal(eventRequests[1].headers["Last-Event-ID"], "test-epoch:1");
	assert.equal(elements.get("status").textContent, "Pi処理完了（独立Verifier判定なし）");
});

test("UI refreshes a stale token and retries a state-changing request only once", async () => {
	const requests = [];
	let acceptedStarts = 0;
	const { elements } = await loadUi(null, [], async (url, options) => {
		if (url === "/") return { ok: true, status: 200, text: async () => '<script>window.PIUI_TOKEN = "fresh-test-token";</script>' };
		if (url !== "/api/model-server/start") return null;
		requests.push(options);
		if (options.headers["X-PiUI-Token"] === "test-token") return { ok: false, status: 403 };
		acceptedStarts += 1;
		return { ok: true, status: 202, json: async () => ({ status: "starting" }) };
	});

	// The page's initial token is stale; the first mutation is rejected without side effects.
	elements.get("modelServerStart").listeners.click();
	await waitFor(() => acceptedStarts === 1);
	assert.equal(requests.length, 2);
	assert.equal(requests[0].headers["X-PiUI-Token"], "test-token");
	assert.equal(requests[1].headers["X-PiUI-Token"], "fresh-test-token");
	assert.equal(acceptedStarts, 1, "the state-changing request reaches the handler once");
});

test("UI handles an event replay gap by fetching and displaying current server state", async () => {
	let stateCalls = 0;
	const gapFrame = `data: ${JSON.stringify({ kind: "replay_gap", text: "履歴の保持範囲を超えました" })}\n\n`;
	const recoveredState = {
		connected: true,
		status: "ready",
		mode: "p1-fixture",
		workspace: "/scratch/recovered-run",
		model: { configuredName: "Bonsai 2 27B MLX", observed: null },
		modelServer: { status: "available" },
		hostMemory: { status: "available", availableGiB: 13, memoryPressureFreePercent: 82 },
	};
	const { elements } = await loadUi(null, [gapFrame], async (url) => {
		if (url !== "/api/state") return null;
		stateCalls += 1;
		return { ok: true, json: async () => stateCalls === 1 ? {
			connected: false,
			status: "未接続",
			mode: "read-only",
			workspace: "/initial",
			hostMemory: { status: "available", availableGiB: 14, memoryPressureFreePercent: 82 },
			modelServer: { status: "stopped" },
		} : recoveredState };
	});
	await waitFor(() => elements.get("workspace").value === "/scratch/recovered-run");
	assert.equal(stateCalls, 2);
	assert.equal(elements.get("mode").value, "p1-fixture");
	assert.equal(elements.get("workspace").readOnly, true);
	assert.ok(elements.get("messages").children.some((row) => row.children.some((child) => child.textContent.includes("履歴の保持範囲を超えました"))));
});

test("UI warns at low memory while keeping abort user-controlled", async () => {
	let abortRequests = 0;
	const { context, elements } = await loadUi(null, [], async (url) => {
		if (url === "/api/abort") abortRequests += 1;
		return null;
	});
	context.showState({
		connected: true,
		status: "running",
		mode: "read-only",
		workspace: "/workspace/read-only",
		model: { configuredName: "Bonsai 2 27B MLX", observed: null },
		modelServer: { status: "available" },
		hostMemory: { status: "available", availableGiB: 3.5, memoryPressureFreePercent: 35 },
		memory: { initialGiB: 12, currentGiB: 3.5, minimumGiB: 3.5, dropGiB: 8.5 },
	});
	assert.equal(elements.get("memoryWarning").hidden, false);
	assert.match(elements.get("memoryWarning").textContent, /新しい依頼を開始せず/);
	assert.match(elements.get("memoryWarning").textContent, /必要ならPiの「停止」/);
	assert.equal(elements.get("abort").disabled, false, "the user can still request a stop");
	assert.equal(elements.get("send").disabled, true);
	assert.equal(abortRequests, 0, "the warning does not abort the active Pi run");
});

test("UI escalates the warning below 2 GiB without killing the active run", async () => {
	const { context, elements } = await loadUi(null);
	context.showState({
		connected: true,
		status: "running",
		mode: "read-only",
		workspace: "/workspace/read-only",
		model: { configuredName: "Bonsai 2 27B MLX", observed: null },
		modelServer: { status: "available" },
		hostMemory: { status: "available", availableGiB: 1.8, memoryPressureFreePercent: 10 },
		memory: { initialGiB: 12, currentGiB: 1.8, minimumGiB: 1.8, dropGiB: 10.2 },
	});
	assert.match(elements.get("memoryWarning").textContent, /強いメモリ圧迫の目安/);
	assert.match(elements.get("memoryWarning").textContent, /停止/);
	assert.equal(elements.get("abort").disabled, false);
});

test("UI labels a low-memory cold-start rejection as held and disables retry", async () => {
	const { context, elements } = await loadUi(null);
	context.showState({
		connected: false,
		status: "未接続",
		mode: "read-only",
		workspace: "/workspace/read-only",
		hostMemory: { status: "available", availableGiB: 10.2, memoryPressureFreePercent: 82 },
		modelServer: { status: "error", error: "Bonsai 2の冷間起動を保留しました。使用可能メモリ推定 10.20 GiB は運用目安 13.5 GiB 未満です。" },
	});
	assert.match(elements.get("modelServerStatus").textContent, /起動をメモリ回復まで保留しています/);
	assert.match(elements.get("modelServerStatus").textContent, /13\.5 GiB/);
	assert.equal(elements.get("modelServerStart").disabled, true);
	assert.equal(elements.get("modelServerStart").textContent, "メモリ回復待ち");
});

test("Markdown in answers escapes HTML and allows only http(s) links", async () => {
	const { context } = await loadUi(null);
	// const/let bindings are not context properties, so call through the script scope.
	context.__mdInput = ("<script>alert(1)</script> **太字**\n\n[ok](https://example.com/a) [bad](javascript:alert(1)) <img src=x onerror=alert(1)>\n\n```js\n<b>x</b>\n```");
	const html = vm.runInContext("MD.render(__mdInput)", context);
	assert.doesNotMatch(html, /<script|<img|<b>x|href="javascript/i);
	assert.match(html, /&lt;script&gt;/);
	assert.match(html, /<strong>太字<\/strong>/);
	assert.match(html, /<a href="https:\/\/example\.com\/a" target="_blank" rel="noopener noreferrer">ok<\/a>/);
	assert.match(html, /<pre><code>&lt;b&gt;x&lt;\/b&gt;<\/code><\/pre>/);
});

test("Streamed answer text is rendered as Markdown in one assistant bubble", async () => {
	const { context, elements } = await loadUi(null);
	vm.runInContext('appendAssistantDelta("# 見出し\\n- 一"); appendAssistantDelta("\\n- 二");', context);
	const rows = elements.get("messages").children;
	assert.equal(rows.length, 1);
	assert.equal(rows[0].className, "row assistant");
	assert.equal(rows[0].children[1].innerHTML, "<h1>見出し</h1><ul><li>一</li><li>二</li></ul>");
});

test("An answer wrapped whole in ```markdown is shown as Markdown, other fences are kept", async () => {
	const { context } = await loadUi(null);
	const run = (src) => { context.__in = src; return vm.runInContext("unwrapMarkdownFence(__in)", context); };
	assert.equal(run("```markdown\n## 見出し\n- **一**\n```"), "## 見出し\n- **一**");
	assert.equal(run("```md\n本文\n```\n補足"), "本文\n補足");
	// Nested code block: the inner pair stays, the outer close is removed.
	assert.equal(run("```markdown\n# 手順\n```bash\nls\n```\n終わり\n```"), "# 手順\n```bash\nls\n```\n終わり");
	// Streaming, outer close not yet arrived: the inner close must not be taken for it.
	assert.equal(run("```markdown\n# 手順\n```bash\nls\n```\n途中"), "# 手順\n```bash\nls\n```\n途中");
	// Not starting with the fence, or another language: unchanged.
	assert.equal(run("説明\n```markdown\nx\n```"), "説明\n```markdown\nx\n```");
	assert.equal(run("```python\nprint(1)\n```"), "```python\nprint(1)\n```");
	context.__in = "```markdown\n## 量子化\n- **低ビット**\n```";
	assert.equal(vm.runInContext("renderAnswer(__in)", context), "<h2>量子化</h2><ul><li><strong>低ビット</strong></li></ul>");
});

test("a finished answer gets an answer-check button; an aborted one does not", async () => {
	const frames = `id: e:1\ndata: ${JSON.stringify({ kind: "text", text: "答え" })}\n\nid: e:2\ndata: ${JSON.stringify({ kind: "settled", aborted: false })}\n\n` +
		`id: e:3\ndata: ${JSON.stringify({ kind: "text", text: "途中" })}\n\nid: e:4\ndata: ${JSON.stringify({ kind: "settled", aborted: true })}\n\n`;
	const { elements } = await loadUi(null, [frames]);
	await waitFor(() => elements.get("status").textContent === "中断");
	const kinds = elements.get("messages").children.map((row) => row.className);
	assert.deepEqual(kinds, ["row assistant", "row check", "row assistant"]);
	assert.equal(elements.get("messages").children[1].children[0].textContent, "答えを検査");
});

test("a bare URL ends before full-width brackets and punctuation", async () => {
	const { context } = await loadUi(null);
	context.__mdInput = "（URL: https://huggingface.co/tencent/HunyuanVideo-1.5）と、出典：https://e.org/a。";
	const html = vm.runInContext("MD.render(__mdInput)", context);
	assert.match(html, /href="https:\/\/huggingface\.co\/tencent\/HunyuanVideo-1\.5"/);
	assert.match(html, /href="https:\/\/e\.org\/a"/);
});

test("rethinkPrompt asks briefly about at most three flagged items, numbers only when not found in sources", async () => {
	const { context } = await loadUi(null);
	context.__d = { flags: { number_not_in_sources: ["1591", "1537年3月27日", "1598"], claims_unverified: ["主な経歴をまとめます。"], url_unseen: [] },
		numbers: [{ number: "1537年3月27日", found: "nowhere" }, { number: "1575", found: "source" }, { number: "1591", found: "nowhere" }, { number: "1598", found: "nowhere" }] };
	const text = vm.runInContext("rethinkPrompt(__d)", context);
	assert.match(text, /^あなたの答えの次の箇所は/);
	assert.match(text, /\n- 1537年3月27日\n- 1591\n- 1598\n/);
	assert.doesNotMatch(text, /1575/);
	assert.doesNotMatch(text, /主な経歴/, "only the first three items are sent");
	assert.match(text, /答え全体は書き直さないでください/);
	assert.ok(text.length < 250, text.length);
});

// 2026-12-16: 「新しいセッション」 = 切断 + 接続 with the same folder and mode, then an empty chat; disabled while running.
test("new session button disconnects, reconnects with the same folder and mode, and clears the chat", async () => {
	const ready = { connected: true, status: "ready", mode: "read-only", workspace: "/w", modelServer: { status: "available" }, hostMemory: { status: "available", availableGiB: 14, memoryPressureFreePercent: 82 } };
	const calls = [];
	const { elements } = await loadUi(null, [], async (url, options) => {
		if (url === "/api/state") return { ok: true, json: async () => ready };
		if (url === "/api/disconnect") { calls.push(["disconnect"]); return { ok: true, json: async () => ({ ...ready, connected: false, status: "未接続" }) }; }
		if (url === "/api/start") { calls.push(["start", JSON.parse(options.body)]); return { ok: true, json: async () => ready }; }
		return null;
	});
	await waitFor(() => elements.get("newSession").disabled === false);
	elements.get("workspace").value = "/w"; elements.get("mode").value = "read-only";
	if (!elements.has("messages")) elements.set("messages", new Element("messages"));
	elements.get("messages").append({ old: true });
	elements.get("newSession").listeners.click();
	await waitFor(() => calls.length === 2 && elements.get("status").textContent === "新しいセッションを始めました");
	assert.deepEqual(calls, [["disconnect"], ["start", { workspace: "/w", mode: "read-only" }]]);
	assert.equal(elements.get("messages").children.length, 0, "old chat is cleared");
});

test("new session button is disabled while a task is running", async () => {
	const running = { connected: true, status: "running", mode: "read-only", workspace: "/w", modelServer: { status: "available" }, hostMemory: { status: "available", availableGiB: 14, memoryPressureFreePercent: 82 } };
	const { elements } = await loadUi(null, [], async (url) => url === "/api/state" ? { ok: true, json: async () => running } : null);
	await new Promise((r) => setImmediate(r));
	assert.equal(elements.get("newSession").disabled, true);
});

// 2026-12-16: a finished answer gets a 「回答をコピー」 button inside its own row (the answer-check row is replaced by its result).
test("finished answer has a copy button that copies the answer text", async () => {
	const { context } = await loadUi(null);
	const copied = [];
	context.copyText = async (t) => { copied.push(t); return true; };
	vm.runInContext('appendAssistantDelta("## 答え\\n- 一"); appendAssistantDelta("\\n- 二\\n"); flushAssistant(); addAnswerCopy(assistantRow, assistantRaw);', context);
	const row = vm.runInContext("assistantRow", context);
	const button = row.children.find((c) => c.textContent === "回答をコピー");
	assert.ok(button, "copy button is in the answer row");
	await button.listeners.click();
	assert.deepEqual(copied, ["## 答え\n- 一\n- 二"]);
	assert.equal(button.textContent, "コピーしました");
	vm.runInContext('addAnswerCopy(assistantRow, "   ")', context);
	assert.equal(row.children.filter((c) => c.textContent === "回答をコピー").length, 0, "no button for an empty answer");
});
