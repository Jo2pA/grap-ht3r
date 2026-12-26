// Search widening by code (2026-11-17, agent-test/PLAN.md stage AS). Used by search_tools.js only when SEARCH_EXPAND=1.
// Problem it targets: LFM3 does not know a field's name (e.g. "text-to-motion") and only paraphrases the request in its
// own language, so it never reaches the pages that use that name. On the first web_search of a run, code (not LFM3):
//  1. turns the request into a short English query with a tools-free LFM3 call, and searches 4 queries
//     (the model's query, English, English + "model github", English + "arxiv paper");
//  2. picks English technical terms that recur in the results (hyphenated words, mixed-case names), asks d1 which of them
//     name a kind of tool/model/method that does what the request asks, and searches "<term> model" for the top 2 (p >= 0.5);
//  3. asks d1, per result, whether it describes a specific tool/model/service that does what the request asks, and
//     returns the results in that order (top 8) with the terms found.
// Every step's input and output goes to SEARCH_EXPAND_LOG (jsonl). On any failure the caller falls back to a plain search.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const LFM_URL = process.env.LFM_URL || "http://127.0.0.1:8082/v1/chat/completions";
const D1_URL = process.env.D1_URL || "http://127.0.0.1:8084/v1/systemone";

async function post(url, body, ms) {
	const r = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal: AbortSignal.timeout(ms) });
	if (!r.ok) throw new Error(`${url} HTTP ${r.status}`);
	return r.json();
}

// The request is passed as quoted data and the reply is forced to JSON: with the request as a plain user message, LFM3
// answered it (in Japanese) instead of rewriting it (2026-11-17, results/stage_as/try_english*.py).
const ENG_SCHEMA = { type: "object", properties: { english_query: { type: "string" } }, required: ["english_query"] };
export async function toEnglish(request, call = (b) => post(LFM_URL, b, 60_000)) {
	const d = await call({ messages: [
		{ role: "system", content: "You write English web search queries. Do not answer the request." },
		{ role: "user", content: "Here is a request written in Japanese:\n<<<\n" + String(request).slice(0, 600) + "\n>>>\nWrite one short English web search query (at most 10 words) that would find what the request is looking for. Leave out instructions about answer language, length or citations." }],
		max_tokens: 80, temperature: 0.1, chat_template_kwargs: { enable_thinking: false },
		response_format: { type: "json_schema", json_schema: { name: "out", schema: ENG_SCHEMA } } });
	const q = String(JSON.parse(d?.choices?.[0]?.message?.content || "{}").english_query || "").trim().slice(0, 120);
	if (!q || /[\u3040-\u30ff\u4e00-\u9fff]/.test(q)) throw new Error(`no English query: ${JSON.stringify(q)}`);
	return q;
}

const HYPHEN = /\b[A-Za-z][A-Za-z0-9]*(?:-[A-Za-z0-9]+){1,3}\b/g;
const MIXED = /\b[A-Z][a-z0-9]+[A-Z][A-Za-z0-9]*\b|\b[A-Z]{2,}[a-z]+[A-Za-z0-9]*\b/g;
// Terms that appear in at least minDocs different results, not already in the queries. Returns [{term, docs, context}].
export function harvestTerms(results, queries = [], minDocs = 2, max = 8) {
	const seen = new Map();
	const inQueries = queries.join(" ").toLowerCase();
	for (const r of results) {
		const text = `${r.title || ""} ${r.snippet || ""}`;
		const here = new Set();
		for (const m of [...text.matchAll(HYPHEN), ...text.matchAll(MIXED)]) {
			const t = m[0], key = t.toLowerCase();
			if (key.length < 4 || here.has(key) || inQueries.includes(key)) continue;
			here.add(key);
			const s = seen.get(key) || { term: t, docs: 0, context: text.slice(Math.max(0, m.index - 80), m.index + t.length + 80) };
			s.docs += 1; seen.set(key, s);
		}
	}
	return [...seen.values()].filter((s) => s.docs >= minDocs).sort((a, b) => b.docs - a.docs).slice(0, max);
}

