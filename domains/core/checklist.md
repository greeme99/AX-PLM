# CHECKLIST (core)

- [x] 사용자 확정 PLM·R&D 소유권 경계 반영
- [x] G0 task-plan.md 작성
- [x] AX-PLM 단계별 개발계획 초안 작성
- [x] 코드 배치·MVP 범위·NPI Governance 사용자·Claude 승인
- [x] PLM·MDM·R&D 현재·목표 소유권 표 작성
- [x] 제품구조·Revision·설계변경 Aggregate 후보 정의
- [x] MDM→PLM 원천 전환 계획 작성
- [x] R&D NPI 요청·소비 API/Event 계약 후보 작성
- [x] OpenAPI·Event·R&D 계약 정적 검증 통과
- [x] E2E-PLM-001~010 시나리오 작성
- [x] context.md의 미결 질문 해소 또는 후속 Gate 이월 승인
- [x] Claude·프로젝트 책임자의 G0 승인
- [x] G1 NestJS·Prisma 공통 골격 구현
- [x] G1 인증·오류·멱등성·감사·Outbox·Health 구현
- [x] G1 Prisma 검증·타입체크·테스트·빌드
- [x] PLM Prisma Client 앱 전용 격리와 WMS 비간섭 타입체크
- [x] G1 검증 증적과 Context Notes 갱신
- [x] Evaluator 검수 pass
- [x] G2-1 Product·Revision 계획과 완료조건 작성
- [x] G2-1 역할 Mapping·Review 증적·Product 상태전이 승인
- [x] Product·Revision Schema와 Migration 구현
- [x] Product·Revision API와 회사 경계 구현
- [x] Revision Review·Release·Supersede·감사·Outbox 구현
- [x] G2-1 테스트·타입체크·빌드·비간섭 검증
- [x] G2-1 Evaluator 검수 pass
- [x] G2-2 EBOM 계획과 완료조건 작성
- [x] G2-2 Lifecycle·Baseline·Component Revision·Where-used 결정 승인
- [x] EBOM Schema와 Migration 구현
- [x] EBOM 작성·검토·Release·Where-used API 구현
- [x] 순환·중복 Sequence·유효기간·Released 불변식 구현
- [x] BOM Shadow Event와 Revision Release 연계 구현
- [x] G2-2 테스트·타입체크·빌드·비간섭 검증
- [x] G2-2 코드·과잉구현 검수 pass

## 2026-07-21 ADR-020 계약 정리

- [x] PLM 발행 Event 타입을 중앙 등록된 `com.ax.plm.*` 3종으로 제한.
- [x] PLM의 `com.ax.mdm.*` 직접 발행 호출과 로컬 중복 Payload를 제거.
- [x] 계약 경계 테스트·타입체크·테스트·빌드로 회귀검증.
- [x] MDM 내부 API Adapter의 승인 계약 공백과 후속 조건을 기록.

## Wave 3 W3-2 PLM→MES 연계

- [x] Platform Team 개발용 HTTP 전송 승인과 MES 수신 계약 확인.
- [x] `productCode`·`revisionCode` 발행 Payload 계약 대조.
- [x] PLM 기본 포트를 4040으로 이동.
- [x] 개발 HTTP Transport와 대상 URL 설정 검증.
- [x] Revision Released Event 성공 발행·실패 재시도 구현.
- [x] 비대상 PLM Event pending 유지.
- [x] Prisma·타입체크·테스트·빌드와 4040 런타임 검증.
- [x] W3-2 증적과 Claude 합동 E2E 인계 기록.

## Wave 3 W3-3 Claude 런타임 지원

- [x] 네이티브 MES·PLM DB와 HTTP Runtime 정합 확인.
- [x] `axedp`·`mes_db` 정본 마커 최초 설정.
- [x] Claude 합동 E2E 1~7단계 PASS 22 확인.
- [x] Step 8 `Idempotency-Key` 누락 HTTP 400 재현.
- [x] Key 보완 후 dual-mode 직무분리 HTTP 403 재현.
- [x] 테스트용 PLM 데이터 정리와 Claude 수정 요청 기록.
- [x] Claude 스크립트에 멱등 Key와 Engineer·Reviewer·Approver OIDC Token 반영. 후속 R1-3 교차재현 증적 참조.
- [x] 수정된 합동 E2E를 재실행해 FAIL 0·SKIP 0 확인. 후속 R1-3에서 PASS 35 · FAIL 0 · SKIP 0.

## 2026-07-25 W3-4 무우회 재관통

