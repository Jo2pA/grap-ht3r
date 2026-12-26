// Stage AB (2026-11-15): an arithmetic tool for a small model. calc(expression, path?) -> exact result. No eval: a small parser.
// Numbers, + - * / ** %, parentheses, lists [a, b], and functions:
//   q("query")   values from the JSON file `path` (same query syntax as json_query); one match -> a number, several -> a list
//   sum mean min max len round(x, digits) abs
//   list arithmetic works element by element: q("legs[*].P_leg") / 1e6 ; q("a[*]") / q("b[*]")
import fs from "node:fs";
import path from "node:path";
import { isOutside } from "./guard.js";
import { queryJson } from "./json_tool.js";

function tokenize(s) {
	const out = []; let i = 0;
	while (i < s.length) {
		const c = s[i];
		if (/\s/.test(c)) { i++; continue; }
		const num = s.slice(i).match(/^(\d[\d_]*(\.\d+)?|\.\d+)(e[+-]?\d+)?/i);
		if (num) { out.push({ t: "num", v: Number(num[0].replace(/_/g, "")) }); i += num[0].length; continue; }
		const id = s.slice(i).match(/^[A-Za-z_]\w*/);
		if (id) { out.push({ t: "id", v: id[0] }); i += id[0].length; continue; }
		if (c === '"' || c === "'") { const j = s.indexOf(c, i + 1); if (j < 0) throw new Error("a string is not closed"); out.push({ t: "str", v: s.slice(i + 1, j) }); i = j + 1; continue; }
		if (s.startsWith("**", i)) { out.push({ t: "op", v: "**" }); i += 2; continue; }
		if ("+-*/%(),[]".includes(c)) { out.push({ t: "op", v: c }); i++; continue; }
		throw new Error(`cannot read ${JSON.stringify(s.slice(i, i + 10))}`);
	}
	return out;
}

const elementwise = (a, b, f) => {
	if (Array.isArray(a) && Array.isArray(b)) { if (a.length !== b.length) throw new Error(`lists of different length (${a.length} and ${b.length})`); return a.map((x, i) => f(x, b[i])); }
	if (Array.isArray(a)) return a.map((x) => f(x, b));
	if (Array.isArray(b)) return b.map((y) => f(a, y));
	return f(a, b);
};
const flat = (args) => args.flat(Infinity);
const num = (x) => { if (typeof x !== "number" || Number.isNaN(x)) throw new Error(`not a number: ${JSON.stringify(x)}`); return x; };

export function evaluate(expr, cwd, rel) {
	const tk = tokenize(String(expr || "")); let p = 0;
	const peek = () => tk[p], take = () => tk[p++];
	const expect = (v) => { const t = take(); if (!t || t.v !== v) throw new Error(`expected ${v}`); };
	const fns = {
		sum: (...a) => flat(a).reduce((x, y) => x + num(y), 0),
		mean: (...a) => { const v = flat(a); if (!v.length) throw new Error("mean of nothing"); return v.reduce((x, y) => x + num(y), 0) / v.length; },
		min: (...a) => Math.min(...flat(a).map(num)), max: (...a) => Math.max(...flat(a).map(num)), len: (...a) => flat(a).length,
		abs: (x) => elementwise(x, 0, (a) => Math.abs(num(a))),
		round: (x, d = 0) => elementwise(x, d, (a, n) => { const f = 10 ** n; return Math.round(num(a) * f) / f; }),
		q: (query) => {
			if (!rel) throw new Error('q() needs the "path" of a JSON file');
			const r = queryJson(cwd, rel, query); if (r.error) throw new Error(r.error);
			const v = r.matches.map(([, x]) => x); if (!v.length) throw new Error(`q(${JSON.stringify(query)}) found 0 matches`);
			return v.length === 1 ? (Array.isArray(v[0]) ? v[0] : v[0]) : v;
		},
	};
	function primary() {
		const t = take(); if (!t) throw new Error("the expression ends too early");
		if (t.t === "num") return t.v;
		if (t.t === "str") return t.v;
		if (t.v === "(") { const v = add(); expect(")"); return v; }
		if (t.v === "[") { const v = []; if (peek()?.v !== "]") { v.push(add()); while (peek()?.v === ",") { take(); v.push(add()); } } expect("]"); return v; }
		if (t.v === "-") return elementwise(unary(), 0, (a) => -num(a));
		if (t.t === "id") {
			if (!fns[t.v]) throw new Error(`unknown name ${t.v}. Use numbers, q("..."), sum, mean, min, max, len, round, abs`);
			expect("("); const args = []; if (peek()?.v !== ")") { args.push(add()); while (peek()?.v === ",") { take(); args.push(add()); } } expect(")");
			return fns[t.v](...args);
		}
		throw new Error(`unexpected ${t.v}`);
	}
	function unary() { return primary(); }
	function pow() { let a = unary(); while (peek()?.v === "**") { take(); const b = unary(); a = elementwise(a, b, (x, y) => num(x) ** num(y)); } return a; }
	function mul() { let a = pow(); while (["*", "/", "%"].includes(peek()?.v)) { const o = take().v; const b = pow(); a = elementwise(a, b, (x, y) => (o === "*" ? num(x) * num(y) : o === "/" ? num(x) / num(y) : num(x) % num(y))); } return a; }
	function add() { let a = mul(); while (["+", "-"].includes(peek()?.v)) { const o = take().v; const b = mul(); a = elementwise(a, b, (x, y) => (o === "+" ? num(x) + num(y) : num(x) - num(y))); } return a; }
	const v = add(); if (p < tk.length) throw new Error(`unexpected ${tk[p].v}`);
	return v;
}

export default function (pi) {
	pi.registerTool({
		name: "calc",
		label: "Calculate",
		description: "Calculate exactly. Never do arithmetic in your head; use this tool. Numbers, + - * / ** %, parentheses, lists [1, 2], and functions sum, mean, min, max, len, round(x, digits), abs. "
			+ "With \"path\" set to a JSON file, q(\"query\") gives the values from that file (same query syntax as json_query), so you do not need to copy numbers. Lists work element by element. "
			+ "Examples: round(mean(q(\"legs[*].size\")) / 1e6, 1)  |  max(q(\"legs[*].size\")) - min(q(\"legs[*].size\"))  |  q(\"a[*]\") / q(\"b[*]\")",
		parameters: { type: "object", required: ["expression"], properties: {
			expression: { type: "string", description: "For example round(sum(q(\"items[*].n\")) / 3, 2)" },
			path: { type: "string", description: "Optional relative path of the JSON file that q(...) reads, for example \"results/summary.json\"" },
		} },
		async execute(_id, params, _signal, _onUpdate, ctx) {
			const cwd = ctx?.cwd || process.cwd(); const rel = params?.path || "";
			if (rel && isOutside(cwd, rel)) throw new Error(`[guard] blocked: path ${JSON.stringify(rel)} is outside the current working directory.`);
			if (rel && !fs.existsSync(path.resolve(cwd, rel))) throw new Error(`File not found: ${rel}`);
			const v = evaluate(params?.expression, cwd, rel);
			return { content: [{ type: "text", text: `${params?.expression} = ${JSON.stringify(v)}` }], details: {} };
		},
	});
}
