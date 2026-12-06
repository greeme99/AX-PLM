# AX-PLM G2-3 Engineering Change (ECR/ECO) 개발계획 및 검증 요약

구현 상태는 **Implemented / Validated**다 (2026-12-06 사용자 지시로 1순위 QMS 연계 2단계와 함께 순차 구현·검증).

## 목표

ECR(영향분석·승인·반려) → ECO 전환 → 시행 Action 추적 → ECO 완료 시 신규 Revision·EBOM Baseline의 원자적 릴리즈와 중앙 Event Catalog 기반 Outbox 발행을 구현해 Design-to-Release 및 Change-to-Release 주기를 완결한다. 아울러 G2-3 참조 검사(활성 EBOM·미완료 ECR/ECO)를 연동해 `Product.OBSOLETE` 전이를 활성화한다.

## 구현 범위

- **Schema & Migration (`006_engineering_change.sql`):** `plm.engineering_changes`, `plm.change_impacts`, `plm.change_actions` 및 8개 Enum.
- **정책 & 직무분리 (`engineering-change.policy.ts`):**
  - ECR: `DRAFT → SUBMITTED → IMPACT_ANALYSIS → APPROVED → CONVERTED` (`REJECTED` 분기).
  - ECO: `DRAFT → SUBMITTED → APPROVED → IN_IMPLEMENTATION → COMPLETED` (`CANCELLED`/`REJECTED` 분기), 승인된 `parentEcrId` 필수.
  - SoD(403): 요청자(`requestedBy`)·제출자(`submittedBy`)는 승인·반려·완료 불가.
  - 완료 조건: 취소 제외 모든 Action `COMPLETED`, 대상 Revision 1건 이상 지정, 단일 트랜잭션으로 Structure·Revision 릴리즈, 이전 Revision `SUPERSEDED`, `Product.currentRevisionId` 갱신, 감사로그 및 Outbox(`com.ax.plm.revision.released.v1`, `com.ax.plm.engineering-change.completed.v1`) 기록.
- **Product `OBSOLETE` 활성화:** `ACTIVE`/`INACTIVE → OBSOLETE` 전이 시 활성 EBOM 라인과 미완료 ECR/ECO Impact 참조를 검사해 존재 시 409 차단.
- **Web Workbench (`apps/plm-web`):** `제품·Revision`(유효일자 `asOf`·제품군 필터), `EBOM·Where-used`, `ECR/ECO 변경관리` 3탭 워크플로우 확장.

## 검증 결과 (2026-12-06)

1. `apps/plm`: `prisma generate`, `prisma validate`, `tsc --noEmit`, `npm test` — **59/59 PASS · FAIL 0 · SKIP 0**.
2. `apps/plm-web`: `tsc --noEmit`, `next build` (Turbopack) — **PASS**.
3. 실 Keycloak(`:8081`) + 실 PostgreSQL(`axedp`) + OIDC PLM API 무우회 E2E (`collab/qms-plm/tests/h08-g23-real-keycloak-e2e.mjs`) — **7/7 PASS · FAIL 0 · SKIP 0**.
4. `plm.outbox` 적재 확인: `com.ax.plm.engineering-change.approved.v1`(2), `com.ax.plm.engineering-change.completed.v1`(1), `com.ax.plm.revision.released.v1`(3).
