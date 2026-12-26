// Guard for PiUI (2026-11-16) = guard_v2.js, but the budget and the repeat memory start over for each user request.
// Why: lfm_run.py starts a new Pi process per task, so guard_v2's per-process state was per task there. PiUI keeps one
// Pi process for many requests, and guard_v2 then stopped every tool after 12 calls in total (seen 2026-11-16 00:10).
// guard_v2.js is left unchanged because the measurements in PLAN.md used it.
import { makeGuard } from "./guard.js";
export default function (pi) {
	const budget = Number(process.env.GUARD_BUDGET || 12);
	let decide = null;
	// before_agent_start fires once per user input (agent_start can repeat within one request, e.g. retries).
	pi.on("before_agent_start", async () => { decide = null; });
	pi.on("tool_call", async (event, ctx) => {
		if (!decide) decide = makeGuard({ cwd: ctx?.cwd || process.cwd(), budget, log: process.env.GUARD_LOG, rereadAfterEdit: true });
		return decide(event.toolName, event.input);
	});
}
