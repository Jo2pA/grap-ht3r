// Stage Q (2026-11-15): after every successful edit/write, check the file and append the outcome to the tool result.
//  .json -> JSON.parse ; .py -> python3 -m py_compile ; then CHECK_TEST_CMD (if set) run in the working directory.
// Nothing is reverted; the model only gets the message. Optional CHECK_LOG=<file>.
import fs from "node:fs";
import path from "node:path";
import { spawnSync } from "node:child_process";

export function checkFile(cwd, rel, testCmd) {
	const notes = [];
	const full = path.resolve(cwd, rel);
	if (full.endsWith(".json")) {
		try { JSON.parse(fs.readFileSync(full, "utf8")); notes.push(`[check] ${rel}: valid JSON.`); }
		catch (e) {
			let hint = "";
			if (process.env.CHECK_JSON_HINT) {  // Q2: show the offending line and the general quoting rule
				const m = /line (\d+)/.exec(e.message);
				const line = m ? fs.readFileSync(full, "utf8").split("\n")[Number(m[1]) - 1] : "";
				hint = ` The problem is in this line: ${JSON.stringify((line || "").trim())}. In JSON, any value that is not a plain number, true, false or null must be wrapped in double quotes.`;
			}
			notes.push(`[check] FAILED: ${rel} is not valid JSON: ${e.message}.${hint} Fix the file now.`);
		}
	}
	if (full.endsWith(".py")) {
		const r = spawnSync("python3", ["-I", "-B", "-c", "import ast,sys;ast.parse(open(sys.argv[1]).read())", full], { encoding: "utf8", timeout: 20000 });
		if (r.status !== 0) notes.push(`[check] FAILED: ${rel} has a Python syntax error:\n${(r.stderr || "").slice(-400)}\nFix the file now.`);
	}
	if (testCmd) {
		const r = spawnSync("/bin/sh", ["-c", testCmd], { cwd, encoding: "utf8", timeout: 30000 });
		if (r.status === 0) notes.push(`[check] tests: ${(r.stdout || "").trim().slice(-100)}`);
		else {
			const out = ((r.stderr || "") + (r.stdout || "")).trim();
			let hint = "";
			if (process.env.CHECK_IMPORT_HINT && /ModuleNotFoundError|ImportError/.test(out)) {  // stage U-a: show a real import line from a sibling file
				try {
					const dir = path.dirname(full);
					for (const n of fs.readdirSync(dir).sort()) {
						if (!n.endsWith(".py") || path.join(dir, n) === full) continue;
						const m = /^(from\s+\w+\s+import\s+.+|import\s+\w+)$/m.exec(fs.readFileSync(path.join(dir, n), "utf8"));
						if (m) { hint = `\n[check] hint: another file in the same folder (${n}) imports like this: \`${m[1].trim()}\`. Import modules that are in the same folder in the same way: the module name only.`; break; }
					}
				} catch {}
			}
			notes.push(`[check] FAILED: the project's tests fail after this change:\n${out.slice(-600)}${hint}\nFix the cause before giving your final answer.`);
		}
	}
	return notes;
}

export default function (pi) {
	pi.on("tool_result", async (event, ctx) => {
		if (event.isError || (event.toolName !== "edit" && event.toolName !== "write")) return undefined;
		const rel = event.input?.path;
		if (typeof rel !== "string") return undefined;
		const notes = checkFile(ctx?.cwd || process.cwd(), rel, process.env.CHECK_TEST_CMD);
		if (process.env.CHECK_LOG) try { fs.appendFileSync(process.env.CHECK_LOG, JSON.stringify({ rel, notes }) + "\n"); } catch {}
		if (!notes.length) return undefined;
		return { content: [...event.content, { type: "text", text: "\n" + notes.join("\n") }] };
	});
}
