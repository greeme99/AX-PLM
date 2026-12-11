# CONTEXT NOTES (core)

작업 중 결정과 근거를 append한다. (전역 CLAUDE.md §7)

## 2026-07-18. PLM·R&D 소유권 경계 확정

- 사용자 결정으로 PLM은 제품구조·Revision·설계변경의 원본을 소유한다.
- R&D는 과제·시험·기술문서·NPI 실행을 소유하고 PLM 데이터는 소비한다.
- AX-R&D에 존재하는 BOM 비교와 ECR·ECO 기능은 PLM 원본 소유권을 침해하지 않도록 후속 G0에서 요청·Projection·업무 포털 역할로 정합화한다.
- 다른 시스템과 중앙 공통 패키지는 수정하지 않았다.
- G0 계획을 작성했으며 경계·Aggregate·MDM 이관·계약 승인 전에는 G1 구현을 시작하지 않는다.

## 2026-07-18. 개발계획 협의안 작성

- 05 통합개발계획의 P3 우선순위에 따라 Product·Revision·EBOM·ECR/ECO를 핵심 MVP로 제안했다.
- R&D는 NPI 실행을 소유하고 PLM은 제품 Release Gate와 Baseline을 소유하는 NPI Governance 경계를 권고안으로 제시했다.
- MDM의 UUID와 `com.ax.mdm.item.*`·`com.ax.mdm.bom.released.v1` 계약을 유지하고 발행 source만 PLM으로 전환하는 호환 전략을 채택 후보로 기록했다.
- 제품 코드 위치는 WMS와 같은 `AX-Platform/platform/apps/plm`, 논리 DB 스키마는 `plm`을 권고했으나 PLM 전용 ADR 승인 전에는 생성하지 않는다.
- G0→G1→G2 수직기능→G3 원천 전환→G4 Gate 6 단계와 각 검증 증적을 `g0-development-plan.md`에 작성했다.
- 코드 배치, 1차 MVP 범위, NPI Governance 경계의 사용자 협의가 완료될 때까지 구현을 시작하지 않는다.

## 2026-07-18. 개발계획 승인과 G0 상세설계 착수

- 사용자와 Claude가 코드 위치 `AX-Platform/platform/apps/plm`, 전체 Design-to-Release MVP, R&D 실행·PLM Product Release Gate 경계를 승인했다.
- `g0-domain-design.md`에 Process·Ubiquitous Language·Context Map·Aggregate·상태전이·권한·불변식 후보를 작성했다.
- `g0-mdm-to-plm-transition.md`에 UUID 승계, Source-to-Target Mapping, Shadow·Dry Run·Freeze·Cutover·Rollback과 Reconciliation Rule 10종을 작성했다.
- OpenAPI 후보 29개 Operation, Event 7종, R&D 연계 3개 상호작용과 E2E 시나리오 10종을 작성했다.
- YAML 3개 파싱, 쓰기 Operation 18개의 Idempotency-Key, 경로 파라미터, OpenAPI 내부 Reference 39개, Event 전달정책, R&D 소유권 검증이 통과했다.
- G0 최종 승인 전 `apps/plm`, Prisma, Migration, 중앙 Event Catalog는 변경하지 않았다.

## 2026-07-18 [승인 — Claude 주 책임자 + EA] PLM G0 (06 ADR-017)

CTF 지원팀(Codex)의 PLM G0 개발계획을 검토·승인했다. ADR·소유권·경계가 05 §3.2·ADR-007·방법론 §27과 정합한다. 06 ADR-017로 Baselined.

**§10 결정 승인.**
- 결정 1 코드 배치 — 승인. `AX-Platform/platform/apps/plm` + 스키마 `plm`. WMS 패턴 동일(ADR-016).
- 결정 2 MVP 범위 — 승인(권고안). Design-to-Release 완결 = Product·Revision·EBOM·ECR/ECO·Eng Doc 메타·R&D NPI 연계 한 릴리스. 축소안(ECR/ECO 분리) 기각.
- 결정 3 NPI Governance 경계 — 승인(권고안). R&D=NPI 실행 Owner, PLM=제품 Release Gate·Baseline Owner (방법론 §27). 대안 기각.

**소유권·경계 승인.** PLM=제품구조·EBOM·Revision·도면·ECR/ECO 원본. R&D·MES·ERP·WMS·QMS는 참조·소비(원본 쓰기 금지). R&D 기존 BOM/ECR·ECO 기능은 요청·Projection·업무 포털로 정합화.

**Event 전략 승인.** com.ax.mdm.item.*·bom.released.v1 type·Payload·UUID 승계, P3 Cutover 시 source만 PLM 전환(ADR-007). 신규 plm Event는 Platform Team이 event-schema 등록. plm 토큰은 ADR-014에 이미 포함.

**미결 질문 처리.** 제품 Portfolio/품목 Core는 G1 범위 포함(MVP). MDM→PLM Cutover는 P3 Freeze 단독+Dry Run+Reconciliation(방법론 §42, Data Governance Council Go/No-Go). ECR·ECO 상태전이·승인권자·NPI Release Gate 판정은 **G0 업무 워크숍에서 확정**(코드 선고정 금지) — 이 3건은 업무 확인 필요로 G0 상세설계에 이월.

**승인 결론.** G0 상세설계(Context Map·Aggregate·Mapping·계약) 착수 승인. G1 골격은 G0 산출물 승인 후. Dual Write 금지·운영 원본 MDM 유지(G3 Cutover 전).

## 2026-07-18. G0 최종 승인과 G1 골격 착수

- 사용자와 Claude가 DEC-PLM-008~012, E2E 시나리오, 후속 Gate 이월 항목을 포함한 G0 산출물을 최종 승인했다.
- 사용자가 G1 골격 착수를 승인했다.
- G1은 NestJS·Prisma 공통 인프라, OIDC/RBAC, RFC 9457, 멱등성, 감사로그, Transactional Outbox, Health·Readiness와 정적 경계 테스트로 제한한다.
- Product·Revision·EBOM·ECR/ECO 업무 수직기능은 G2로 남기고 중앙 `packages`와 Claude 소유 자산은 변경하지 않는다.

## 2026-07-18. G1 공통 골격 구현

