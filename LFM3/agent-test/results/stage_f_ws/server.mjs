import { timingSafeEqual, randomBytes } from "node:crypto";
import { createServer } from "node:http";
import { pathToFileURL } from "node:url";
import path from "node:path";
import { createPiUiApp } from "./app.mjs";

export const LOOPBACK_HOST = "127.0.0.1";
const DEFAULT_PORT = 4173;

function parsePort(value) {
	const port = Number(value ?? DEFAULT_PORT);
	if (!Number.isInteger(port) || port < 1 || port > 65535) {
		throw new Error("PORT must be an integer between 1 and 65535");
	}
	return port;
}

export function isLoopback(address) {
	return address === "127.0.0.1" || address === "::1" || address === "::ffff:127.0.0.1";
}

export function isExpectedHost(value, port) {
	return value === `127.0.0.1:${port}`;
}

export function sameOrigin(origin, expectedOrigin) {
	if (typeof origin !== "string") return false;
	try {
		return new URL(origin).origin === expectedOrigin;
	} catch {
		return false;
	}
}

export function hasValidToken(candidate, expected) {
	if (typeof candidate !== "string") return false;
	const supplied = Buffer.from(candidate);
	const actual = Buffer.from(expected);
	return supplied.length === actual.length && timingSafeEqual(supplied, actual);
}

function sendJson(response, status, body, extraHeaders = {}) {
	response.writeHead(status, {
		"Content-Type": "application/json; charset=utf-8",
		"Cache-Control": "no-store, max-age=0",
		"X-Content-Type-Options": "nosniff",
		...extraHeaders,
	});
	response.end(JSON.stringify(body));
}

/**
 * Start the Grap:Ht3r host. The generated token stays in memory, is
 * injected into the same-origin HTML bootstrap, and is never placed in a URL
 * or log. API access still requires the token and same-origin protection.
 */
export function createPiUiHost({ port = parsePort(process.env.PORT), onRequest } = {}) {
	const token = randomBytes(32).toString("base64url");
	const expectedOrigin = `http://${LOOPBACK_HOST}:${port}`;

	const server = createServer(async (request, response) => {
		const host = request.headers.host;
		if (!isLoopback(request.socket.remoteAddress) || !isExpectedHost(host, port)) {
			sendJson(response, 403, { error: "forbidden" });
			return;
		}

		let pathname;
		try {
			pathname = new URL(request.url ?? "/", expectedOrigin).pathname;
		} catch {
			sendJson(response, 400, { error: "bad_request" });
			return;
		}

		if (pathname === "/healthz") {
			if (request.method !== "GET") {
				sendJson(response, 405, { error: "method_not_allowed" }, { Allow: "GET" });
				return;
			}
			sendJson(response, 200, { status: "ok" });
			return;
		}
		if (pathname === "/" && request.method === "GET" && onRequest) {
			try {
				await onRequest(request, response, { pathname, token, port, bootstrap: true });
				if (!response.writableEnded) sendJson(response, 404, { error: "not_found" });
			} catch {
				if (!response.headersSent) sendJson(response, 500, { error: "internal_error" });
				else response.destroy();
			}
			return;
		}

		// Read-only APIs require the token; state-changing APIs require both the
		// token and same-origin Origin. CORS is never enabled.
		const isReadOnlyMethod = request.method === "GET" || request.method === "HEAD";
		const origin = request.headers.origin;
		const originValid = origin === undefined ? isReadOnlyMethod : sameOrigin(origin, expectedOrigin);
		if (!originValid || !hasValidToken(request.headers["x-piui-token"], token)) {
			sendJson(response, 403, { error: "forbidden" });
			return;
		}

		if (onRequest) {
			try {
				await onRequest(request, response, { pathname, token, port, bootstrap: false });
				// Streaming routes (SSE) have sent headers but intentionally remain open.
				if (response.writableEnded || response.headersSent) return;
			} catch {
				if (!response.headersSent) sendJson(response, 500, { error: "internal_error" });
				else response.destroy();
				return;
			}
		}
		sendJson(response, 404, { error: "not_found" });
	});

	return {
		server,
		port,
		// Kept as a process-local capability for later UI bootstrap integration.
		getToken: () => token,
		listen() {
			return new Promise((resolve, reject) => {
				const onError = (error) => {
					server.off("listening", onListening);
					reject(error);
				};
				const onListening = () => {
					server.off("error", onError);
					resolve(server.address());
				};
				server.once("error", onError);
				server.once("listening", onListening);
				server.listen(port, LOOPBACK_HOST);
			});
		},
		close() {
			return new Promise((resolve, reject) => {
				if (!server.listening) return resolve();
				server.close((error) => error ? reject(error) : resolve());
			});
		},
	};
}

async function main() {
	const app = createPiUiApp();
	const host = createPiUiHost({ onRequest: app.handle });
	const address = await host.listen();
	console.log(`Grap:Ht3r host listening on http://${LOOPBACK_HOST}:${address.port}`);
	let closing = false;
	const shutdown = async () => {
		if (closing) return;
		closing = true;
		await app.close();
		await host.close();
	};
	process.once("SIGINT", shutdown);
	process.once("SIGTERM", shutdown);
}

const invokedPath = process.argv[1] ? pathToFileURL(path.resolve(process.argv[1])).href : "";
if (invokedPath === import.meta.url) {
	main().catch((error) => {
		console.error(`Grap:Ht3r host failed to start: ${error.message}`);
		process.exitCode = 1;
	});
}
