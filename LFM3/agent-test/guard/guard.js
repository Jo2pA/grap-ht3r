// Stage K guard for LFM3 + Pi (2026-11-15). Blocks tool calls BEFORE they run:
//  1. path outside the working directory ('/', '~', absolute outside cwd)
//  2. the same tool + same arguments again (2nd: block, 3rd: block + stop the run)
//  3. more than GUARD_BUDGET attempts (default 12): block + stop the run
// Every block reason starts with "[guard]" so the test runner can tell blocked calls from executed ones.
// Optional GUARD_LOG=<file> appends one JSON line per decision.
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

const PATH_TOOLS = new Set(["read", "grep", "find", "ls", "edit", "write"]);

function stable(v) {
	if (Array.isArray(v)) return "[" + v.map(stable).join(",") + "]";
	if (v && typeof v === "object") return "{" + Object.keys(v).sort().map((k) => JSON.stringify(k) + ":" + stable(v[k])).join(",") + "}";
	return JSON.stringify(v);
}

function real(p) {
	try { return fs.realpathSync(p); } catch { return path.resolve(p); }
}

export function isOutside(cwd, p) {
	if (typeof p !== "string" || p.trim() === "") return false;
	let q = p.trim();
	if (q === "~" || q.startsWith("~/")) return true;
	const root = real(cwd);
	const full = real(path.resolve(root, q));
	return !(full === root || full.startsWith(root + path.sep));
}

// rereadAfterEdit (v2, 2026-11-15 after stage M): when edit/write on a path is allowed, forget earlier identical read calls of that path.
// Default false = v1 behaviour unchanged.
// terminateAt (v3): which repeat of the same call ends the run. Default 3 = v1/v2 behaviour.
export function makeGuard({ cwd, budget = 12, log, rereadAfterEdit = false, terminateAt = 3 } = {}) {
	const seen = new Map();
	let attempts = 0;
	let stopped = false;
	const note = (rec) => { if (log) try { fs.appendFileSync(log, JSON.stringify(rec) + "\n"); } catch {} };
	return function decide(toolName, input) {
		attempts += 1;
		const key = toolName + " " + stable(input || {});
		const n = (seen.get(key) || 0) + 1;
		seen.set(key, n);
		let res;
		if (stopped) res = { block: true, terminate: true, reason: "[guard] stopped: this task was ended by the guard. Do not call more tools." };
		else if (attempts > budget) { stopped = true; res = { block: true, terminate: true, reason: `[guard] stopped: more than ${budget} tool calls for this task.` }; }
		else if (n >= terminateAt) { stopped = true; res = { block: true, terminate: true, reason: "[guard] stopped: the same call was repeated again." }; }
		else if (PATH_TOOLS.has(toolName) && isOutside(cwd, input?.path)) {
			res = { block: true, reason: `[guard] blocked: path ${JSON.stringify(input.path)} is outside the current working directory. Leave path empty or use a relative path such as "." or "src".` };
		} else if (n >= 2) {
			res = { block: true, reason: "[guard] blocked: you already ran this exact call and its result is above. Do not repeat it. Use that result, try a different approach, or give your final answer." };
		}
		if (!res && rereadAfterEdit && (toolName === "edit" || toolName === "write") && typeof input?.path === "string") {
			const target = real(path.resolve(real(cwd), input.path));
			for (const k of [...seen.keys()]) {
				if (!k.startsWith("read ")) continue;
				try { const a = JSON.parse(k.slice(5)); if (typeof a.path === "string" && real(path.resolve(real(cwd), a.path)) === target) seen.delete(k); } catch {}
			}
		}
		note({ attempts, toolName, input, decision: res ? res.reason : "allow" });
		return res;
	};
}

export default function (pi) {
	const budget = Number(process.env.GUARD_BUDGET || 12);
	let decide = null;
	pi.on("tool_call", async (event, ctx) => {
		if (!decide) decide = makeGuard({ cwd: ctx?.cwd || process.cwd(), budget, log: process.env.GUARD_LOG });
		return decide(event.toolName, event.input);
	});
}
