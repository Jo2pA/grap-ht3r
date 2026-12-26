// Guard v2 = guard.js with rereadAfterEdit on (re-reading a file after editing it is allowed again). See PLAN.md stage O.
import { makeGuard } from "./guard.js";
export default function (pi) {
	const budget = Number(process.env.GUARD_BUDGET || 12);
	let decide = null;
	pi.on("tool_call", async (event, ctx) => {
		if (!decide) decide = makeGuard({ cwd: ctx?.cwd || process.cwd(), budget, log: process.env.GUARD_LOG, rereadAfterEdit: true });
		return decide(event.toolName, event.input);
	});
}