async function askD1(state, questions, call = (b) => post(D1_URL, b, 60_000)) {
	const d = await call({ state, questions });
	return d.answers || {};
}

export async function judgeTerms(request, terms, ask = askD1) {
	if (!terms.length) return [];
	const state = { request: String(request).slice(0, 600), contexts: Object.fromEntries(terms.map((t, i) => [`t${i}`, t.context])) };
	const questions = Object.fromEntries(terms.map((t, i) => [`t${i}`, { type: "noul",
		instructions: `Is "${t.term}" (used in \`contexts.t${i}\`) the name of a kind of tool, model or method that does what \`request\` asks for?`,
		criteria: { true: `"${t.term}" names that kind of thing, or the field of such tools.`,
			false: `"${t.term}" is a general word, a product feature, a file format, or names something that does a different job.` } }]));
	const a = await ask(state, questions);
	return terms.map((t, i) => ({ ...t, p: a?.[`t${i}`]?.noul ?? null }));
}

export async function judgeResults(request, results, ask = askD1, chunk = 8) {
	const out = [];
	for (let s = 0; s < results.length; s += chunk) {
		const part = results.slice(s, s + chunk);
		const state = { request: String(request).slice(0, 600), results: Object.fromEntries(part.map((r, i) => [`r${i}`, `${r.title}\n${r.url}\n${String(r.snippet || "").slice(0, 300)}`])) };
		const questions = Object.fromEntries(part.map((_, i) => [`r${i}`, { type: "noul",
			instructions: `Does \`results.r${i}\` describe a specific tool, model or service that does what \`request\` asks for?`,
			criteria: { true: "The result names such a tool, model or service, or lists several of them.",
				false: "The result is about something else, a general tutorial, a different kind of tool, or names nothing specific." } }]));
		const a = await ask(state, questions);
		part.forEach((r, i) => out.push({ ...r, p: a?.[`r${i}`]?.noul ?? null }));
	}
	return out;
}

// search(query, n) -> [{title, url, snippet}]. Returns {results (sorted, top `top`), terms, queries}.
export async function widen({ request, query, search, english = toEnglish, ask = askD1, log = () => {}, top = 8 }) {
	const eng = await english(request);
	log({ step: "english", request: String(request).slice(0, 300), english: eng });
	const queries = [...new Set([String(query), eng, eng && `${eng} model github`, eng && `${eng} arxiv paper`].filter(Boolean))];
	const byUrl = new Map();
	const add = (rs, q) => { for (const r of rs) if (r.url && !byUrl.has(r.url)) byUrl.set(r.url, { ...r, q }); };
	for (const q of queries) { const rs = await search(q, 6); log({ step: "search", q, n: rs.length, urls: rs.map((r) => r.url) }); add(rs, q); }
	const cands = harvestTerms([...byUrl.values()], queries);
	const judged = await judgeTerms(request, cands, ask);
	log({ step: "terms", terms: judged.map(({ term, docs, p }) => ({ term, docs, p })) });
	const chosen = judged.filter((t) => typeof t.p === "number" && t.p >= 0.5).sort((a, b) => b.p - a.p).slice(0, 2);
	for (const t of chosen) { const q = `${t.term} model`; const rs = await search(q, 6); log({ step: "search", q, n: rs.length, urls: rs.map((r) => r.url) }); add(rs, q); queries.push(q); }
	const scored = await judgeResults(request, [...byUrl.values()], ask);
	scored.sort((a, b) => (b.p ?? -1) - (a.p ?? -1));
	log({ step: "rank", ranked: scored.map(({ url, p, q }) => ({ url, p, q })) });
	return { results: scored.slice(0, top), terms: chosen.map((t) => t.term), queries };
}

export function fileLog(path = process.env.SEARCH_EXPAND_LOG) {
	return (rec) => { if (path) try { fs.appendFileSync(path, JSON.stringify({ t: Date.now(), ...rec }) + "\n"); } catch {} };
}