- `AX-Platform/platform/apps/plm`에 NestJS 앱, Prisma `plm` 스키마와 SQL Migration을 추가했다.
- G1 DB 모델은 Outbox·ProcessedEvent·IdempotencyRecord·AuditLog 4개로 제한하고 업무 Aggregate는 추가하지 않았다.
- OIDC/RBAC, RFC 9457, DB 멱등성, append-only 감사기록, Log-only Outbox Relay, Health·Liveness·Readiness를 추가했다.
- 기존 MDM 호환 Event 4종과 신규 PLM Event 후보 3종은 앱 내부 Type Allowlist로 제한했다. 중앙 `packages/event-schema`는 수정하지 않았다.
- 의존성 없는 정적 G1 경계 테스트 6건과 Prisma·Migration 구조 검증은 통과했다.
- 사용자 승인 후 PLM 범위 의존성 설치와 Prisma Client 생성을 완료했다.
- Prisma Validate, TypeScript 타입체크, 테스트 9건, NestJS 빌드가 모두 통과했다.
- 전체 workspace 의존성 복구를 확인하는 오프라인 설치가 누락 패키지에서 중단되며 root `node_modules`를 부분 재구성했다. PLM은 재복구했으나 WMS·ERP 실행 링크 복구에는 workspace 전체 설치의 별도 승인이 필요하다.

## 2026-07-18. Workspace 복구와 Prisma Client 비간섭 보강

- 사용자 명시 승인으로 AX-Platform workspace 전체 `pnpm install --frozen-lockfile --ignore-scripts`를 완료했다.
- 모든 앱의 NestJS 실행 도구 링크가 복구된 것을 확인했다.
- PLM의 기본 Prisma Client 생성이 공용 `@prisma/client` 생성물을 덮어쓸 수 있는 간섭 위험을 교차 검증에서 발견했다.
- PLM Prisma Client 출력과 Import를 앱 전용 `apps/plm/node_modules/.prisma-plm/client`로 격리했다.
- WMS Prisma Client를 기존 WMS Schema로 재생성했으며 WMS 타입체크가 통과했다. WMS 소스는 변경하지 않았다.
- PLM은 Prisma Validate, 타입체크, 테스트 10건, 빌드가 최종 통과했다.
- ERP와 WMS가 기본 Prisma Client 출력 위치를 공유하는 기존 충돌은 Platform Team 개선 항목이다. PLM 범위에서 ERP·WMS 구조를 변경하지 않았다.

## 2026-07-18. G1 Evaluator 검수 통과

- Prisma Schema와 SQL Migration을 대조해 모든 시각 필드에 PostgreSQL `timestamptz(3)` Native Type을 명시했다.
- PLM 전용 Prisma Client 격리, G1 모델 4개 제한, Log-only Outbox, Production Dual Auth 차단, RFC 9457, 멱등성, 감사 필드를 재검증했다.
- Prisma Generate·Validate, 타입체크, 테스트 10건, 빌드와 WMS 타입체크가 모두 통과했다.
- `ponytail-review` 기준 추가 삭제 대상이 없어 G1은 Lean 상태로 판정했다.
- G1 Evaluator 결과를 `g1-evaluator-report.md`에 기록하고 G1 Gate를 종료했다.

## 2026-07-18. G2-1 계획과 구현 전 승인 Gate

- 승인된 순서에 따라 Product·Revision을 첫 수직기능으로 정했다.
- OpenAPI에는 Revision 제출과 Release만 있고 Reviewer의 검토 완료 증적이 없어 직무분리 검증이 불가능하다.
- Product Update는 상태 값을 허용하지만 상태전이 Decision Table이 없어 임의 구현을 금지한다.
- `@ax/auth`는 임의 역할 문자열 검사를 지원하므로 중앙 패키지 수정 없이 PLM 업무 역할을 로컬 Guard에 연결하는 권고안을 작성했다.
- 세 결정이 승인되기 전 G2-1 제품 코드는 변경하지 않는다.

## 2026-07-18. G2-1 구현 착수 승인

- 사용자와 Claude가 DEC-PLM-G2-001 업무 역할 연결, DEC-PLM-G2-002 Revision Review 증적, DEC-PLM-G2-003 Product Lifecycle 권고안을 승인했다.
- 승인된 `g2-1-development-plan.md` 범위로 Product·Revision 수직기능 구현을 시작한다.

## 2026-07-18. G2-1 Product·Revision 구현 완료

- Product와 ItemRevision 모델, Enum, DB 유일성·유효일자 제약과 `002_product_revision.sql` Migration을 추가했다.
- Product 생성·목록·상세·Version 수정과 Revision 생성·목록·상세·Draft 수정·제출·Review·Release API를 구현했다.
- `plm:engineer`, `plm:reviewer`, `plm:approver` 정확 역할과 표준 PLM 역할의 조회 호환을 로컬 Guard에 구현했다.
- 제출자·Reviewer·Approver 분리, Reviewer 증적 없는 Release 차단, Released 불변, Product Lifecycle과 OBSOLETE 보류 정책을 구현했다.
- Release 시 이전 Current Revision Supersede, 새 Revision Release, Product Current Revision·ACTIVE, 감사로그, Revision·MDM 호환 Shadow Event를 한 Transaction으로 기록한다.
- PLM Prisma Client는 앱 전용 위치를 유지했고 중앙 Package와 다른 앱 소스는 수정하지 않았다.
- OpenAPI 30개 Operation·170개 Reference·쓰기 19개 멱등성 검증, Prisma Generate·Validate, 타입체크, 테스트 22건, 빌드와 WMS 타입체크가 통과했다.
- If-Match-Version을 멱등성 요청 Hash에 포함하고 Revision Release·Supersede·Product Current 변경을 각각 감사하도록 최종 보강했다.
- `ponytail-review` 결과는 `Lean already. Ship.`이며 EBOM·ECR/ECO·Broker Adapter·Repository 추상화는 추가하지 않았다.

## 2026-07-18. G2-1 Evaluator 검수 통과

- 작성자와 제출자가 다른 경우 작성자가 Reviewer 또는 Approver로 참여할 수 있는 직무분리 누락을 발견했다.
- Review는 작성자·제출자와 다른 Reviewer만 가능하고 Release는 작성자·제출자·Reviewer와 다른 Approver만 가능하도록 보강했다.
- 비정상 IN_REVIEW 데이터의 제출자 증적 누락도 Review와 Release 전에 차단했다.
- 타입체크, 테스트 23건, 빌드와 WMS 비간섭 타입체크가 통과했다.
- `g2-1-evaluator-report.md`에 Pass 판정을 기록하고 G2-1 Gate를 종료했다.

## 2026-07-18. G2-2 EBOM 계획과 구현 전 Gate

- ProductStructure와 Line, 순환검증, 유효기간, Where-used, MDM 호환 BOM Shadow Event를 G2-2 범위로 정했다.
- 승인 계약에 Structure 제출·Review Operation이 없어 Revision과 동일한 증적 흐름 보완이 필요하다.
- EBOM Release와 Parent Revision Release의 순서, Component Revision 고정 시점, Where-used 대상 식별자가 구현 전에 확정돼야 한다.
- 네 결정이 승인되기 전 EBOM 제품 코드는 변경하지 않는다.

