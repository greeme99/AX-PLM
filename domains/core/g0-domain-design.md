# AX-PLM G0 도메인 설계안

| 항목 | 내용 |
|---|---|
| 상태 | Approved / Baselined for G1·G2 |
| 배포 방향 | 독립 Core Domain, Platform-Native |
| 코드 위치 | `AX-Platform/platform/apps/plm` |
| 논리 스키마 | `plm` |
| 핵심 Owner | 제품구조·Revision·설계변경·제품 Baseline |
| 결정 주체 | 사용자·Claude 주 책임자·프로젝트 책임자 |

## 1. Business Process

### Design-to-Release

제품·품목 초안 확인 → Revision 작성 → EBOM 구성 → 설계검토 → Release 요청 → 승인 → Product Baseline 확정 → MDM 중립 Event 발행.

### Change-to-Release

ECR 등록 → 영향대상 Snapshot → 영향분석 → ECR 승인 → ECO 전환 → 시행 Action 수행 → 새 Revision·EBOM 검증 → ECO 완료 승인 → 새 Baseline Release.

### R&D-NPI-to-PLM

R&D 과제·NPI 실행 → PLM Product·Revision·EBOM 조회 → 변경 필요 시 ECR 요청 → PLM 변경 통제 → Released Baseline Event 소비 → R&D NPI 후속 실행.

R&D는 과제·시험·기술문서·일정의 원본을 유지한다. PLM은 R&D 업무 ID와 필요한 Snapshot만 보존한다.

### MDM-to-PLM Transition

MDM 품목·EBOM 프로파일링 → UUID 고정 Mapping → Shadow 이관 → Dry Run·Reconciliation → 쓰기 Freeze → PLM 원본 활성화 → Event source 전환 → 소비자 회귀 검증.

## 2. Ubiquitous Language

| 용어 | 정의 |
|---|---|
| Product | 시장·설계 관점에서 Lifecycle을 관리하는 제품 또는 품목의 안정 식별자 |
| Product Code | 회사 경계에서 유일한 비즈니스 식별자 |
| Revision | Product의 승인 가능한 설계 Baseline 후보 또는 확정본 |
| Product Structure | 특정 Parent Revision을 기준으로 구성한 EBOM Version |
| EBOM | 설계 관점의 부품 구성과 수량 구조 |
| Baseline | Release 승인된 Revision·EBOM·문서 메타데이터 묶음 |
| ECR | 설계변경의 필요성과 영향을 검토하는 요청 |
| ECO | 승인된 설계변경을 시행하고 새 Baseline을 만드는 명령 |
| Impact Target | 변경 영향분석 시점에 고정한 Product·Revision·EBOM·문서·외부 참조 Snapshot |
| Where-used | 특정 Product 또는 Revision이 포함된 상위 Product Structure 목록 |
| Supersede | 새 Released Revision이 이전 Released Revision을 대체하는 전이 |
| NPI Execution | R&D가 소유하는 과제·시험·문서·일정 실행 |
| NPI Governance | PLM이 소유하는 Product Release Gate와 승인 Baseline 통제 |

## 3. Context Map

| Context | 관계 | PLM이 소비 | PLM이 제공 | 금지사항 |
|---|---|---|---|---|
| MDM | 과도기 Upstream→Cutover 후 PLM Projection | 기존 Item·EBOM·UUID | Product·EBOM 중립 Event | 동시 쓰기, ID 재발급 |
| R&D/NPI | Partnership | 과제·NPI·시험 식별자와 변경요청 | Released Product·Revision·EBOM·변경상태 | 과제·시험·문서 원본 복제·변경 |
| MES | Customer/Supplier | 제조가능성 Feedback·MBOM 상관키 | Released EBOM·Revision | MBOM·Routing·설비 변경 |
| ERP | Customer/Supplier | 회사·사업장·원가·구매 Extension 참조 | Active Product와 Revision | 발주·원가속성 변경 |
| PP/MRP | Downstream Consumer | 없음 | Released Product·EBOM | 계획 파라미터·계획결과 변경 |
| QMS | Partnership | 규정·품질 Feedback·NCR 참조 | Product·Revision·변경 Baseline | 검사·NCR·CAPA 판정 변경 |
| WMS | Downstream Consumer | 없음 | Active Product·UOM·Revision 참조 | 실물재고 변경 |
| IAM | Generic Upstream | JWT·역할·회사 Claim | 권한결정 감사 | 자체 사용자 원본 생성 |
| Platform Event Bus | Generic Upstream | 전달·재시도·DLQ | CloudEvents Outbox | 중앙 Catalog 직접 변경 |

