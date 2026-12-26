import { createHash } from "node:crypto";
import { spawn } from "node:child_process";
import { copyFile, lstat, mkdir, readFile, readlink, realpath, rm, stat, writeFile } from "node:fs/promises";
import path from "node:path";

const TEMP_ROOT = "/private/tmp";
const DEFAULT_IMAGE_SIZE = "1g";
const MAX_CAPTURE_BYTES = 16 * 1024 * 1024;

function assertRunId(runId) {
	if (typeof runId !== "string" || !/^pi-[A-Za-z0-9._-]{1,120}$/.test(runId)) {
		throw new Error("invalid_run_id");
	}
}

function seatbeltString(value) {
	if (typeof value !== "string" || !path.isAbsolute(value) || /[\r\n\0]/.test(value)) {
		throw new Error("sandbox path must be an absolute single-line path");
	}
	return JSON.stringify(value);
}

function run(command, args, { cwd, env, timeoutMs = 30_000, maxBytes = MAX_CAPTURE_BYTES } = {}) {
	return new Promise((resolve, reject) => {
		const child = spawn(command, args, { cwd, env, shell: false, stdio: ["ignore", "pipe", "pipe"] });
		const stdout = [];
		const stderr = [];
		let stdoutBytes = 0;
		let stderrBytes = 0;
		let settled = false;
		let terminationError = null;
		let killTimer = null;
		const timer = setTimeout(() => {
			terminationError = new Error(`${command} timed out`);
			child.kill("SIGTERM");
			killTimer = setTimeout(() => { if (child.exitCode === null) child.kill("SIGKILL"); }, 1_000);
		}, timeoutMs);
		const finish = (error, result) => {
			if (settled) return;
			settled = true;
			clearTimeout(timer);
			error ? reject(error) : resolve(result);
		};
		child.stdout.on("data", (chunk) => {
			stdoutBytes += chunk.length;
			if (stdoutBytes > maxBytes) {
				terminationError ??= new Error(`${command} stdout exceeded limit`);
				child.kill("SIGTERM");
				killTimer ??= setTimeout(() => { if (child.exitCode === null) child.kill("SIGKILL"); }, 1_000);
				return;
			}
			stdout.push(chunk);
		});
		child.stderr.on("data", (chunk) => {
			stderrBytes += chunk.length;
			if (stderrBytes > maxBytes) {
				terminationError ??= new Error(`${command} stderr exceeded limit`);
				child.kill("SIGTERM");
				killTimer ??= setTimeout(() => { if (child.exitCode === null) child.kill("SIGKILL"); }, 1_000);
				return;
			}
			stderr.push(chunk);
		});
		child.once("error", finish);
		child.once("close", (code, signal) => {
			clearTimeout(killTimer);
			const result = { code, signal, stdout: Buffer.concat(stdout), stderr: Buffer.concat(stderr) };
			if (terminationError) { terminationError.result = result; return finish(terminationError); }
			if (code === 0) return finish(null, result);
			const error = new Error(`${command} exited with code=${code} signal=${signal ?? "none"}: ${result.stderr.toString("utf8").trim()}`);
			error.result = result;
			finish(error);
		});
	});
}

async function writeProfile(profilePath, { workspace = null, sessionDir = null, readOnly = false }) {
	const lines = ["(version 1)", "(allow default)", "(deny file-write*)", '(allow file-write* (literal "/dev/null"))'];
	if (!readOnly) {
		lines.push(`(allow file-write* (subpath ${seatbeltString(workspace)}))`);
		lines.push(`(allow file-write* (subpath ${seatbeltString(sessionDir)}))`);
		lines.push('(allow file-write* (subpath "/Users/YOU/Desktop/Void/bonsai/pi/agent/settings.json.lock"))');
		lines.push('(allow file-write* (subpath "/Users/YOU/Desktop/Void/bonsai/pi/agent/auth.json.lock"))');
	}
	lines.push("(deny network*)");
	lines.push('(allow network-outbound (remote ip "localhost:8081"))');
	await writeFile(profilePath, `${lines.join("\n")}\n`, { mode: 0o600, flag: "wx" });
	return profilePath;
}