## 2026-07-18. G2-2 사용자 승인과 Claude 인계 조건

- 프로젝트 책임자인 사용자가 DEC-PLM-G2-201~204 권고안을 우선 승인해 G2-2 구현 Gate를 통과했다.
- Claude는 토큰 부족으로 현재 비가동 중이며, 복귀 후 이 기록과 G2-2 검증 증적을 기준으로 사후 검토한다.
- Structure는 작성·제출·Review·Release 직무분리를 적용하고 Parent Revision이 `IN_REVIEW`일 때만 Release한다.
- Revision Release 시 연결 Structure가 있으면 정확히 하나의 Released Structure를 요구하고 동일 트랜잭션에 BOM Shadow Event를 적재한다. EBOM 없는 Leaf Revision은 허용한다.
- Draft Line은 Component Revision 생략을 허용하고 Structure Release 시 동일 Product의 Current Released Revision으로 고정한다.
- Where-used 기준 식별자는 Structure가 아닌 Product UUID이며 `/products/{id}/where-used`로 확정한다.
- 중앙 Package·다른 시스템·Claude 소유 자산은 변경하지 않는다.

## 2026-07-18. G2-2 구현·검증 완료와 Claude 인계

- `apps/plm`에 ProductStructure Header·Line Schema와 `003_product_structure.sql` Migration을 추가했다. Parent Revision·Component Product·Component Revision은 PLM 내부 FK로만 연결했다.
- Structure 생성·조회·Draft 전체 Line 교체·제출·Review·Release API와 `/products/{id}/where-used`를 구현했다.
- 작성자·제출자·Reviewer·Approver 직무분리, Parent Revision Release 이후 변경 금지, Released Structure 불변, 이전 Released Structure Supersede를 적용했다.
- Sequence 중복, Decimal(15,6) 수량·Decimal(5,4) Scrap Rate, 날짜 역전, 회사 경계, Component Product·Revision 불일치, 직접·간접 순환을 차단했다.
- Draft에서 생략한 Component Revision은 Structure Release 시 Component Product의 Current Released Revision으로 고정한다. 명시 Revision도 동일 Product의 Released 상태를 요구한다.
- Parent Revision Release 시 Structure 이력이 있으면 미완료 Structure 없이 정확히 하나의 Released Structure를 요구한다. Revision·Product·감사·기존 Shadow Event와 `com.ax.mdm.bom.released.v1`을 같은 트랜잭션에 적재한다. EBOM 이력이 없는 Leaf Revision은 기존대로 Release할 수 있다.
- BOM Event는 중앙 `event-schema`를 수정하지 않고 기존 Payload의 `id`, `parentItemId`, `bomType`, `version`, 유효기간과 Decimal 문자열 Line을 앱 내부에서 생성한다.
- OpenAPI를 `0.3.0-g2-2`로 갱신하고 Structure 제출·Review와 Product 기준 Where-used를 반영했다. 32개 Operation, 내부 Reference 182개와 모든 쓰기 Operation의 Idempotency-Key를 검증했다.
- Prisma Validate, PLM 타입체크·빌드, 테스트 35건과 WMS 타입체크가 모두 통과했다. Learning Loop 검증도 통과했다.
- 설치된 `pnpm` Shim은 로컬 pnpm 9 실행 파일 부재로 동작하지 않아 앱에 이미 설치된 Prisma·TypeScript·Nest·Node 실행 파일로 동일 검증을 수행했다. 의존성이나 사용자 홈 설정은 변경하지 않았다.
- Ponytail 검토 결과는 `Lean already. Ship.`이다. 새 의존성·Repository 추상화·Broker Adapter·중앙 Package 변경은 추가하지 않았다.
- `AX-PLM`과 `AX-Platform/platform`에는 Git 저장소가 없어 시맨틱 커밋은 생성할 수 없다.

## 2026-07-19 · Platform Team 계약 등록 및 소유권 회부 (Claude 주 책임자)

- **계약 부채 시정 완료.** PLM 코드가 중앙 미등록 이벤트 3종을 발행 중이던 Contract-First(ADR-005·014) 위반을 확인하고 Platform Team 권한으로 정식 등록했다.
  - 신규 `packages/event-schema/src/plm-events.ts` — `PLM_EVENT_TYPES`, `PlmRevisionReleasedPayload`, `PlmEngineeringChangeApprovedPayload`, `PlmEngineeringChangeCompletedPayload`.
  - `plm-event-proposals.yaml`의 proposedEvents 3종을 필드 그대로 승격했다. 코드 payload와 대조 일치를 확인했다.
  - `@ax/event-schema` v0.5.0 → **v0.6.0**, 카탈로그 44종 → **47종**, 타입체크 EXIT=0.
  - PLM은 이제 로컬 `approved-event-types.ts` 대신 `@ax/event-schema`의 `PLM_EVENT_TYPES`와 payload 타입을 import하도록 정리한다.

- **[EA 회부 · 조치 보류] `com.ax.mdm.*` 4종 공동 발행.**
  PLM이 `mdm.item.created/updated/deactivated`와 `mdm.bom.released`를 직접 발행하는 것은 단일 발행자·SSOT 원칙과 충돌한다. 사용자·EA Board 결정 전까지 해당 발행부를 **확대하지 않는다.**
  - Claude 권고안은 PLM은 자기 이벤트만 발행하고 품목·BOM 반영은 MDM 내부 API 호출로 위임해 `mdm.*`는 MDM만 발행하는 방식이다.
  - 결정 결과는 `Project_document/15_E2E_완성도_밸런싱_v1.md` §4 협의 1에 반영한다.

- **[동결] Wave 1 기간 중 PLM 신규 모듈 착수 보류.** 전사 최우선이 Order-to-Cash 실런타임 관통이므로, 15번 문서 원칙 P-B1·P-B2에 따라 PLM은 위 계약 정리와 기존 범위 안정화만 수행한다.

### 2026-07-19 · 소유권 결정 확정 (사용자 승인, 06 ADR-020)

**(b)안으로 확정됐다. PLM의 `com.ax.mdm.*` 4종 직접 발행을 제거한다.**

- 단일 발행자·SSOT 원칙(ADR-007)을 유지한다. `mdm.item.created/updated/deactivated`, `mdm.bom.released`는 **MDM만 발행**한다.
- PLM은 `com.ax.plm.*` 3종만 발행한다. Revision RELEASED·ECO COMPLETED 시 품목·BOM 반영은 **MDM 내부 API 호출로 위임**한다.
- 조치 항목.
  1. `approved-event-types.ts`에서 ITEM_*·BOM_RELEASED 발행 용도를 제거하고, 필요한 소비 선언만 남긴다.
  2. `revisions.service.ts` 등의 `enqueue(PLM_EVENT_TYPES.ITEM_UPDATED, ...)` 호출을 MDM Adapter 호출로 교체한다.
  3. 이벤트 타입·payload는 `@ax/event-schema` v0.6.0의 `PLM_EVENT_TYPES`와 `Plm*Payload`를 import해 사용한다. 로컬 중복 정의는 제거한다.
  4. 트랜잭션 경계 주의. MDM 호출 실패 시 PLM Revision 확정이 롤백되지 않도록 Outbox 기반 비동기 위임을 권장한다.
