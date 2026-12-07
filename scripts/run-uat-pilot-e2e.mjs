// AX-PLM v1.3.0 현업 UAT(UAT-01~UAT-08, UAT-10) 실환경 자동 관통 검증기.
// 전제: 실 PostgreSQL(axedp, plm 001~008), 실 Keycloak(:8081, ax-enterprise), 실 Redis(:16379), apps/plm 빌드(dist/main.js).
// 실행: PLM_DATABASE_URL=... PLM_ACTOR_PASSWORD=... REDIS_URL=redis://127.0.0.1:16379 node scripts/run-uat-pilot-e2e.mjs
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import crypto from "node:crypto";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const PLM_DIR = path.resolve(here, "../../AX-Platform/platform/apps/plm");

const DB = process.env.PLM_DATABASE_URL;
const ACTOR_PW = process.env.PLM_ACTOR_PASSWORD;
const KC = (process.env.KEYCLOAK_BASE ?? "http://127.0.0.1:8081").replace(/\/$/, "");
const REALM = process.env.KEYCLOAK_REALM ?? "ax-enterprise";
const REDIS_URL = process.env.REDIS_URL ?? "redis://127.0.0.1:16379";
const PORT = Number(process.env.VERIFY_PLM_PORT ?? "4049");
const API = `http://127.0.0.1:${PORT}/api/v1`;
const ISSUER = `${KC}/realms/${REALM}`;

if (!DB || !ACTOR_PW) {
  console.error("PLM_DATABASE_URL and PLM_ACTOR_PASSWORD are required");
  process.exit(2);
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let passed = 0;
async function step(label, fn) {
  await fn();
  passed++;
  console.log(`  PASS  ${label}`);
}

async function passwordToken(username) {
  const r = await fetch(`${ISSUER}/protocol/openid-connect/token`, {
    method: "POST",
    headers: { "content-type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({
      grant_type: "password",
      client_id: "ax-plm-api",
      username,
      password: ACTOR_PW,
    }),
  });
  assert.equal(r.status, 200, `Keycloak login failed for ${username}: HTTP ${r.status}`);
  return (await r.json()).access_token;
}