export async function createIsolatedFixture({ runId, runDir, sessionDir, fixtureRoot, verifierPath }) {
	assertRunId(runId);
	if (process.platform !== "darwin") throw new Error("P1 APFS workspace requires macOS");
	const root = path.join(TEMP_ROOT, `pi-local-studio-${runId}`);
	const image = path.join(root, "workspace.sparseimage");
	const mountpoint = path.join(root, "mountpoint");
	const workspace = path.join(mountpoint, "workspace");
	const sandboxProfile = path.join(runDir, "sandbox.sb");
	let attached = false;
	let cleaned = false;
	try {
		await mkdir(root, { recursive: false, mode: 0o700 });
		await mkdir(mountpoint, { mode: 0o700 });
		await run("hdiutil", ["create", "-type", "SPARSE", "-size", DEFAULT_IMAGE_SIZE, "-fs", "APFS", "-volname", `PiUI-${runId.slice(-12)}`, "-ov", image]);
		await run("hdiutil", ["attach", "-nobrowse", "-mountpoint", mountpoint, image]);
		attached = true;
		await mkdir(workspace, { mode: 0o700 });
		await mkdir(path.join(workspace, ".tmp"), { mode: 0o700 });
		const fixtureFile = path.join(await realpath(fixtureRoot), "calculator.py");
		const fixtureInfo = await lstat(fixtureFile);
		if (!fixtureInfo.isFile() || fixtureInfo.isSymbolicLink()) throw new Error("fixture_file_must_be_regular");
		const fixtureSourceSha256 = createHash("sha256").update(await readFile(fixtureFile)).digest("hex");
		await copyFile(fixtureFile, path.join(workspace, "calculator.py"));
		await writeFile(path.join(workspace, ".gitignore"), ".tmp/\n__pycache__/\n", { mode: 0o600, flag: "wx" });
		await run("git", ["init", "--quiet"], { cwd: workspace });
		await run("git", ["config", "user.name", "Grap:Ht3r fixture"], { cwd: workspace });
		await run("git", ["config", "user.email", "pi-local-studio-fixture@localhost"], { cwd: workspace });
		await run("git", ["add", "calculator.py", ".gitignore"], { cwd: workspace });
		await run("git", ["commit", "--quiet", "-m", "P1 fixture baseline"], { cwd: workspace });
		const head = (await run("git", ["rev-parse", "HEAD"], { cwd: workspace })).stdout.toString("utf8").trim();
		await writeProfile(sandboxProfile, { workspace, sessionDir });
		const workspaceDevice = (await stat(workspace)).dev;
		const fixtureDevice = (await stat(fixtureFile)).dev;
		const verifierInfo = await stat(verifierPath);
		const verifierHash = createHash("sha256").update(await readFile(verifierPath)).digest("hex");
		if (workspaceDevice === fixtureDevice || workspaceDevice === verifierInfo.dev) {
			throw new Error("workspace_not_on_separate_device");
		}
		const baselineVerifier = await runIndependentVerifier({ workspace, verifierPath, verifierHash, runDir, recordFilename: "baseline-verifier.json" });
		if (baselineVerifier.exitCode === 0 || baselineVerifier.parsedResult?.passed !== false || baselineVerifier.verifierUnchanged !== true) {
			throw new Error("P1 fixture baseline must fail the protected verifier before Pi starts");
		}
		return {
			runId, root, image, mountpoint, workspace, sandboxProfile,
			gitHead: head,
			fixtureSourceSha256,
			devices: { workspace: workspaceDevice, fixture: fixtureDevice, verifier: verifierInfo.dev },
			verifierPath, verifierHash,
			baselineVerifier,
			async captureChanges() { return captureChanges({ workspace, runDir }); },
			async verify() { return runIndependentVerifier({ workspace, verifierPath, verifierHash, runDir }); },
			async cleanup() {
				if (cleaned) return { confirmed: true, detached: true };
				const result = await run("hdiutil", ["detach", mountpoint], { timeoutMs: 30_000 }).then(() => ({ confirmed: true, detached: true }), (error) => ({ confirmed: false, detached: false, error: error.message }));
				if (result.detached) {
					cleaned = true;
					await rm(root, { recursive: true, force: true });
				}
				return result;
			},
		};
	} catch (error) {
		if (attached) {
			const detached = await run("hdiutil", ["detach", mountpoint], { timeoutMs: 30_000 }).then(() => true, () => false);
			if (detached) await rm(root, { recursive: true, force: true });
		} else await rm(root, { recursive: true, force: true });
		throw error;
	}
}

