# TASK PLAN (core)

상세 개발계획과 협의 항목은 `g0-development-plan.md`를 기준으로 한다.

## 작업 등급

T1 전략·설계. PLM·R&D·MDM·MES·ERP 사이의 제품정보 원본 소유권과 전환 경계를 확정한다.

## G0 계획

1. 승인 ADR과 MDM·R&D 설계자산을 대조해 현재·목표 소유권을 정리한다. 검증은 데이터별 Owner·Consumer 표로 확인한다.
2. 제품구조·Revision·설계변경 Aggregate와 R&D NPI 경계를 정의한다. 검증은 R&D 원본이 PLM Aggregate에 포함되지 않는지 확인한다.
3. MDM→PLM 원천 전환과 기존 소비자 계약 유지 방식을 설계한다. 검증은 Freeze·Dry Run·Reconciliation·Rollback 절차로 확인한다.
4. PLM API·Event 후보와 R&D 요청·소비 계약을 작성한다. 검증은 Contract-First, CloudEvents, 멱등성 기준으로 확인한다.
5. G0 미결 질문과 승인 체크리스트를 Claude·프로젝트 책임자에게 제출한다. 검증은 승인 전 구현이 차단돼 있는지 확인한다.

G1 구현은 G0 경계·Aggregate·이관·계약 승인 후에만 착수한다. 2026-07-18 사용자·Claude 최종 승인으로 착수 Gate를 통과했다.

## G0 진행 결과

2026-07-18 도메인 설계, MDM→PLM 전환, OpenAPI, Event, R&D NPI 계약 후보와 E2E 시나리오를 작성했다. YAML 파싱, OpenAPI Operation·Idempotency-Key·Path Parameter·내부 Reference, Event 전달정책, R&D 소유권 정적 검증을 통과했다. 사용자·Claude가 G0를 최종 승인했다.

## G1 공통 골격 계획

1. `apps/plm` NestJS·Prisma 서비스 골격과 `plm` 논리 스키마를 만든다. 검증은 Prisma Schema와 SQL Migration의 공통 인프라 테이블 일치로 확인한다.
2. OIDC/RBAC, RFC 9457 오류, DB 멱등성, 감사로그를 구성한다. 검증은 정적 테스트와 TypeScript 타입체크로 확인한다.
3. Transactional Outbox와 Log-only Relay, Health·Liveness·Readiness를 구성한다. 검증은 미등록 Broker로 Event를 발행 완료 처리하지 않는지 확인한다.
4. G1 경계 테스트를 추가한다. 검증은 Product·Revision·EBOM·ECR/ECO 업무 모듈과 중앙 패키지 변경이 G1에 포함되지 않았는지 확인한다.
5. Prisma 검증·타입체크·테스트·빌드를 실행하고 증적을 기록한다. 검증은 모든 명령의 종료 코드 0으로 확인한다.

## G1 검수 결과

2026-07-18 독립 검수에서 Prisma Client를 PLM 앱 전용 경로로 격리하고 SQL Migration의 `timestamptz`와 Prisma Native Type을 정합화했다. Prisma Generate·Validate, 타입체크, 테스트 10건, 빌드와 WMS 비간섭 타입체크가 통과해 G1 Gate를 종료했다.

## G2-1 Product·Revision 계획

상세 범위와 승인 항목은 `g2-1-development-plan.md`를 기준으로 한다.

1. Product·ItemRevision 데이터 모델과 회사 경계·낙관적 Version을 구현한다. 검증은 DB 유일성·회사별 조회·Version 충돌 테스트로 확인한다.
2. 승인된 OpenAPI의 Product·Revision 생성·조회·수정·제출 계약을 구현한다. 검증은 DTO Validation과 RFC 9457 실패 응답 테스트로 확인한다.
3. Reviewer 완료 증적과 Approver Release를 승인된 보완 계약에 따라 구현한다. 검증은 역할 분리·Released 불변·원자적 Supersede 테스트로 확인한다.
4. Revision Release, Product 현재 Revision, 감사로그, Shadow Outbox를 한 트랜잭션으로 기록한다. 검증은 실패 주입 시 Side Effect가 남지 않는지 확인한다.
5. Prisma Generate·Validate, 타입체크, 테스트, 빌드와 WMS 비간섭 검증을 수행한다.

