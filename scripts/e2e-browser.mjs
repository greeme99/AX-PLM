import assert from 'node:assert/strict';
import { spawn, spawnSync } from 'node:child_process';
import { createHash, randomUUID } from 'node:crypto';
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { createServer } from 'node:http';
import net from 'node:net';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const apiDir = path.join(root, 'apps', 'api');
const webDir = path.join(root, 'apps', 'web');
const resultsDir = path.join(root, 'test-results');
const python = process.env.AXPLM_E2E_PYTHON ?? path.join(apiDir, '.venv', 'Scripts', 'python.exe');
const chrome = process.env.AXPLM_E2E_CHROME ?? 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';
const runId = randomUUID().slice(0, 8).toUpperCase();
const tempDir = mkdtempSync(path.join(os.tmpdir(), 'axplm-browser-e2e-'));
const children = [];
const serviceLogs = new Map();
const checks = [];
let cdp;
let mockOidc;

function check(name, condition) {
  assert.ok(condition, name);
  checks.push(name);
  process.stdout.write(`PASS ${name}\n`);
}

function start(name, command, args, options = {}) {
  const child = spawn(command, args, { windowsHide: true, stdio: ['ignore', 'pipe', 'pipe'], ...options });
  const lines = [];
  for (const stream of [child.stdout, child.stderr]) {
    stream.on('data', (data) => {
      lines.push(data.toString());
      if (lines.length > 100) lines.shift();
    });
  }
  child.on('error', (error) => lines.push(`process error: ${error.message}`));
  child.on('exit', (code, signal) => {
    if (code !== 0) lines.push(`process exit: code=${code} signal=${signal}`);
  });
  children.push(child);
  serviceLogs.set(name, lines);
  return child;
}

async function freePort() {
  return new Promise((resolve, reject) => {
    const server = net.createServer();
    server.once('error', reject);
    server.listen(0, '127.0.0.1', () => {
      const port = server.address().port;
      server.close(() => resolve(port));
    });
  });
}

async function waitUntil(label, predicate, timeoutMs = 30000) {
  const deadline = Date.now() + timeoutMs;
  let lastError;
  while (Date.now() < deadline) {
    try {
      const value = await predicate();
      if (value) return value;
    } catch (error) {
      lastError = error;
    }
    await new Promise((resolve) => setTimeout(resolve, 250));
  }
  throw new Error(`${label} timed out${lastError ? `: ${lastError.message}` : ''}`);
}

