// Stage BU (PLAN.md): search step of research_pipeline_v2.py, no LFM3.
//   node widen_cli_v2.mjs '<json {"request","query","extra":[...],"top","log"}>'
//   -> {"tag","queries","candidates","results":[{title,url,snippet,p}]}
// Queries = query + extra (made by code) + the English field name and "<name> github" when d1 picks a wiki tag (stage BN's pickTag).
// All results are merged by URL (8 per query) and ranked by d1 (judgeResults); the top `top` are returned.
import { expandSearch } from "../search/pi/search_tools.js";
import { pickTag, loadTagIndex, judgeResults, fileLog } from "../search/pi/search_expand.js";
const a = JSON.parse(process.argv[2]);
const search = expandSearch();
const log = a.log ? fileLog(a.log) : () => {};
let pick = null;
try { pick = await pickTag(a.request, loadTagIndex(), undefined, log); } catch (e) { log({ step: "tag_error", error: String(e).slice(0, 300) }); }
const queries = [...new Set([a.query, ...(a.extra || []), ...(pick?.english ? [pick.english, `${pick.english} github`] : [])].filter(Boolean))];
const byUrl = new Map();
for (const q of queries) {
	const rs = await search(q, 8); log({ step: "search", q, n: rs.length, urls: rs.map((r) => r.url) });
	for (const r of rs) if (r.url && !byUrl.has(r.url)) byUrl.set(r.url, { ...r, q });
}
const scored = await judgeResults(a.request, [...byUrl.values()]);
scored.sort((x, y) => (y.p ?? -1) - (x.p ?? -1));
log({ step: "rank", ranked: scored.map(({ url, title, p, q }) => ({ url, title, p, q })) });
console.log(JSON.stringify({ tag: pick?.english ? pick.tag : null, queries, candidates: scored.length,
	results: scored.slice(0, a.top ?? 16).map(({ title, url, snippet, p }) => ({ title, url, snippet, p })) }));