## G2-1 진행 결과

2026-07-18 Product·ItemRevision Schema와 Migration, 회사 경계 API 11개, 정확 업무 역할, Reviewer 증적, Release·Supersede·Current Revision·감사·Shadow Outbox 원자 처리를 구현했다. OpenAPI 파싱·내부 Reference·쓰기 멱등성 검증, Prisma Generate·Validate, 타입체크, 테스트 22건, 빌드와 WMS 비간섭 타입체크가 통과했다.

## G2-1 검수 결과

2026-07-18 Evaluator 검수에서 작성자와 제출자가 다를 때 작성자가 Review 또는 Release에 참여할 수 있는 직무분리 누락을 수정했다. 작성자·제출자·Reviewer·Approver 분리와 제출 증적을 보강한 뒤 테스트 23건과 전체 회귀검증이 통과해 G2-1 Gate를 종료했다.

## G2-2 EBOM 계획

상세 범위와 승인 항목은 `g2-2-development-plan.md`를 기준으로 한다.

1. ProductStructure Header·Line과 Decimal·회사 경계·Version을 구현한다. 검증은 Schema·Migration·Unique·Date 제약으로 확인한다.
2. Draft 전체 Line 교체, 제출, Reviewer 증적, Release를 구현한다. 검증은 역할 분리와 Released 불변 테스트로 확인한다.
3. Direct·Indirect Cycle, Sequence 중복, Component Revision 정합성, 유효기간 충돌을 차단한다. 검증은 Domain Decision Table 테스트로 확인한다.
4. Where-used와 MDM 호환 BOM Shadow Event를 구현한다. 검증은 경로·수량 문자열 정밀도·회사 경계 계약 테스트로 확인한다.
5. Prisma Generate·Validate, 타입체크, 테스트, 빌드와 WMS 비간섭 검증을 수행한다.

## G2-2 진행 결과

2026-07-18 ProductStructure Header·Line, Draft 전체 Line 교체, 제출·Review·Release 직무분리, Component Revision 고정, 직접·간접 순환 차단, Released 불변, Where-used와 Revision Release 시 BOM Shadow Event 원자 적재를 구현했다. OpenAPI 32개 Operation·182개 내부 Reference·모든 쓰기 멱등성, Prisma Validate, 타입체크, 테스트 35건, 빌드와 WMS 비간섭 타입체크가 통과했다.

## W3-2 PLM→MES HTTP Relay 계획

1. PLM Outbox 설정에 개발용 `http` Transport와 Revision Released 대상 URL을 추가한다. 검증은 URL 누락과 Production HTTP 설정이 기동 단계에서 차단되는지 확인한다.
2. 기본 포트를 WMS와 충돌하지 않는 4040으로 이동한다. 검증은 설정 기본값과 실제 Health 응답 포트로 확인한다.
3. 미발행 Revision Released Event만 MES로 CloudEvent 원문 그대로 전달한다. 검증은 HTTP 실패 시 attempts 증가·미발행 유지, 성공 시 publishedAt 기록으로 확인한다.
4. 다른 PLM Event는 MES 대상이 아니므로 pending 상태를 유지한다. 검증은 필터 계약 테스트로 확인한다.
5. Prisma Validate·타입체크·테스트·빌드와 실제 4040 기동·Mock MES 전송을 검증하고 증적을 기록한다.

## W3-2 진행 결과

