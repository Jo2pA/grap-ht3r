// node check_web_fetch_live.mjs   (2026-11-16) — calls the real web_fetch tool once with a Japanese URL.
// Needs: zsh ~/Desktop/Void/LFM3/search/search.sh start. Pass: the result is page text, not "connection_error".
import ext from "./search_tools.js";
const tools = {};
ext({ registerTool: (t) => { tools[t.name] = t; } });
const url = process.argv[2] || "https://ja.wikipedia.org/wiki/量子化";
const r = await tools.web_fetch.execute("check", { url, max_chars: 300 });
const out = r.content[0].text;
console.log(`url: ${url}`);
console.log(out.slice(0, 300).replace(/\n/g, " / "));
process.exit(/connection_error|UnicodeEncodeError|web_fetch error/.test(out) ? 1 : 0);