- [x] Claude 개정 스크립트의 Idempotency-Key·3-token·무우회 조건 정적 확인.
- [x] Keycloak 4-actor 시드와 OIDC 토큰 발급 확인. R1-3 교차재현 증적 참조.
- [x] PLM OIDC 기동과 MES 기동 확인.
- [x] 수정 없는 제3자 재현 1회 실행.
- [x] SoD 403·업무 트리거 Outbox·MES 자동 반영 확인. R1-3 교차재현 증적 참조.
- [x] 결과를 `AX-PLM/context-notes.md`에 P-B6 형식으로 기록.
- [x] Claude가 Keycloak 시드의 Direct Access Grant 실패를 해소한 뒤 재실행. R1-3 교차재현 증적 참조.

## 2026-07-25 C-3 잔여 부채 확인

- [x] PLM 앱의 `com.ax.mdm.*` 직접 발행 코드가 제거된 것을 확인.
- [x] QMS Claim 이벤트 정정이 현재 계약과 코드에 반영된 것을 확인.
- [x] MDM 내부 API 위임 계약 부재를 보류 사유로 기록.

## 2026-07-25 R-1 C-1 재실행

- [x] Keycloak 시드 v2의 속성 영속과 Direct Access Grant 응답 검증.
- [x] 세 actor access token의 `sub` 누락을 확인하고 §8 검증 누락 기록.
- [x] PLM OIDC와 MES 기동 확인.
- [x] 수정 없는 제3자 재현 1회 실행.
- [x] SoD 403·Outbox 적재·MES 자동 반영 확인. 시드 v3 교차재현에서 PASS 35 · FAIL 0 · SKIP 0.
- [x] 결과를 `AX-PLM/context-notes.md`에 P-B6 형식으로 기록.

## 2026-07-25 R-1-3 선택 교차재현

- [x] Keycloak 시드 v3의 3-actor subject 상이와 PLM·MES 런타임 준비 확인.
- [x] Claude 소유 통합 스크립트를 수정 없이 1회 실행.
- [x] SoD 403·Release Outbox·MES 자동 반영·무우회 검사와 `PASS 35 · FAIL 0 · SKIP 0` 확인.
- [x] 실행 주체·일시·판정을 `w3-4-runtime-support-findings.md`에 기록.

## 2026-07-25 R-2 PLM 릴레이 2-대상 확장

- [x] ADR-023과 MDM 전용 위임 API 계약 확인.
- [x] 사용자 환경의 MDM 001~003 마이그레이션 적용·기동·OIDC 엔드포인트 확인.
- [x] PLM Outbox 서비스 계정의 Client Credentials·역할·회사 클레임 계약 확정.
- [x] MES·MDM 2-대상 Outbox 릴레이 구현.
- [x] `plm.products.legacy_mdm_item_id` Migration·Prisma `legacyMdmItemId` 기록과 4xx 비재시도·5xx 재시도 테스트.
- [x] 실제 릴리즈 Outbox 기반 위임 검증 증적 인계. P-B6 제3자 재현 기록 참조.

## 2026-07-26 R-6 Event Archive 배선

- [x] 문서 26·24의 Archive API·P-B9·개방 조건 확인.
- [x] PLM Outbox `archived_at` Migration·Prisma 모델 반영.
- [x] `ARCHIVE_URL`과 서비스계정 인증을 이용한 독립 아카이브 배치 구현.
- [x] 아카이브 5xx가 업무 전달 상태·`attempts`를 바꾸지 않는 테스트.
- [x] 무우회 런타임 A-1·A-3·A-4·A-6·A-7 증적 인계.
- [ ] Claude Archive smoke A-2(중복)·A-5(미등록 타입) 인수 증적 인계.

## 2026-07-29 PLM Web Workbench

- [x] `apps/plm-web` Next.js 앱과 PLM API 동일 출처 프록시를 만든다.
- [x] 제품 조회·생성 및 Revision 조회·생성 화면을 구현한다.
- [x] 역할별 Bearer 토큰으로 Revision 상태 전이를 실행하도록 구현한다.
- [x] 타입 검사와 프로덕션 빌드를 통과시키고 로컬 서버 응답을 확인한다.
- [x] 변경 사항을 논리 단위 커밋으로 남긴다. `29820b7`

## 2026-07-29 MES 룩앤필 정렬

- [x] MES 기준 헤더·좌측 메뉴·업무 캔버스·KPI 카드 적용.
- [x] PLM 제품·Revision 업무 흐름 유지 확인.
- [x] 타입검사·빌드·로컬 화면 확인과 결과 기록.

