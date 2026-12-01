# PLM-04 — 배포 구성과 개발 도구

> 소스 코드 묶음입니다. 원본 경로를 각 파일 제목에 보존했습니다. 환경별 비밀값, DB·캐시·빌드 결과와 생성물은 제외했습니다.

## 포함 파일

- `.gitlab-ci.yml`
- `deploy/compose.yml`
- `deploy/keycloak\axplm-realm.json`
- `deploy/README.md`
- `scripts/e2e-browser.mjs`
- `scripts/run-api-dev.bat`
- `scripts/run-compose-integration.ps1`
- `scripts/run-web-dev.bat`
- `start-axplm-dev.bat`

## 파일 내용

### `.gitlab-ci.yml`

````yml
stages:
  - validate
  - test
  - security
  - build

default:
  interruptible: true

variables:
  PIP_CACHE_DIR: "$CI_PROJECT_DIR/.cache/pip"
  npm_config_cache: "$CI_PROJECT_DIR/.cache/npm"

api-quality:
  stage: test
  image: python:3.12-slim
  cache:
    key: python-312
    paths: [.cache/pip]
  before_script:
    - python -m pip install -e "apps/api[dev]"
  script:
    - python -m ruff format --check apps/api/src apps/api/tests
    - python -m ruff check apps/api/src apps/api/tests
    - python -m pytest apps/api/tests --junitxml=test-results/api-junit.xml --cov=axplm --cov-report=xml:test-results/api-coverage.xml
  artifacts:
    when: always
    reports:
      junit: test-results/api-junit.xml
      coverage_report:
        coverage_format: cobertura
        path: test-results/api-coverage.xml
    paths: [test-results/]
    expire_in: 30 days

contracts:
  stage: validate
  image: python:3.12-slim
  before_script:
    - python -m pip install -e "apps/api[dev]"
  script:
    - python -c "import json,pathlib; from axplm.main import app; generated=json.dumps(app.openapi(),ensure_ascii=False,indent=2); committed=pathlib.Path('docs/contracts/openapi.json').read_text(encoding='utf-8'); assert generated == committed, 'OpenAPI contract is stale'"
    - python -c "import json,pathlib,yaml; json.loads(pathlib.Path('deploy/keycloak/axplm-realm.json').read_text(encoding='utf-8')); yaml.safe_load(pathlib.Path('deploy/compose.yml').read_text(encoding='utf-8')); yaml.safe_load(pathlib.Path('docs/contracts/asyncapi.yml').read_text(encoding='utf-8'))"

web-quality:
  stage: test
  image: node:24-alpine
  cache:
    key: web-node-24
    paths: [.cache/npm]
  before_script:
    - cd apps/web
    - npm ci
  script:
    - npm run test
    - npm run build
    - npm run build-storybook
  artifacts:
    paths:
      - apps/web/dist/
      - apps/web/storybook-static/
    expire_in: 14 days

filesystem-security:
  stage: security
  image:
    name: aquasec/trivy:0.65.0
    entrypoint: [""]
  script:
    - mkdir -p security-results
    - trivy fs --format cyclonedx --output security-results/sbom.cdx.json .
    - trivy fs --scanners vuln,secret,misconfig --severity HIGH,CRITICAL --ignore-unfixed --exit-code 1 .
  artifacts:
    when: always
    paths: [security-results/]
    expire_in: 90 days

container-build:
  stage: build
  image: docker:27-cli
  services:
    - name: docker:27-dind
  variables:
    DOCKER_TLS_CERTDIR: "/certs"
  script:
    - docker build --pull -t "$CI_REGISTRY_IMAGE/api:$CI_COMMIT_SHA" apps/api
    - docker build --pull -t "$CI_REGISTRY_IMAGE/web:$CI_COMMIT_SHA" apps/web
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH || $CI_COMMIT_TAG'
````

### `deploy/compose.yml`

````yml
name: axplm

