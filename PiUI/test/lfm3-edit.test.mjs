// 2026-11-18 (LFM3/agent-test/PLAN.md stage BP): lfm3-edit = limited editing on a copy. No LFM3 or Pi is started.
import test from "node:test";
import assert from "node:assert/strict";
import { Readable } from "node:stream";
import { createHash } from "node:crypto";
import { mkdtemp, mkdir, readFile, writeFile, symlink, readdir, realpath } from "node:fs/promises";
import { existsSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { copyForEdit, editDiff, runTools, createPiUiApp, MODEL_CHOICES } from "../app.mjs";

async function tree(root) {
	const out = {};
	async function walk(rel) { for (const n of await readdir(path.join(root, rel), { withFileTypes: true })) {
		const r = path.join(rel, n.name); if (n.isDirectory()) await walk(r); else out[r] = createHash("sha256").update(await readFile(path.join(root, r))).digest("hex"); } }
	await walk(""); return out;
}
async function fixture() {
	const root = await realpath(await mkdtemp(path.join(tmpdir(), "piui-edit-")));
	const src = path.join(root, "src");
	await mkdir(path.join(src, ".git"), { recursive: true }); await mkdir(path.join(src, "pkg"), { recursive: true });
	await writeFile(path.join(src, "config.py"), "PORT = 8095\n"); await writeFile(path.join(src, "pkg", "a.py"), "x = 1\n");
	await writeFile(path.join(src, ".git", "HEAD"), "ref"); await writeFile(path.join(root, "outside.txt"), "secret");
	await symlink(path.join(root, "outside.txt"), path.join(src, "link.txt"));
	return { root, src };
}

test("(a)(b) the copy skips .git and symlinks, and the original stays the same", async () => {
	const { root, src } = await fixture(); const before = await tree(src);
	const r = await copyForEdit(src, path.join(root, "ws"));
	assert.equal(r.files, 2);
	assert.ok(existsSync(path.join(root, "ws", "config.py")) && existsSync(path.join(root, "ws", "pkg", "a.py")));
	assert.equal(existsSync(path.join(root, "ws", ".git")), false); assert.equal(existsSync(path.join(root, "ws", "link.txt")), false);
	await writeFile(path.join(root, "ws", "config.py"), "PORT = 9000\n");
	assert.deepEqual(await tree(src), before, "editing the copy does not touch the original");
});

test("(b) a folder over the limit is refused before anything is copied", async () => {
	const { root, src } = await fixture();
	await assert.rejects(copyForEdit(src, path.join(root, "ws2"), 5), /larger than/);
	assert.equal(existsSync(path.join(root, "ws2")), false);
});

test("(c) tools: edit/write but no bash; extensions: the guard only", () => {
	const t = runTools("lfm3-edit", MODEL_CHOICES.lfm3);
	assert.ok(t.toolAllowlist.includes("edit") && t.toolAllowlist.includes("write"));
	assert.equal(t.toolAllowlist.includes("bash"), false);
	assert.equal(t.toolAllowlist.some((x) => x.startsWith("web_") || x.startsWith("wiki_")), false);
	assert.equal(t.extensions.length, 1); assert.match(path.basename(t.extensions[0]), /^guard/);
	assert.deepEqual(runTools("read-only", MODEL_CHOICES.lfm3).toolAllowlist, ["read", "grep", "find", "ls", ...MODEL_CHOICES.lfm3.extraReadOnlyTools], "read-only unchanged");
});

test("(d) lfm3-edit is refused for other models", async () => {
	const prev = globalThis.fetch; globalThis.fetch = async () => ({ ok: false, status: 500 });
	const app = createPiUiApp({ memoryReader: () => ({ status: "available", availableGiB: 10, memoryPressureFreePercent: 82 }) });
	const call = async (pathname, body) => {
		const request = Readable.from([Buffer.from(JSON.stringify(body))]); request.method = "POST"; request.headers = { "content-type": "application/json" };
		const response = { writeHead(s) { this.statusCode = s; }, end(v) { this.body = v; this.writableEnded = true; }, setHeader() {}, on() {} };
		await app.handle(request, response, { pathname }); return { status: response.statusCode, body: JSON.parse(response.body) };
	};
	try {
		const { src } = await fixture();
		assert.equal((await call("/api/model", { model: "bonsai" })).status, 200);
		const r = await call("/api/start", { workspace: src, mode: "lfm3-edit" });
		assert.equal(r.status, 400); assert.match(r.body.error, /lfm3-edit/);
	} finally { await app.close(); globalThis.fetch = prev; }
});

test("(e) editDiff: one changed file is ok, two or none escalate", async () => {
	const { root, src } = await fixture(); const ws = path.join(root, "ws"); await copyForEdit(src, ws);
	assert.equal((await editDiff(ws, src)).status, "escalate", "no change");
	await writeFile(path.join(ws, "config.py"), "PORT = 9000\n");
	const one = await editDiff(ws, src); assert.equal(one.status, "ok"); assert.deepEqual(one.changed.map((c) => c.file), ["config.py"]);
	await writeFile(path.join(ws, "pkg", "new.py"), "y = 2\n");
	const two = await editDiff(ws, src); assert.equal(two.status, "escalate"); assert.match(two.reason, /2 files/);
});

test("(f) Verifier v2: a changed .json must load and a changed .py must parse (2026-11-18, stage BR)", async () => {
	const { root, src } = await fixture(); await writeFile(path.join(src, "conf.json"), '{"a": 1}\n');
	const ws = path.join(root, "ws"); await copyForEdit(src, ws);
	await writeFile(path.join(ws, "conf.json"), '{"a": 1 "b": 2}\n');
	const j = await editDiff(ws, src); assert.equal(j.status, "escalate"); assert.match(j.reason, /conf\.json is not valid JSON/);
	await writeFile(path.join(ws, "conf.json"), '{\n  "a": 1,\n  "b": 2\n}\n');
	assert.equal((await editDiff(ws, src)).status, "ok", "valid JSON, reformatted");
	await writeFile(path.join(ws, "conf.json"), '{"a": 1}\n');
	await writeFile(path.join(ws, "config.py"), "PORT = (9000\n");
	const p = await editDiff(ws, src); assert.equal(p.status, "escalate"); assert.match(p.reason, /config\.py does not parse/);
	await writeFile(path.join(ws, "config.py"), "PORT = 9000\n");
	assert.equal((await editDiff(ws, src)).status, "ok", "valid Python");
});
