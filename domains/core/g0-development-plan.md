# AX-PLM 개발계획 초안

## 문서 상태

| 항목 | 내용 |
|---|---|
| 상태 | G0 Approved / G1 Complete |
| 작성일 | 2026-07-18 |
| 구현 상태 | G1 공통 골격 검수 통과, G2-1 계획 |
| 승인 주체 | 사용자·Claude 주 책임자·프로젝트 책임자 |
| 기준 문서 | 05 통합개발계획, 06 Approved ADR, 07 MDM 모델설계서, 04 구축방법론 §27·§39·§42 |

사용자와 Claude가 2026-07-18 코드 배치, 1차 MVP 범위, NPI Governance 경계를 승인했다. G0 상세설계 산출물이 승인되기 전에는 제품 코드를 구현하지 않는다.

## 1. 목표

AX-PLM을 독립 Core Domain이자 Platform-Native 시스템으로 구축한다. 제품구조, Revision, 설계변경의 단일 원본을 제공하고 R&D·ERP·MES·PP/MRP·QMS가 PLM DB를 직접 읽지 않고 승인된 API와 Event로 동일한 제품 정의를 소비하게 한다.

첫 릴리스의 핵심 업무 흐름은 Design-to-Release로 한정한다.

1. 품목·제품 초안을 등록한다.
2. Revision과 EBOM을 설계한다.
3. ECR을 등록하고 영향도를 검토한다.
4. ECO를 승인하고 변경 작업을 시행한다.
5. 새 Revision과 EBOM을 Release한다.
6. MDM 중립 Event 계약으로 소비 시스템에 배포한다.

## 2. 확정된 소유권 기준선

| 데이터·업무 | 원본 Owner | PLM 처리 |
|---|---|---|
| 제품구조·EBOM | PLM | 원본 관리 |
| 품목 Revision·도면 번호 | PLM | 원본 관리 |
| ECR·ECO·변경 영향·시행 이력 | PLM | 원본 관리 |
| Product Master·Portfolio | PLM | 단계별 원본 전환 대상 |
| R&D 과제·시험·기술문서·NPI 실행 | R&D | 참조와 상태 소비 |
| NPI 제품 Release Gate | 협의 필요 | PLM Governance와 R&D 실행 경계 확정 필요 |
| MBOM·Routing·작업장·설비 | MES | PLM EBOM 제공, 원본 변경 금지 |
| 발주속성·원가속성 | ERP | 품목 ID 참조만 제공 |
| 실물재고 | WMS | 품목 ID 참조만 제공 |
| 검사·NCR·CAPA | QMS | 제품·Revision 참조 제공 |

## 3. 1차 MVP 권고 범위

### 포함

- Product·Item Core 조회와 신규 원천 등록.
- Item Revision 생성, 비교, Release, Supersede.
- EBOM Header·Line·Version·유효기간 관리.
- Where-used와 Revision·BOM 비교.
- ECR 등록, 영향분석, 검토, 승인 또는 반려.
- ECO 승인, 시행 Action 추적, Release 연결.
- Engineering Document 메타데이터와 Revision 연결.
- R&D NPI가 PLM 제품·Revision·EBOM을 조회하는 계약.
- OIDC·RBAC, 회사 경계, 감사로그, 요청 멱등성, Transactional Outbox.
- MDM→PLM 원천 전환을 위한 Mapping·Dry Run·Reconciliation 도구와 증적.

### 제외

- R&D 과제·시험·기술문서 본문·NPI 작업 실행.
- MES MBOM·Routing 편집.
- CAD 저작도구와 PDM Vault 자체 구현.
- Variant Configurator와 복잡한 Configuration Rule 엔진.
- Compliance 규칙 엔진과 규제기관 제출 자동화.
- 공급사 협업 Portal과 외부 공개.
- AI 자동 승인과 무인 설계변경.

제외 항목은 G1 성공 이후 별도 Backlog와 ADR로 재평가한다.

## 4. 목표 배치와 기술 기준

### 권고 배치

- 설계·승인·계약 산출물은 `AX-PLM/domains/core`에 둔다.
- 제품 코드는 Platform-Native 원칙에 따라 `AX-Platform/platform/apps/plm`에 둔다.
- 논리 PostgreSQL 스키마는 `plm`으로 분리한다.
- 중앙 `AX-Platform/platform/packages`는 PLM 과제에서 직접 수정하지 않는다.
- 공통 계약 변경은 Platform Team Backlog와 승인 절차로 전달한다.

코드 배치는 WMS의 승인 패턴과 일치하지만 PLM 전용 ADR이 아직 없으므로 사용자·Claude 승인 후 확정한다.

### 표준

