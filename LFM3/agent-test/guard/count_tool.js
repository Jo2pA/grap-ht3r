// Stage R (2026-11-15): a dedicated counting tool for a small model. count_lines(path?, pattern?) -> files with line counts, largest first.
import fs from "node:fs";
import path from "node:path";
import { isOutside } from "./guard.js";

export function countLines(cwd, rel = ".", pattern = "") {
	if (isOutside(cwd, rel)) return { error: `[guard] blocked: path ${JSON.stringify(rel)} is outside the current working directory. Use a relative path such as "." or "test".` };
	const full = path.resolve(cwd, rel);
	if (!fs.existsSync(full)) return { error: `Path not found: ${rel}. Use a relative path such as "." or "test".` };
	const names = fs.statSync(full).isDirectory() ? fs.readdirSync(full).filter((n) => fs.statSync(path.join(full, n)).isFile()).map((n) => path.join(rel, n)) : [rel];
	const pat = pattern.replace(/^\*+/, "");
	const rows = names.filter((n) => !pat || n.endsWith(pat) || n.includes(pat)).map((n) => {
		const text = fs.readFileSync(path.resolve(cwd, n), "utf8");
		return { file: n.replace(/^\.\//, ""), lines: text.split("\n").length - (text.endsWith("\n") ? 1 : 0) };
	}).sort((a, b) => b.lines - a.lines);
	return { rows };
}

export default function (pi) {
	pi.registerTool({
		name: "count_lines",
		label: "Count lines",
		description: "Count files and lines. Returns every file directly inside a folder with its number of lines, sorted from most lines to fewest, plus the number of files. Use this to count files or to find the longest or shortest file. Do not read files to count lines.",
		parameters: { type: "object", properties: {
			path: { type: "string", description: "Relative folder or file, for example \".\" or \"test\". Default \".\"" },
			pattern: { type: "string", description: "Optional file name ending to keep, for example \".mjs\"" },
		} },
		async execute(_id, params, _signal, _onUpdate, ctx) {
			const r = countLines(ctx?.cwd || process.cwd(), params?.path || ".", params?.pattern || "");
			if (r.error) throw new Error(r.error);
			const body = r.rows.map((x) => `${x.lines}\t${x.file}`).join("\n");
			return { content: [{ type: "text", text: `${r.rows.length} files (lines, file; most lines first):\n${body}` }], details: {} };
		},
	});
}
