# AX-PLM

중견 전자제조 기업의 300명 이상 다사업장 운영을 목표로 하는 온프레미스 PLM(Product Lifecycle Management)입니다. 품목·리비전, EBOM·Redline, 통제 문서·체크아웃, ECR/ECO/ECN, 승인·직무분리(SoD), 감사 추적, 연계 대사 및 권한 기반 AI 보조를 하나의 Digital Thread로 관리합니다.

- **라이브 인터랙티브 데모 (GitHub Pages)**: https://greeme99.github.io/AX-PLM/
- **개발진척 대시보드 (v1.3.0)**: https://greeme99.github.io/AX-PLM/reports/AX-PLM-development-progress-v1.3.0.html
- **현재 버전**: `v1.3.0` (`PLM-08` · `PLM-09` · `PR #5` 반영 완료)

> [!NOTE]
> **아키텍처 경계 안내 (ADR-002 · ADR-017)**
> 이 저장소(`AX-PLM`)의 `apps/api`·`apps/web`은 FastAPI·SQLAlchemy·React 기반 독립 PLM 실행본 및 설계·계약 정본(`domains/core/`)을 포함합니다. AX-EP 통합 플랫폼의 ADR-002 정본 런타임(NestJS + Prisma 6 + PostgreSQL `plm` 스키마 + Next.js `plm-web`)은 `AX-Platform/platform/apps/plm` 및 `plm-web`에서 운영되며, 본 저장소의 `domains/core/contracts/openapi.yaml` (`0.5.0-v1.3.0`)이 Contract-First 정본 계약입니다.

## 저장소 구조

- `apps/api/`: FastAPI 기반 모듈형 PLM API, SQL 마이그레이션(`0001`–`0013`), 워커(Outbox·NATS·OpenSearch·ClamAV·ERP/MES 모의 어댑터) 및 자동시험(86개)
- `apps/web/`: React·TypeScript 기반 웹 UI, Storybook 및 Vitest 단위시험(27개)
- `domains/core/`: 도메인 설계, Contract-First OpenAPI 3.1(`contracts/openapi.yaml` `0.5.0-v1.3.0`), 체크리스트·결정 기록
- `docs/`: SRS, PRD/FS, IA, 화면·UI, 시험·UAT 체크리스트, 진척 리포트(`reports/`) 및 GitHub Pages 정적 데모(`index.html`)
- `deploy/`: Docker Compose 통합 인프라(`compose.yml`) 및 Kubernetes HA 매니페스트(`k8s/`)
- `scripts/`: Compose 통합 검증, Mock OIDC Chrome E2E, 실 Keycloak PKCE SSO, 실환경 UAT 관통, OpenAPI 계약 검증, 문서 이관·DR 스크립트

## 주요 구현 범위 (`v1.3.0` · `PLM-08` · `PLM-09`)

### 1. 품목 · 리비전 · EBOM · Redline (`PLM-08`)
- 품목·리비전 등록·조회, 상태 전이, `ETag` 낙관적 잠금, `Idempotency-Key` 멱등성
- 다단계 EBOM 구성, 순환 참조 차단, 정전개·역전개(Where-Used), 효력일·대체품·기준선(Baseline)
- **리비전·기준선 Redline 비교**: 추가/삭제/변경/Find Number 이동(`MOVED`) 비교, 상·하위 품목 권한 범위 필터링, UTF-8 BOM + 수식주입 방어 CSV 내보내기(`0011_baseline_line_spec.sql`)

### 2. 통제 문서 · 파일 보안 · 체크아웃 잠금 (`PLM-09 B-10`)
- 문서·도면 리비전, MinIO presigned 업로드 세션, SHA-256 무결성 검증, ClamAV 악성코드 검사 및 릴리스 불변성
- **통제된 다운로드**: CLEAN 파일만 API 스트리밍(`GET /api/v1/file-versions/{id}/content`), 확장자 기반 서버 고정 `Content-Type`, `X-Content-Type-Options: nosniff`, `Content-Security-Policy: sandbox`, 다운로드 감사 기록
- **파일 형식 정책 및 실패 추적**: 허용 확장자·이중 확장자(실행파일 위장)·제어문자·MIME 불일치 422 차단, 감염·오류·만료 업로드 이력 조회 및 재업로드
- **문서 체크아웃 잠금**: 체크아웃(24시간 만료)·체크인·관리자 사유 기반 강제 해제(`0013_document_checkout.sql`), 상태 전이 시 자동 해제, 스캐너 잠금 대기

### 3. 설계변경(ECR/ECO) · 승인 Inbox · 연계 대사 (`PLM-09 B-09`)
- ECR/ECO 생성, 상·하위 BOM 영향분석, 역할별 승인 Inbox 및 직무분리(SoD)
- ECO 릴리스 시 단일 트랜잭션 감사 이벤트 + Transactional Outbox 기록 및 NATS JetStream 전달(지수 백오프 재시도 5회 후 `term`)
- **모의 ERP/MES 업무 필드 대사 및 수동 재처리**: 적용 시점 projection 보관(`0012_integration_projection.sql`), 품번·리비전·상태·기준선 체크섬·라인 수량/단위 불일치 검출, 관리자 수동 재처리 API(`POST /api/v1/integrations/deliveries/{event_id}/reprocess`)