services:
  postgres:
    image: pgvector/pgvector:pg17
    environment:
      POSTGRES_DB: axplm
      POSTGRES_USER: axplm
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:-change-me}
    volumes:
      - postgres-data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U axplm -d axplm"]
      interval: 10s
      timeout: 5s
      retries: 10
    networks: [backend]

  minio:
    image: quay.io/minio/minio:RELEASE.2025-07-23T15-54-02Z
    command: server /data --console-address :9001
    environment:
      MINIO_ROOT_USER: ${MINIO_ROOT_USER:-axplm}
      MINIO_ROOT_PASSWORD: ${MINIO_ROOT_PASSWORD:-change-me-now}
    volumes:
      - minio-data:/data
    healthcheck:
      test: ["CMD", "mc", "ready", "local"]
      interval: 10s
      timeout: 5s
      retries: 10
    networks: [backend]

  clamav:
    image: clamav/clamav:1.4
    volumes:
      - clamav-data:/var/lib/clamav
    healthcheck:
      test: ["CMD-SHELL", "clamdscan --ping=1 || exit 1"]
      interval: 20s
      timeout: 10s
      retries: 20
      start_period: 60s
    networks: [backend]

  nats:
    image: nats:2.11-alpine
    command: ["--jetstream", "--store_dir", "/data", "--http_port", "8222"]
    volumes:
      - nats-data:/data
    healthcheck:
      test: ["CMD", "wget", "-q", "-O", "-", "http://localhost:8222/healthz"]
      interval: 10s
      timeout: 5s
      retries: 10
    networks: [backend]

  opensearch:
    build:
      context: ./opensearch
    environment:
      discovery.type: single-node
      plugins.security.disabled: "true"
      OPENSEARCH_JAVA_OPTS: -Xms512m -Xmx512m
    volumes:
      - opensearch-data:/usr/share/opensearch/data
    healthcheck:
      test: ["CMD-SHELL", "curl -fsS http://localhost:9200/_cluster/health || exit 1"]
      interval: 15s
      timeout: 5s
      retries: 20
    networks: [backend]

  keycloak:
    image: quay.io/keycloak/keycloak:26.3
    command: start-dev --import-realm
    environment:
      KC_BOOTSTRAP_ADMIN_USERNAME: ${KEYCLOAK_ADMIN:-admin}
      KC_BOOTSTRAP_ADMIN_PASSWORD: ${KEYCLOAK_ADMIN_PASSWORD:-change-me}
    volumes:
      - ./keycloak/axplm-realm.json:/opt/keycloak/data/import/axplm-realm.json:ro
    ports:
      - "127.0.0.1:${AXPLM_KEYCLOAK_HOST_PORT:-8081}:8080"
    networks: [backend]

  db-migrate:
    build:
      context: ../apps/api
    command: ["python", "-m", "axplm.db_migrate", "--directory", "/app/migrations"]
    environment:
      AXPLM_DATABASE_URL: postgresql+psycopg://axplm:${POSTGRES_PASSWORD:-change-me}@postgres:5432/axplm
    depends_on:
      postgres:
        condition: service_healthy
    restart: "no"
    networks: [backend]

  api:
    build:
      context: ../apps/api
    environment:
      AXPLM_ENVIRONMENT: development
      AXPLM_DATABASE_URL: postgresql+psycopg://axplm:${POSTGRES_PASSWORD:-change-me}@postgres:5432/axplm
      AXPLM_AUTH_MODE: development
      AXPLM_AUTO_CREATE_SCHEMA: "false"
      AXPLM_KEYCLOAK_ISSUER: http://keycloak:8080/realms/axplm
      AXPLM_KEYCLOAK_AUDIENCE: axplm-api
      AXPLM_AI_ENABLED: "false"
      AXPLM_SEARCH_ENABLED: "true"
      AXPLM_OPENSEARCH_URL: http://opensearch:9200
      AXPLM_OPENSEARCH_INDEX: axplm-records-v1
      AXPLM_MINIO_ENDPOINT: minio:9000
      AXPLM_MINIO_ACCESS_KEY: ${MINIO_ROOT_USER:-axplm}
      AXPLM_MINIO_SECRET_KEY: ${MINIO_ROOT_PASSWORD:-change-me-now}
      AXPLM_MINIO_BUCKET: axplm-files
      AXPLM_MINIO_SECURE: "false"
    depends_on:
      db-migrate:
        condition: service_completed_successfully
      postgres:
        condition: service_healthy
      nats:
        condition: service_healthy
      minio:
        condition: service_healthy
      opensearch:
        condition: service_healthy
    ports:
      - "127.0.0.1:${AXPLM_API_HOST_PORT:-8000}:8000"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - >-
          import urllib.request;
          urllib.request.urlopen('http://localhost:8000/health', timeout=3)
      interval: 10s
      timeout: 5s
      retries: 20
      start_period: 10s
    networks: [frontend, backend]

  outbox-worker:
    build:
      context: ../apps/api
    command: ["python", "-m", "axplm.outbox"]
    environment:
      AXPLM_ENVIRONMENT: development
      AXPLM_DATABASE_URL: postgresql+psycopg://axplm:${POSTGRES_PASSWORD:-change-me}@postgres:5432/axplm
      AXPLM_AUTO_CREATE_SCHEMA: "false"
      AXPLM_NATS_URL: nats://nats:4222
    depends_on:
      api:
        condition: service_healthy
      nats:
        condition: service_healthy
    networks: [backend]

  search-indexer:
    build:
      context: ../apps/api
    command: ["python", "-m", "axplm.search_indexer"]
    environment:
      AXPLM_ENVIRONMENT: development
      AXPLM_DATABASE_URL: postgresql+psycopg://axplm:${POSTGRES_PASSWORD:-change-me}@postgres:5432/axplm
      AXPLM_AUTO_CREATE_SCHEMA: "false"
      AXPLM_NATS_URL: nats://nats:4222
      AXPLM_SEARCH_ENABLED: "true"
      AXPLM_OPENSEARCH_URL: http://opensearch:9200
      AXPLM_OPENSEARCH_INDEX: axplm-records-v1
    depends_on:
      api:
        condition: service_healthy
      nats:
        condition: service_healthy
      opensearch:
        condition: service_healthy
    networks: [backend]

  file-scanner:
    build:
      context: ../apps/api
    command: ["python", "-m", "axplm.file_scanner"]
    environment:
      AXPLM_ENVIRONMENT: development
      AXPLM_DATABASE_URL: postgresql+psycopg://axplm:${POSTGRES_PASSWORD:-change-me}@postgres:5432/axplm
      AXPLM_AUTO_CREATE_SCHEMA: "false"
      AXPLM_MINIO_ENDPOINT: minio:9000
      AXPLM_MINIO_ACCESS_KEY: ${MINIO_ROOT_USER:-axplm}
      AXPLM_MINIO_SECRET_KEY: ${MINIO_ROOT_PASSWORD:-change-me-now}
      AXPLM_MINIO_BUCKET: axplm-files
      AXPLM_MINIO_SECURE: "false"
      AXPLM_CLAMAV_HOST: clamav
      AXPLM_CLAMAV_PORT: "3310"
    depends_on:
      api:
        condition: service_healthy
      minio:
        condition: service_healthy
      clamav:
        condition: service_healthy
    networks: [backend]

  web:
    build:
      context: ../apps/web
      args:
        VITE_AUTH_MODE: ${VITE_AUTH_MODE:-development}
        VITE_API_BASE_URL: ${VITE_API_BASE_URL:-}
        VITE_KEYCLOAK_URL: ${VITE_KEYCLOAK_URL:-http://localhost:8081}
        VITE_KEYCLOAK_REALM: ${VITE_KEYCLOAK_REALM:-axplm}
        VITE_KEYCLOAK_CLIENT_ID: ${VITE_KEYCLOAK_CLIENT_ID:-axplm-web}
    depends_on: [api]
    ports:
      - "127.0.0.1:${AXPLM_WEB_HOST_PORT:-8080}:8080"
    networks: [frontend]

networks:
  frontend:
  backend:
    internal: true

volumes:
  postgres-data:
  minio-data:
  nats-data:
  opensearch-data:
  clamav-data:
````

### `deploy/keycloak\axplm-realm.json`

````json
{
  "realm": "axplm",
  "enabled": true,
  "displayName": "AX-PLM",
  "sslRequired": "external",
  "registrationAllowed": false,
  "resetPasswordAllowed": true,
  "bruteForceProtected": true,
  "roles": {
    "realm": [
      { "name": "designer" },
      { "name": "change_manager" },
      { "name": "approver" },
      { "name": "production" },
      { "name": "purchasing" },
      { "name": "quality" },
      { "name": "auditor" },
      { "name": "admin" },
      { "name": "file_scanner" }
    ]
  },
  "clients": [
    {
      "clientId": "axplm-web",
      "name": "AX-PLM Web",
      "enabled": true,
      "publicClient": true,
      "standardFlowEnabled": true,
      "directAccessGrantsEnabled": false,
      "redirectUris": ["http://localhost:8080/*", "http://localhost:5173/*"],
      "webOrigins": ["http://localhost:8080", "http://localhost:5173"],
      "protocol": "openid-connect",
      "attributes": { "pkce.code.challenge.method": "S256" },
      "protocolMappers": [
        {
          "name": "axplm-api-audience",
          "protocol": "openid-connect",
          "protocolMapper": "oidc-audience-mapper",
          "config": {
            "included.client.audience": "axplm-api",
            "access.token.claim": "true"
          }
        },
        {
          "name": "site-ids",
          "protocol": "openid-connect",
          "protocolMapper": "oidc-usermodel-attribute-mapper",
          "config": {
            "user.attribute": "site_ids",
            "claim.name": "site_ids",
            "jsonType.label": "String",
            "multivalued": "true",
            "access.token.claim": "true",
            "id.token.claim": "false",
            "userinfo.token.claim": "false"
          }
        },
        {
          "name": "project-ids",
          "protocol": "openid-connect",
          "protocolMapper": "oidc-usermodel-attribute-mapper",
          "config": {
            "user.attribute": "project_ids",
            "claim.name": "project_ids",
            "jsonType.label": "String",
            "multivalued": "true",
            "access.token.claim": "true",
            "id.token.claim": "false",
            "userinfo.token.claim": "false"
          }
        }
      ]
    },
    {
      "clientId": "axplm-api",
      "name": "AX-PLM API",
      "enabled": true,
      "bearerOnly": true,
      "protocol": "openid-connect"
    },
    {
      "clientId": "axplm-file-scanner",
      "name": "AX-PLM File Scanner",
      "enabled": true,
      "publicClient": false,
      "serviceAccountsEnabled": true,
      "standardFlowEnabled": false,
      "directAccessGrantsEnabled": false,
      "protocol": "openid-connect",
      "protocolMappers": [
        {
          "name": "axplm-api-audience",
          "protocol": "openid-connect",
          "protocolMapper": "oidc-audience-mapper",
          "config": {
            "included.client.audience": "axplm-api",
            "access.token.claim": "true"
          }
        }
      ]
    }
  ],
  "users": [
    {
      "username": "service-account-axplm-file-scanner",
      "enabled": true,
      "serviceAccountClientId": "axplm-file-scanner",
      "realmRoles": ["file_scanner"]
    }
  ]
}
````

### `deploy/README.md`

````md
# 배포 구성

`compose.yml`은 개발·통합시험용 단일 호스트 구성입니다. 운영용 HA 토폴로지가 아니며 운영에서는 RKE2, Patroni PostgreSQL, 분산 객체 저장소, 별도 DR을 사용해야 합니다.

## 개발 실행

1. `.env.example`을 저장소 루트의 `.env`로 복사하고 모든 기본 암호를 변경합니다.
2. `docker compose -f deploy/compose.yml config`로 설정을 검증합니다.
3. `docker compose -f deploy/compose.yml up --build`로 실행합니다.
4. Web `http://localhost:8080`, API `http://localhost:8000/docs`, Keycloak `http://localhost:8081`을 확인합니다.
5. 파일 업로드 후 `file-scanner` 로그에서 SHA-256·ClamAV 검사와 격리 영역 정리가 완료되는지 확인합니다.

개발 Compose는 편의를 위해 API 개발 인증과 Keycloak 개발 모드를 사용합니다. 운영에 그대로 사용해서는 안 됩니다.

## 실제 구성요소 통합시험

Docker Engine과 Compose가 있는 Windows PowerShell 환경에서 저장소 루트의 `./scripts/run-compose-integration.ps1`을 실행합니다. 실행기는 고유 Compose 프로젝트와 빈 로컬 포트를 사용하고, 종료 시 시험용 볼륨까지 정리합니다. PostgreSQL 8개 마이그레이션, Keycloak 공개 키, NATS·OpenSearch 검색 투영, MinIO·ClamAV 파일 경로를 확인합니다. 결과는 `test-results/compose-integration-result.txt`, 실패 시 로그는 `test-results/compose-integration-logs.txt`에 남습니다. `-KeepRunning`을 지정하면 서비스를 유지하며 접속 주소를 표시합니다.

현재 시험 스크립트의 통과 기록은 없으며, 인증은 Keycloak 연결까지만 확인합니다. 완료 기준과 남은 OIDC 검증은 [게이트 01 문서](../docs/release-gates/01-component-integration.md)를 참조합니다.

## 운영 필수 차이

- API 인증을 `oidc`로 설정하고 개발 헤더를 차단합니다.
- Web 빌드의 `VITE_AUTH_MODE=oidc`, 공개 Keycloak URL·realm·client ID를 운영 주소로 고정합니다. 이 값들은 공개 설정이며 client secret을 넣지 않습니다.
- Web CSP의 `connect-src`에는 승인된 내부 Keycloak Origin만 허용하고, 개발용 `http://localhost:8081`은 제거합니다.
- TLS 인증서, NetworkPolicy, Pod Security, 비밀 중앙관리, egress 기본 거부를 적용합니다.
- DB·객체·NATS·검색·AI를 다중 노드로 구성하고 장애·복구 시험을 수행합니다.
- 이미지 tag가 아니라 승인된 digest로 배포합니다.
- 외부 반입물은 내부 미러에서만 가져오며 SBOM, 해시, 서명, 라이선스를 검증합니다.
- MinIO 버킷에는 버전 관리와 Object Lock 보존 정책을 적용하고, ClamAV 시그니처는 승인된 오프라인 반입 절차로 갱신합니다.
````

### `scripts/e2e-browser.mjs`

````mjs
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
````

### `scripts/run-api-dev.bat`

````bat
@echo off
setlocal
cd /d "%~dp0..\apps/api"
set "AXPLM_AUTO_CREATE_SCHEMA=true"
set "AXPLM_AUTH_MODE=development"
".\.venv\Scripts\python.exe" -m uvicorn axplm.main:app --reload --host 127.0.0.1 --port 8000
endlocal
````

### `scripts/run-compose-integration.ps1`

````ps1
param(
    [switch]$KeepRunning
)

$ErrorActionPreference = 'Stop'
$workspace = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$composeFile = Join-Path $workspace 'deploy/compose.yml'
$resultsDir = Join-Path $workspace 'test-results'
$projectName = 'axplm-smoke-' + $PID + '-' + [guid]::NewGuid().ToString('N').Substring(0, 8)
$composeArgs = @('compose', '-f', $composeFile, '-p', $projectName)
$started = $false
$portVariables = @('AXPLM_KEYCLOAK_HOST_PORT', 'AXPLM_API_HOST_PORT', 'AXPLM_WEB_HOST_PORT', 'VITE_KEYCLOAK_URL')
$previousPorts = @{}
$assignedPorts = @()

function Get-FreeTcpPort {
    $listener = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Loopback, 0)
    try {
        $listener.Start()
        return $listener.LocalEndpoint.Port
    } finally {
        $listener.Stop()
    }
}

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    throw 'Docker CLI가 없습니다. Docker Engine/Compose가 있는 환경에서 이 스크립트를 다시 실행하세요.'
}