let server = null;
let serverErr = "";
try {
  for (let i = 0; i < 40; i++) {
    try {
      if ((await fetch(`${ISSUER}/.well-known/openid-configuration`)).ok) break;
    } catch { /* wait */ }
    await sleep(500);
  }

  const engToken = await passwordToken("plm.engineer");
  const revToken = await passwordToken("plm.reviewer");
  const appToken = await passwordToken("plm.approver");

  server = spawn(process.execPath, ["dist/main.js"], {
    cwd: PLM_DIR,
    env: {
      ...process.env,
      PORT: String(PORT),
      DATABASE_URL: DB,
      AUTH_MODE: "oidc",
      OIDC_ISSUER: ISSUER,
      OUTBOX_TRANSPORT: "redis",
      REDIS_URL,
      OUTBOX_POLL_INTERVAL_MS: "400",
    },
    stdio: ["ignore", "ignore", "pipe"],
  });
  server.stderr.on("data", (chunk) => {
    serverErr = (serverErr + chunk).slice(-4000);
  });

  for (let i = 0; i < 60; i++) {
    if (server.exitCode !== null) throw new Error(`PLM exited early: ${serverErr}`);
    try {
      if ((await fetch(`${API}/health/ready`)).ok) break;
    } catch { /* wait */ }
    await sleep(300);
  }
  assert.ok((await fetch(`${API}/health/ready`)).ok, `PLM readiness failed: ${serverErr}`);

  const call = async (token, method, p, body, extra = {}) => {
    const headers = { ...extra };
    if (token) headers.authorization = `Bearer ${token}`;
    if (body !== undefined) headers["content-type"] = "application/json";
    if (method !== "GET") headers["idempotency-key"] = crypto.randomUUID();
    const r = await fetch(`${API}/${p}`, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
    const ct = r.headers.get("content-type") ?? "";
    return { status: r.status, body: ct.includes("json") ? await r.json() : await r.text() };
  };

  const tag = Date.now().toString(36).toUpperCase();
  let topProd, compA, compB, topRev1, topRev2, struct1, struct2, ecr, eco, docId;

  await step("UAT-01 제품·부품·Draft Revision 생성 및 중복 코드 409 차단", async () => {
    const rTop = await call(engToken, "POST", "products", {
      productCode: `UAT-TOP-${tag}`,
      productName: `UAT 완제품 ${tag}`,
      productType: "PRODUCT",
      productGroup: "DRIVE",
      baseUom: "EA",
    });
    assert.equal(rTop.status, 201, JSON.stringify(rTop.body));
    topProd = rTop.body;

    const rDup = await call(engToken, "POST", "products", {
      productCode: `UAT-TOP-${tag}`,
      productName: "중복 테스트",
      productType: "PRODUCT",
      baseUom: "EA",
    });
    assert.equal(rDup.status, 409);

    compA = (await call(engToken, "POST", "products", {
      productCode: `UAT-CMP-A-${tag}`,
      productName: `UAT 공용부품 A ${tag}`,
      productType: "COMPONENT",
      baseUom: "EA",
    })).body;
    compB = (await call(engToken, "POST", "products", {
      productCode: `UAT-CMP-B-${tag}`,
      productName: `UAT 단종부품 B ${tag}`,
      productType: "COMPONENT",
      baseUom: "EA",
    })).body;

    // Release component revisions so EBOM release succeeds
    for (const c of [compA, compB]) {
      const cr = (await call(engToken, "POST", `products/${c.id}/revisions`, { revisionCode: "A", effectiveFrom: "2026-12-01" })).body;
      assert.equal((await call(engToken, "POST", `revisions/${cr.id}/submit`)).status, 200);
      assert.equal((await call(revToken, "POST", `revisions/${cr.id}/review`, { comment: "comp review" })).status, 200);
      assert.equal((await call(appToken, "POST", `revisions/${cr.id}/release`, { comment: "comp release" })).status, 200);
    }

    const rRev = await call(engToken, "POST", `products/${topProd.id}/revisions`, {
      revisionCode: "A",
      effectiveFrom: "2026-12-01",
    });
    assert.equal(rRev.status, 201, JSON.stringify(rRev.body));
    topRev1 = rRev.body;
  });

  await step("UAT-02 EBOM 라인 구성(Decimal/Scrap) 및 자기참조 순환 409 차단", async () => {
    const rStruct = await call(engToken, "POST", `revisions/${topRev1.id}/structures`, {
      structureVersion: "1",
      effectiveFrom: "2026-12-01",
      lines: [
        { sequence: 10, componentProductId: compA.id, quantity: "2.500", scrapRate: "0.02" },
        { sequence: 20, componentProductId: compB.id, quantity: "1.000" },
      ],
    });
    assert.equal(rStruct.status, 201, JSON.stringify(rStruct.body));
    struct1 = rStruct.body;

    const rCycle = await call(engToken, "POST", `revisions/${topRev1.id}/structures`, {
      structureVersion: "99",
      effectiveFrom: "2026-12-01",
      lines: [{ sequence: 10, componentProductId: topProd.id, quantity: "1.000" }],
    });
    assert.equal(rCycle.status, 409, `Expected 409 for self-cycle, got ${rCycle.status}: ${JSON.stringify(rCycle.body)}`);
  });

  await step("UAT-03 작성자 본인 검토 SoD 403 차단 및 제3자 Reviewer 검토 완료", async () => {
    assert.equal((await call(engToken, "POST", `revisions/${topRev1.id}/submit`)).status, 200);
    assert.equal((await call(engToken, "POST", `revisions/${topRev1.id}/review`, { comment: "self-review" })).status, 403);
    assert.equal((await call(revToken, "POST", `revisions/${topRev1.id}/review`, { comment: "reviewer OK" })).status, 200);

    assert.equal((await call(engToken, "POST", `structures/${struct1.id}/submit`)).status, 200);
    assert.equal((await call(revToken, "POST", `structures/${struct1.id}/review`, { comment: "EBOM OK" })).status, 200);
  });

  await step("UAT-04 Approver 최종 릴리즈 및 Redis Streams Outbox 자동 발행 확인", async () => {
    const before = (await call(null, "GET", "health/ready")).body.checks.outbox;
    assert.equal((await call(appToken, "POST", `structures/${struct1.id}/release`, { comment: "EBOM release" })).status, 200);
    assert.equal((await call(appToken, "POST", `revisions/${topRev1.id}/release`, { comment: "Rev A release" })).status, 200);
    let ready;
    for (let i = 0; i < 16; i++) {
      ready = (await call(null, "GET", "health/ready")).body;
      if (ready.checks.outbox.pending === 0) break;
      await sleep(500);
    }
    assert.equal(ready.status, "ready");
    assert.equal(ready.checks.outbox.transport, "redis");
    assert.equal(ready.checks.outbox.pending, 0, JSON.stringify(ready.checks.outbox));
    assert.equal(ready.checks.outbox.terminalFailures, before.terminalFailures, JSON.stringify(ready.checks.outbox));
  });

  await step("UAT-05 ECR 생성 → 영향분석 → 승인 → ECO 전환 → Action 완료 → 원자적 Baseline 릴리즈", async () => {
    topRev2 = (await call(engToken, "POST", `products/${topProd.id}/revisions`, {
      revisionCode: "B",
      effectiveFrom: "2026-12-10",
    })).body;
    struct2 = (await call(engToken, "POST", `revisions/${topRev2.id}/structures`, {
      structureVersion: "2",
      effectiveFrom: "2026-12-10",
      lines: [{ sequence: 10, componentProductId: compA.id, quantity: "3.000" }],
    })).body;
    assert.equal((await call(engToken, "POST", `revisions/${topRev2.id}/submit`)).status, 200);
    assert.equal((await call(revToken, "POST", `revisions/${topRev2.id}/review`, { comment: "Rev B reviewed" })).status, 200);
    assert.equal((await call(engToken, "POST", `structures/${struct2.id}/submit`)).status, 200);
    assert.equal((await call(revToken, "POST", `structures/${struct2.id}/review`, { comment: "EBOM v2 reviewed" })).status, 200);

    const ecrRes = await call(engToken, "POST", "engineering-changes", {
      type: "ECR",
      title: `UAT 변경요청 ${tag}`,
      reason: "UAT-05 검증",
      priority: "HIGH",
    });
    assert.equal(ecrRes.status, 201, JSON.stringify(ecrRes.body));
    ecr = ecrRes.body;

    assert.equal((await call(engToken, "POST", `engineering-changes/${ecr.id}/submit`)).status, 200);
    const impRes = await call(revToken, "POST", `engineering-changes/${ecr.id}/impacts`, {
      targetType: "PRODUCT",
      targetId: topProd.id,
      impactType: "FUNCTION",
      disposition: "CHANGE_REQUIRED",
      comment: "Rev B 전환",
    });
    assert.equal(impRes.status, 201, JSON.stringify(impRes.body));
    assert.equal((await call(appToken, "POST", `engineering-changes/${ecr.id}/approve`, { comment: "ECR approved" })).status, 200);

    const ecoRes = await call(engToken, "POST", `engineering-changes/${ecr.id}/convert-to-eco`);
    assert.equal(ecoRes.status, 201, JSON.stringify(ecoRes.body));
    eco = ecoRes.body;

    const actRes = await call(engToken, "POST", `engineering-changes/${eco.id}/actions`, {
      actionType: "CREATE_REVISION",
      ownerId: "plm-engineer",
      resultRef: topRev2.id,
    });
    assert.equal(actRes.status, 201, JSON.stringify(actRes.body));
    assert.equal((await call(engToken, "POST", `engineering-changes/${eco.id}/submit`)).status, 200);
    assert.equal((await call(appToken, "POST", `engineering-changes/${eco.id}/approve`, { comment: "ECO approved" })).status, 200);
    assert.equal((await call(engToken, "POST", `engineering-changes/${eco.id}/start`)).status, 200);
    assert.equal((await call(engToken, "PATCH", `engineering-changes/${eco.id}/actions/${actRes.body.id}`, { status: "COMPLETED" })).status, 200);

    const compRes = await call(appToken, "POST", `engineering-changes/${eco.id}/complete`, {
      comment: "ECO baseline release",
      releaseRevisionIds: [topRev2.id],
      releaseStructureIds: [struct2.id],
    });
    assert.equal(compRes.status, 200, JSON.stringify(compRes.body));
    assert.equal(compRes.body.status, "COMPLETED");
  });

  await step("UAT-06 리비전 특별특성(CC/SC/KPC) 불변 409 차단·Draft 등록·조회 및 asOf 조회(QMS R3/R4)", async () => {
    const immRes = await call(engToken, "POST", `revisions/${topRev1.id}/characteristics`, {
      code: "CC-01",
      name: "릴리즈 리비전 수정 차단",
      category: "CC",
    });
    assert.equal(immRes.status, 409, `Expected 409 on released revision, got ${immRes.status}`);

    const draftRevC = (await call(engToken, "POST", `products/${topProd.id}/revisions`, {
      revisionCode: "C",
      effectiveFrom: "2026-12-20",
    })).body;
    const cRes = await call(engToken, "POST", `revisions/${draftRevC.id}/characteristics`, {
      code: "CC-01",
      name: "축 외경 공차",
      category: "CC",
      nominalValue: "25.00",
      lowerLimit: "24.98",
      upperLimit: "25.02",
      unit: "mm",
    });
    assert.equal(cRes.status, 201, JSON.stringify(cRes.body));
    const listRes = await call(revToken, "GET", `revisions/${draftRevC.id}/characteristics`);
    assert.equal(listRes.status, 200);
    assert.ok(listRes.body.some((c) => c.code === "CC-01" && c.category === "CC"));

    const asOfRes = await call(revToken, "GET", `products/${topProd.id}/revisions?status=RELEASED&asOf=2026-12-15`);
    assert.equal(asOfRes.status, 200);
    assert.ok(asOfRes.body.length >= 1, JSON.stringify(asOfRes.body));
  });

  await step("UAT-07 설계문서 메타데이터(SHA-256) 등록 및 Approver 릴리즈", async () => {
    const sha256 = crypto.createHash("sha256").update(`uat-doc-${tag}`).digest("hex");
    const dRes = await call(engToken, "POST", "engineering-documents", {
      documentNo: `DWG-UAT-${tag}`,
      revision: "A",
      title: "UAT 조립도면",
      storageUri: `https://vault.ax-edp.local/uat/${tag}.pdf`,
      checksum: sha256,
      mimeType: "application/pdf",
      productId: topProd.id,
      revisionId: topRev1.id,
    });
    assert.equal(dRes.status, 201, JSON.stringify(dRes.body));
    docId = dRes.body.id;

    const relRes = await call(appToken, "POST", `engineering-documents/${docId}/release`, {
      comment: "UAT 도면 승인",
    });
    assert.equal(relRes.status, 200, JSON.stringify(relRes.body));
    assert.equal(relRes.body.status, "RELEASED");
  });

  await step("UAT-08 RoHS/REACH 부적합 및 EOL 등록 → 상위 EBOM 자동 롤업 경고 검출", async () => {
    assert.equal((await call(engToken, "PUT", `products/${compA.id}/compliance`, {
      rohsStatus: "COMPLIANT",
      reachStatus: "COMPLIANT",
      lifecycleRisk: "ACTIVE",
    })).status, 200);

    assert.equal((await call(engToken, "PUT", `products/${compB.id}/compliance`, {
      rohsStatus: "NON_COMPLIANT",
      reachStatus: "COMPLIANT",
      lifecycleRisk: "EOL",
      eolDate: "2027-06-30",
      replacementProductId: compA.id,
    })).status, 200);

    const rollup = await call(engToken, "GET", `revisions/${topRev1.id}/compliance-rollup`);
    assert.equal(rollup.status, 200, JSON.stringify(rollup.body));
    assert.equal(rollup.body.overallRohs, "NON_COMPLIANT", JSON.stringify(rollup.body));
    assert.equal(rollup.body.overallLifecycleRisk, "EOL", JSON.stringify(rollup.body));
    assert.ok(rollup.body.flaggedComponents.some((c) => c.productId === compB.id), JSON.stringify(rollup.body));
  });

  await step("UAT-10 운영 관측 Prometheus /api/v1/health/metrics 검증", async () => {
    const mRes = await call(null, "GET", "health/metrics");
    assert.equal(mRes.status, 200);
    assert.match(mRes.body, /plm_products_total\s+\d+/);
    assert.match(mRes.body, /plm_outbox_pending\s+\d+/);
    assert.match(mRes.body, /plm_outbox_failed\s+\d+/);
    assert.match(mRes.body, /plm_engineering_changes_open\s+\d+/);
  });

  console.log(`\nALL UAT LIVE CHECKS PASSED (${passed}/${passed} PASS · FAIL 0 · SKIP 0)`);
} finally {
  if (server && server.exitCode === null) {
    server.kill("SIGTERM");
    await sleep(300);
  }
}