2026-07-21 PLM 기본 포트를 4040으로 이동하고 개발 전용 HTTP Outbox Transport를 구현했다. Revision Released만 MES 수신 경로로 전달하며 실패 시 attempts 증가·미발행 유지, HTTP 2xx 성공 시에만 publishedAt을 기록한다. 다른 PLM Event는 pending으로 유지한다. Prisma Validate·타입체크·빌드·테스트 38건과 실제 4040 Health, MES 4000 전달, 연결 실패 재시도 런타임 검증이 통과했다.

## W3-4 무우회 재관통 계획

1. Claude 소유 Keycloak 시드와 통합 스크립트의 사전조건을 변경 없이 확인한다. 검증은 서로 다른 Engineer·Reviewer·Approver OIDC 토큰 발급으로 한다.
2. PLM을 `AUTH_MODE=oidc`로, MES를 승인된 기본 설정으로 기동한다. 검증은 PLM Ready와 MES API 응답으로 한다.
3. Claude 소유 `wave3-e2e-plm-mes.sh`를 수정 없이 1회 실행한다. 검증은 Step 8의 업무 API 경로, SoD 403, Outbox 적재, 릴레이 반영과 최종 `FAIL 0 · SKIP 0`이다.
4. P-B6 제3자 재현 결과와 실패 시 원인을 `AX-PLM/context-notes.md`에 기록한다. 검증은 실행 주체·일시·PASS·FAIL·SKIP이 남는 것으로 한다.

## 2026-07-25 C-3 잔여 부채 확인 계획

1. PLM 앱이 `com.ax.mdm.*`를 직접 발행하지 않는지 확인한다. 검증은 발행 코드 검색과 PLM Event Allowlist 대조로 한다.
2. MDM 내부 API 위임의 승인 계약과 UUID·멱등·재처리 지원 여부를 확인한다. 검증은 승인 계약 또는 구현이 없으면 보류 사유를 기록하는 것으로 한다.
3. QMS Claim 이벤트 정정이 계약과 코드에 반영됐는지 확인한다. 검증은 `com.ax.crm.claim.registered.v1`가 현재 QMS 계약과 코드에 없는 것으로 한다.

## 2026-07-25 R-1 C-1 재실행 계획

1. Claude 소유 Keycloak 시드 v2를 변경 없이 실행한다. 검증은 속성 영속, 세 actor Direct Access Grant, 그리고 서로 다른 비어 있지 않은 `sub`가 모두 확인되는 것으로 한다.
2. PLM을 OIDC 모드로, MES를 승인된 기본 설정으로 기동한다. 검증은 PLM Ready와 MES API 응답으로 한다.
3. Claude 소유 `wave3-e2e-plm-mes.sh`를 수정 없이 1회 실행한다. 검증은 SoD 403, 업무 릴리즈 Outbox, MES 자동 반영과 최종 `FAIL 0 · SKIP 0`이다.
4. P-B6 재현 결과를 `AX-PLM/context-notes.md`에 기록한다. 검증은 실행 주체·일시·PASS·FAIL·SKIP이 남는 것으로 한다.

## 2026-07-25 R-1-3 선택 교차재현 계획

1. Claude 소유 시드 v3와 OIDC 런타임의 사전조건을 변경 없이 확인한다. 검증은 세 actor의 서로 다른 `sub`와 PLM·MES Ready 응답으로 한다.
2. Claude 소유 `wave3-e2e-plm-mes.sh`를 수정 없이 1회 실행한다. 검증은 Step 8 SoD 403·Release Outbox·MES 자동 반영과 최종 `PASS 35 · FAIL 0 · SKIP 0`으로 한다.
3. 실행 주체·일시·판정을 `w3-4-runtime-support-findings.md`에 기록한다. 검증은 C3의 기존 확정 판정과 교차재현의 성격이 구분돼 있는 것으로 한다.

## 2026-07-25 R-2 PLM 릴레이 2-대상 확장 계획

