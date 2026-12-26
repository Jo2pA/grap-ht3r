// Offline checks of json_tool.js on the stage AA fixture. Rerun: node guard/test_json_tool.mjs
import { queryJson, format } from "./json_tool.js";
import path from "node:path"; import { fileURLToPath } from "node:url";
const ws = path.join(path.dirname(fileURLToPath(import.meta.url)), "..", "stage_aa_ws");
let fail = 0; const ok = (n, c) => { console.log(c ? "ok  " : "FAIL", n); if (!c) fail++; };
const q = (f, s) => format(queryJson(ws, f, s));
const P = "docs/progress.json", E = "results/e83_summary.json";
ok("fixed value", q(P, "updated").includes("updated = \"2026-10-13T21:30:52+09:00\""));
ok("filter then key", q(P, "groups[*].items[id=resident6].status").includes("= \"not_met\""));
ok("count by filter", q(P, "groups[*].items[status=partial]").startsWith("4 matches"));
ok("all statuses 12", q(P, "groups[*].items[*].status").startsWith("12 matches"));
ok("list of lists keys", q(P, "groups[*].items").includes("groups[0].items = list of 9") || q(P, "groups[*].items").includes("groups[0].items"));
ok("$ prefix ok", q(P, "$.updated").includes("2026-10-13"));
ok("numbers min", q(E, "classified.recorded.legs[*].margin_to_6e9").includes("smallest: classified.recorded.legs[1].margin_to_6e9 = 243753912"));
ok("band", q(E, "classified.band").includes("runtime_boundary_256_passes"));
ok("no match message", q(P, "nothing.here").startsWith("0 matches"));
ok("outside blocked", queryJson(ws, "../../x.json", "a").error?.includes("[guard]"));
console.log(q(P, "groups[*].items").slice(0, 300));
// 2026-12-15: a not-found error does not echo the path (short or long, with newlines and a dummy marker).
const nf1 = queryJson(ws, "no_such_file.json", "a");
ok("not found: plain message, no path", nf1.error === "File not found" && !nf1.matches);
const longPath = "```\n- draft line ZZ_DUMMY_7f3a\n" + "x".repeat(3000) + "\nhf jobs --run quantize";
const nf2 = queryJson(ws, longPath, "a");
ok("not found: long multi-line path not echoed", nf2.error === "File not found" && !nf2.error.includes("ZZ_DUMMY") && !nf2.error.includes("hf jobs"));
// 2026-12-15: blocked and invalid-JSON errors are fixed messages (no path, no parser detail).
const out1 = queryJson(ws, "../../ZZ_DUMMY_out\nx.json", "a");
ok("outside: refused with fixed message", out1.error === "[guard] Access blocked: outside workspace" && !out1.matches);
const os_ = await import("node:os"), fs_ = await import("node:fs");
const tmp = fs_.mkdtempSync(path.join(os_.tmpdir(), "jt-"));
fs_.writeFileSync(path.join(tmp, "ZZ_DUMMY_bad.json"), '{"a": ZZ_DUMMY_value');
const bad = queryJson(tmp, "ZZ_DUMMY_bad.json", "a");
fs_.rmSync(tmp, { recursive: true });
ok("invalid JSON: fixed message, no path or dummy text", bad.error === "Invalid JSON" && !bad.error.includes("ZZ_DUMMY") && !bad.matches);
process.exit(fail ? 1 : 0);
