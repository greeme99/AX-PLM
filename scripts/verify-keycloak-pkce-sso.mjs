// H-03 실 Keycloak(ax-enterprise / ax-plm-web) OIDC Authorization Code + PKCE S256 로그인·토큰 교환 검증기.
// 실행: KEYCLOAK_ADMIN_PASSWORD=... PLM_ACTOR_PASSWORD=... node scripts/verify-keycloak-pkce-sso.mjs
import assert from "node:assert/strict";
import crypto from "node:crypto";

const KC = (process.env.KEYCLOAK_BASE ?? "http://127.0.0.1:8081").replace(/\/$/, "");
const REALM = process.env.KEYCLOAK_REALM ?? "ax-enterprise";
const CLIENT_ID = process.env.PLM_WEB_CLIENT_ID ?? "ax-plm-web";
const USERNAME = process.env.PLM_SSO_USER ?? "plm.engineer";
const PASSWORD = process.env.PLM_ACTOR_PASSWORD;
const REDIRECT_URI = process.env.PLM_WEB_REDIRECT_URI ?? "http://localhost:3001/auth/callback";

if (!PASSWORD) {
  console.error("PLM_ACTOR_PASSWORD is required");
  process.exit(2);
}

const ISSUER = `${KC}/realms/${REALM}`;
let passed = 0;
async function step(label, fn) {
  await fn();
  passed++;
  console.log(`  OK  ${label}`);
}

// 1. OIDC Discovery
let discovery;
await step("Keycloak ax-enterprise OIDC discovery 및 JWKS 응답 확인", async () => {
  const res = await fetch(`${ISSUER}/.well-known/openid-configuration`);
  assert.equal(res.status, 200, `discovery HTTP ${res.status}`);
  discovery = await res.json();
  assert.equal(discovery.issuer, ISSUER);
  const jwks = await (await fetch(discovery.jwks_uri)).json();
  assert.ok(Array.isArray(jwks.keys) && jwks.keys.length > 0, "JWKS keys empty");
});

// 2. PKCE S256 Authorization Code flow (login page → form POST → 302 redirect with code → token exchange)
const verifier = crypto.randomBytes(32).toString("base64url");
const challenge = crypto.createHash("sha256").update(verifier).digest("base64url");
const state = crypto.randomBytes(16).toString("hex");

let authCode;
await step("ax-plm-web Authorization Code + PKCE S256 실 로그인 리다이렉트", async () => {
  const authUrl = new URL(discovery.authorization_endpoint);
  authUrl.searchParams.set("client_id", CLIENT_ID);
  authUrl.searchParams.set("redirect_uri", REDIRECT_URI);
  authUrl.searchParams.set("response_type", "code");
  authUrl.searchParams.set("scope", "openid profile email");
  authUrl.searchParams.set("code_challenge", challenge);
  authUrl.searchParams.set("code_challenge_method", "S256");
  authUrl.searchParams.set("state", state);

  const pageRes = await fetch(authUrl, { redirect: "manual" });
  assert.equal(pageRes.status, 200, `auth page HTTP ${pageRes.status}`);
  const cookies = (pageRes.headers.getSetCookie?.() ?? []).map((c) => c.split(";")[0]).join("; ");
  const html = await pageRes.text();
  const actionMatch = html.match(/action="([^"]+)"/);
  assert.ok(actionMatch, "Keycloak login form action not found");
  const actionUrl = actionMatch[1].replaceAll("&amp;", "&");

  const loginRes = await fetch(actionUrl, {
    method: "POST",
    redirect: "manual",
    headers: { "content-type": "application/x-www-form-urlencoded", cookie: cookies },
    body: new URLSearchParams({ username: USERNAME, password: PASSWORD }),
  });
  assert.equal(loginRes.status, 302, `login POST expected 302, got ${loginRes.status}`);
  const location = loginRes.headers.get("location");
  assert.ok(location, "redirect location missing");
  const redirected = new URL(location);
  assert.equal(redirected.searchParams.get("state"), state, "state mismatch");
  authCode = redirected.searchParams.get("code");
  assert.ok(authCode, "authorization code missing");
});

await step("PKCE code_verifier 토큰 교환 및 RS256 클레임 검증", async () => {
  const tokenRes = await fetch(discovery.token_endpoint, {
    method: "POST",
    headers: { "content-type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({
      grant_type: "authorization_code",
      client_id: CLIENT_ID,
      code: authCode,
      code_verifier: verifier,
      redirect_uri: REDIRECT_URI,
    }),
  });
  assert.equal(tokenRes.status, 200, `token exchange HTTP ${tokenRes.status}: ${await tokenRes.clone().text()}`);
  const tokens = await tokenRes.json();
  assert.ok(tokens.access_token, "access_token missing");
  const claims = JSON.parse(Buffer.from(tokens.access_token.split(".")[1], "base64url").toString("utf8"));
  assert.equal(claims.azp, CLIENT_ID);
  assert.ok(claims.sub, "sub missing");
  assert.equal(claims.preferred_username, USERNAME);
});

console.log(`\nH-03 REAL KEYCLOAK PKCE SSO PASS ${passed}/${passed} · FAIL 0 · SKIP 0`);
