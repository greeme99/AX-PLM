# AX-PLM A-PC → B-PC 인계·협업 가이드

- 작성일: 2026-12-03
- 대상: A-PC에서 사내 네트워크 제한으로 보류한 검증을 B-PC의 별도 브랜치에서 이어받는 담당자
- 역할: Claude가 Main 설계·통합 책임자, Codex는 PLM 구현과 연계·관통 시험 지원

## 목적과 진행 원칙

A-PC에서 설치·접근·실행이 사내 보안 정책에 막힌 항목을 B-PC에서 이어서 검증한다. A-PC의 기존 미커밋 작업을 덮어쓰지 않고, B-PC는 지정 기준점에서 별도 브랜치를 만들어 진행한다.

- PLM은 제품·Revision 원본을 소유하고, QMS는 검사기준·검사결과·부적합·CAPA 원본을 소유한다.
- QMS와 공통 기준정보 계약은 Claude가 조율·승인한다. Codex는 승인된 PLM 측 계약과 테스트만 구현한다.
- QMS 또는 AX-Platform 소유 파일, 공유 패키지, 다른 시스템 DB는 직접 수정하지 않는다. 연계는 승인된 API/Event로만 검증한다.
- Docker, 실제 Keycloak, 사내 서비스 연결은 B-PC에서 접근 가능 여부와 보안 정책을 먼저 확인한 뒤 실행한다. A-PC에서 우회 설치나 보안 정책 변경을 시도하지 않는다.
- 비밀값, 토큰, 원시 인증 응답을 인계 문서나 시험 로그에 넣지 않는다.

## Mother 모듈·저장소 이름 변경

- 정식 Mother 모듈 및 GitHub 저장소 이름은 `AX-EP`다. A-PC 체크아웃 경로·원격 URL과 활성 참조는 Claude가 정리 중이므로, B-PC는 그 변경 완료 후 Claude가 지정한 새 clone 경로와 원격을 사용한다.
- 원격 URL은 출력이나 문서에 복사하지 않고, 이름이 맞는지만 확인한다.

  ```powershell
  $origin = git remote get-url origin
  if ($origin -match 'AX-EP') { 'origin name verified' } else { 'origin name mismatch' }
  ```

- B-PC 브랜치에서 활성 소스·지침·설정·개발 스크립트의 옛 Mother 경로와 GitHub 참조를 검색해 Claude의 정식 URL/경로로 바꾼다. A-PC Claude 변경과 겹치는 파일은 그 변경을 먼저 받은 뒤 차이를 병합한다.

  ```powershell
  rg -n --hidden --glob '!.git/**' --glob '!PLM-0[1-7].md' --glob '!docs/reports/pc-a-pc-b-handoff-guide.md' 'AX-Portal' .
  ```

- 경로는 가능한 한 저장소 기준 상대경로로 만든다. 과거 증분 스냅샷 PLM-01~PLM-06의 역사적 내용은 일괄 치환하지 않는다. Claude가 보존 정책을 정하면 그 기준을 따른다.

## A-PC에서 확인된 상태

| 항목 | A-PC 결과 | B-PC 후속 |
|---|---|---|
| 로컬 Chrome 업무 흐름 | SQLite 개발 API와 모의 OIDC 제공자로 27개 검사 통과. PKCE S256, callback, token exchange, session logout 포함 | 같은 스크립트 재실행 후 실제 Keycloak 환경으로 별도 검증 |
| API 회귀 | 30개 통과. RS256 테스트 키, issuer/audience, 역할 허용·거부 포함 | 전체 API 회귀 재실행 |
| Web 회귀·빌드 | 7개 통과, TypeScript 검사와 프로덕션 빌드 통과 | 전체 Web 회귀·빌드 재실행 |
| 실제 PostgreSQL·Keycloak·MinIO·ClamAV·NATS·OpenSearch | 미검증. Docker 영역은 사용자 지시에 따라 A-PC에서 보류 | B-PC에서 Docker Engine/Compose와 사내 접근이 허용될 때만 검증 |
| 실제 Keycloak | 로컬 discovery 경로가 403을 반환해 사용 불가 | 실제 realm·JWKS, 역할 토큰, Chrome 로그인과 API 허용·거부를 검증 |
| Python 가상환경 | 기존 editable 경로가 이동 전 체크아웃을 가리켜 현재 A-PC 경로로 갱신함 | B-PC에서 자체 가상환경을 만들고 현재 저장소 경로에 editable 설치 |

세부 결과는 [릴리스 게이트 01 기록](../release-gates/01-component-integration.md)과 [PLM context notes](../../domains/core/context-notes.md)에 있다. 모의 OIDC 시험은 실제 Keycloak 통합 증거가 아니다.

## Claude가 먼저 결정할 설계 항목

실제 PLM-QMS 연계 구현 전에 Claude가 아래 기준을 확정하고 승인된 연락 문서 위치·형식을 알려준다.

1. 공통 회사·사업장 식별자의 정본과 PLM 권한 범위에서 QMS `companyCode`로 대응하는 방법.
2. 제품·Revision의 정본 ID, 업무 코드, 표시명, 유효 상태와 QMS가 참조할 수 있는 Revision 상태.
3. QMS PLM 참조 계약의 경로·응답 필드·페이지 규약과 서비스 계정 역할.
4. QMS가 PLM 조회 API를 호출하는 방식을 유지할지, 별도 승인된 Event/Projection 계약을 둘지.
5. PLM 장애 때 QMS 쓰기 검증을 차단하는 정책과 화면 표시용 조회의 대체 동작.

