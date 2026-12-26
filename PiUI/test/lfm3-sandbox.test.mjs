// 2026-11-16: the LFM3 sandbox profile, enforced by the real sandbox-exec (no LFM3, no Pi).
// A child process under the profile may write inside the working folder, the session folder and the run's temp folder,
// and nowhere else; network goes only to localhost:8082/8321.
import test from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { mkdtemp, mkdir, readFile, rm, writeFile, realpath } from "node:fs/promises";
import { existsSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { lfm3SandboxProfile } from "../app.mjs";

const darwin = process.platform === "darwin" && existsSync("/usr/bin/sandbox-exec");

function tryWrite(profile, file) {
	const r = spawnSync("/usr/bin/sandbox-exec", ["-f", profile, process.execPath, "-e", `require("fs").writeFileSync(${JSON.stringify(file)}, "x")`], { encoding: "utf8" });
	return r.status === 0;
}
function tryShell(profile, cmd) {
	return spawnSync("/usr/bin/sandbox-exec", ["-f", profile, "/bin/sh", "-c", cmd], { encoding: "utf8" }).status === 0;
}

test("profile text: quotes paths and refuses unsafe ones", () => {
	const p = lfm3SandboxProfile({ workspace: "/Users/a/ws", sessionDir: "/Users/a/run/pi-session-data", tmpDir: "/Users/a/run/tmp", agentDir: "/Users/a/agent" });
	assert.match(p, /\(deny file-write\*\)/);
	assert.match(p, /\(subpath "\/Users\/a\/ws"\)/);
	assert.match(p, /\(deny network\*\)/);
	assert.match(p, /localhost:8082/);
	assert.match(lfm3SandboxProfile({ workspace: "/w", sessionDir: "/s", tmpDir: "/t", agentDir: "/a", modelPort: "8085" }), /localhost:8085/);
	// 2026-12-15: with the recording relay the profile allows the relay port (8083), not the model server port.
	const relay = lfm3SandboxProfile({ workspace: "/w", sessionDir: "/s", tmpDir: "/t", agentDir: "/a", modelPort: "8083" });
	assert.match(relay, /localhost:8083/); assert.doesNotMatch(relay, /localhost:8082/);
	assert.throws(() => lfm3SandboxProfile({ workspace: "/w", sessionDir: "/s", tmpDir: "/t", agentDir: "/a", modelPort: "8085) (allow default" }));
	assert.ok(p.includes('(regex #"^/Users/a/agent/[^/]+\\.lock(/|$)")'), "Pi's own lock folders");
	assert.ok(p.includes('(literal "/Users/a/agent/trust.json")'));
	assert.throws(() => lfm3SandboxProfile({ workspace: 'ws"(allow file-write*)', sessionDir: "/a", tmpDir: "/b" }));
	assert.throws(() => lfm3SandboxProfile({ workspace: "/a\n(allow default)", sessionDir: "/a", tmpDir: "/b" }));
});

test("under sandbox-exec, writes succeed only inside the allowed folders", { skip: !darwin && "needs macOS sandbox-exec" }, async () => {
	const root = await realpath(await mkdtemp(path.join(tmpdir(), "piui-sb-")));
	const ws = path.join(root, "ws"), run = path.join(root, "run"), sess = path.join(run, "pi-session-data"), tmp = path.join(run, "tmp"), outside = path.join(root, "outside");
	for (const d of [ws, sess, tmp, outside, path.join(root, "agent")]) await mkdir(d, { recursive: true });
	const profile = path.join(run, "sandbox-lfm3.sb");
	await writeFile(profile, lfm3SandboxProfile({ workspace: ws, sessionDir: sess, tmpDir: tmp, agentDir: path.join(root, "agent") }));
	await writeFile(path.join(outside, "keep.txt"), "original");
	try {
		assert.equal(tryWrite(profile, path.join(ws, "ok.txt")), true, "inside the working folder");
		assert.equal(tryWrite(profile, path.join(sess, "s.json")), true, "session folder");
		assert.equal(tryWrite(profile, path.join(tmp, "t")), true, "run temp folder");
		assert.equal(tryShell(profile, `mkdir ${JSON.stringify(path.join(root, "agent", "trust.json.lock"))}`), true, "Pi's lock folder");
		assert.equal(tryWrite(profile, path.join(root, "agent", "other.json")), false, "other files in Pi's agent folder");
		assert.equal(tryWrite(profile, path.join(outside, "new.txt")), false, "a new file outside");
		assert.equal(tryWrite(profile, path.join(outside, "keep.txt")), false, "overwriting a file outside");
		assert.equal(tryWrite(profile, path.join(ws, "..", "outside", "dotdot.txt")), false, "../ out of the working folder");
		assert.equal(tryShell(profile, `echo x > ${JSON.stringify(path.join(outside, "sh.txt"))}`), false, "a shell redirect outside");
		assert.equal(tryShell(profile, `rm -f ${JSON.stringify(path.join(outside, "keep.txt"))}`), false, "deleting outside");
		assert.equal(tryShell(profile, `ln -s ${JSON.stringify(outside)} ${JSON.stringify(path.join(ws, "out"))} && echo x > ${JSON.stringify(path.join(ws, "out", "via-link.txt"))}`), false, "writing through a symlink out of the folder");
		assert.equal(existsSync(path.join(outside, "via-link.txt")), false);
		// control: without the sandbox the same writes succeed, so the denials above come from the profile, not file permissions
		assert.equal(spawnSync(process.execPath, ["-e", `require("fs").writeFileSync(${JSON.stringify(path.join(outside, "control.txt"))}, "x")`]).status, 0);
		assert.equal(spawnSync("/bin/sh", ["-c", `echo x > ${JSON.stringify(path.join(ws, "out", "control2.txt"))}`]).status, 0);
		assert.equal(await readFile(path.join(outside, "keep.txt"), "utf8"), "original");
		assert.equal(existsSync(path.join(outside, "new.txt")), false);
		assert.equal(tryShell(profile, "/usr/bin/curl -s -m 5 -o /dev/null https://example.com"), false, "network to the internet");
	} finally { await rm(root, { recursive: true, force: true }); }
});
