import test from "node:test";
import assert from "node:assert/strict";
import { hasValidToken, isExpectedHost, isLoopback, LOOPBACK_HOST, sameOrigin } from "../server.mjs";

test("PiUI host policy is fixed to loopback and the configured Host header", () => {
	assert.equal(LOOPBACK_HOST, "127.0.0.1");
	assert.equal(isLoopback("127.0.0.1"), true);
	assert.equal(isLoopback("::1"), true);
	assert.equal(isLoopback("192.168.1.8"), false);
	assert.equal(isExpectedHost("127.0.0.1:4174", 4174), true);
	assert.equal(isExpectedHost("localhost:4174", 4174), false);
	assert.equal(isExpectedHost("127.0.0.1:4173", 4174), false);
});

test("PiUI request policy requires the launch token and same-origin writes", () => {
	const expectedOrigin = "http://127.0.0.1:4174";
	const token = "random-per-launch-token";
	assert.equal(hasValidToken(token, token), true);
	assert.equal(hasValidToken("wrong-token", token), false);
	assert.equal(hasValidToken(`${token}x`, token), false);
	assert.equal(sameOrigin(expectedOrigin, expectedOrigin), true);
	assert.equal(sameOrigin("http://attacker.invalid", expectedOrigin), false);
	assert.equal(sameOrigin(undefined, expectedOrigin), false);
});
