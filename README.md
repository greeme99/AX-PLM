# AX-PLM

중견 전자제조 기업의 300명 이상 다사업장 운영을 목표로 하는 온프레미스 PLM입니다. 품목·리비전, EBOM, 문서, ECR/ECO/ECN, 승인, 감사 추적과 권한 기반 AI 보조를 하나의 제품 데이터 흐름으로 관리합니다.

이 코드는 `mkharry` 브랜치의 독립 FastAPI·React 개발본입니다. `main` 브랜치의 기존 통합 플랫폼 설계·구현과 별도로 백업하며, 운영 기준선으로 병합하려면 아키텍처와 데이터 원장 경계를 먼저 검토해야 합니다.

## 저장소 구조

- `docs/`: SRS, PRD/FS, IA, 화면·UI, 시험, 배포, 운영 문서와 요구사항 추적표
- `apps/api/`: FastAPI 기반 모듈형 PLM API
- `apps/web/`: React·TypeScript 기반 웹 UI와 Storybook
- `deploy/`: 로컬 개발 및 온프레미스 배포 정의

## 현재 구현 범위

- 품목과 리비전 등록·조회
- 리비전 상태 전이와 `ETag` 낙관적 잠금
- EBOM 라인 등록, 순환 검증, 정전개·역전개
- ECR/ECO 생성, 승인 상태 전이 및 상·하위 BOM 영향분석
- 역할별 승인 Inbox, 의사결정 증적과 승인 전 상태 진행 차단
- 품목–문서 Digital Thread 관계와 품목별 문서·변경·감사 조회
- OpenSearch 기반 품목·문서 통합검색, ACL 이중검증과 DB 대체검색
- ECO 릴리스 시 감사 이벤트와 Transactional Outbox 이벤트 기록
- NATS JetStream 전송 워커, 재시도, 안정된 메시지 ID와 DLQ 전환
- `Idempotency-Key` 기반 변경 명령 중복 방지
- 문서·도면 리비전, MinIO 업로드 세션, SHA-256·ClamAV 검사와 릴리스 불변성
- CSV/XLSX 품목·BOM 이관, 사전 검증, 원자적 반영과 대사 보고서
- 권한 경계를 보존하는 AI API 계약 및 비활성 기본 구현
- OIDC Authorization Code + PKCE 로그인과 개발 인증 모드
- React 업무 셸, 실제 경로 이동, 품목 검색·리비전·EBOM·Where-used 작업공간
- 변경 목록·영향분석·승인 Inbox 작업공간과 Storybook 디자인 토큰
- PostgreSQL, Keycloak, MinIO, NATS, OpenSearch 기반 개발용 Compose 정의

## 빠른 시작

### Windows 원클릭 실행

저장소 루트의 `start-axplm-dev.bat`을 더블클릭하면 API와 Web 개발 서버를 실행하고 `http://127.0.0.1:5173`을 Chrome에서 엽니다. 최초 실행은 Web 패키지를 설치하며, 승인된 npm 레지스트리에 연결할 수 없으면 실행 중인 API 문서 `http://127.0.0.1:8000/docs`를 대체 화면으로 엽니다.

### API

```powershell
cd apps/api
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
pytest
$env:AXPLM_AUTO_CREATE_SCHEMA="true"
uvicorn axplm.main:app --reload
```

API 문서는 `http://localhost:8000/docs`, 상태 확인은 `http://localhost:8000/health`에서 제공됩니다. 개발 기본값은 SQLite이며 `AXPLM_DATABASE_URL`을 지정하면 PostgreSQL을 사용합니다.

### Web

```powershell
cd apps/web
npm install
npm run test
npm run dev
```

기본값은 로컬 개발을 위한 헤더 인증입니다. Keycloak 로그인을 확인하려면 `apps/web/.env.example`을 `.env.local`로 복사하고 `VITE_AUTH_MODE=oidc`로 변경합니다. OIDC 관련 `VITE_*` 값은 브라우저 번들에 포함되는 공개 설정이며 비밀값을 넣지 않습니다.

### 통합 인프라

Docker가 설치된 환경에서 저장소 루트의 `.env.example`을 `.env`로 복사한 뒤 실행합니다.

```powershell
docker compose -f deploy/compose.yml up --build
```

## 중요한 안전 원칙

- AI는 조회·요약·추출·영향분석 초안만 제공하며 승인·릴리스·통제 데이터 변경을 수행하지 않습니다.
- 릴리스된 리비전과 BOM 베이스라인은 직접 수정하지 않습니다.
- 모든 변경은 사용자, 시간, 원인, 이전/이후 상태가 포함된 감사 이벤트로 남깁니다.
- 운영 환경은 외부 AI API, CDN, 폰홈 호출을 허용하지 않습니다.

전체 범위와 단계별 게이트는 [문서 인덱스](docs/README.md)를 참조하십시오.