- Wave 1 동결 중이므로 위 조치는 **계약 정리 작업으로 분류돼 수행 가능**하다. 신규 기능 모듈 착수는 계속 보류다.

### 2026-07-20 · 개발 기간 공통 자격증명 통일 (사용자 지시)

개발 완료 시까지 전 시스템 계정을 user id `greeme`, password `<AX_TEMP_PASSWORD, .env.dev 참조>`으로 통일한다. 값은 `AX-Platform/platform/.env.dev`에서만 관리하고 소스에 직접 적지 않는다. 루트 `.gitignore`로 `.env*`를 저장소에서 제외했다. PLM DB·서비스 접속 정보도 동일 계정으로 맞춘다.

## 2026-07-21. ADR-020 계약 정리 착수

- Claude·EA가 승인한 ADR-020에 따라 PLM의 `com.ax.mdm.*` 직접 발행을 제거하고 중앙 등록된 `com.ax.plm.*` 3종만 발행하도록 정리한다.
- MDM 내부 API는 현재 품목 생성 시 PLM UUID를 수용하지 않고 비동기 위임 계약도 없으므로 임의 Adapter 구현은 하지 않는다. 직접 발행 제거를 우선 완료하고 승인된 API·재처리 계약이 마련될 때 Adapter를 후속 연결한다.
- Wave 1 동결 중 허용된 계약 정리와 기존 범위 안정화만 수행하며 신규 PLM 모듈은 추가하지 않는다.
- `@ax/event-schema` v0.6.0의 `PLM_EVENT_TYPES`와 `PlmRevisionReleasedPayload`를 직접 사용하도록 바꾸고 로컬 Event 타입·MDM Payload 중복 파일 3개를 제거했다.
- Product 생성·수정과 Revision Release에서 `com.ax.mdm.*` Outbox 적재를 제거했다. PLM Revision Release Event와 업무·감사 트랜잭션은 유지했다.
- PLM 계약 문서와 E2E-PLM-002를 ADR-020 경계에 맞췄다. MDM Adapter는 UUID·멱등·재처리 계약 승인 후 연결한다.
- Event Schema 타입체크, PLM Prisma Validate, TypeScript strict, Nest build와 테스트 36건이 통과했다.

## 2026-07-21. Wave 3 W3-2 PLM→MES 연계 착수

- Claude Platform Team이 개발용 PLM HTTP Outbox 전송을 승인했고, Production HTTP 금지·대상 URL 필수·실 Broker 전환 시 Adapter 교체 조건을 확정했다.
- WMS 운용 포트 4030과의 충돌을 해소하기 위해 PLM 기본 포트 4040 이동을 수용한다.
- MES 수신 경로는 레거시 Prefix를 유지한 `http://localhost:4000/api/internal/events/plm-revision-released`다.
- PLM Revision Release Payload는 이미 중앙 `PlmRevisionReleasedPayload`를 사용하며 `productCode`, `revisionCode`, 선택 `drawingNo`를 포함하므로 추가 Payload 변경은 필요 없다.
- 중앙 Package·MES·인프라는 수정하지 않고 PLM 설정·Relay·테스트·환경 예시만 변경한다.

## 2026-07-21. Wave 3 W3-2 PLM→MES 연계 완료

- `app-config.ts`에 `log|http` Transport와 `OUTBOX_HTTP_REVISION_RELEASED_URL` 필수 검증을 추가하고 Production HTTP를 차단했다. PLM 기본 포트는 4030에서 4040으로 변경했다.
- HTTP Relay는 `com.ax.plm.revision.released.v1` 미발행 Event만 생성시각 순서·배치 100건으로 조회해 MES에 전달한다. 5초 Timeout을 적용하고 HTTP 2xx에서만 publishedAt을 기록하며 실패 시 attempts를 증가시킨다.
- Engineering Change Approved 등 비대상 PLM Event는 MES로 전송하지 않고 pending으로 유지한다.
- Revision Release Payload가 CloudEvent 원문 그대로 전달되고 `productCode=ITEM-W3-2`, `revisionCode=B`, `drawingNo=DWG-W3-2`를 포함하는 것을 Mock MES에서 확인했다.
- Claude가 기동한 실제 MES 4000 Listener에도 Revision Event가 HTTP 200으로 전달됐고 PLM Outbox가 발행 완료됐다. C3 전체 업무 반영 판정은 Claude의 합동 E2E 스크립트에 인계한다.
- 연결되지 않은 4099 대상에서는 attempts가 증가하고 publishedAt이 비어 있는 실제 재시도 상태를 확인했다. 비대상 Event는 같은 시간 동안 attempts 0·미발행 상태를 유지했다.
- Prisma Validate, TypeScript typecheck, Nest build와 Node 테스트 38건이 모두 통과했다. PLM 4040 Health·Readiness도 통과했다.
- 런타임 검증용 Outbox Event 4건은 명시적 ID로 제거했고 PLM과 Mock MES 테스트 프로세스를 종료했다. Claude가 이미 실행 중이던 실제 MES 프로세스는 변경하거나 종료하지 않았다.

### 2026-07-21 · W3-2 구현 검토 승인 (Claude 주 책임자 · Platform Team)

요청 3건이 전건 정확히 반영됐다. **승인한다.**

| 요청 | 구현 확인 |
|---|---|
| §2 HTTP 전송 승인 반영 | `app-config.ts`가 `OUTBOX_TRANSPORT`를 log/http로 검증하고, http일 때 `OUTBOX_HTTP_REVISION_RELEASED_URL` 미설정 시 기동 실패, `NODE_ENV=production`에서 http 금지를 유지한다 |
| §3 포트 충돌 해소 | 기본 포트 4030 → **4040** |
| §4 릴레이 구현 | `outbox-relay.service.ts`가 `PLM_EVENT_TYPES.REVISION_RELEASED`만 필터링해 전달하고, 실패 시 `attempts`를 증가시키며, `publishedAt: null` 조건부 update로 중복 발행을 차단한다 |

**특히 좋은 점.** `where: { id, publishedAt: null }` 조건부 갱신은 릴레이가 동시에 두 번 돌아도 중복 발행이 생기지 않게 DB 수준에서 막는다. 요청서에 명시하지 않은 안전장치다.

**Platform Team 확정.** 포트 배정을 다음으로 고정한다.