// ---- v2 (2026-11-17, PLAN.md stage AT), used when SEARCH_EXPAND=2. Changes from v1 (kept above for reruns):
//  - two English queries: english_query, and kind_query (what goes in / what comes out, keeps "not ...", no product names);
//  - field terms come from the bodies of the top 3 pages: LFM3 proposes terms per page, code keeps only terms that are
//    literally in that page; d1's term judgement (which kept general words in stage AS) is not used.
const ENG2_SCHEMA = { type: "object", properties: { english_query: { type: "string" }, kind_query: { type: "string" } }, required: ["english_query", "kind_query"] };
const JP = /[぀-ヿ一-鿿]/;
export async function toEnglish2(request, call = (b) => post(LFM_URL, b, 60_000)) {
	const d = await call({ messages: [
		{ role: "system", content: "You write English web search queries. Do not answer the request." },
		{ role: "user", content: "Here is a request written in Japanese:\n<<<\n" + String(request).slice(0, 600) + "\n>>>\nWrite two short English web search queries (each at most 12 words).\n- english_query: finds what the request is looking for.\n- kind_query: describes the kind of tool by what goes in and what comes out (like \"AI that generates X from Y\"). If the request says \"not ...\", keep that condition. Do not include names of software products.\nLeave out instructions about answer language, length or citations." }],
		max_tokens: 120, temperature: 0.1, chat_template_kwargs: { enable_thinking: false },
		response_format: { type: "json_schema", json_schema: { name: "out", schema: ENG2_SCHEMA } } });
	const o = JSON.parse(d?.choices?.[0]?.message?.content || "{}");
	const clean = (s) => String(s || "").trim().slice(0, 140);
	const english = clean(o.english_query), kind = clean(o.kind_query);
	if (!english || JP.test(english)) throw new Error(`no English query: ${JSON.stringify(english)}`);
	return { english, kind: kind && !JP.test(kind) ? kind : "" };
}

const TERMS_SCHEMA = { type: "object", properties: { terms: { type: "array", maxItems: 5, items: { type: "string" } } }, required: ["terms"] };
export async function proposeTerms(request, body, call = (b) => post(LFM_URL, b, 90_000)) {
	const d = await call({ messages: [
		{ role: "system", content: "You pick terms from a text. Do not answer the request." },
		{ role: "user", content: "Request (Japanese):\n<<<\n" + String(request).slice(0, 600) + "\n>>>\nText of a web page:\n<<<\n" + String(body).slice(0, 6000) + "\n>>>\nList up to 5 English terms that appear in the text and are the name of the field, technique or category of tool that the request is about (for example \"speech-to-text\", \"optical character recognition\", \"image upscaling\"). Copy each term exactly as written in the text. Do not list product or company names, and do not list general words. If there is none, return an empty list." }],
		max_tokens: 150, temperature: 0.1, chat_template_kwargs: { enable_thinking: false },
		response_format: { type: "json_schema", json_schema: { name: "out", schema: TERMS_SCHEMA } } });
	const o = JSON.parse(d?.choices?.[0]?.message?.content || "{}");
	return Array.isArray(o.terms) ? o.terms.map((t) => String(t).trim()) : [];
}

const GENERIC = /^(state-of-the-art|high-quality|high-resolution|real-time|open-source|ai-powered|ai-driven|ai-generated|ai-based|easy-to-use|step-by-step|end-to-end|user-friendly|low-cost|well-known|built-in|all-in-one|third-party|web-based|cloud-based|browser-based|ai|artificial intelligence|machine learning|deep learning|software|tool|tools|model|models|app|online|free)$/i;
// Keeps proposed terms that are literally in the page they were proposed from; drops general words and query words.
// pages: [{url, body, proposed: [...]}]; texts: every text seen (snippets and bodies). Returns [{term, votes, docs}] sorted.
export function keepTerms(pages, texts, queries = []) {
	const inQueries = queries.join(" ").toLowerCase();
	const m = new Map();
	for (const p of pages) {
		const low = p.body.toLowerCase(), here = new Set();
		for (const t of p.proposed) {
			const key = t.toLowerCase().replace(/\s+/g, " ");
			if (key.length < 3 || key.length > 40 || !/[a-z]/.test(key) || JP.test(key) || GENERIC.test(key) || here.has(key)) continue;
			if (!low.includes(key) || inQueries.includes(key)) continue;
			here.add(key);
			const s = m.get(key) || { term: t.replace(/\s+/g, " "), votes: 0, docs: 0 };
			s.votes += 1; m.set(key, s);
		}
	}
	for (const [key, s] of m) s.docs = texts.filter((x) => x.toLowerCase().includes(key)).length;
	return [...m.values()].sort((a, b) => b.votes - a.votes || b.docs - a.docs);
}

