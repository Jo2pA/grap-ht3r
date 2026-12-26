// Guard with a d1 stop (2026-11-16, PLAN.md stage AM). Not used by default.
// The idea (user): loosen the call budget, and let d1-2B say when the collected material is enough.
//  - The request is split into parts (D1STOP_REQS, written by a person from the request; else the request itself is one part).
//  - After each tool result, d1-2B is asked, for each part not yet covered: does this result directly give that information?
//    (Yes/No, covered at >= 0.7). When every part is covered, a note is added to that tool result and later tool calls are
//    blocked with "write the final answer now" -- blocked, not terminated, so the model still gets a turn to write.
//  - Budget D1STOP_BUDGET (default 30): over it, calls are blocked the same way. Path checks and repeated-call checks are
//    guard.js's. Three blocked calls in a row end the run (runaway stop).
//  - D1STOP_HANDOFF=1 (stage AN): once the stop fires (enough, or over budget), the next tool call ends the run at once;
//    the caller (answer_writer.py) then writes the answer from the collected results with a separate tools-free call.
//  - D1STOP_JUDGE_TOOLS (stage AQ, comma list, default: every tool): only these tools' results are judged by d1,
//    e.g. web_fetch,wiki_read,read so search-result snippets alone never count as the material.
// Env: D1_URL (default http://127.0.0.1:8084/v1/systemone), D1STOP_REQS (JSON [{match, items:[...]}]), D1STOP_LOG (jsonl).
import fs from "node:fs";
import { makeGuard } from "./guard.js";

const ENOUGH = "[guard] enough: the material you collected answers every part of the request. Do not call more tools. Write your final answer now from the tool results above.";
const BUDGET_MSG = (n) => `[guard] limit: ${n} tool calls used. Do not call more tools. Write your final answer now from the tool results above; say what you could not find.`;

export function requirementsFor(prompt, reqsJson = process.env.D1STOP_REQS) {
	let table = [];
	try { table = JSON.parse(reqsJson || "[]"); } catch {}
	const hit = table.find((r) => r && r.match && String(prompt).includes(r.match));
	if (hit && Array.isArray(hit.items) && hit.items.length) return hit.items.map(String);
	return [String(prompt).trim().slice(0, 300)];
}

async function askD1(payload, url = process.env.D1_URL || "http://127.0.0.1:8084/v1/systemone") {
	const r = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload), signal: AbortSignal.timeout(30_000) });
	if (!r.ok) throw new Error(`d1 HTTP ${r.status}`);
	return (await r.json()).answers;
}

const textOf = (content) => (content || []).filter((c) => c?.type === "text").map((c) => c.text).join("\n");

export function makeD1Stop({ cwd, prompt, items, ask = askD1, budget = 30, log = null, threshold = 0.7, handoff = false, judgeTools = null }) {
	const covered = items.map(() => false);
	const decide = makeGuard({ cwd, budget: Infinity, log: null, rereadAfterEdit: true, terminateAt: Infinity });
	let calls = 0, blockedInRow = 0, enough = false, d1Calls = 0, results = 0;
	const note = (rec) => { if (log) try { fs.appendFileSync(log, JSON.stringify({ t: Date.now(), ...rec }) + "\n"); } catch {} };
	return {
		get enough() { return enough; }, get covered() { return [...covered]; }, get d1Calls() { return d1Calls; },
		onToolCall(name, input) {
			calls += 1;
			let res = null;
			if (enough) res = { block: true, reason: ENOUGH };
			else if (calls > budget) res = { block: true, reason: BUDGET_MSG(budget) };
			else {
				const g = decide(name, input);
				if (g?.block) res = { block: true, reason: g.reason.replace(/^\[guard\] stopped: the same call was repeated again\.$/, "[guard] blocked: you already ran this exact call and its result is above. Use that result or give your final answer.") };
			}
			blockedInRow = res ? blockedInRow + 1 : 0;
			if (res && (blockedInRow >= 3 || (handoff && (enough || calls > budget)))) res.terminate = true;
			note({ ev: "call", calls, name, decision: res ? res.reason.slice(0, 60) : "allow", terminate: Boolean(res?.terminate) });
			return res ?? undefined;
		},
		async onToolResult(content, isError, name = "") {
			results += 1;
			if (enough) return undefined;
			if (judgeTools && !judgeTools.includes(name)) return undefined;
			const text = textOf(content);
			if (isError || !text.trim() || text.startsWith("[guard]") || /^(wiki_read error|web_fetch error|\/fetch )/.test(text)) return undefined;
			const open = items.map((it, i) => [it, i]).filter(([, i]) => !covered[i]);
			const questions = {};
			for (const [it, i] of open) questions[`part${i}`] = { type: "noul",
				instructions: `Does \`result\` directly give this information asked in \`request\`: ${it}`,
				criteria: { true: "The text states the information itself (a name, a number, a step, a yes/no fact) for this part.",
					false: "The text is about something else, only mentions the topic, or does not state this information." } };
			let answers = null;
			try { d1Calls += 1; answers = await ask({ state: { request: String(prompt).slice(0, 1200), result: text.slice(0, 4000) }, questions }); }
			catch (e) { note({ ev: "d1_error", error: String(e).slice(0, 120) }); return undefined; }
			for (const [, i] of open) { const p = answers?.[`part${i}`]?.noul; if (typeof p === "number" && p >= threshold) covered[i] = true; }
			note({ ev: "judge", result: results, head: text.slice(0, 120), covered: [...covered], p: Object.fromEntries(open.map(([, i]) => [i, answers?.[`part${i}`]?.noul])) });
			if (covered.every(Boolean)) {
				enough = true;
				return { content: [...(content || []), { type: "text", text: "\n(Note: the material collected so far answers every part of the request. Do not call more tools; write the final answer now.)" }] };
			}
			return undefined;
		},
	};
}

export default function (pi) {
	let state = null;
	const budget = Number(process.env.D1STOP_BUDGET || 30), handoff = process.env.D1STOP_HANDOFF === "1";
	const judgeTools = process.env.D1STOP_JUDGE_TOOLS ? process.env.D1STOP_JUDGE_TOOLS.split(",").map((t) => t.trim()).filter(Boolean) : null;
	pi.on("before_agent_start", async (event, ctx) => {
		const prompt = event?.prompt ?? "";
		state = makeD1Stop({ cwd: ctx?.cwd || process.cwd(), prompt, items: requirementsFor(prompt), budget, log: process.env.D1STOP_LOG, handoff, judgeTools });
	});
	pi.on("tool_call", async (event, ctx) => {
		if (!state) state = makeD1Stop({ cwd: ctx?.cwd || process.cwd(), prompt: "", items: [""], budget, log: process.env.D1STOP_LOG });
		return state.onToolCall(event.toolName, event.input);
	});
	pi.on("tool_result", async (event) => state ? state.onToolResult(event.content, event.isError, event.toolName) : undefined);
}
