// Unit tests for search_expand.js (stage AS) with fake search / LFM3 / d1.  node test_search_expand.mjs
import assert from "node:assert/strict";
import { harvestTerms, widen, toEnglish } from "./search_expand.js";
const R = (title, url, snippet) => ({ title, url, snippet });
// harvest: recurring hyphenated / mixed-case terms, not in queries, in >= 2 results
const t = harvestTerms([R("MotionGPT: text-to-motion", "u1", "a text-to-motion model"), R("HY-Motion text-to-motion", "u2", "MotionGPT and HY-Motion"), R("Blender", "u3", "rigging")], ["blender motion"]);
assert.deepEqual(t.map((x) => x.term).sort(), ["MotionGPT", "text-to-motion"]); // HY-Motion is in one result only
assert.equal(harvestTerms([R("text-to-motion", "u1", ""), R("x", "u2", "")]).length, 0, "one result only -> not kept");
assert.equal(harvestTerms([R("text-to-motion a", "u1", ""), R("text-to-motion b", "u2", "")], ["Text-to-Motion model"]).length, 0, "already in queries");
// toEnglish: first line, quotes stripped, thinking off
let body; const q = await toEnglish("動きを生成するモデル", async (b) => { body = b; return { choices: [{ message: { content: '{"english_query": " text to 3D motion model "}' } }] }; });
assert.equal(q, "text to 3D motion model"); assert.equal(body.chat_template_kwargs.enable_thinking, false); assert.ok(body.response_format);
await assert.rejects(toEnglish("x", async () => ({ choices: [{ message: { content: '{"english_query": "動きの生成"}' } }] })), /no English query/);
// widen: queries, term search for p >= 0.5 only, ranking by p, log steps
const searched = [], logs = [];
const search = async (qq) => { searched.push(qq); return qq.startsWith("text-to-motion") ? [R("HY-Motion 1.0", "hy", "text-to-motion model")] : [R("Mixamo", "mx", "rigging, text-to-motion, rig-tool"), R("MDM", "mdm", "text-to-motion rig-tool diffusion")]; };
const ask = async (state, questions) => Object.fromEntries(Object.keys(questions).map((k) => {
	if (state.contexts) return [k, { noul: questions[k].instructions.includes('"text-to-motion"') ? 0.9 : 0.2 }];
	return [k, { noul: state.results[k].startsWith("HY-Motion") ? 0.95 : state.results[k].startsWith("MDM") ? 0.8 : 0.1 }];
}));
const w = await widen({ request: "動きを生成するモデルは？", query: "blender 動き 生成", search, english: async () => "motion generation model", ask, log: (r) => logs.push(r) });
assert.deepEqual(searched, ["blender 動き 生成", "motion generation model", "motion generation model model github", "motion generation model arxiv paper", "text-to-motion model"]);
assert.deepEqual(w.terms, ["text-to-motion"]);
assert.deepEqual(w.results.map((r) => r.url), ["hy", "mdm", "mx"]);
assert.deepEqual(logs.map((l) => l.step), ["english", "search", "search", "search", "search", "terms", "search", "rank"]);
// failure propagates (caller falls back and notes it)
await assert.rejects(widen({ request: "x", query: "x", search, english: async () => { throw new Error("lfm down"); }, ask }));
console.log("search_expand tests: ok");
// ---- v2 (stage AT)
import { toEnglish2, keepTerms, widen2 } from "./search_expand.js";
const e2 = await toEnglish2("x", async () => ({ choices: [{ message: { content: '{"english_query":"blender motion","kind_query":"AI that generates 3D motion from text, not video"}' } }] }));
assert.deepEqual(e2, { english: "blender motion", kind: "AI that generates 3D motion from text, not video" });
assert.equal((await toEnglish2("x", async () => ({ choices: [{ message: { content: '{"english_query":"a b","kind_query":"動き"}' } }] }))).kind, "", "Japanese kind_query dropped");
await assert.rejects(toEnglish2("x", async () => ({ choices: [{ message: { content: '{"english_query":"","kind_query":"a"}' } }] })));
const kt = keepTerms([{ url: "a", body: "This is a Text-to-Motion tool. State-of-the-art.", proposed: ["text-to-motion", "motion capture", "state-of-the-art", "text-to-motion"] },
	{ url: "b", body: "text-to-motion and motion synthesis models", proposed: ["Text-to-Motion", "motion synthesis", "video"] }], ["x text-to-motion", "motion synthesis here", "text-to-motion y"], ["video generator"]);
assert.deepEqual(kt.map((t) => [t.term, t.votes, t.docs]), [["text-to-motion", 2, 2], ["motion synthesis", 1, 1]]);  // not in body / generic / in queries dropped
const s2 = [], l2 = [];
const search2 = async (qq) => { s2.push(qq); return qq.startsWith("text-to-motion") ? [R("HY-Motion 1.0", "hy", "text-to-motion model")] : [R("Guide", "guide", "overview"), R("Mixamo", "mx", "rigging")]; };
const ask2 = async (state, questions) => Object.fromEntries(Object.keys(questions).map((k) => [k, { noul: state.results[k].startsWith("HY-Motion") ? 0.95 : state.results[k].startsWith("Guide") ? 0.8 : 0.1 }]));
const w2 = await widen2({ request: "動き", query: "blender 動き", search: search2, ask: ask2, log: (r) => l2.push(r),
	english: async () => ({ english: "blender animation", kind: "AI motion from text" }),
	fetchPage: async (u) => { if (u === "mx") throw new Error("403"); return "x".repeat(300) + " this field is called text-to-motion generation"; },
	propose: async () => ["text-to-motion", "made-up-term"] });
assert.deepEqual(s2, ["blender 動き", "blender animation", "AI motion from text", "AI motion from text model github", "text-to-motion model"]);
assert.deepEqual(w2.terms, ["text-to-motion"]);
assert.deepEqual(w2.results.map((r) => r.url), ["hy", "guide", "mx"]);
assert.ok(l2.some((l) => l.step === "fetch_error" && l.url === "mx"));
console.log("search_expand v2 tests: ok");
