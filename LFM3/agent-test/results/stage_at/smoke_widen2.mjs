// Live smoke test of search_expand.widen2 on development questions (not the stage AT questions; not counted).
//   node smoke_widen2.mjs "request" "query"   -> appends every step to smoke_widen2.jsonl
import { widen2, fileLog } from "../../../search/pi/search_expand.js";
import { gw, normalizeUrl } from "../../../search/pi/search_tools.js";
const [request, query] = process.argv.slice(2);
const search = async (q, n) => (await gw("/search", { query: q, n, backend: "searxng" })).results.map((x) => ({ title: x.title, url: x.url, snippet: String(x.content || x.snippet || "") }));
const fetchPage = async (u) => String((await gw("/fetch", { url: normalizeUrl(u), backend: "searxng", max_chars: 6000 })).markdown || "").trim();
const t = Date.now();
const w = await widen2({ request, query, search, fetchPage, log: fileLog(new URL("./smoke_widen2.jsonl", import.meta.url).pathname) });
console.log(((Date.now() - t) / 1000).toFixed(1) + "s", JSON.stringify(w.queries), "terms:", w.terms);
for (const r of w.results) console.log((r.p ?? -1).toFixed(2), r.title.slice(0, 70), r.url.slice(0, 80));