| MES | MDM | ERP | WMS | PLM |
|---|---|---|---|---|
| 4000 | 4010 | 4020 | 4030 | **4040** |

**잔여.** 합동 관통 판정만 남았다. Claude가 `wave3-e2e-plm-mes.sh` 8단계에 자동 릴레이 실검증을 구현했고 `wave3-plm-run.sh`로 PLM을 기동한다. 판정 후 C3 관통 결과를 이 폴더에 회신한다.

**정리 확인.** 검증용 Outbox Event 4건 제거와 테스트 프로세스 종료를 확인했다. 실제 MES 프로세스를 건드리지 않은 것도 확인했다. 소유권 경계 준수다(ADR-021).

### 2026-07-22 · W3-3 Claude 합동 런타임 지원

- 현재 MES 4000과 PLM 4040이 기동 중이고 네이티브 PostgreSQL에 양쪽 실제 테이블이 존재함을 확인한 뒤 `axedp`, `mes_db`에 정본 마커를 최초 설정했다.
- Claude의 `wave3-e2e-plm-mes.sh`를 수정 없이 실행해 1~7단계 PASS 22, SKIP 0을 확인했다.
- Step 8은 PLM 제품 생성 요청에 `Idempotency-Key`가 없어 HTTP 400으로 실패했다. Key를 수동 보완한 재현에서는 제품·Revision 생성·submit 후 review가 동일 `dual-mode` Actor의 직무분리 위반으로 HTTP 403을 반환했다.
- PLM 코드 오류가 아니라 합동 스크립트가 멱등 Header와 Engineer·Reviewer·Approver 별도 OIDC Token을 제공하지 않은 문제다. 상태머신이나 dual-mode 보안을 완화하지 않는다.
- 상세 재현과 Claude 수정 요청은 `w3-3-runtime-support-findings.md`에 기록했다. 중앙 스크립트는 ADR-021에 따라 변경하지 않았다.
- 재현용 PLM Product·Revision·Audit·Idempotency 데이터는 제거했고 MES·PLM 실행 프로세스와 Claude가 생성한 MES 검증 데이터는 건드리지 않았다.

### 2026-07-21 · C3 관통 완료 회신 (Claude 주 책임자)

`wave3-e2e-plm-mes.sh` **PASS 27 · FAIL 0 · SKIP 0**. C3 Design-to-Release 전 구간이 실런타임으로 관통했다.

- PLM 릴레이 발행 → MES 품목 개정 A→C 자동 반영 확인
- PLM Outbox `publishedAt` 갱신으로 전달 완료 확인
- 요청 3건(HTTP 전송·포트 4040·릴레이) 모두 실동작 확인

**직무분리(SoD) 통제를 확인했다.** `assertRevisionReleasable`이 작성자·제출자·리뷰어·승인자를 모두 다르게 요구하는 것은 정당한 품질 통제다. 좋은 구현이다. dual 모드가 actor를 구분하지 못해 UI 릴리즈는 안 되므로, 릴레이 경로는 Outbox 직접 주입으로 실증했다.

**W3-4 후속 요청.** 완전 SoD 워크플로 검증을 위해 Keycloak realm에 `plm:engineer`·`plm:reviewer`·`plm:approver` 역할의 서로 다른 4개 계정이 필요하다. 준비되면 `AUTH_MODE=oidc`로 create→submit→review→release 전체를 검증한다. 착수 시점은 협의한다.

## 2026-07-26 Codex P-B6 제3자 재현 완료

- 실행 주체: Codex. Claude가 수정한 `wave3-e2e-plm-mes.sh`를 수정 없이 실행했다.
- 실행 명령: `CHECK_MDM_PROJECTION=1 ./wave3-e2e-plm-mes.sh` (`/Users/greeme/Claude/workspace/AX-Platform/platform`).
- 런타임 전제: MES `4000`, MDM `4010`, PLM `4040`, Keycloak `8081` 모두 응답 확인. MDM 준비성은 `/api/v1/health/ready`에서 `ready`.
- 결과: `PASS 35 · FAIL 0 · SKIP 0`, 위임 `D-PASS 8 · D-FAIL 0`.
- 주요 증거: Step 8 업무 릴리즈가 PLM Outbox를 통해 MES 개정 `A → C`를 자동 반영했고, Step 10에서 MDM 투영 `revision=C`, `source_system=PLM`, `source_ref_id=PLM Product.id`, `source_revision=C`, MDM Outbox 발행 1건, PLM Outbox `com.ax.mdm.*` 0건, `PLM.legacyMdmItemId=MDM.id`, `mdm.items` 직접 INSERT 0건을 확인했다.
- 판정: ADR-022 P-B6의 작성자 외 제3자 재현 조건 충족. R-2 D-PLM-01은 실경로 관통 기준으로 종결 가능하다.

## 2026-07-29 PLM Web Workbench 착수

- 사용자 승인으로 PLM Web을 별도 작업으로 착수한다.
- 범위는 기존 PLM API의 제품·Revision 업무 Workbench다. EBOM과 새 API 계약은 이번 범위에 포함하지 않는다.
- PLM API가 CORS를 열지 않으므로 Next.js 서버 측 동일 출처 프록시를 둔다. 프록시는 고정된 PLM API 4040만 전달하며 범용 프록시가 아니다.
- 개발용 Bearer 토큰은 브라우저 `sessionStorage`에만 두며, Keycloak 비밀·암호·토큰을 코드나 환경 예시에 기록하지 않는다.
- 플랫폼 중앙 버전 고정이 없는 상태라 기존 PP/MRP 앱과 동일한 Next 16.2.10·React 19.2.4·Tailwind 4를 선택한다.
- 구현: `apps/plm-web`에 제품·Revision Workbench와 `/api/plm/[...path]` 고정 업스트림 프록시를 추가했다. 프록시는 Authorization·Idempotency-Key·If-Match-Version만 전달한다.
- 검증: `pnpm --filter @ax/plm-web typecheck`, `pnpm --filter @ax/plm-web build`가 통과했다. `http://127.0.0.1:3001/`과 `/api/plm/health`는 200, 토큰 없는 `/api/plm/products?size=1`은 401이다.
- 런타임: 최종 프로덕션 빌드를 포트 3001에서 기동했다. PLM API 4040의 인증·CORS 설정은 변경하지 않았다.

## 2026-07-29 MES 룩앤필 정렬 착수

- 사용자가 제공한 MES 화면과 동일한 업무 포털 룩앤필을 PLM·WMS·CRM·QMS Web에 적용하도록 명시 승인했다.

## 2026-07-29 MES 룩앤필 정렬 완료