## 2026-12-04 B-06 R9 project 검색 범위

- [x] AX-EP Project_document 공통 기준(ADR-002·004·006·017·021·022) 확인 및 PLM AGENTS 반영.
- [x] project_ids 없는 사용자의 DB 검색 누출을 회귀시험으로 재현(기존 검색 대상에서 project part 반환).
- [x] DB 검색 fallback을 상세조회와 같은 project 범위로 제한(parts·documents).
- [x] 검색 회귀시험 통과(5 passed).
- [x] API 전체 31개 시험 통과. B-03은 필요한 QMS PostgreSQL·Mock IdP 실행 전제 확인; A-PC hold 범위는 재기동하지 않고 기존 7/7 결과 유지.
- [x] 최종 diff 검토: 검색 fallback 외 동작 변경 없이 최소 SQL 조건 2개와 회귀시험만 포함. Ruff format·검색 테스트 lint·diff 검사 통과.

## 2026-12-06 1순위 QMS 연계 2단계(B-04·H-08) 및 2순위 G2-3 ECR/ECO·plm-web

- [x] `collab/qms-plm/requests/REQ-QP-001-master-data.md` 전 항목(R1~R9) 공식 회신 및 `board.md`·`log.md` 갱신.
- [x] Platform PLM 정본에 `R3`(`GET /products/:id/revisions?status=&asOf=`), `R6`(`GET /products?productGroup=`), `R2`(`Product.OBSOLETE` 활성 EBOM·미완료 ECR/ECO 참조 검사) 구현 및 `openapi.yaml` 0.4.0-g2-3 반영.
- [x] G2-3 `EngineeringChange`·`ChangeImpact`·`ChangeAction` Prisma 스키마 및 `006_engineering_change.sql` 작성·`axedp` 적용.
- [x] ECR/ECO 상태전이·SoD 403·원자적 Baseline Release·Outbox(`approved.v1`/`completed.v1`/`revision.released.v1`) 백엔드 구현.
- [x] `apps/plm-web`에 EBOM·Where-used 및 ECR/ECO 변경관리 탭 UI 확장 및 Next.js 프로덕션 빌드 통과.
- [x] `apps/plm` `prisma validate`·`tsc --noEmit`·`npm test`(59/59 PASS) 및 실 Keycloak(`:8081` `svc-qms-plm` + 3-actor) + 실 PostgreSQL 무우회 E2E(`h08-g23-real-keycloak-e2e.mjs` 7/7 PASS) 완료.

## 2026-12-07 3~9순위 순차 완료

- [x] `seed-qms-plm-client.sh` 실 Keycloak(`:8081`) 검증(OK 16 · FAIL 0) 및 `B-02` DONE.
- [x] 3순위 릴리스 게이트 01 실 Compose 통합(`scripts/run-compose-integration.sh`, 14/14 PASS) 및 `H-03` 실 Keycloak PKCE SSO(`verify-keycloak-pkce-sso.mjs`, 3/3 PASS).
- [x] 4순위·6순위·7순위 `apps/web` `/documents` · `/admin` · `/ai` 작업공간 및 `PartWorkspace` 열 설정/필터 완성(Placeholder 0건, Web 10/10 PASS, GitHub Pages 배포).
- [x] 5순위 Platform PLM `EngineeringDocument` · `R4` 특별특성(`007_engineering_document_and_characteristics.sql`, `DEC-QP-002`) · `plm-web` 설계문서/특별특성 탭 구현(`apps/plm` 61/61 PASS, `plm-web` 빌드 PASS).
- [x] 8순위 `G3` MDM→PLM Cutover 대사 도구(`g3-mdm-cutover-reconcile.mjs` `READY_FOR_DRY_RUN`) 및 QMS `PlmProductClient` `PLM_API_CONTRACT=platform` 정렬(QMS `typecheck`·`build` PASS).
- [x] 9순위 공유폴더 문서 이관 SHA-256 대사 CLI(`migrate-documents-folder.py` 100%), 10,000라인 BOM 성능 벤치마크(p95 `12.88ms` < 5,000ms), 실 PG DR 백업/복구(`dr-backup-restore-check.sh` 14/14 테이블 · RTO 5s) PASS.

## 2026-12-07 10~16순위 완결 및 Contract-First·실환경 UAT 관통