## 4. Aggregate

### Product

안정 Product ID와 Code, 분류, 기준 UOM, Lifecycle 상태를 관리한다. MDM의 Item UUID를 Product ID로 승계한다.

주요 규칙.

- `companyCode + productCode`는 유일하다.
- Product ID는 Cutover 전후 변경하지 않는다.
- Released Revision이 있는 Product의 Code와 Item Type은 직접 변경하지 않고 ECO 영향분석을 거친다.
- OBSOLETE 전환은 활성 EBOM과 미완료 Engineering Change 참조를 검사한다.

### ItemRevision

Product의 설계속성, 도면번호, Spec, Release 상태와 유효기간을 관리한다.

후보 상태.

`DRAFT → IN_REVIEW → RELEASED → SUPERSEDED`

`DRAFT`와 `IN_REVIEW`는 `CANCELLED`로 종료할 수 있다.

주요 규칙.

- `productId + revisionCode`는 유일하다.
- RELEASED Revision은 불변이며 수정 요청은 새 Revision과 ECO를 생성한다.
- 같은 Product에서 하나의 Revision만 기본 Current Baseline이 될 수 있다.
- Supersede 시점은 새 Revision Release와 같은 트랜잭션에서 기록한다.

### ProductStructure

특정 Parent Revision의 EBOM Version과 Line을 관리한다.

후보 상태.

`DRAFT → IN_REVIEW → RELEASED → SUPERSEDED`

주요 규칙.

- `parentRevisionId + structureVersion`은 유일하다.
- RELEASED 구조는 불변이다.
- Line은 Component Product와 선택적 Component Revision Baseline을 참조한다.
- Parent와 Component 사이 직접·간접 순환을 금지한다.
- 같은 구조 안 Sequence와 Line ID는 유일하다.
- 수량은 Decimal(15,6), Scrap Rate는 Decimal(5,4)를 유지한다.
- 유효기간이 겹치는 Current Released 구조를 허용하지 않는다.

### EngineeringChange

ECR 검토와 ECO 시행을 하나의 변경 추적 경계에서 관리한다. ECR 승인 후 ECO 시행계획을 연결하며 이력은 분리 보존한다.

ECR 후보 상태.

`DRAFT → SUBMITTED → IMPACT_ANALYSIS → APPROVED → CONVERTED`

`SUBMITTED` 또는 `IMPACT_ANALYSIS`는 `REJECTED`로 종료할 수 있다.

ECO 후보 상태.

`DRAFT → SUBMITTED → APPROVED → IN_IMPLEMENTATION → COMPLETED`

`DRAFT` 또는 `SUBMITTED`는 `CANCELLED`로 종료할 수 있다.

주요 규칙.

- ECR 제출 시 Impact Target Snapshot을 고정한다.
- ECR 승인 없이 ECO를 승인할 수 없다.
- ECO 승인 전에 시행 Action, 책임자, 목표일, 대상 Revision을 지정한다.
- 승인자와 요청자는 분리한다. 예외는 별도 업무정책 승인 없이는 허용하지 않는다.
- COMPLETED는 모든 필수 Action 완료와 새 Baseline 검증 후에만 가능하다.
- Baseline Release, 이전 Revision Supersede, Outbox, 감사로그를 원자적으로 기록한다.

### EngineeringDocument

설계문서 메타데이터, 외부 저장소 URI, Checksum, Revision 연결과 승인상태를 관리한다.

주요 규칙.