1. 사용자 환경의 MDM `003_mdm_plm_delegation.sql` 적용과 `POST /api/v1/internal/plm/item-projection` 런타임을 확인한다. 검증은 schema·엔드포인트·OIDC 수신이 모두 확인되는 것으로 한다.
2. PLM Outbox 서비스 계정의 Client Credentials·역할·회사 클레임 계약을 확정한다. 검증은 MDM 위임 API가 요구하는 Bearer 토큰을 비동기 릴레이가 사용자 토큰 저장 없이 얻을 수 있는 것으로 한다.
3. PLM Outbox 릴레이에 MES와 MDM 위임을 별도 대상으로 추가한다. 검증은 MDM 호출이 릴리즈 트랜잭션 밖에서 발생하는 것으로 한다.
4. 200·201 응답의 `mdmItemId`를 `Product.legacyMdmItemId`에 기록하고 4xx는 재시도 없이 실패 기록, 5xx·네트워크 오류는 기존 재시도 정책을 적용한다. 검증은 계약 23 §3.4·§4의 경우별 테스트로 한다.
5. MDM 런타임과 실제 릴리즈 Outbox를 통한 V-1~V-8 관통을 검증한다. 검증은 Claude 소유 Step 10에 인계할 수 있는 증적이 남는 것으로 한다.

## 2026-07-26 R-6 Event Archive 배선 계획

1. 문서 26·24의 R-6 개방 조건과 Archive 수집 API를 대조한다. 검증은 `ARCHIVE_URL`·인증·원문 봉투 계약이 일치하는 것으로 한다.
2. PLM Outbox에 `archived_at`을 별도 추가하고 모든 Outbox 이벤트를 아카이브에 전달한다. 검증은 `published_at`·`attempts`와 독립된 상태 갱신으로 한다.
3. 아카이브 실패가 MES·MDM 업무 전달, 릴리즈 트랜잭션, 부채대장 소비자 판정을 바꾸지 않음을 테스트한다. 검증은 5xx에서 `archived_at`만 null로 남고 업무 전달 상태가 보존되는 것으로 한다.
4. Claude 소유 `wave-archive-smoke.sh` 인수 기준 A-1~A-7에 필요한 런타임 증적을 인계한다. 검증은 P-B5 무우회 시작점과 P-B9 비소비 판정이 기록되는 것으로 한다.

## 2026-07-29 PLM Web Workbench 계획

1. `apps/plm-web`에 PLM API 4040을 사용하는 제품·Revision 업무 Workbench를 신설한다. 새 도메인 계약이나 백엔드 API는 만들지 않는다.
2. API 직접 노출과 CORS 변경을 피하기 위해 Next.js 동일 출처 프록시를 둔다. Bearer 토큰은 브라우저 `sessionStorage`에만 보관하고 서버·저장소에 비밀을 두지 않는다.
3. 제품 조회·생성, Revision 조회·생성·상태 전이를 제공한다. 쓰기 요청에는 `Idempotency-Key`를 부여한다.
4. PP/MRP와 동일한 Next 16.2.10·React 19.2.4·Tailwind 4를 앱 의존성에 고정한다. 중앙 패키지 버전 고정이 부재한 현재 기준의 최소 편차 선택이다.
5. TypeScript 검사와 프로덕션 빌드를 통과시키고, PLM API가 기동된 로컬 환경에서 Web 서버 응답을 확인한다.

## 2026-07-29 MES 룩앤필 정렬 계획

1. 제공된 MES 화면을 기준으로 2단 네이비 헤더, 좌측 PLM 메뉴, 밝은 업무 캔버스와 상태 KPI 카드를 적용한다. 검증은 제품·Revision API 호출과 토큰 보관이 변하지 않는 것으로 한다.
2. 플랫폼 공용 패키지 없이 PLM Web 컴포넌트와 CSS만 수정한다. 검증은 TypeScript strict·Next.js build·로컬 화면 확인으로 한다.
