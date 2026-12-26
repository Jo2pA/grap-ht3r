// 2026-11-15: phone access via tailscale serve is opt-in (PIUI_TAILNET_ORIGIN). Without it nothing changes.
import test from "node:test";
import assert from "node:assert/strict";
import { createPiUiHost, isExpectedHost, parseTailnetOrigin } from "../server.mjs";

const T = "https://my-mac.example.ts.net:8443";
test("tailnet origin is opt-in and limited to one https ts.net origin", () => {
	assert.equal(parseTailnetOrigin(undefined), null);
	assert.deepEqual(parseTailnetOrigin(T).hosts, ["my-mac.example.ts.net:8443", "my-mac.example.ts.net:8443"]);
	for (const bad of ["http://my-mac.example.ts.net:8443", "https://example.com", "https://a.ts.net/x"]) assert.throws(() => parseTailnetOrigin(bad));
	assert.equal(isExpectedHost("my-mac.example.ts.net:8443", 4173), false);
	assert.equal(isExpectedHost("my-mac.example.ts.net:8443", 4173, parseTailnetOrigin(T).hosts), true);
});

import http from "node:http";
async function hit(host, headers, withToken = false) {
	const address = await host.listen();
	try {
		return await new Promise((resolve, reject) => {
			const req = http.request({ host: "127.0.0.1", port: address.port, path: "/api/state", method: "GET",
				headers: { ...headers, ...(withToken ? { "x-piui-token": host.getToken() } : {}) } }, (res) => { res.resume(); resolve(res.statusCode); });
			req.on("error", reject); req.end();
		});
	} finally { await host.close(); }
}
test("without the option a tailnet Host is refused; with it, the token is still required", async () => {
	const onRequest = async (_q, res) => { res.writeHead(200, { "Content-Type": "application/json" }); res.end("{}"); };
	assert.equal(await hit(createPiUiHost({ port: 0, onRequest, tailnetOrigin: null }), { host: "my-mac.example.ts.net:8443" }), 403);
	const h = createPiUiHost({ port: 0, onRequest, tailnetOrigin: parseTailnetOrigin(T) });
	assert.equal(await hit(h, { host: "my-mac.example.ts.net:8443", origin: T }), 403);   // no token
	const h2 = createPiUiHost({ port: 0, onRequest, tailnetOrigin: parseTailnetOrigin(T) });
	assert.equal(await hit(h2, { host: "my-mac.example.ts.net:8443", origin: T }, true), 200);
	const h3 = createPiUiHost({ port: 0, onRequest, tailnetOrigin: null });
	assert.equal(await hit(h3, { host: "my-mac.example.ts.net:8443", origin: T }, true), 403);   // option off: refused even with token
	const h4 = createPiUiHost({ port: 0, onRequest, tailnetOrigin: parseTailnetOrigin(T) });
	assert.equal(await hit(h4, { host: "my-mac.example.ts.net:8443", origin: "https://evil.ts.net" }, true), 403);
});