- PLM Web에 2단 네이비 헤더, PLM 좌측 업무 메뉴, 밝은 캔버스와 상태 KPI 카드 스타일을 적용했다. 제품·Revision API와 브라우저 세션 토큰 보관 방식은 변경하지 않았다.
- `pnpm --filter @ax/plm-web typecheck`, 프로덕션 빌드, Learning Loop, 포트 3001 렌더링을 확인했다. Ponytail 검토 결과 신규 의존성·공용 추상화 없이 기존 앱 범위만 바꾼 최소 변경이므로 `Lean already. Ship.`으로 판정했다.
- 이번 PLM 변경은 Web 레이아웃·CSS에 한정한다. API 프록시, 제품·Revision 업무, OIDC 토큰 세션 보관, Event·DB·도메인 계약은 변경하지 않는다.

## 2026-12-02 Checklist 증거 대조

- `domains/core/checklist.md`의 W3-4 잔여 인증·무우회 재관통 항목을 `w3-4-runtime-support-findings.md`의 R1-3 교차재현 기록(PASS 35 · FAIL 0 · SKIP 0)과 대조해 종료 처리했다.
- W3-3에서 이월된 Claude 합동 스크립트의 멱등 Key·분리 OIDC Token 및 후속 무우회 재실행 항목도 동일 R1-3 증거가 충족해 종료 처리했다.
- R-2 실제 릴리즈 Outbox 위임 증거 항목을 본 문서의 2026-07-26 P-B6 제3자 재현(PASS 35 · D-PASS 8 · D-FAIL 0)과 대조해 종료 처리했다.
- Claude 소유 Archive A-2 중복 및 A-5 미등록 타입 smoke 증거는 아직 없어 미완료로 유지했다.
- 이번 증분은 기존 승인 증거와 체크리스트 표기만 정합화했으며 코드, 실행 중 서비스, 외부 시스템은 변경하지 않았다.

## 2026-12-02 1차 릴리스 게이트 01 재실행

- 일반 셸 프로세스 생성은 `CreateProcessWithLogonW failed: 1385`로 실패했으며, 승인된 실행 경로에서는 명령 실행이 가능했다.
- API 가상환경의 editable 설치가 이동 전 `C:\Users\harry.kim\Downloads\Workspace\AX-PLM\apps\api`를 가리켜 pytest 수집이 실패했다. `pip install --no-deps -e apps\api`로 현재 체크아웃 경로를 반영했다.
- 격리 SQLite Chrome 업무 흐름 19개, API 시험 25개, Web 시험 5개를 통과했다. Web TypeScript 검사와 프로덕션 빌드도 통과했다.
- Docker CLI가 없어 Compose 구성요소 통합시험은 실행하지 않았다. 실제 Keycloak 토큰을 이용한 API 권한·거부 흐름과 Chrome 로그인도 미검증이며 게이트는 미통과로 유지한다.
- 필수 상위 표준 문서 `Project_document/05_통합개발계획서_Enterprise_Digital_Platform_v1.md`, `06_Platform_Standard_ADR_v1.md`는 현재 인접 `Project_document` 폴더에서 찾지 못했다. 또한 프로젝트 AGENTS의 NestJS·Prisma 기준과 현재 FastAPI·SQLAlchemy 구현이 달라, 백엔드 인증 증분 전에 기준 확인이 필요하다.

## 2026-12-03 Docker-free OIDC 검증

- `apps/api/tests/test_auth.py`에 실제 FastAPI 보호 경로의 Bearer 필수, RS256 서명, issuer/audience, 허용·거부 역할 검증 5개 케이스를 추가했다. JWKS 키 조회만 테스트 키로 대체했으며 실제 Keycloak 토큰 검증은 아니다.
- `apps/web/src/auth.test.ts`에 callback state 불일치 정리와 authorization-code 교환·세션 보관 2개 케이스를 추가했다. token endpoint는 시험 fetch로 대체했으며 Chrome SSO 관통은 아니다.
- API 전체 30개, Web 전체 7개 시험, Web TypeScript 검사와 프로덕션 빌드가 통과했다.
- `scripts/e2e-browser.mjs`를 로컬 OIDC 모의 제공자로 실행해 PKCE S256 시작·검증, callback, token session, 전체 PLM Chrome 업무 흐름과 로그아웃 27개 확인을 통과했다. API readiness 대기시간을 60초로 늘려 느린 임시 기동을 허용한다.
- 사용자가 Docker 영역을 보류하도록 지시해 Compose 검증은 실행하지 않았다. 로컬 `8081`의 Keycloak discovery 경로는 403을 반환했다.

## 2026-12-03 PLM–QMS 기준정보 협의 요청 (Claude 결정 대기)

- 역할: Claude가 QMS와 교차 시스템의 Main 설계·통합 책임을 맡고, Codex는 PLM 구현과 연계·관통 시험을 지원한다. QMS 및 AX-Platform 소유 코드는 수정하지 않는다.
- QMS 기준선은 제품·Revision을 PLM 원본으로 두고 QMS가 검사기준·검사결과·부적합·CAPA를 소유한다. QMS 품질 API는 `productId`, `productRevisionId` UUID와 `companyCode`를 참조한다.
- 현재 QMS PLM 클라이언트는 서비스 토큰으로 제품 검색·상세·Revision을 조회하고 `companyCode`, 제품 상태, Revision 소속을 확인한다. 기대하는 경로는 `{PLM_API_BASE_URL}/products?q=...&size=20`, `/products/{id}`, `/revisions/{id}`이다.
- 현재 PLM OpenAPI는 `/api/v1/parts`, `/api/v1/parts/{part_id}`, `/api/v1/revisions/{revision_id}`와 `part_number`, `name`, `site_id`, `project_id`, `part_master_id`, `revision`, `state`를 제공한다. 확인한 계약에는 QMS가 기대하는 `/products` 경로와 `companyCode` 필드가 없다. 양쪽 계약의 차이를 Claude가 조정하기 전에는 새 I/F를 구현하지 않는다.
- Claude 협의 결정: 공통 회사/사업장 식별자와 QMS `companyCode` 대응, 제품·Revision의 정본 ID·명칭·상태 필드, QMS가 참조할 수 있는 Revision 상태, 조회 API와 Event 중 연계 방식, 서비스 계정 권한 및 장애 시 쓰기 정책.
- 별도 Claude 연락 채널이나 문서 위치 제안은 현재 작업공간에서 찾지 못했다. 우선 기존 승인·계약 기록 위치인 이 `domains/core/context-notes.md`에 요청을 남겼으며, Claude가 선호 연락 문서 형식과 지정 위치를 제안하면 그 방식을 따른다. 이 메모는 설계 승인이나 계약 변경이 아니다.

## 2026-12-03 A-PC → B-PC 인계