- 파일 Blob은 PLM DB에 저장하지 않는다.
- Released Baseline에 포함된 문서 URI·Checksum·Revision은 불변이다.
- 기술문서 본문과 R&D 문서 Workflow는 R&D가 소유하며 PLM은 Baseline 참조만 관리한다.

## 5. 권한과 직무분리

| 역할 | 권한 |
|---|---|
| `plm:viewer` | Released Product·Revision·EBOM·변경상태 조회 |
| `plm:engineer` | Draft Product·Revision·EBOM·ECR 작성과 수정 |
| `plm:reviewer` | 설계검토·영향분석 의견·Review 완료 |
| `plm:approver` | Revision·EBOM·ECR·ECO 승인 또는 반려 |
| `plm:admin` | 분류·정책·권한설정과 운영관리 |
| `platform:auditor` | 읽기와 감사조회만 가능 |

승인자는 자신이 요청한 ECR·ECO를 최종 승인할 수 없다. 회사 Claim이 다른 데이터는 목록에서 제외하고 직접 접근은 404로 은닉한다.

## 6. 데이터 모델 후보

| Entity | 핵심 키·필드 |
|---|---|
| `products` | id=MDM Item UUID, company_code, product_code, type, base_uom, lifecycle_status, version |
| `item_revisions` | id, product_id, revision_code, spec, drawing_no, status, effective_from/to, released_at/by |
| `product_structures` | id, parent_revision_id, structure_version, status, effective_from/to |
| `product_structure_lines` | id, structure_id, sequence, component_product_id, component_revision_id, quantity, scrap_rate |
| `engineering_changes` | id, change_no, type, status, title, reason, priority, requested_by, approved_by, source_ref |
| `change_impacts` | id, change_id, target_type, target_id, snapshot, impact_type, disposition |
| `change_actions` | id, change_id, action_type, owner_id, due_at, status, result_ref |
| `engineering_documents` | id, document_no, revision, title, storage_uri, checksum, status |
| `baseline_documents` | baseline_type, baseline_id, document_id |
| `idempotency_records` | company_code, key, request_hash, status, response_status/body |
| `processed_events` | event_id, type, source, business_key, payload_hash, processed_at |
| `outbox` | CloudEvents Envelope, payload, attempts, published_at |
| `audit_logs` | actor, roles, action, resource, company_code, trace_id, before/after, occurred_at |

외부 도메인 ID는 문자열·UUID 값으로만 보존하고 DB Foreign Key를 만들지 않는다.

## 7. 불변식과 실패 처리

- 모든 쓰기는 Idempotency-Key와 회사 경계를 검증한다.
- 같은 Key·같은 Body는 기존 응답을 재생하고 같은 Key·다른 Body는 409를 반환한다.
- 같은 Event ID·Business Key·Payload Hash는 한 번만 처리한다.
- 낙관적 Version 충돌은 409와 재조회 요구로 반환한다.
- 승인·Release 트랜잭션은 상태변경, Baseline, Outbox, 감사로그를 원자 처리한다.
- 외부 Event 발행 실패는 Outbox 재시도로 복구하고 승인 트랜잭션을 되돌리지 않는다.
- 외부 저장소 장애 시 새 문서 Baseline Release를 보류하고 기존 Released Baseline은 유지한다.
- 순환 BOM 또는 유효기간 충돌은 409로 차단한다.

## 8. 보안·감사

- OIDC JWT의 subject, role, company_code를 신뢰 원천으로 사용한다.
- 자체 사용자·조직 테이블을 만들지 않는다.
- Product Release, Revision Supersede, ECR·ECO 승인·반려·완료, 권한거부를 감사한다.
- 감사로그는 actor, roles, company, action, resource, reason, Trace ID, before·after를 보존한다.
- 설계도면과 기술자료는 민감도 등급을 적용하고 조회·다운로드를 별도 감사한다.

## 9. G1 착수 조건

- 본 Aggregate·상태전이·직무분리 승인.
- MDM→PLM 전환과 ID 승계 계획 승인.
- OpenAPI와 Event·R&D NPI 계약 후보 검토 완료.
- Engineering Document 저장소 책임과 URI·Checksum 정책 승인.
- 사용자·Claude의 G0 최종 승인.
