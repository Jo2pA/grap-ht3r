// Stage AA (2026-11-15): a JSON lookup tool for a small model. json_query(path, query) -> matching values with their locations.
// Query: dotted keys; "[*]" = every list element; "[key=value]" = list elements whose key equals value; "*" = every key of an object.
//   a.b                      groups[*].items[*].status
//   groups[*].items[id=resident6].status          classified.recorded.legs[*].P_leg
// Result: number of matches, each "location = value", and for numbers the smallest and largest with their location.
import fs from "node:fs";
import path from "node:path";
import { isOutside } from "./guard.js";

function parse(q) {
	const steps = [];
	for (const part of String(q || "").trim().replace(/^\$\.?/, "").split(/\.(?![^[]*\])/)) {
		if (!part) continue;
		const m = part.match(/^([^[\]]*)((?:\[[^\]]*\])*)$/);
		if (!m) throw new Error(`Cannot read the query part ${JSON.stringify(part)}. Use keys separated by dots, [*], or [key=value].`);
		if (m[1]) steps.push({ key: m[1] });
		for (const b of m[2].match(/\[[^\]]*\]/g) || []) {
			const inner = b.slice(1, -1).trim();
			if (inner === "*" || inner === "") steps.push({ all: true });
			else if (/^-?\d+$/.test(inner)) steps.push({ index: Number(inner) });
			else if (inner.includes("=")) { const [k, ...v] = inner.split("="); steps.push({ where: k.trim(), equals: v.join("=").trim().replace(/^["']|["']$/g, "") }); }
			else steps.push({ key: inner.replace(/^["']|["']$/g, "") });
		}
	}
	return steps;
}

export function queryJson(cwd, rel, query) {
	// 2026-12-15: fixed messages; neither the raw path nor parser details go back to the model. "[guard]" is kept because
	// pi_run.py / stage_p.py / answer_writer.py recognise blocked tool results by it.
	if (isOutside(cwd, rel)) return { error: "[guard] Access blocked: outside workspace" };
	const full = path.resolve(cwd, rel);
	// 2026-12-15: the raw path is not returned. A model once put its whole draft answer into path and got it back as a tool result.
	if (!fs.existsSync(full)) return { error: "File not found" };
	let data;
	try { data = JSON.parse(fs.readFileSync(full, "utf8")); } catch { return { error: "Invalid JSON" }; }
	let cur = [["", data]];
	for (const s of parse(query)) {
		const next = [];
		for (const [loc, v] of cur) {
			if (s.key !== undefined) {
				if (s.key === "*" && v && typeof v === "object") for (const [k, x] of Object.entries(v)) next.push([`${loc}.${k}`, x]);
				else if (v && typeof v === "object" && !Array.isArray(v) && s.key in v) next.push([loc ? `${loc}.${s.key}` : s.key, v[s.key]]);
				else if (Array.isArray(v)) v.forEach((x, i) => { if (x && typeof x === "object" && s.key in x) next.push([`${loc}[${i}].${s.key}`, x[s.key]]); });
			} else if (s.all) {
				if (Array.isArray(v)) v.forEach((x, i) => next.push([`${loc}[${i}]`, x]));
				else if (v && typeof v === "object") for (const [k, x] of Object.entries(v)) next.push([`${loc}.${k}`, x]);
			} else if (s.index !== undefined) {
				if (Array.isArray(v) && v.at(s.index) !== undefined) next.push([`${loc}[${s.index}]`, v.at(s.index)]);
			} else {
				const items = Array.isArray(v) ? v.map((x, i) => [`${loc}[${i}]`, x]) : [[loc, v]];
				for (const [l, x] of items) if (x && typeof x === "object" && String(x[s.where]) === s.equals) next.push([l, x]);
			}
		}
		cur = next;
	}
	return { matches: cur };
}

function show(v) {
	if (v && typeof v === "object") {
		const s = JSON.stringify(v);
		return s.length <= 300 ? s : `${Array.isArray(v) ? `list of ${v.length}` : `object with keys ${Object.keys(v).join(", ")}`} (too long to show; query a key inside it)`;
	}
	return JSON.stringify(v);
}

export function format(r) {
	const m = r.matches;
	if (!m.length) return "0 matches. Check the key names in the file's structure and try again.";
	const lines = m.slice(0, 40).map(([l, v]) => `${l || "(root)"} = ${show(v)}`);
	const out = [`${m.length} match${m.length === 1 ? "" : "es"}:`, ...lines];
	if (m.length > 40) out.push(`(+${m.length - 40} more)`);
	const nums = m.filter(([, v]) => typeof v === "number");
	if (nums.length >= 2 && nums.length === m.length) {
		const lo = nums.reduce((a, b) => (b[1] < a[1] ? b : a)), hi = nums.reduce((a, b) => (b[1] > a[1] ? b : a));
		out.push(`smallest: ${lo[0]} = ${lo[1]}`, `largest: ${hi[0]} = ${hi[1]}`);
	}
	return out.join("\n");
}

export default function (pi) {
	pi.registerTool({
		name: "json_query",
		label: "JSON query",
		description: "Read values from a JSON file without reading the whole file. Returns how many values match and each value with its location; for numbers also the smallest and the largest. Query syntax: keys separated by dots, [*] for every element of a list, [key=value] for the list elements whose key equals value. Examples: \"updated\", \"groups[*].items[*].status\", \"groups[*].items[id=abc].status\", \"groups[*].items[status=met]\".",
		parameters: { type: "object", required: ["path", "query"], properties: {
			path: { type: "string", description: "Relative path of the JSON file, for example \"docs/progress.json\"" },
			query: { type: "string", description: "For example \"groups[*].items[id=abc].status\"" },
		} },
		async execute(_id, params, _signal, _onUpdate, ctx) {
			let r;
			try { r = queryJson(ctx?.cwd || process.cwd(), params?.path || "", params?.query || ""); } catch (e) { throw new Error(e.message); }
			if (r.error) throw new Error(r.error);
			return { content: [{ type: "text", text: format(r) }], details: {} };
		},
	});
}
