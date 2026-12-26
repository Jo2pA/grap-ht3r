// Live smoke test of search_expand.widen (not counted in stage AS). node smoke_widen.mjs "request" "query"  -> smoke_widen.jsonl
import { widen, fileLog } from "../../../search/pi/search_expand.js";
import { gw } from "../../../search/pi/search_tools.js";
const [request, query] = process.argv.slice(2);
const search = async (q, n) => (await gw("/search", { query: q, n, backend: "searxng" })).results.map((x) => ({ title: x.title, url: x.url, snippet: String(x.content || x.snippet || "") }));
const t = Date.now();
const w = await widen({ request, query, search, log: fileLog(new URL("./smoke_widen.jsonl", import.meta.url).pathname) });
console.log(((Date.now() - t) / 1000).toFixed(1) + "s", JSON.stringify(w.queries), "terms:", w.terms);
for (const r of w.results) console.log((r.p ?? -1).toFixed(2), r.title.slice(0, 70), r.url.slice(0, 80));
