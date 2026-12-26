// Live check for widen3 (stage BN) with the real d1 (8084), gateway (8321) and, on fallback, LFM3 (8082).
//   node check_widen3_live.mjs <logdir>     -> <logdir>/live_<id>.jsonl, prints a summary per request
import fs from "node:fs";
import path from "node:path";
import { gw, normalizeUrl, expandSearch } from "./search_tools.js";
import { widen3, fileLog } from "./search_expand.js";
const dir = process.argv[2]; fs.mkdirSync(dir, { recursive: true });
const CASES = { N14: ["3Dモデルのポリゴンを自動できれいに作り直してくれるツールはある？", "ポリゴン 作り直し 自動"],
                N20: ["英語のメールを丁寧な日本語に訳してくれるAIはある？", "英語 メール 翻訳 AI"] };
const search = expandSearch();
const fetchPage = async (u) => String((await gw("/fetch", { url: normalizeUrl(u), backend: "searxng", max_chars: 6000 })).markdown || "").trim();
for (const [id, [request, query]] of Object.entries(CASES)) {
	const file = path.join(dir, `live_${id}.jsonl`), log = fileLog(file), t0 = Date.now();
	try {
		const w = await widen3({ request, query, search, fetchPage, log });
		console.log(id, JSON.stringify({ sec: Math.round((Date.now() - t0) / 1000), tag: w.tag ?? null, queries: w.queries, results: w.results.length, top3: w.results.slice(0, 3).map((r) => r.title) }));
	} catch (e) { log({ step: "error", error: String(e).slice(0, 300) }); console.log(id, "ERROR", String(e).slice(0, 200), Math.round((Date.now() - t0) / 1000), "s"); }
}
