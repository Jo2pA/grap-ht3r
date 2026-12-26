// 2026-11-16: "調べ方の型: モデル選び" — input is validated before anything runs; runModelScout passes the family word
// as an argument (no shell) and returns the script's markdown. A stub script stands in for model_scout.py (no network).
import test from "node:test";
import assert from "node:assert/strict";
import { mkdtemp, readFile, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";
import { runModelScout } from "../app.mjs";

async function stub() {
	const dir = await mkdtemp(path.join(tmpdir(), "piui-scout-"));
	const script = path.join(dir, "stub.py");
	await writeFile(script, `import json, sys
a = sys.argv[1:]; out = a[a.index("--out") + 1]
open(out + ".json", "w").write(json.dumps({"org_candidates": [{"org": "Wan-AI", "original_repos": 26}, {"org": "alibaba-pai", "original_repos": 8}], "args": a}))
open(out + ".md", "w").write("# model choice\\n" + " ".join(a))
`);
	return { dir, script };
}

test("bad family or account names are refused before the script runs", async () => {
	for (const bad of [{ word: "" }, { word: "Wan; rm -rf ~" }, { word: "../x" }, { word: "Wan", org: "a b" }]) {
		await assert.rejects(runModelScout(bad, { python: "/nonexistent", llmCheck: async () => true }), (e) => e.status === 400);
	}
});

test("runModelScout searches by family word, passes --no-llm when LFM3 is down, and returns the markdown", async () => {
	const { dir, script } = await stub();
	try {
		const r = await runModelScout({ word: "Wan" }, { python: "python3", script, outDir: dir, llmCheck: async () => false });
		assert.equal(r.org, "Wan-AI");
		assert.equal(r.llmUsed, false);
		assert.match(r.markdown, /--search Wan --family Wan --out .* --no-llm/);
		const r2 = await runModelScout({ word: "Wan", org: "alibaba-pai" }, { python: "python3", script, outDir: dir, llmCheck: async () => true });
		assert.equal(r2.org, "alibaba-pai");
		assert.match(r2.markdown, /^# model choice\nalibaba-pai --family Wan --out /);
		assert.doesNotMatch(r2.markdown, /--no-llm/);
	} finally { await rm(dir, { recursive: true, force: true }); }
});