async function captureChanges({ workspace, runDir }) {
	const status = await run("git", ["status", "--porcelain=v1", "-z", "--untracked-files=all"], { cwd: workspace });
	const entries = status.stdout.toString("utf8").split("\0").filter(Boolean);
	const files = [];
	for (const entry of entries) {
		const code = entry.slice(0, 2);
		const relativePath = entry.slice(3);
		const absolutePath = path.resolve(workspace, relativePath);
		if (!absolutePath.startsWith(`${path.resolve(workspace)}${path.sep}`)) throw new Error("git_status_path_escaped_workspace");
		let kind = "missing";
		let sha256 = null;
		try {
			const info = await lstat(absolutePath);
			if (info.isSymbolicLink()) {
				kind = "symlink";
				sha256 = createHash("sha256").update(await readlink(absolutePath)).digest("hex");
			} else if (info.isFile()) {
				kind = "file";
				sha256 = createHash("sha256").update(await readFile(absolutePath)).digest("hex");
			} else if (info.isDirectory()) kind = "directory";
		} catch (error) { if (error.code !== "ENOENT") throw error; }
		files.push({ status: code, path: relativePath, kind, sha256 });
	}
	const patch = await run("git", ["diff", "--binary", "HEAD"], { cwd: workspace });
	await writeFile(path.join(runDir, "git-diff.patch"), patch.stdout, { mode: 0o600 });
	await writeFile(path.join(runDir, "changed-files.json"), `${JSON.stringify({ git_status: files, tracked_diff_bytes: patch.stdout.length }, null, 2)}\n`, { mode: 0o600 });
	return { files, trackedDiffPath: "git-diff.patch", trackedDiffBytes: patch.stdout.length };
}

async function runIndependentVerifier({ workspace, verifierPath, verifierHash, runDir, recordFilename = "independent-verifier.json" }) {
	const candidatePath = path.join(workspace, "calculator.py");
	const candidateInfo = await lstat(candidatePath);
	if (!candidateInfo.isFile() || candidateInfo.isSymbolicLink()) throw new Error("verifier_candidate_must_be_regular_file");
	const candidateRealPath = await realpath(candidatePath);
	if (!candidateRealPath.startsWith(`${path.resolve(workspace)}${path.sep}`)) throw new Error("verifier_candidate_escaped_workspace");
	const candidateSha256 = createHash("sha256").update(await readFile(candidatePath)).digest("hex");
	const before = createHash("sha256").update(await readFile(verifierPath)).digest("hex");
	const readOnlyProfile = path.join(runDir, recordFilename.replace(/\.json$/, "-readonly.sb"));
	await writeProfile(readOnlyProfile, { readOnly: true });
	const python = process.env.PYTHON_BIN || "python3";
	const result = await run("/usr/bin/sandbox-exec", ["-f", readOnlyProfile, python, "-B", verifierPath, candidatePath], {
		cwd: workspace,
		env: { ...process.env, PYTHONDONTWRITEBYTECODE: "1", PI_OFFLINE: "1" },
		timeoutMs: 120_000,
	}).then((value) => ({ exitCode: value.code, stdout: value.stdout.toString("utf8"), stderr: value.stderr.toString("utf8") }), (error) => ({ exitCode: error.result?.code ?? null, stdout: error.result?.stdout?.toString("utf8") ?? "", stderr: error.result?.stderr?.toString("utf8") ?? error.message }));
	const after = createHash("sha256").update(await readFile(verifierPath)).digest("hex");
	const candidateAfterSha256 = createHash("sha256").update(await readFile(candidatePath)).digest("hex");
	let output = null;
	try { output = JSON.parse(result.stdout); } catch {}
	const verifierUnchanged = before === verifierHash && before === after;
	const record = {
		...result,
		status: result.exitCode === 0 && output?.passed === true && verifierUnchanged && candidateSha256 === candidateAfterSha256 ? "passed" : "failed",
		candidatePath,
		candidateSha256,
		candidateAfterSha256,
		verifierPath,
		readOnlyProfile,
		verifierSha256Expected: verifierHash,
		verifierSha256Before: before,
		verifierSha256After: after,
		verifierUnchanged,
		parsedResult: output,
	};
	await writeFile(path.join(runDir, recordFilename), `${JSON.stringify(record, null, 2)}\n`, { mode: 0o600 });
	return record;
}