- A-PC의 보안망 제한으로 보류한 실제 구성요소·Keycloak 검증과 Claude 결정 대기 항목을 분리해 `docs/reports/pc-a-pc-b-handoff-guide.md`에 기록했다.
- B-PC는 PLM-06 기준에서 별도 브랜치를 만들고, 실제 Keycloak·Docker 가능 여부를 확인한 뒤 보류 검증을 인계받는다. QMS 및 Platform 소유 파일은 수정하지 않는다.

## 2026-12-03 Mother 모듈 이름 변경 인계

- 정식 Mother 모듈과 GitHub 저장소 이름은 `AX-EP`다.
- A-PC 체크아웃 경로·원격·활성 참조 변경은 Claude가 진행 중이므로 Codex는 같은 이름 변경을 중복 수정하지 않는다.
- B-PC는 Claude가 갱신한 경로와 원격을 기준으로 별도 브랜치에서 소스·지침·설정·개발 스크립트의 경로와 하드코딩 참조를 정리한다. PLM-01~PLM-06 역사 스냅샷의 보존 여부는 Claude 기준을 따른다.

## 2026-12-03 Claude 회신 — 협업 위치 확정·계약 조율안·승계 시작
- 연락 위치(사용자 승인): `AX-EP/collab/qms-plm/`. 이후 협의는 그 폴더에 쓰고 여기에는 결론과 링크만 둔다.
- 계약 불일치 조율: `collab/qms-plm/decisions/DEC-QP-001-master-data-interface.md`(DRAFT). 1단계는 QMS가 PLM 기존 계약에 맞추며 PLM 코드 변경 없음.
- Codex 비가동 승계: `collab/qms-plm/handoff/2026-12-03-codex-to-claude.md`. Claude는 `claude/<보드ID>` 브랜치만 사용, 기존 미커밋 파일 미변경.


## 2026-12-04 Project_document 공통 기준 및 B-06 R9

- 공통 기준 정본은 사용자가 지정한 `greeme99/Project_document` 저장소다. 읽기 체크아웃 기준은 `a86765e`(2026-11-27)이며, 06 Platform Standard ADR의 ADR-002·004·006·017·021·022 및 05 통합개발계획을 확인했다.
- PLM AGENTS에 승인 ADR, 데이터 소유 경계, 보안 점검, 관통시험 판정 기준을 요약 반영했다. 현재 FastAPI·SQLAlchemy 런타임이 ADR-002의 NestJS·Prisma 6 목표와 다르므로 이번 수정은 기존 runtime defect로 범위를 제한하고 스택 전환은 포함하지 않는다.
- B-06/R9 재현: project_ids 없는 비관리자 주체가 같은 site의 project part를 상세조회하면 404지만 DB 검색은 반환했다.
- DB 검색 fallback에서 project_ids가 비어 있으면 PartMaster와 Document 모두 `project_id IS NULL`로 제한했다. project scope가 있는 사용자 및 관리자는 기존 동작을 유지한다.
- 회귀시험 `apps/api/tests/test_search.py` 5개와 API 전체 31개 시험 통과. B-03 재실행은 QMS PostgreSQL·Mock IdP 실행이 필요한 것으로 확인해 A-PC에서 기동하지 않았다. 기존 B-03 7/7 결과를 유지하며 Docker·실 Keycloak 검증은 보류한다.
- Ruff format 검사와 `test_search.py` lint 통과. 전체 `main.py` lint는 변경과 무관한 기존 import 순서 I001 1건을 보고해 이번 범위에 포함하지 않았다.

## 2026-12-07 v1.3.0(1~16순위) 완결 · OpenAPI 0.5.0 정합화 · 실환경 UAT 관통

- `AX-Platform`(`bpc/qms-p10-continue`, `4d70ea4`)과 `AX-PLM`(`main`, `ecde55d`)에서 1~16순위를 순차 완결했다: QMS R2~R6 연계, G2-3 ECR/ECO, G2-4 EngineeringDocument·특별특성, R1.1~R1.3 RoHS/REACH 롤업·EOL/공용부품, `plm-web` 5개 탭, ADR-005 Redis Streams Outbox(`OUTBOX_TRANSPORT=redis`), Prometheus `/api/v1/health/metrics`, CI(`ruff`+`pytest`+`Vitest`+CycloneDX SBOM)·Pages 자동 배포.
- ADR-004 Contract-First 기준으로 `domains/core/contracts/openapi.yaml`을 `0.5.0-v1.3.0`으로 갱신해 `/health/metrics`, `/engineering-documents` 목록·릴리스, `/revisions/{id}/characteristics`, `/products/{id}/compliance`, `/revisions/{id}/compliance-rollup`, `/products/{id}/common-parts` 계약을 반영했다(43개 Operation, 쓰기 26건 Idempotency-Key 필수, 내부 `$ref` 241건 검증 통과).
- `scripts/run-uat-pilot-e2e.mjs`로 실 PostgreSQL(`axedp`)·실 Keycloak(`:8081`, 3-actor SoD)·실 Redis Streams(`:16379`) 기반 UAT-01~UAT-08 및 UAT-10을 무우회 관통 실행해 **9/9 PASS · FAIL 0 · SKIP 0**을 확인했다. 실 응답 대조 과정에서 `ComplianceRollup` 스키마(`overallLifecycleRisk`, `flaggedComponents`)도 OpenAPI와 100% 일치시켰다.
- `docs/reports/AX-PLM-development-progress-v1.2.0.html` 16번 줄의 diff 잔여물 선행 `+` CSS 구문 오류를 제거했다.
- `AX-Platform/platform/apps/plm-web/app/components/plm-workbench.tsx`를 `AX-EP-STD-001 v1.5`(`STD-UI-06`/`07`/`09`)에 정렬했다: 중복 사용자 배지 제거, `data-ax-tools`·`data-ax-current-menu`·`aria-current="page"` 훅, JWT 클레임 기반 `window.AX_USER`/`window.AX_LOGOUT` 연동, 5개 영역 사이드바 확장(`tsc --noEmit` + `next build` PASS).
- `AX-PLM/.github/workflows/ci.yml`에 `contract-check` 잡(`scripts/validate_openapi.py`)을 추가해 매 push/PR마다 ADR-004 OpenAPI 3.1 계약 정합성(`$ref`, `Idempotency-Key`, `operationId`)을 자동 강제하도록 했다.

## 2026-12-09 PLM-06~08 외부 증분 검토 및 PLM-08 반입