async function jsonRequest(base, route, method = 'GET', body, extraHeaders = {}) {
  const response = await fetch(`${base}${route}`, {
    method,
    headers: { 'X-User-ID': 'browser-e2e', 'X-Roles': 'admin', 'Content-Type': 'application/json', ...extraHeaders },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const payload = await response.json();
  if (!response.ok) throw new Error(`${method} ${route}: ${response.status} ${JSON.stringify(payload)}`);
  return payload;
}

async function startMockOidcProvider(port, webOrigin) {
  const stats = { authorizationRequestValid: false, codeVerifierValid: false, logoutRequestValid: false };
  const authorizationCodes = new Map();
  const server = createServer(async (request, response) => {
    const url = new URL(request.url ?? '/', `http://${request.headers.host}`);
    response.setHeader('Access-Control-Allow-Origin', webOrigin);
    response.setHeader('Vary', 'Origin');

    if (request.method === 'GET' && url.pathname.endsWith('/protocol/openid-connect/auth')) {
      const state = url.searchParams.get('state');
      const redirectUri = url.searchParams.get('redirect_uri');
      const challenge = url.searchParams.get('code_challenge');
      stats.authorizationRequestValid = url.searchParams.get('client_id') === 'axplm-web'
        && url.searchParams.get('response_type') === 'code'
        && url.searchParams.get('code_challenge_method') === 'S256'
        && Boolean(state && challenge?.match(/^[A-Za-z0-9_-]{43}$/))
        && redirectUri === `${webOrigin}/auth/callback`;
      if (!stats.authorizationRequestValid) {
        response.writeHead(400).end('Invalid authorization request');
        return;
      }
      const code = `mock-code-${state}`;
      authorizationCodes.set(code, { challenge, redirectUri });
      response.writeHead(302, {
        Location: `${redirectUri}?${new URLSearchParams({ code, state })}`,
      }).end();
      return;
    }

    if (request.method === 'POST' && url.pathname.endsWith('/protocol/openid-connect/token')) {
      let rawBody = '';
      for await (const chunk of request) rawBody += chunk;
      const form = new URLSearchParams(rawBody);
      const code = authorizationCodes.get(form.get('code'));
      const verifier = form.get('code_verifier') ?? '';
      const calculatedChallenge = createHash('sha256').update(verifier).digest('base64url');
      stats.codeVerifierValid = form.get('grant_type') === 'authorization_code'
        && form.get('client_id') === 'axplm-web'
        && form.get('redirect_uri') === code?.redirectUri
        && calculatedChallenge === code?.challenge;
      if (!stats.codeVerifierValid) {
        response.writeHead(400, { 'Content-Type': 'application/json' })
          .end(JSON.stringify({ error: 'invalid_grant' }));
        return;
      }
      const claims = Buffer.from(JSON.stringify({
        sub: 'browser-e2e-user',
        name: 'PLM Browser E2E',
        exp: Math.floor(Date.now() / 1000) + 3600,
        realm_access: { roles: ['admin'] },
      })).toString('base64url');
      response.writeHead(200, { 'Content-Type': 'application/json' }).end(JSON.stringify({
        access_token: `eyJhbGciOiJub25lIn0.${claims}.mock-signature`,
        refresh_token: 'browser-e2e-refresh',
        expires_in: 3600,
      }));
      return;
    }

    if (request.method === 'GET' && url.pathname.endsWith('/protocol/openid-connect/logout')) {
      const redirectUri = url.searchParams.get('post_logout_redirect_uri');
      stats.logoutRequestValid = url.searchParams.get('client_id') === 'axplm-web'
        && redirectUri === webOrigin;
      if (!stats.logoutRequestValid) {
        response.writeHead(400).end('Invalid logout request');
        return;
      }
      response.writeHead(302, { Location: redirectUri }).end();
      return;
    }

    response.writeHead(404).end();
  });
  await new Promise((resolve, reject) => {
    server.once('error', reject);
    server.listen(port, '127.0.0.1', resolve);
  });
  return { server, stats };
}

class DevTools {
  constructor(socket) {
    this.socket = socket;
    this.nextId = 0;
    this.pending = new Map();
    socket.addEventListener('message', (event) => {
      const message = JSON.parse(event.data);
      if (!message.id) return;
      const pending = this.pending.get(message.id);
      if (!pending) return;
      this.pending.delete(message.id);
      if (message.error) pending.reject(new Error(message.error.message));
      else pending.resolve(message.result);
    });
    socket.addEventListener('close', () => {
      for (const pending of this.pending.values()) pending.reject(new Error('Chrome DevTools disconnected'));
      this.pending.clear();
    });
  }

  send(method, params = {}) {
    const id = ++this.nextId;
    return new Promise((resolve, reject) => {
      this.pending.set(id, { resolve, reject });
      this.socket.send(JSON.stringify({ id, method, params }));
    });
  }

  async evaluate(expression) {
    const response = await this.send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true });
    if (response.exceptionDetails) throw new Error(response.exceptionDetails.text);
    return response.result.value;
  }

  close() {
    this.socket.close();
  }
}

async function connectChrome(port) {
  const tabs = await waitUntil('Chrome DevTools', async () => {
    const response = await fetch(`http://127.0.0.1:${port}/json/list`);
    if (!response.ok) return null;
    const pages = await response.json();
    return pages.find((page) => page.type === 'page') ? pages : null;
  });
  const target = tabs.find((page) => page.type === 'page');
  const socket = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((resolve, reject) => {
    socket.addEventListener('open', resolve, { once: true });
    socket.addEventListener('error', reject, { once: true });
  });
  const client = new DevTools(socket);
  await client.send('Page.enable');
  await client.send('Runtime.enable');
  return client;
}

async function browserWait(label, expression) {
  return waitUntil(label, async () => cdp.evaluate(expression), 20000);
}