### 4. 통합검색 · 자동완성 · 저장 검색 · AI 보조 (`PLM-09 B-11/B-12`)
- OpenSearch 기반 품목·문서 통합검색(ACL 이중검증 + DB 대체검색) 및 시작 시 인덱스 초기화 재시도
- **고급 필터 및 접두 자동완성**: 최신 리비전 기준 상태(`state`), 사업장(`site_id`), 프로젝트(`project_id`), KST 일 경계 수정일(`updated_from`/`updated_to`) 필터, 접두 제안(`GET /api/v1/search/suggest`), 사용자당 50개 상한 저장 검색
- **권한 경계 AI 도우미(`/ai`)**: ACL 범위 내 검색 근거 기반 질의·인용 표시 및 데이터 변경·승인 원천 차단

### 5. 웹 작업공간 · 플랫폼 연계 · 관측성
- React 전체 업무 화면(`/`, `/products`, `/documents`, `/changes`, `/search`, `/integrations`, `/ai`, `/admin`) 및 `Pretendard Variable` 디자인 정렬(`PR #5`)
- Platform PLM 정본 연계: QMS R2~R6(`OBSOLETE` 차단, `asOf` 유효 리비전, 특별특성 CC/SC/KPC, `productGroup`), R1.2/R1.3 RoHS/REACH EBOM 롤업 및 EOL·공용부품 리스크, ADR-005 Redis Streams Outbox, Prometheus `/api/v1/health/metrics`

## 검증 및 CI 품질 게이트

GitHub Actions(`.github/workflows/ci.yml`, `deploy-pages.yml`)가 매 push/PR마다 자동 검증합니다.

| 항목 | 검증 내용 | 기준 결과 |
|---|---|---|
| **API 자동시험 (`api-test`)** | Ruff 린트 + `pytest` (인메모리 SQLite) | **86 passed** |
| **Web 시험·빌드·SBOM (`web-test-and-build`)** | Vitest + `tsc -b` + Vite 빌드 + CycloneDX SBOM | **27 passed** |
| **계약 정합성 (`contract-check`)** | `scripts/validate_openapi.py` (`0.5.0-v1.3.0`) | **43 ops · 26 writes 멱등키 · 242 `$ref` PASS** |
| **브라우저 E2E** | `node scripts/e2e-browser.mjs` (Mock OIDC Chrome) | **55 checks PASS** |
| **게이트 01 Compose 통합** | PostgreSQL(`0001`–`0013`)·Keycloak·OpenSearch·NATS·MinIO·ClamAV | **14/14 PASS** |
| **실환경 UAT 관통** | `scripts/run-uat-pilot-e2e.mjs` (실 PG·Keycloak 3-actor·Redis Streams) | **9/9 PASS** |

## 빠른 시작

### Windows 원클릭 실행

저장소 루트의 `start-axplm-dev.bat`을 실행하면 API와 Web 개발 서버를 기동하고 `http://127.0.0.1:5173`을 Chrome에서 엽니다.

### API (Python 3.12+)

```bash
cd apps/api
python3 -m venv .venv
source .venv/bin/activate   # Windows: .\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
ruff check src tests
pytest -q
AXPLM_AUTO_CREATE_SCHEMA=true uvicorn axplm.main:app --reload
```

- API 문서: `http://localhost:8000/docs` · 상태 확인: `http://localhost:8000/health`
- 개발 기본 DB는 SQLite이며 `AXPLM_DATABASE_URL`을 지정하면 PostgreSQL을 사용합니다.

### Web (Node.js 22+)

```bash
cd apps/web
npm ci
npm run test
npx tsc -b && npm run build
npm run dev
```

- 기본값은 로컬 개발용 헤더 인증이며, Keycloak PKCE SSO 확인 시 `apps/web/.env.example`을 `.env.local`로 복사해 `VITE_AUTH_MODE=oidc`로 설정합니다(비밀값 금지).

### 통합 인프라 (Docker Compose)

```bash
cp .env.example .env
docker compose -f deploy/compose.yml up --build
```

## 중요한 안전 원칙

- AI는 조회·요약·추출·영향분석 초안만 제공하며 승인·릴리스·통제 데이터 변경을 수행하지 않습니다.
- 릴리스된 리비전과 BOM 베이스라인은 불변이며 직접 수정할 수 없습니다.
- 모든 쓰기 명령과 통제 파일 다운로드·강제 잠금 해제·연계 재처리는 사용자·시각·사유·이전/이후 상태가 포함된 감사 이벤트로 기록됩니다.
- 운영 환경은 외부 AI API, CDN, 폰홈 호출을 허용하지 않습니다.

전체 설계·시험·UAT 문서는 [문서 인덱스](docs/README.md) 및 [UAT 체크리스트](docs/uat/uat-pilot-checklist.md)를 참조하십시오.