export async function widen2({ request, query, search, fetchPage, english = toEnglish2, propose = proposeTerms, ask = askD1, log = () => {}, top = 8, pagesN = 3 }) {
	const eng = await english(request);
	log({ step: "english", request: String(request).slice(0, 300), english: eng.english, kind: eng.kind });
	const queries = [...new Set([String(query), eng.english, eng.kind, eng.kind && `${eng.kind} model github`].filter(Boolean))];
	const byUrl = new Map();
	const add = (rs, q) => { for (const r of rs) if (r.url && !byUrl.has(r.url)) byUrl.set(r.url, { ...r, q }); };
	for (const q of queries) { const rs = await search(q, 6); log({ step: "search", q, n: rs.length, urls: rs.map((r) => r.url) }); add(rs, q); }
	let scored = await judgeResults(request, [...byUrl.values()], ask);
	scored.sort((a, b) => (b.p ?? -1) - (a.p ?? -1));
	const pages = [];
	for (const r of scored) {
		if (pages.length >= pagesN) break;
		let body = "";
		try { body = String(await fetchPage(r.url) || ""); } catch (e) { log({ step: "fetch_error", url: r.url, error: String(e).slice(0, 150) }); continue; }
		if (body.length < 300) { log({ step: "fetch_short", url: r.url, chars: body.length }); continue; }
		let proposed = [];
		try { proposed = await propose(request, body); } catch (e) { log({ step: "propose_error", url: r.url, error: String(e).slice(0, 150) }); }
		log({ step: "page", url: r.url, chars: body.length, proposed });
		pages.push({ url: r.url, body, proposed });
	}
	const texts = [...[...byUrl.values()].map((r) => `${r.title} ${r.snippet}`), ...pages.map((p) => p.body)];
	const kept = keepTerms(pages, texts, queries);
	log({ step: "terms", terms: kept });
	const chosen = kept.slice(0, 2);
	const fresh = [];
	for (const t of chosen) {
		const q = `${t.term} model`; const rs = await search(q, 6); log({ step: "search", q, n: rs.length, urls: rs.map((r) => r.url) });
		for (const r of rs) if (r.url && !byUrl.has(r.url)) { byUrl.set(r.url, { ...r, q }); fresh.push({ ...r, q }); }
		queries.push(q);
	}
	if (fresh.length) { scored = [...scored, ...(await judgeResults(request, fresh, ask))]; scored.sort((a, b) => (b.p ?? -1) - (a.p ?? -1)); }
	log({ step: "rank", ranked: scored.map(({ url, title, p, q }) => ({ url, title, p, q })) });
	return { results: scored.slice(0, top), terms: chosen.map((t) => t.term), queries };
}