async function clickByText(selector, text) {
  const expression = `(() => { const item = [...document.querySelectorAll(${JSON.stringify(selector)})].find(el => el.textContent.trim().includes(${JSON.stringify(text)})); if (!item) return false; item.click(); return true; })()`;
  check(`click ${text}`, await cdp.evaluate(expression));
}

function stop(child) {
  if (!child || child.exitCode !== null || !child.pid) return;
  if (process.platform === 'win32') {
    spawnSync('taskkill.exe', ['/PID', String(child.pid), '/T', '/F'], { windowsHide: true, stdio: 'ignore', timeout: 5000 });
  } else child.kill('SIGTERM');
  child.stdout?.destroy();
  child.stderr?.destroy();
}

async function main() {
  mkdirSync(resultsDir, { recursive: true });
  const [apiPort, webPort, debugPort, oidcPort] = await Promise.all([freePort(), freePort(), freePort(), freePort()]);
  const apiBase = `http://127.0.0.1:${apiPort}`;
  const webBase = `http://127.0.0.1:${webPort}`;
  const oidcBase = `http://127.0.0.1:${oidcPort}`;
  start('api', python, ['-m', 'uvicorn', 'axplm.main:app', '--host', '127.0.0.1', '--port', String(apiPort)], {
    cwd: tempDir,
    env: {
      ...process.env,
      PYTHONPATH: path.join(apiDir, 'src'),
      AXPLM_DATABASE_URL: 'sqlite:///./browser-e2e.db',
      AXPLM_AUTO_CREATE_SCHEMA: 'true',
      AXPLM_AUTH_MODE: 'development',
      AXPLM_SEARCH_ENABLED: 'false',
    },
  });
  await waitUntil('API health', async () => (await fetch(`${apiBase}/health`)).ok, 60000);
  check('API health', true);

  const topNumber = `E2E-ASM-${runId}`;
  const childNumber = `E2E-PCB-${runId}`;
  const changeNumber = `ECO-E2E-${runId}`;
  async function partAndRevision(number, name) {
    const part = await jsonRequest(apiBase, '/api/v1/parts', 'POST', {
      part_number: number, name, classification: 'ELECTRONIC',
    });
    const revision = await jsonRequest(apiBase, `/api/v1/parts/${part.id}/revisions`, 'POST', {
      revision: 'A', attributes: { source: 'browser-e2e' },
    });
    return { part, revision };
  }
  const top = await partAndRevision(topNumber, 'E2E Assembly');
  const child = await partAndRevision(childNumber, 'E2E PCB');
  await jsonRequest(apiBase, `/api/v1/revisions/${top.revision.id}/bom-lines`, 'POST', {
    child_revision_id: child.revision.id, find_number: '0010', quantity: '2', unit: 'EA',
  });
  await jsonRequest(apiBase, '/api/v1/changes', 'POST', {
    change_number: changeNumber, change_type: 'ECO', title: 'E2E PCB 변경',
    reason: '브라우저 E2E 영향 검증', affected_revision_ids: [child.revision.id],
  });

  // Redline 시나리오: 릴리스된 두 리비전(참조지정자 변경·Find Number 재배번)을 업무 API로 만든다.
  async function releaseRevision(revision, number) {
    await jsonRequest(apiBase, `/api/v1/revisions/${revision.id}/transitions`, 'POST', { target_state: 'Review', reason: 'e2e review' }, { 'If-Match': '"1"' });
    const eco = await jsonRequest(apiBase, '/api/v1/changes', 'POST', {
      change_number: number, change_type: 'ECO', title: `${number} 릴리스`, reason: 'Redline E2E', affected_revision_ids: [revision.id],
    });
    let version = 1;
    for (const state of ['ImpactAnalysis', 'Approval', 'Scheduled', 'Implemented', 'Released']) {
      await jsonRequest(apiBase, `/api/v1/changes/${eco.id}/transitions`, 'POST', { target_state: state, reason: state }, { 'If-Match': `"${version}"`, 'Idempotency-Key': `${number}-${state}` });
      version += 1;
      if (state === 'Approval') {
        const [approval] = await jsonRequest(apiBase, '/api/v1/approvals/inbox');
        await jsonRequest(apiBase, `/api/v1/approvals/${approval.id}/decisions`, 'POST', { decision: 'Approve', reason: 'e2e approved' }, { 'If-Match': '"1"', 'Idempotency-Key': `${number}-approve` });
      }
    }
  }
  const rlNumber = `E2E-RL-${runId}`;
  const rlEcoB = `ECO-E2E-RL-B-${runId}`;
  const rlChild1 = await partAndRevision(`E2E-RL1-${runId}`, 'Redline child 1');
  const rlChild2 = await partAndRevision(`E2E-RL2-${runId}`, 'Redline child 2');
  const rlAsm = await partAndRevision(rlNumber, 'Redline Assembly');
  await jsonRequest(apiBase, `/api/v1/revisions/${rlAsm.revision.id}/bom-lines`, 'POST', { child_revision_id: rlChild1.revision.id, find_number: '0010', quantity: '1', reference_designators: 'R1' });
  await jsonRequest(apiBase, `/api/v1/revisions/${rlAsm.revision.id}/bom-lines`, 'POST', { child_revision_id: rlChild2.revision.id, find_number: '0020', quantity: '1' });
  await releaseRevision(rlAsm.revision, `ECO-E2E-RL-A-${runId}`);
  const rlRevB = await jsonRequest(apiBase, `/api/v1/parts/${rlAsm.part.id}/revisions`, 'POST', { revision: 'B' });
  await jsonRequest(apiBase, `/api/v1/revisions/${rlRevB.id}/bom-lines`, 'POST', { child_revision_id: rlChild1.revision.id, find_number: '0010', quantity: '1', reference_designators: 'R1,R2' });
  await jsonRequest(apiBase, `/api/v1/revisions/${rlRevB.id}/bom-lines`, 'POST', { child_revision_id: rlChild2.revision.id, find_number: '0025', quantity: '1' });
  await releaseRevision(rlRevB, rlEcoB);

  // 파일 통제 시나리오: 검사 통과·감염 파일 버전과 다른 사용자의 체크아웃 잠금을 업무 API로 만든다.
  const fcNumber = `E2E-FC-${runId}`;
  const fcSite = await jsonRequest(apiBase, '/api/v1/sites', 'POST', { code: `FC${runId}`, name: 'File control site' });
  const fcDoc = await jsonRequest(apiBase, '/api/v1/documents', 'POST', {
    document_number: `E2E-DOC-${runId}`, title: 'E2E 파일 통제 도면', classification: 'DRAWING', site_id: fcSite.id,
  });
  const fcDocRev = await jsonRequest(apiBase, `/api/v1/documents/${fcDoc.id}/revisions`, 'POST', { revision: 'A' });
  const fcPart = await partAndRevision(fcNumber, 'File control part');
  await jsonRequest(apiBase, '/api/v1/object-relations', 'POST', {
    source_type: 'PartRevision', source_id: fcPart.revision.id, target_type: 'DocumentRevision', target_id: fcDocRev.id, relation_type: 'Drawing',
  });
  // 업로드 세션 API는 MinIO(지역 조회)가 필요해 이 로컬 실행에서는 쓸 수 없다. 스캐너 결과와 같은 상태를 DB에 직접 둔다.
  const seed = spawnSync(python, ['-I', '-c', `
import sys
from datetime import timedelta
from axplm.database import SessionLocal
from axplm.models import FileUploadSession, FileVersion, utc_now
doc_id, rev_id = sys.argv[1:3]
with SessionLocal() as db:
    db.add(FileUploadSession(document_revision_id=rev_id, file_name='fc-infected.step', object_key=f'quarantine/{doc_id}/{rev_id}/infected',
        expected_sha256='b' * 64, expected_size_bytes=4, content_type='model/step', status='INFECTED', error='EICAR-Test-Signature',
        expires_at=utc_now() + timedelta(minutes=15), created_by='browser-e2e'))
    db.add(FileVersion(document_revision_id=rev_id, version=1, file_name='fc-clean.step', object_key=f'documents/{doc_id}/{rev_id}/clean/fc-clean.step',
        sha256='b' * 64, size_bytes=4, content_type='model/step', scan_status='CLEAN', created_by='browser-e2e'))
    db.commit()
`, fcDoc.id, fcDocRev.id], {
    cwd: tempDir,
    env: { ...process.env, PYTHONPATH: path.join(apiDir, 'src'), AXPLM_DATABASE_URL: 'sqlite:///./browser-e2e.db' },
    encoding: 'utf-8',
  });
  assert.equal(seed.status, 0, `file control seed failed: ${seed.stderr}`);
  const otherUser = { 'X-User-ID': 'e2e-other', 'X-Roles': 'designer', 'X-Site-IDs': fcSite.id };
  await jsonRequest(apiBase, `/api/v1/document-revisions/${fcDocRev.id}/checkout`, 'POST', undefined, otherUser);

  mockOidc =await startMockOidcProvider(oidcPort, webBase);

  start('web', process.execPath, [path.join(webDir, 'node_modules', 'vite', 'bin', 'vite.js'), '--config', path.join(webDir, 'vite.config.ts'), '--host', '127.0.0.1', '--port', String(webPort), '--strictPort'], {
    cwd: webDir,
    env: {
      ...process.env,
      AXPLM_DEV_API_URL: apiBase,
      AXPLM_E2E_DEBUG: 'true',
      VITE_AUTH_MODE: 'oidc',
      VITE_KEYCLOAK_URL: oidcBase,
      VITE_KEYCLOAK_REALM: 'axplm',
      VITE_KEYCLOAK_CLIENT_ID: 'axplm-web',
    },
  });
  await waitUntil('Web server', async () => (await fetch(webBase)).ok);
  check('Web server', true);
  check('Vite API proxy connects', (await fetch(`${webBase}/api/v1/parts?limit=1`)).ok);

  start('chrome', chrome, [
    '--headless=new', '--disable-gpu', '--no-first-run', '--no-default-browser-check',
    `--remote-debugging-port=${debugPort}`, `--user-data-dir=${path.join(tempDir, 'chrome')}`,
    '--window-size=1440,1000', 'about:blank',
  ]);
  cdp = await connectChrome(debugPort);
  await cdp.send('Page.navigate', { url: webBase });
  check('OIDC login screen rendered', await browserWait('OIDC login screen', `document.body.innerText.includes('Keycloak 로그인')`));
  await clickByText('.auth-card button', 'Keycloak 로그인');
  check('Dashboard rendered', await browserWait('Dashboard', `document.body.innerText.includes('제품 데이터 운영 현황')`));
  check('OIDC access token stored in session', await cdp.evaluate(`Boolean(sessionStorage.getItem('axplm.access_token'))`));
  check('OIDC authorization request uses PKCE S256', mockOidc.stats.authorizationRequestValid);
  check('OIDC code exchange validates PKCE verifier', mockOidc.stats.codeVerifierValid);

  await clickByText('.sidebar nav button', '제품');
  check('Part list rendered', await browserWait('Part list', `document.body.innerText.includes(${JSON.stringify(topNumber)}) && document.body.innerText.includes(${JSON.stringify(childNumber)})`));
  await clickByText('.table-link', topNumber);
  check('EBOM child shown', await browserWait('EBOM', `document.querySelector('.structure-table')?.innerText.includes(${JSON.stringify(childNumber)})`));
  check('EBOM quantity shown', await cdp.evaluate(`document.querySelector('.structure-table')?.innerText.includes('2 EA')`));
  await clickByText('.breadcrumb', '제품');
  await browserWait('Part list return', `document.body.innerText.includes(${JSON.stringify(childNumber)})`);
  await clickByText('.table-link', childNumber);
  await browserWait('Child workspace', `document.querySelector('h1')?.innerText.includes(${JSON.stringify(childNumber)})`);
  await clickByText('[role="tab"]', 'Where-used');
  check('Where-used parent shown', await browserWait('Where-used', `document.querySelector('.structure-table')?.innerText.includes(${JSON.stringify(topNumber)})`));

  await cdp.evaluate(`document.querySelector('input[aria-label="통합검색"]').focus()`);
  await cdp.send('Input.insertText', { text: topNumber });
  check('Autocomplete suggests part by number prefix', await browserWait('Autocomplete', `[...document.querySelectorAll('.search-suggestions [role="option"]')].some(el => el.innerText.includes(${JSON.stringify(topNumber)}))`));
  await cdp.send('Input.dispatchKeyEvent', { type: 'keyDown', key: 'Enter', code: 'Enter', windowsVirtualKeyCode: 13 });
  await cdp.send('Input.dispatchKeyEvent', { type: 'keyUp', key: 'Enter', code: 'Enter', windowsVirtualKeyCode: 13 });
  await cdp.evaluate(`document.querySelector('.global-search').requestSubmit()`);
  check('Search result shown', await browserWait('Search results', `location.pathname === '/search' && [...document.querySelectorAll('section table tbody tr')].some(row => row.innerText.includes(${JSON.stringify(topNumber)}))`));
  check('Search uses DB mode', await browserWait('Search DB mode', `document.querySelector('.search-mode')?.innerText.includes('DB 검색')`));
  await cdp.evaluate(`(() => { const el = document.querySelector('select[aria-label="상태 필터"]'); Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, 'value').set.call(el, 'Obsolete'); el.dispatchEvent(new Event('change', { bubbles: true })); })()`);
  await clickByText('.search-filters button', '필터 적용');
  check('State filter narrows search to none', await browserWait('State filter', `location.search.includes('state=Obsolete') && document.body.innerText.includes('권한 범위에서 일치하는 결과가 없습니다.')`));
  await clickByText('.search-filters button', '필터 초기화');
  check('Filter reset restores results', await browserWait('Filter reset', `!location.search.includes('state=') && [...document.querySelectorAll('section table tbody tr')].some(row => row.innerText.includes(${JSON.stringify(topNumber)}))`));

  await clickByText('.sidebar nav button', '변경');
  check('Change list rendered', await browserWait('Change list', `document.body.innerText.includes(${JSON.stringify(changeNumber)})`));
  await clickByText('.table-link', changeNumber);
  check('Change impact shown', await browserWait('Change impact', `document.querySelector('h1')?.innerText.includes(${JSON.stringify(changeNumber)}) && document.body.innerText.includes(${JSON.stringify(topNumber)}) && document.body.innerText.includes(${JSON.stringify(childNumber)})`));

  // Redline: ECO 상세에서 열기 → 재배번·참조지정자 변경·CSV 버튼
  await clickByText('.sidebar nav button', '변경');
  await browserWait('Redline ECO list', `document.body.innerText.includes(${JSON.stringify(rlEcoB)})`);
  await clickByText('.table-link', rlEcoB);
  await browserWait('Redline ECO workspace', `document.querySelector('h1')?.innerText.includes(${JSON.stringify(rlEcoB)})`);
  await clickByText('.table-link', 'Redline 열기');
  check('ECO Redline shows moved find number', await browserWait('ECO Redline', `document.querySelector('.redline-panel')?.innerText.includes('0020 → 0025')`));
  check('ECO Redline shows reference designator change', await cdp.evaluate(`document.querySelector('.redline-panel')?.innerText.includes('참조지정자')`));
  check('ECO Redline offers CSV export', await cdp.evaluate(`[...document.querySelectorAll('.redline-panel button')].some(el => el.textContent.includes('CSV 내보내기'))`));
  // Redline: 품목 작업공간에서 릴리스 리비전 직접 비교
  await clickByText('.sidebar nav button', '제품');
  await browserWait('Redline part list', `document.body.innerText.includes(${JSON.stringify(rlNumber)})`);
  await clickByText('.table-link', rlNumber);
  await browserWait('Redline part workspace', `document.querySelector('h1')?.innerText.includes(${JSON.stringify(rlNumber)})`);
  check('Revision compare button enabled', await browserWait('Revision compare enabled', `(() => { const b = [...document.querySelectorAll('.object-actions button')].find(el => el.textContent.includes('리비전 비교')); return Boolean(b) && !b.disabled; })()`));
  await clickByText('.object-actions button', '리비전 비교');
  check('Part Redline shows moved find number', await browserWait('Part Redline', `document.querySelector('.redline-panel')?.innerText.includes('0020 → 0025')`));

  await clickByText('.sidebar nav button', '제품');
  await browserWait('File control part list', `document.body.innerText.includes(${JSON.stringify(fcNumber)})`);
  await clickByText('.table-link', fcNumber);
  await browserWait('File control part workspace', `document.querySelector('h1')?.innerText.includes(${JSON.stringify(fcNumber)})`);
  await clickByText('.workspace-tabs button', '문서');
  const toolbarHas = (text) => `document.querySelector('.document-files-toolbar')?.innerText.includes(${JSON.stringify(text)})`;
  const uploadDisabled = `document.querySelector('.document-files-toolbar input[type="file"]')?.disabled`;
  check('Failed upload shows infected state and reason', await browserWait('Failed uploads', `(() => { const t = document.querySelector('.document-file-failures')?.innerText ?? ''; return t.includes('감염 격리') && t.includes('EICAR-Test-Signature'); })()`));
  check('Download offered for clean file only', await cdp.evaluate(`[...document.querySelectorAll('.document-file-list:not(.document-file-failures) button')].filter(el => el.textContent.includes('다운로드')).length === 1`));
  check('Other user checkout lock shown', await browserWait('Checkout lock', toolbarHas('e2e-other님이 체크아웃 중')));
  check('Upload disabled while locked by another user', await cdp.evaluate(uploadDisabled));
  check('Admin sees force release', await cdp.evaluate(`[...document.querySelectorAll('.document-files-toolbar button')].some(el => el.textContent.includes('강제 해제'))`));
  await jsonRequest(apiBase, `/api/v1/document-revisions/${fcDocRev.id}/checkout/force-release`, 'POST', { reason: 'e2e release' });
  await clickByText('.document-files-toolbar button', '새로고침');
  check('Force release re-enables upload and checkout', await browserWait('Lock released', `${toolbarHas('체크아웃 없음')} && !(${uploadDisabled})`));
  await clickByText('.document-files-toolbar button', '체크아웃');
  check('Own checkout shows check-in', await browserWait('Own checkout', `${toolbarHas('내가 체크아웃 중')} && [...document.querySelectorAll('.document-files-toolbar button')].some(el => el.textContent.trim() === '체크인')`));

  const screenshot = await cdp.send('Page.captureScreenshot', { format: 'png' });
  writeFileSync(path.join(resultsDir, 'browser-e2e-change-impact.png'), Buffer.from(screenshot.data, 'base64'));
  await clickByText('.profile', 'PL');
  check('OIDC logout clears session and returns to login', await browserWait(
    'OIDC logged out',
    `document.body.innerText.includes('Keycloak 로그인') && !sessionStorage.getItem('axplm.access_token')`,
  ));
  check('OIDC logout reaches provider', mockOidc.stats.logoutRequestValid);
  writeFileSync(path.join(resultsDir, 'browser-e2e-result.json'), JSON.stringify({
    date: new Date().toISOString(), mode: 'local-sqlite-oidc-mock', checks, status: 'passed',
    limitation: 'OIDC used a local protocol mock; PostgreSQL, Keycloak, MinIO, NATS and OpenSearch were not integrated in this run',
  }, null, 2));
  process.stdout.write(`Browser E2E passed: ${checks.length} checks\n`);
}

try {
  await main();
} catch (error) {
  process.stderr.write(`${error.stack ?? error}\n`);
  for (const [name, lines] of serviceLogs) process.stderr.write(`${name} log: ${lines.join('').slice(-3000)}\n`);
  process.exitCode = 1;
} finally {
  cdp?.close();
  for (const child of children.reverse()) stop(child);
  if (mockOidc?.server.listening) {
    await new Promise((resolve) => mockOidc.server.close(resolve));
  }
  const resolved = path.resolve(tempDir);
  const tempRoot = path.resolve(os.tmpdir()) + path.sep;
  if (resolved.startsWith(tempRoot)) {
    try { rmSync(resolved, { recursive: true, force: true }); } catch { /* Chrome may still be exiting. */ }
  }
  process.exit(process.exitCode ?? 0);
}