- Backend는 NestJS + Prisma 6 + PostgreSQL을 사용한다.
- Frontend는 Unified Portal Shell 기준 Next.js LTS + React 19 + TypeScript strict + Tailwind를 사용한다.
- API는 OpenAPI 3.1, `/api/v1`, RFC 9457, 쓰기 `Idempotency-Key`를 적용한다.
- Event는 CloudEvents 1.0, Transactional Outbox, at-least-once, 멱등 소비를 적용한다.
- 인증은 OIDC/Keycloak과 `@ax/auth`를 사용하며 자체 사용자 테이블을 만들지 않는다.

## 5. 도메인 모델 후보

G0에서 다음 Aggregate 후보를 업무 Owner와 검증한다.

| Aggregate | 핵심 책임 | 주요 불변식 후보 |
|---|---|---|
| Product | 제품 식별과 Lifecycle | 회사 경계 내 코드 유일, Release 후 식별정보 직접 변경 금지 |
| ItemRevision | 설계 Revision과 Release | 같은 품목의 Revision 유일, Released Revision 불변 |
| ProductStructure | EBOM Version과 Line | 순환 BOM 금지, 유효기간 중복 금지, Decimal 정밀도 유지 |
| EngineeringChange | ECR→ECO→시행→완료 | 승인 없는 ECO 시행 금지, 영향 대상 Snapshot 보존 |
| EngineeringDocument | 설계문서 메타데이터 | 파일 Blob 대신 저장소 참조, Revision과 승인 이력 보존 |

상태전이와 승인권자는 G0 업무 워크숍에서 확정한다. 후보 상태를 코드에 먼저 고정하지 않는다.

## 6. API·Event 전략

### 호환 유지 계약

- `com.ax.mdm.item.created.v1`
- `com.ax.mdm.item.updated.v1`
- `com.ax.mdm.item.deactivated.v1`
- `com.ax.mdm.bom.released.v1`

P3 원천 전환 후에도 Event type과 Payload 호환성을 유지하고 CloudEvents `source`만 MDM에서 PLM으로 전환하는 방향을 따른다. ID 재발급을 금지하고 기존 MDM UUID를 승계한다.

### 신규 계약 후보

- `com.ax.plm.revision.released.v1`
- `com.ax.plm.engineering-change.approved.v1`
- `com.ax.plm.engineering-change.completed.v1`

신규 Event는 G0 계약 검토 후 Platform Team이 중앙 Event Catalog에 등록한다. PLM 과제에서 `event-schema`를 직접 수정하지 않는다.

### R&D 연계 후보

- R&D는 PLM 제품·Revision·EBOM·변경상태를 조회하거나 Event로 소비한다.
- R&D NPI에서 설계변경이 필요하면 PLM ECR 생성 명령을 호출하고 R&D 업무 ID를 상관키로 전달한다.
- PLM은 R&D 과제·시험·기술문서 원본을 복제하지 않고 식별자와 Snapshot만 보존한다.

## 7. 단계별 실행계획

G1·G2 개발 중 운영 원본은 MDM에 유지한다. PLM은 격리된 Shadow 데이터와 Mock 소비자로 기능을 검증하고 G3 Cutover 승인 전에는 운영 `com.ax.mdm.*` Event의 발행 source가 되거나 MDM 제품계열 쓰기를 차단하지 않는다. 이를 통해 개발 기간의 Dual Write를 방지한다.

### G0. Business·Architecture 승인

1. Idea-to-Portfolio·Requirement-to-Product·Design-to-Release·Concept-to-Launch 프로세스를 연결한다.
2. PLM·R&D·MDM·MES·ERP·QMS Context Map과 데이터 소유권을 확정한다.
3. Aggregate, 상태전이, 권한, 불변식을 정의한다.
4. MDM→PLM Source-to-Target Mapping과 Cutover 전략을 정의한다.
5. OpenAPI·Event·R&D 연계 계약 후보를 작성한다.
6. 코드 위치와 MVP 범위를 ADR로 승인한다.

완료 기준은 G0 승인 문서와 미결 질문 0건이다.

### G1. Platform-Native 골격

1. 승인된 경로에 NestJS 앱과 `plm` 스키마를 구성한다.
2. OIDC·RBAC, RFC 9457, DB 요청 멱등성, 감사로그, Outbox를 구성한다.
3. Health·Liveness·Readiness와 환경설정 검증을 구성한다.
4. Prisma 검증, 타입체크, 계약 테스트, 빌드를 수행한다.

완료 기준은 업무 기능을 넣기 전 공통 불변식과 운영 골격의 검증 통과다.

### G2-1. Product·Revision 수직기능

1. Product와 ItemRevision 생성·조회·상태전이를 구현한다.
2. Released Revision 불변성과 회사 경계를 검증한다.
3. 품목 Event 호환 Outbox를 Shadow Transport와 Mock 소비자에 연결한다.

### G2-2. EBOM 수직기능

1. EBOM Version·Line·유효기간·Where-used를 구현한다.
2. 순환 BOM, 중복 Line, 유효기간 충돌을 차단한다.
3. BOM Release Event와 소비자 계약 테스트를 Shadow Transport에서 연결한다.

### G2-3. ECR·ECO 수직기능

