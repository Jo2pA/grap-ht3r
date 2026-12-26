// Stage BT (PLAN.md): search step of research_pipeline.py, no LFM3.
//   node widen_cli.mjs '<json {"request","query","top","log"}>'  -> prints {"tag","queries","results":[{title,url,snippet,p}]}
// widen3 (stage BN: d1 picks a wiki tag, adds its English field name, d1 re-ranks). When no tag is picked, the fallback
// searches the plain query only and lets d1 rank it (widen2 is not used: it asks LFM3 for English terms).
import { expandSearch } from "../search/pi/search_tools.js";
import { widen3, judgeResults, fileLog } from "../search/pi/search_expand.js";
const a = JSON.parse(process.argv[2]);
const search = expandSearch();
const log = a.log ? fileLog(a.log) : () => {};
const fallback = async ({ request, query, log, top }) => {
	const rs = await search(query, 8); log({ step: "search", q: query, n: rs.length, urls: rs.map((r) => r.url) });
	const scored = await judgeResults(request, rs); scored.sort((x, y) => (y.p ?? -1) - (x.p ?? -1));
	log({ step: "rank", ranked: scored.map(({ url, title, p }) => ({ url, title, p })) });
	return { results: scored.slice(0, top), queries: [query], tag: null };
};
const w = await widen3({ request: a.request, query: a.query, search, fetchPage: async () => "", log, top: a.top ?? 12, fallback });
console.log(JSON.stringify({ tag: w.tag ?? null, queries: w.queries, results: w.results.map(({ title, url, snippet, p }) => ({ title, url, snippet, p })) }));
