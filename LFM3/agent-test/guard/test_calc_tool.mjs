// Offline checks of calc_tool.js. Rerun: node guard/test_calc_tool.mjs
import { evaluate } from "./calc_tool.js";
import path from "node:path"; import { fileURLToPath } from "node:url";
const ws = path.join(path.dirname(fileURLToPath(import.meta.url)), "..", "stage_aa_ws");
let fail = 0; const ok = (n, c) => { console.log(c ? "ok  " : "FAIL", n); if (!c) fail++; };
const E = "results/e83_summary.json", P = "docs/progress.json", L = "classified.recorded.legs";
const e = (x, r = E) => evaluate(x, ws, r);
ok("plain", e("1 + 2 * 3") === 7 && e("(1+2)*3") === 9 && e("2**10") === 1024 && e("-3 + 1") === -2 && e("1_000 / 4") === 250);
ok("list mb", JSON.stringify(e(`round(q("${L}[*].P_leg") / 1e6, 1)`)) === "[5736.1,5756.2,5745]");
ok("mean", e(`round(mean(q("${L}[*].P_leg")) / 1e6, 1)`) === 5745.8);
ok("range", e(`round((max(q("${L}[*].P_leg")) - min(q("${L}[*].P_leg"))) / 1e6, 1)`) === 20.1);
ok("identity", JSON.stringify(e(`6e9 - q("${L}[*].P_leg") - q("${L}[*].margin_to_6e9")`)) === "[0,0,0]");
ok("sum of list field", e(`round(sum(q("${L}[leg=1].http_wall")), 1)`) === 346.6);
ok("rate mean", e(`round(mean(q("${L}[leg=2].completion_tokens") / q("${L}[leg=2].http_wall")), 2)`) === 2.95);
ok("share", e(`len(q("groups[*].items[status=met]")) / len(q("groups[*].items[*]")) * 100`, P) === 25);
let err = ""; try { e("open('x')"); } catch (x) { err = x.message; } ok("no eval", err.includes("unknown name"));
try { e(`q("nothing")`); err = ""; } catch (x) { err = x.message; } ok("0 matches error", err.includes("0 matches"));
process.exit(fail ? 1 : 0);