1. ECR 등록과 영향대상 Snapshot을 구현한다.
2. 검토·승인·반려와 권한 분리를 구현한다.
3. ECO 시행 Action과 새 Revision·EBOM Release를 원자적으로 연결한다.
4. 승인·시행·완료 감사 증적을 남긴다.

### G2-4. R&D NPI 연계

1. R&D 조회와 ECR 생성 계약을 Mock으로 검증한다.
2. 상관키, 재전송 멱등성, 실패 재처리를 검증한다.
3. R&D 원본 데이터 무복제와 무수정을 검증한다.

### G3. MDM→PLM 원천 전환

1. 기존 MDM 품목·EBOM을 프로파일링하고 ID를 고정한다.
2. Source-to-Target Mapping과 데이터 품질 오류를 정리한다.
3. Dry Run을 반복하고 건수·속성·BOM 수량·참조 무결성을 대사한다.
4. Freeze 후 PLM 쓰기를 활성화하고 MDM 제품계열 쓰기를 차단한다.
5. Event source 전환과 소비자 회귀 테스트를 수행한다.
6. Rollback 절차를 실행 검증한다.

### G4. Gate 6·운영 준비

1. Unit·Domain·Contract·Integration·Process Scenario 테스트를 통과한다.
2. 성능·보안·회사경계·감사·가용성 기준을 통과한다.
3. 데이터 이행과 Rollback 증적을 승인받는다.
4. Design-to-Release와 R&D NPI 연계 E2E를 통과한다.
5. 운영 Runbook·모니터링·지원체계를 준비한다.

## 8. 검증 전략

| 검증 영역 | 최소 증적 |
|---|---|
| Domain | 상태전이·불변식·권한 Decision Table 테스트 |
| API | OpenAPI 파싱, Contract Test, RFC 9457, 멱등 재전송 |
| Event | CloudEvents Envelope, Payload 호환, Outbox 재처리, 중복 소비 |
| Data | 순환 BOM·유효기간·Revision 유일성, 회사 경계 |
| Security | 무토큰 401, 권한 부족 403, 승인자 분리, 감사로그 |
| Migration | ID 불변, 건수·속성·BOM 수량 대사, Dry Run·Rollback |
| E2E | ECR→ECO→Revision·EBOM Release→R&D·MES 소비 |
| Operations | Health·Readiness, Outbox 적체, 로그·Trace ID |

## 9. 주요 위험과 대응

| 위험 | 영향 | 대응 |
|---|---|---|
| R&D의 기존 BOM·ECR/ECO와 중복 | 이중 원본 | R&D 기능을 요청·Projection·비교 UI로 정합화하고 원본 쓰기 금지 |
| MDM과 PLM 동시 쓰기 | 데이터 분기 | Freeze 단독 전환과 단일 쓰기 Owner Gate 적용 |
| 기존 소비자 Event 계약 변경 | MES·WMS·ERP 장애 | UUID와 `com.ax.mdm.*` 호환 유지, source만 전환 |
| Product·Item·Revision 개념 혼재 | 모델 재작업 | G0 Ubiquitous Language와 Aggregate 승인 선행 |
| CAD·문서 저장 범위 팽창 | 일정 지연 | 1차는 메타데이터와 외부 저장소 참조만 포함 |
| 중앙 패키지 직접 변경 | 플랫폼 충돌 | 계약 변경은 Platform Team Backlog로만 전달 |

## 10. 사용자 협의·승인 요청

### 결정 1. 제품 코드 배치

권고안은 `AX-Platform/platform/apps/plm`에 제품 코드를 두고 `AX-PLM`에는 설계·계약·증적을 유지하는 방식이다. WMS와 동일한 Platform-Native 패턴이며 별도 이관 부채가 없다.

대안은 초기 코드를 `AX-PLM`에 두는 방식이지만 플랫폼 모노레포로 다시 옮겨야 하므로 권고하지 않는다.

### 결정 2. 1차 MVP 범위

권고안은 Product·Revision·EBOM·ECR/ECO·Engineering Document 메타데이터·R&D NPI 연계를 한 릴리스에 포함하는 방식이다.

더 작은 대안은 Product·Revision·EBOM만 먼저 구현하고 ECR/ECO를 다음 릴리스로 분리하는 방식이다. 구현은 빠르지만 Design-to-Release가 완결되지 않는다.

### 결정 3. NPI Governance 경계

권고안은 R&D가 NPI Task·시험·문서·일정을 실행하고 PLM이 제품 Release Gate와 승인된 제품 Baseline을 소유하는 방식이다.

대안은 NPI Governance까지 전부 R&D가 소유하고 PLM은 제품 Baseline만 제공하는 방식이다. 이 경우 04 방법론 §27의 `NPI Governance` 소유 원칙에 대한 ADR 보완이 필요하다.

세 결정은 사용자·Claude가 2026-07-18 승인했다. 이 기준으로 G0 상세설계를 진행한다.