New-Item -ItemType Directory -Path $resultsDir -Force | Out-Null

try {
    foreach ($name in $portVariables) {
        $previousPorts[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
        if ($name -ne 'VITE_KEYCLOAK_URL') {
            do { $port = Get-FreeTcpPort } while ($assignedPorts -contains $port)
            $assignedPorts += $port
            [Environment]::SetEnvironmentVariable($name, [string]$port, 'Process')
        }
    }
    $env:VITE_KEYCLOAK_URL = 'http://localhost:' + $env:AXPLM_KEYCLOAK_HOST_PORT
    & docker @composeArgs config --quiet
    if ($LASTEXITCODE -ne 0) { throw 'Compose 설정 검증 실패' }

    $started = $true
    & docker @composeArgs up --build -d
    if ($LASTEXITCODE -ne 0) { throw 'Compose 서비스 시작 실패' }

    $resultPath = Join-Path $resultsDir 'compose-integration-result.txt'
    & docker @composeArgs exec -T api python /app/scripts/compose_smoke.py 2>&1 |
        Tee-Object -FilePath $resultPath
    if ($LASTEXITCODE -ne 0) { throw 'PostgreSQL·Keycloak·MinIO·ClamAV·NATS·OpenSearch 통합시험 실패' }

    Write-Output "통합시험 통과. 결과: $resultPath"
    if ($KeepRunning) {
        Write-Output "Web: http://localhost:$env:AXPLM_WEB_HOST_PORT"
        Write-Output "API: http://localhost:$env:AXPLM_API_HOST_PORT/docs"
        Write-Output "Keycloak: $env:VITE_KEYCLOAK_URL"
    }
} catch {
    if ($started) {
        $logPath = Join-Path $resultsDir 'compose-integration-logs.txt'
        & docker @composeArgs logs --no-color 2>&1 | Out-File -LiteralPath $logPath -Encoding utf8
        Write-Warning "컨테이너 로그: $logPath"
    }
    throw
} finally {
    if ($started -and -not $KeepRunning) {
        & docker @composeArgs down --volumes --remove-orphans
    }
    foreach ($name in $portVariables) {
        [Environment]::SetEnvironmentVariable($name, $previousPorts[$name], 'Process')
    }
}
````

### `scripts/run-web-dev.bat`

````bat
@echo off
setlocal
cd /d "%~dp0..\apps/web"
set "VITE_AUTH_MODE=development"
call npm run dev -- --host 127.0.0.1
endlocal
````

### `start-axplm-dev.bat`

````bat
@echo off
setlocal EnableExtensions

set "AXPLM_ROOT=%~dp0"
set "AXPLM_API_DIR=%AXPLM_ROOT%apps/api"
set "AXPLM_WEB_DIR=%AXPLM_ROOT%apps/web"
set "AXPLM_PYTHON=%AXPLM_API_DIR%\.venv\Scripts\python.exe"
set "AXPLM_URL=http://127.0.0.1:5173"
set "AXPLM_CHROME=C:\Program Files\Google\Chrome\Application\chrome.exe"

echo [AX-PLM] Development environment startup

if not exist "%AXPLM_PYTHON%" (
  echo [ERROR] API virtual environment was not found:
  echo         %AXPLM_PYTHON%
  echo Create it with the API quick-start instructions in README.md.
  pause
  exit /b 1
)

where npm.cmd >nul 2>nul
if errorlevel 1 (
  echo [ERROR] npm was not found. Install Node.js 24 or later.
  pause
  exit /b 1
)

powershell -NoProfile -Command "if (Test-NetConnection 127.0.0.1 -Port 8000 -InformationLevel Quiet) { exit 0 } else { exit 1 }" >nul 2>nul
if errorlevel 1 (
  echo [AX-PLM] Starting API at http://127.0.0.1:8000 ...
  start "AX-PLM API" /min cmd.exe /k call "%AXPLM_ROOT%scripts/run-api-dev.bat"
) else (
  echo [AX-PLM] API port 8000 is already running.
)

if not exist "%AXPLM_WEB_DIR%\node_modules\.bin\vite.cmd" (
  echo [AX-PLM] Installing Web dependencies for the first run...
  pushd "%AXPLM_WEB_DIR%"
  powershell -NoProfile -Command "$p=Start-Process -FilePath 'npm.cmd' -ArgumentList @('install','--no-audit','--no-fund','--fetch-timeout=15000','--fetch-retries=1') -NoNewWindow -PassThru; if (-not $p.WaitForExit(60000)) { Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue; exit 124 }; exit $p.ExitCode"
  if errorlevel 1 (
    popd
    echo [ERROR] Web dependency installation failed.
    echo Check access to https://registry.npmjs.org or configure the approved corporate npm mirror.
    echo [AX-PLM] Opening the running API documentation as a fallback.
    powershell -NoProfile -Command "$ready=$false; 1..30 | ForEach-Object { try { $r=Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:8000/health' -TimeoutSec 1; if ($r.StatusCode -eq 200) { $ready=$true; break } } catch {}; Start-Sleep -Seconds 1 }; if (-not $ready) { exit 1 }"
    if exist "%AXPLM_CHROME%" start "" "%AXPLM_CHROME%" "http://127.0.0.1:8000/docs"
    powershell -NoProfile -Command "Start-Sleep -Seconds 5"
    exit /b 1
  )
  popd
)

powershell -NoProfile -Command "if (Test-NetConnection 127.0.0.1 -Port 5173 -InformationLevel Quiet) { exit 0 } else { exit 1 }" >nul 2>nul
if errorlevel 1 (
  echo [AX-PLM] Starting Web at %AXPLM_URL% ...
  start "AX-PLM Web" /min cmd.exe /k call "%AXPLM_ROOT%scripts/run-web-dev.bat"
) else (
  echo [AX-PLM] Web port 5173 is already running.
)

echo [AX-PLM] Waiting for the Web server...
powershell -NoProfile -Command "$ready=$false; 1..60 | ForEach-Object { try { $r=Invoke-WebRequest -UseBasicParsing -Uri '%AXPLM_URL%' -TimeoutSec 1; if ($r.StatusCode -eq 200) { $ready=$true; break } } catch {}; Start-Sleep -Seconds 1 }; if (-not $ready) { exit 1 }"
if errorlevel 1 (
  echo [ERROR] Web server did not become ready within 60 seconds.
  echo Check the minimized AX-PLM API and AX-PLM Web windows.
  pause
  exit /b 1
)

if exist "%AXPLM_CHROME%" (
  echo [AX-PLM] Opening Google Chrome...
  start "" "%AXPLM_CHROME%" "%AXPLM_URL%"
) else (
  echo [WARN] Google Chrome was not found at the default path. Opening the default browser.
  start "" "%AXPLM_URL%"
)

echo [AX-PLM] Ready: %AXPLM_URL%
echo [AX-PLM] API docs: http://127.0.0.1:8000/docs
endlocal
exit /b 0
````

## AX-EP 공통 기준선 정합화 부록

- 현재 Compose·PowerShell·GitLab 설정은 개발 및 통합시험용이다. 운영 기준은 AX-EP의 승인된 CI/CD, OIDC/Keycloak, Observability, PostgreSQL 도메인 스키마, Event Bus와 분리해 관리한다.
- 개발용 SQLite·개발 인증·localhost URL은 운영 설정으로 승격하지 않는다. 운영 전환 시 비밀값은 환경·시크릿 관리로 주입하고 소스·문서 코드 블록에 저장하지 않는다.
- 후속 관통 게이트는 PostgreSQL, Keycloak OIDC, MinIO/ClamAV, NATS Outbox, OpenSearch ACL 검색을 실제 구성요소로 묶어 수행한다. SQLite 개발 시험 통과는 통합시험 통과로 간주하지 않는다.
- 전환 전에는 API·Web·이벤트 계약과 포트·헬스·readiness를 고정하고, 실패 시 재시도·DLQ·감사·상관관계 ID를 확인한다. 운영 HA/DR과 부하 시험은 별도 릴리스 게이트다.