- [x] 10~13순위 QMS R4/R5 관통(`p10-qms-platform-plm-e2e.mjs` 3/3 PASS), 인라인 문서 미리보기·다운로드 감사·리비전 비교, `ComplianceModule`(`008_compliance_eol.sql`), GitHub Actions CI·K8s HA 매니페스트·v1.3.0 리포트 완료.
- [x] 14~16순위 `plm-web` 5번째 탭(`규제·EOL`), ADR-005 무의존성 Redis Streams Outbox(`OUTBOX_TRANSPORT=redis`), Prometheus `/api/v1/health/metrics`, CI `ruff`+CycloneDX SBOM 게이트, UAT 체크리스트·멱등 파일럿 시드·v1.3.0 HTML 대시보드 완료(`apps/plm` 66/66 PASS, CI·Pages green).
- [x] Contract-First 정합화: `domains/core/contracts/openapi.yaml` `0.5.0-v1.3.0`(43개 Operation · 쓰기 26건 멱등키 필수 · 내부 `$ref` 241건 검증 통과).
- [x] 실환경 UAT 자동 관통 검증: `scripts/run-uat-pilot-e2e.mjs`(실 PostgreSQL `axedp` · 실 Keycloak `:8081` 3-actor SoD · 실 Redis Streams `:16379` · Prometheus `/health/metrics`) **9/9 PASS · FAIL 0 · SKIP 0**.
- [x] `plm-web` `AX-EP-STD-001 v1.5` 정렬(`data-ax-tools`, `data-ax-current-menu`, `aria-current="page"`, `window.AX_USER`/`AX_LOGOUT`, 5개 영역 사이드바, `tsc --noEmit` + `next build` PASS) 및 CI `contract-check`(OpenAPI 3.1 자동 검증 게이트) 추가.

## 2026-12-09 PLM-08 Redline 증분 반입

- [x] `main@c92b2c7` 기준으로 `mkharry`를 fast-forward하고 PLM-06·07 중복 반입을 제외했다.
- [x] BOM 기준선의 참조지정자·효력일 비교, Find Number 재배번 감지, 릴리스 Revision 직접 비교와 CSV 내보내기를 반영했다.
- [x] 범위 밖 하위 품목 제외, 미릴리스 Revision 409, CSV 수식 주입 방어 회귀시험을 반영했다.
- [x] `0011_baseline_line_spec.sql`과 Compose DB 검증의 마이그레이션 수·신규 컬럼 검사를 정합화했다.
- [x] FastAPI OpenAPI 3.1 산출물을 재생성하고 신규 비교·CSV 경로 3개 포함을 확인했다.
- [x] API 39개, Web 12개, Ruff, Web 프로덕션 빌드, Mock OIDC Chrome E2E 38개와 diff 검사를 통과했다.
- [x] 신규 기준선 체크섬에 참조지정자·효력일을 포함하고 재배번 탐색을 선형화했다(3,000×3,000 라인 0.12초).
- [ ] 실제 PostgreSQL에 0011 적용 및 격리 Compose 관통시험. Docker Desktop 엔진 미기동과 로컬 PostgreSQL 부재로 미실행하며 PASS로 계산하지 않는다.

## 2026-12-11 PLM-09 외부 증분 반입

- [x] PLM-06·07은 main 포함, PLM-08은 mkharry 포함, PLM-09만 신규 증분임을 비교하고 `origin/mkharry@c6f11ce`를 기준선으로 선택했다.
- [x] 원본 `PLM-09.md`를 `Source_Move/`에 보존하고 SHA-256(`65D384EFADF7D6AEBE2165EBDE6D98CEE1A8D57B7ABC962080E79F0B5E7F37AD`)을 확인했다.
- [x] 통합 전달 대사·재처리, 문서 파일 정책·실패 이력·체크아웃, 검색 필터·자동완성·저장 검색 증분을 기존 PLM-08 기능과 병합했다.
- [x] PostgreSQL 마이그레이션 0012·0013과 Compose 스키마 검증을 반영하고 OpenAPI 3.1 산출물을 갱신했다.
- [x] API 86개, Ruff, Web 27개, 프로덕션 빌드, Mock OIDC Chrome E2E 55개를 통과했다.
- [x] 격리 Compose에서 PostgreSQL 0001–0013, Keycloak, OpenSearch, Outbox→NATS→검색 투영, MinIO, ClamAV 관통시험 14개를 통과했다.
- [x] OpenSearch 최초 인덱스 생성의 일시적 지연에 제한 재시도를 적용하고 회귀시험 2개로 고정했다.