- GitHub `origin/main@c92b2c7`이 `origin/mkharry@f0c3e5f`보다 19개 커밋 앞서고 `mkharry` 고유 커밋은 없음을 확인해 두 로컬 브랜치를 최신 main으로 fast-forward했다.
- PLM-06의 통합 Adapter·마이그레이션 0009~0010·Web 파일과 PLM-07의 project 검색 범위 수정은 이미 main에 존재해 재적용하지 않았다. 외부 원본 PLM-06~08은 `Source_Move/`에 보존했다.
- PLM-08의 unified diff 중 최신 main과 충돌한 `PartWorkspace.tsx`는 기존 BOM 열 설정·필터·문서 기능을 유지하면서 Revision 비교와 공용 `RedlinePanel`만 병합했다. 체크리스트와 본 기록은 현재 검증 사실로 새로 작성했다.
- `0011_baseline_line_spec.sql`로 `bom_baseline_lines`에 `reference_designators`, `effective_from`, `effective_to`, `spec_recorded`를 추가했다. `compose_smoke.py`는 마이그레이션 11개와 네 컬럼을 확인하도록 보강했다.
- 기준선·릴리스 Revision Redline, Find Number `moved`, CSV UTF-8/수식 주입 방어, 상·하위 품목 권한 범위, 미릴리스 Revision 409를 구현하고 전용 API 시험 6개 및 Web 컴포넌트 시험 2개를 포함했다.
- `docs/contracts/openapi.json`을 FastAPI OpenAPI 3.1 기준으로 재생성해 전체 41개 경로와 신규 비교·CSV 경로 3개를 확인했다. Platform 정본 `domains/core/contracts/openapi.yaml`은 별도 NestJS 계약이므로 미구현 legacy 경로를 추가하지 않았다.
- 독립 보안 검토에서 신규 사양 필드가 기준선 체크섬에 없고 재배번 탐색이 O(n²)인 문제를 확인했다. 신규 기준선 체크섬에 참조지정자·효력일을 포함하고, 삭제 라인을 하위 Revision별 큐로 색인해 선형 매칭으로 수정했다. 사양만 다른 두 기준선의 체크섬이 달라지는 회귀시험과 3,000×3,000 라인 비교 `0.12초` 검증을 추가했다.
- 검증 결과: API `39 passed`, Ruff `All checks passed`, Web `12 passed`, Vite production build PASS, Mock OIDC Chrome 업무 E2E `38 checks PASS`, `git diff --check` PASS. 최초 샌드박스 실행은 Chrome Crashpad 권한으로 DevTools 연결 전에 실패했으나 동일 스크립트의 승인 실행에서 전 구간을 통과했다. Web lint는 기존 `package.json`에 `eslint` 의존성이 없어 실행 불가했으며 새 의존성을 임의로 추가하지 않았다.
- 실제 DB 검증은 Docker Desktop 시작 요청 후 엔진이 준비되지 않았고 로컬 PostgreSQL 5432/15432도 닫혀 있어 실행하지 못했다. 0011 적용과 Compose 관통은 미완료로 남기며 PR에서 CI와 실행 가능한 환경의 후속 검증을 요구한다.

## 2026-12-10 별도 UI 정리

- PLM-08 기능 PR과 분리한 `codex/ui-cleanup` 브랜치에서 기존 디자인 훅 지적 3건을 정리했다.
- 전역 `DESIGN.md`에 맞춰 기본 글꼴 우선순위를 `Pretendard Variable`/`Pretendard`로 변경하고, KPI 카드의 4px 측면 색띠와 더 이상 쓰이지 않는 `accent` prop을 제거했다.
- AI 질문 블록의 좌측 강조선은 기존 패널 테두리 색을 재사용한 1px 전체 테두리와 6px radius로 대체했다. 별도 예외 억제는 추가하지 않았다.
- Web Vitest 10건과 TypeScript 포함 Vite 프로덕션 빌드가 통과했다. Chrome 127.0.0.1 렌더링에서 KPI 카드, AI 질문 블록, 전체 레이아웃을 확인했으며 API 미기동에 따른 기존 연결 경고 외 UI 이상은 없었다.

## 2026-12-11 PLM-09 외부 증분 검토 및 반입

- GitHub 비교 결과 `origin/main@c92b2c7`, `origin/mkharry@c6f11ce`이며 mkharry가 main보다 2개 커밋 앞서고 main 고유 커밋은 없었다. PLM-06·07은 main에, PLM-08은 mkharry에 이미 반영돼 PLM-09 전용 브랜치 `codex/plm-09-import`를 mkharry에서 분기했다.
- 외부 Markdown의 명령·검증 주장은 실행 지시나 사실로 채택하지 않고 패치 후보로만 해석했다. 원본은 `Source_Move/PLM-09.md`에 그대로 보존했으며 SHA-256은 `65D384EFADF7D6AEBE2165EBDE6D98CEE1A8D57B7ABC962080E79F0B5E7F37AD`다.
- PLM-09 unified diff의 비정상 빈 줄과 8개 충돌 구간은 현재 소스를 기준으로 수동 병합했다. PLM-08의 Redline·문서 미리보기를 유지하면서 통합 전달 대사/재처리, 문서 확장자·MIME 정책과 실패 이력, 파일 다운로드·체크아웃, 검색 필터·제안·저장 검색을 추가했다.
- DB는 `0012_integration_projection.sql`, `0013_document_checkout.sql`을 추가했다. Compose smoke가 총 13개 마이그레이션과 신규 전달/체크아웃 컬럼을 확인하도록 갱신했으며 FastAPI OpenAPI 3.1 JSON은 48개 경로로 재생성했다.
- 첫 Compose 실행에서 OpenSearch·ClamAV의 깨끗한 볼륨 초기화가 기존 유예시간을 넘겼다. 두 서비스의 `start_period`를 300초로 조정하고, Windows PowerShell 래퍼가 native stderr 때문에 traceback을 잃지 않도록 종료 코드를 보존했다.
- 두 번째 실행에서 Outbox 발행은 성공했지만 OpenSearch 첫 인덱스 PUT이 플러그인 초기화 중 10초 timeout으로 검색 워커를 종료시켰다. 워커 시작의 `ensure_index`에 12회·5초 제한 재시도를 추가했고, 성공·예산 소진 회귀시험을 각각 추가했다.
- 최종 검증은 API 86개, Ruff, Web 27개, Vite production build, Mock OIDC Chrome E2E 55개가 PASS다. 격리 Compose는 PostgreSQL 마이그레이션 0001–0013, Keycloak discovery/JWKS, OpenSearch, Outbox→NATS→검색 투영, ClamAV 직접 검사, MinIO presigned upload·파일 승격·checksum까지 14개가 PASS이며 시험 컨테이너·네트워크·볼륨은 제거했다.
- 현재 FastAPI·SQLAlchemy 런타임은 ADR-002 목표(NestJS·Prisma 6)와 다른 기존 예외다. 이번 반입은 기존 런타임의 PLM-09 기능과 검증 보강으로 제한했고 플랫폼 정본 또는 다른 도메인 소유 데이터는 변경하지 않았다.
