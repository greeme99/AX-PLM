import assert from 'node:assert/strict';
import { spawn, spawnSync } from 'node:child_process';
import { randomUUID } from 'node:crypto';
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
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

async function jsonRequest(base, route, method = 'GET', body) {
  const response = await fetch(`${base}${route}`, {
    method,
    headers: { 'X-User-ID': 'browser-e2e', 'X-Roles': 'admin', 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const payload = await response.json();
  if (!response.ok) throw new Error(`${method} ${route}: ${response.status} ${JSON.stringify(payload)}`);
  return payload;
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
  const [apiPort, webPort, debugPort] = await Promise.all([freePort(), freePort(), freePort()]);
  const apiBase = `http://127.0.0.1:${apiPort}`;
  const webBase = `http://127.0.0.1:${webPort}`;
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
  await waitUntil('API health', async () => (await fetch(`${apiBase}/health`)).ok);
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

  start('web', process.execPath, [path.join(webDir, 'node_modules', 'vite', 'bin', 'vite.js'), '--config', path.join(webDir, 'vite.config.ts'), '--host', '127.0.0.1', '--port', String(webPort), '--strictPort'], {
    cwd: webDir,
    env: { ...process.env, AXPLM_DEV_API_URL: apiBase, AXPLM_E2E_DEBUG: 'true', VITE_AUTH_MODE: 'development' },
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
  check('Dashboard rendered', await browserWait('Dashboard', `document.body.innerText.includes('제품 데이터 운영 현황')`));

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
  await cdp.send('Input.dispatchKeyEvent', { type: 'keyDown', key: 'Enter', code: 'Enter', windowsVirtualKeyCode: 13 });
  await cdp.send('Input.dispatchKeyEvent', { type: 'keyUp', key: 'Enter', code: 'Enter', windowsVirtualKeyCode: 13 });
  await cdp.evaluate(`document.querySelector('.global-search').requestSubmit()`);
  check('Search result shown', await browserWait('Search results', `location.pathname === '/search' && [...document.querySelectorAll('section table tbody tr')].some(row => row.innerText.includes(${JSON.stringify(topNumber)}))`));
  check('Search uses DB mode', await browserWait('Search DB mode', `document.querySelector('.search-mode')?.innerText.includes('DB 검색')`));

  await clickByText('.sidebar nav button', '변경');
  check('Change list rendered', await browserWait('Change list', `document.body.innerText.includes(${JSON.stringify(changeNumber)})`));
  await clickByText('.table-link', changeNumber);
  check('Change impact shown', await browserWait('Change impact', `document.querySelector('h1')?.innerText.includes(${JSON.stringify(changeNumber)}) && document.body.innerText.includes(${JSON.stringify(topNumber)}) && document.body.innerText.includes(${JSON.stringify(childNumber)})`));

  const screenshot = await cdp.send('Page.captureScreenshot', { format: 'png' });
  writeFileSync(path.join(resultsDir, 'browser-e2e-change-impact.png'), Buffer.from(screenshot.data, 'base64'));
  writeFileSync(path.join(resultsDir, 'browser-e2e-result.json'), JSON.stringify({
    date: new Date().toISOString(), mode: 'local-sqlite-development', checks, status: 'passed',
    limitation: 'PostgreSQL, Keycloak, MinIO, NATS and OpenSearch were not integrated in this run',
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
  const resolved = path.resolve(tempDir);
  const tempRoot = path.resolve(os.tmpdir()) + path.sep;
  if (resolved.startsWith(tempRoot)) {
    try { rmSync(resolved, { recursive: true, force: true }); } catch { /* Chrome may still be exiting. */ }
  }
  process.exit(process.exitCode ?? 0);
}