// ---- v3 (2026-11-18, agent-test/PLAN.md stages BB-BN), used when SEARCH_EXPAND=3.
// Picks one LLM Wiki tag that names the request's task, then searches its English field name. No text generation:
//  1. d1 ranks the task tags of tag_index.json (built by agent-test/build_tag_index.py from Opus's one-time descriptions);
//  2. d1 checks the top 5 against each tag's input/output description; a tag passes with both >= 0.7;
//  3. a passing tag marked "broad" cannot be the answer. If no specific tag passes (or anything fails), widen2 runs as before.
export const TAG_INDEX = process.env.TAG_INDEX || path.join(path.dirname(fileURLToPath(import.meta.url)), "tag_index.json");
export function loadTagIndex(p = TAG_INDEX) { return JSON.parse(fs.readFileSync(p, "utf8")); }
const RANK_Q = (tag) => ({ type: "noul", instructions: `Is "${tag}" the name of the field or kind of tool that does what \`request\` asks for?`,
	criteria: { true: "Tools in this field take what the request gives and produce what the request wants.", false: "Tools in this field take or produce something different from what the request asks for." } });
const IO_Q = {
	in: { type: "noul", instructions: "Is `tag.input` the same kind of thing that `request` gives?", criteria: { true: "The request gives that kind of thing.", false: "The request gives a different kind of thing." } },
	out: { type: "noul", instructions: "Is `tag.output` the same kind of thing that `request` wants?", criteria: { true: "The request wants that kind of result.", false: "The request wants a different kind of result." } } };
export async function pickTag(request, index, ask = askD1, log = () => {}, chunk = 8, top = 5) {
	const req = String(request).slice(0, 600), ranked = [];
	for (let s = 0; s < index.length; s += chunk) {
		const part = index.slice(s, s + chunk);
		const a = await ask({ request: req }, Object.fromEntries(part.map((e, i) => [`t${i}`, RANK_Q(e.tag)])));
		part.forEach((e, i) => ranked.push({ e, p: typeof a?.[`t${i}`]?.noul === "number" ? a[`t${i}`].noul : -1 }));
	}
	ranked.sort((a, b) => b.p - a.p);
	const judged = [];
	for (const { e } of ranked.slice(0, top)) {
		const a = await ask({ request: req, tag: { name: e.tag, input: e.input, output: e.output, gloss: e.gloss } }, IO_Q);
		const pin = a?.in?.noul, pout = a?.out?.noul, num = typeof pin === "number" && typeof pout === "number";
		const state = num && pin >= 0.7 && pout >= 0.7 ? "pass" : num && (pin < 0.3 || pout < 0.3) ? "fail" : "unsure";
		judged.push({ tag: e.tag, breadth: e.breadth, in: pin, out: pout, state });
	}
	const ok = judged.filter((j) => j.state === "pass" && j.breadth !== "broad").sort((a, b) => b.in * b.out - a.in * a.out);
	const pick = ok.length ? index.find((e) => e.tag === ok[0].tag) : null;
	log({ step: "tag", top: ranked.slice(0, top).map((x) => ({ tag: x.e.tag, p: x.p })), judged, pick: pick?.tag ?? null, english: pick?.english ?? null });
	return pick;
}

export async function widen3({ request, query, search, fetchPage, index, ask = askD1, log = () => {}, top = 8, fallback = widen2 }) {
	let pick = null;
	try { pick = await pickTag(request, index ?? loadTagIndex(), ask, log); }
	catch (e) { log({ step: "tag_error", error: String(e).slice(0, 300) }); }
	if (!pick || !pick.english) {
		log({ step: "tag_fallback", reason: pick ? `no English name for ${pick.tag}` : "no specific tag" });
		return fallback({ request, query, search, fetchPage, ask, log, top });
	}
	const queries = [...new Set([String(query), pick.english, `${pick.english} github`])];
	const byUrl = new Map();
	for (const q of queries) { const rs = await search(q, 6); log({ step: "search", q, n: rs.length, urls: rs.map((r) => r.url) }); for (const r of rs) if (r.url && !byUrl.has(r.url)) byUrl.set(r.url, { ...r, q }); }
	const scored = await judgeResults(request, [...byUrl.values()], ask);
	scored.sort((a, b) => (b.p ?? -1) - (a.p ?? -1));
	log({ step: "rank", ranked: scored.map(({ url, title, p, q }) => ({ url, title, p, q })) });
	return { results: scored.slice(0, top), terms: [pick.english], queries, tag: pick.tag };
}