현재 구현 차이: QMS의 `PlmProductClient`는 `/products`, `/products/{id}`, `/revisions/{id}`와 `companyCode`, `productCode`, `productName`, `currentRevisionId`를 기대한다. PLM OpenAPI는 `/parts`, `/parts/{id}`, `/revisions/{id}`와 `part_number`, `name`, `site_id`, `project_id`, `part_master_id`, `revision`, `state`를 제공한다. 이 차이는 Claude의 승인 전까지 PLM 코드에서 임의로 맞추지 않는다.

또한 A-PC에서 요구된 상위 Platform 계획·ADR 두 파일을 찾지 못했고, 프로젝트 AGENTS의 NestJS·Prisma 기준과 저장소의 FastAPI·SQLAlchemy 구현도 다르다. Claude/프로젝트 책임자가 적용 기준을 확인하기 전에는 백엔드 프레임워크 전환을 시작하지 않는다.

## B-PC 브랜치 작업 순서

1. A-PC Git 기준은 Mother 이름 변경 전 branch `mkharry`, `HEAD=96dd01d5a2f4c02de7855857add9f709a30cd5bb`이며 작업트리에 기존 미커밋 변경이 있다. Claude의 `AX-EP` 이름 변경을 먼저 반영한 다음 `PLM-06.md` 기준과 인계되는 `PLM-07.md` 증분을 적용한다. A-PC와 B-PC의 `HEAD` 및 작업트리 상태를 기록하고 기준이 다르면 파일을 덮어쓰지 말고 차이를 먼저 검토한다.
2. B-PC에서 공통 기준 커밋으로부터 별도 브랜치를 만든다. 예: `codex/plm-qms-bpc`. A-PC 브랜치·미커밋 파일을 강제 reset, clean, merge하지 않는다.
3. B-PC 전용 Python 3.12+ 가상환경과 Web 의존성을 준비한다. 저장소 lockfile을 확인해 `apps/web`에서 `npm ci`를 사용하고, API는 가상환경에서 `python -m pip install -e ".[dev]"`로 준비한다. `apps/api/.venv`나 `node_modules`를 PC 간 복사하지 않는다.

   ```powershell
   Push-Location apps/api
   .\.venv\Scripts\python.exe -m pip install -e ".[dev]"
   Pop-Location
   Push-Location apps/web
   npm ci
   Pop-Location
   ```

4. 먼저 Docker-free 검증을 실행한다.

   ```powershell
   apps\api\.venv\Scripts\python.exe -m pytest apps\api\tests
   Push-Location apps\web
   npm run test
   npm run build
   Pop-Location
   node scripts\e2e-browser.mjs
   ```

5. Docker/실제 서비스 사용이 승인되고 준비됐을 때만 구성요소 통합을 실행한다.

   ```powershell
   docker version
   docker compose version
   .\scripts\run-compose-integration.ps1
   ```

6. Claude가 기준정보/API 계약을 승인한 후 PLM 측 조회 계약과 QMS 연계 관통 시험을 구현한다. QMS 데이터베이스에 직접 접근하지 말고, 실제 서비스 토큰과 승인 API/Event를 사용한다.
7. 허용·거부, 회사 경계, 제품 상태, Revision 소속, 중복 요청, PLM 장애 응답을 실제 Keycloak 및 서비스 환경에서 검증한다. 사용자 토큰·비밀값은 결과물에 남기지 않는다.
8. 시험 결과·결함·남은 보류를 게이트 기록과 context notes에 남기고, B-PC 브랜치의 기준 커밋·변경 파일·검증 결과를 Claude에게 전달한다. 커밋·푸시·배포는 별도 승인된 절차를 따른다.

## A-PC에서 B-PC로 넘길 항목

- `PLM-06.md`와 생성 후의 `PLM-07.md`를 같은 인계 묶음으로 전달한다.
- B-PC는 PLM-07의 대상 경로를 확인한 뒤에만 증분을 적용하고, 이미 수정된 파일은 diff를 검토해 수동 병합한다.
- 현재 추가된 Docker-free 검증 파일은 `apps/api/tests/test_auth.py`, `apps/web/src/auth.test.ts`, 수정된 `scripts/e2e-browser.mjs`다.
- A-PC에서 미완료인 실제 통합은 `Docker` 구성요소 시험, Keycloak 기반 Chrome SSO/API 역할 시험, 승인 후 PLM-QMS 기준정보 계약 관통이다.
- Mother 모듈 이름 변경은 Claude가 A-PC에서 진행 중이다. B-PC에서는 새 원격/clone 경로를 확인하고 활성 소스·지침·설정·개발 스크립트의 이름·주소 참조를 Claude 기준으로 정리한다.
- Claude가 지정한 연락 문서 형식과 위치를 받으면 이 가이드와 기존 `domains/core/context-notes.md` 기록을 그 기준에 맞춰 갱신한다.

## 완료 판정

B-PC에서 Docker-free 회귀가 재현되고, 실제 인프라 시험은 각 결과와 접근 제한이 분리 기록되며, Claude가 승인한 PLM-QMS 계약에 대해 API·권한·회사 경계·실패 재처리까지 관통 증거가 남아야 해당 항목을 완료로 처리한다. Docker가 계속 불가하면 게이트를 통과로 표시하지 않고 검증 가능한 증거와 보류 사유를 유지한다.
