# MDM→PLM 제품원천 전환 설계안

| 항목 | 내용 |
|---|---|
| 상태 | Proposed / DGC Review Required |
| 대상 | MDM Item·EBOM 제품계열 원천 |
| 목표 Owner | PLM |
| 전환 원칙 | UUID·Event 호환 유지, Freeze 단독 전환, Dual Write 금지 |

## 1. 전환 범위

### PLM으로 원천 이관

- Item의 제품 식별·분류·기준 UOM.
- Item Revision·Drawing No·Spec.
- EBOM Header·Line·Version·유효기간.
- Product Lifecycle과 설계 Release 상태.

### MDM 또는 다른 Owner에 유지

- Partner와 역할은 MDM·ERP 정합 기준을 유지한다.
- 공통 UOM·Code Rule은 Platform MDM 책임을 유지한다.
- 발주속성·원가속성은 ERP, 제조속성은 MES가 유지한다.
- MBOM·Routing·작업장·설비는 MES가 유지한다.

## 2. ID와 계약 불변식

- `mdm.items.id`를 `plm.products.id`로 그대로 승계한다.
- Product Code를 재채번하지 않는다.
- `mdm.boms.id`는 이관 구조 추적을 위해 `legacy_mdm_bom_id`로 보존한다. PLM Structure ID는 새 UUID를 사용할 수 있으나 Mapping이 필수다.
- 기존 소비자가 사용하는 Product ID와 Event type을 변경하지 않는다.
- `com.ax.mdm.item.*`와 `com.ax.mdm.bom.released.v1` Payload의 필수 필드를 삭제·변경하지 않는다.
- Cutover 시 CloudEvents source만 MDM에서 PLM으로 전환한다.

## 3. Source-to-Target Mapping

| MDM Source | PLM Target | 변환 규칙 |
|---|---|---|
| `items.id` | `products.id` | UUID 그대로 승계 |
| `items.item_code` | `products.product_code` | 값 불변 |
| `items.item_name` | `products.product_name` | 값 불변 |
| `items.item_type` | `products.product_type` | 표준 5종 유지 |
| `items.base_uom` | `products.base_uom` | UOM 코드 유지 |
| `items.company_code` | `products.company_code` | 필수 유지 |
| `items.plant_code` | `products.plant_code` | 선택 유지, ERP 사업장 참조 |
| `items.revision` | `item_revisions.revision_code` | 최초 Revision 생성 |
| `items.spec` | `item_revisions.spec` | 최초 Revision Snapshot |
| `items.drawing_no` | `item_revisions.drawing_no` | 최초 Revision Snapshot |
| `items.status` | Product·Revision 상태 | ACTIVE는 RELEASED 후보, DRAFT는 DRAFT, INACTIVE·OBSOLETE는 Lifecycle 매핑 |
| `boms.id` | `product_structures.legacy_mdm_bom_id` | 추적키 보존 |
| `boms.parent_item_id` | Parent Product·Revision | Product ID 매핑 후 Current Revision 연결 |
| `boms.version` | `structure_version` | 문자열 유지 |
| `boms.effective_from/to` | 동일 | 날짜 유지 |
| `bom_lines.component_item_id` | Component Product | Product UUID 유지 |
| `bom_lines.quantity` | 동일 | Decimal(15,6) 문자열 정밀도 검증 |
| `bom_lines.scrap_rate` | 동일 | Decimal(5,4) 정밀도 검증 |

ACTIVE Item과 BOM을 자동 RELEASED로 확정하지 않는다. Shadow 이관 결과를 Product Owner가 검토하고 Release 후보 목록을 승인해야 한다.

## 4. 전환 단계

### T0. Profile

1. Item·BOM 건수와 상태 분포를 추출한다.
2. Code 중복, UOM 누락, 존재하지 않는 Component, 순환 BOM, 날짜 충돌을 검출한다.
3. Float·Decimal 변환 오차와 비정상 Scrap Rate를 식별한다.

완료 기준은 오류 유형별 건수와 업무 Owner 판정 Queue가 존재하는 것이다.

### T1. Shadow Mapping

1. PLM 격리 스키마에 Product·Revision·Structure를 적재한다.
2. MDM UUID와 Business Code를 고정한다.
3. PLM 운영 Event 발행과 소비자 호출은 비활성화한다.
4. Mapping Table과 원천 Row Checksum을 보존한다.

완료 기준은 MDM 운영 데이터와 PLM Shadow 데이터가 독립적으로 공존하고 Dual Write가 없는 것이다.

### T2. Dry Run·Reconciliation

1. 동일 Snapshot으로 최소 2회 Dry Run을 수행한다.
2. Item 건수·코드·상태·UOM·Revision·Drawing을 대사한다.
3. BOM Header·Line 건수와 Parent·Component·Quantity·Scrap Rate를 대사한다.
4. Where-used 결과를 샘플과 전체 집계로 비교한다.
5. 기존 `com.ax.mdm.*` Payload와 PLM 후보 Payload를 Contract Test한다.

완료 기준은 승인된 허용오차 내 대사와 미해결 Critical 오류 0건이다.

### T3. Freeze·Cutover

1. DGC가 Go/No-Go를 판정한다.
2. MDM 제품·EBOM 쓰기를 Freeze하고 마지막 변경 Sequence를 기록한다.
3. Delta를 PLM에 반영하고 최종 Reconciliation을 실행한다.
4. PLM 제품계열 쓰기를 활성화한다.
5. `com.ax.mdm.*` Event source를 PLM으로 전환한다.
6. MDM 제품·EBOM API는 읽기 전용 Projection으로 전환한다.

완료 기준은 단일 쓰기 Owner가 PLM이고 소비자 회귀 테스트가 통과한 상태다.

### T4. Stabilize

1. Event 지연·실패·DLQ와 소비자 오류를 집중 모니터링한다.
2. PLM↔MDM Projection을 일 단위로 대사한다.
3. Hypercare 종료 전 미해결 정합 오류 0건을 확인한다.

## 5. Reconciliation Rule

| Rule ID | 비교 | 합격 기준 |
|---|---|---|
| REC-PLM-001 | Item→Product 건수 | 제외 승인 건 외 100% |
| REC-PLM-002 | Product ID·Code | 100% 동일 |
| REC-PLM-003 | Type·UOM·Company | 100% 동일 |
| REC-PLM-004 | Revision·Drawing·Spec | 승인된 정제 건 외 100% |
| REC-PLM-005 | BOM Header·Line 건수 | 100% 동일 |
| REC-PLM-006 | Parent·Component 참조 | Missing 0건 |
| REC-PLM-007 | Quantity·Scrap Rate | Decimal 정규화 후 100% 동일 |
| REC-PLM-008 | 순환 BOM | 0건 |
| REC-PLM-009 | Event Payload | 필수 필드·값 100% 호환 |
| REC-PLM-010 | 소비자 Contract Test | 전체 통과 |

## 6. Go·No-Go

Go 조건.

- Critical 데이터 오류 0건.
- REC-PLM-001~010 통과.
- Freeze Owner와 시간창 승인.
- PLM·MDM·Event Bus·소비자 Rollback Runbook 검증.
- 업무 Owner와 DGC 승인.

No-Go 조건.

- ID 또는 Product Code가 변경되는 Mapping 존재.
- 순환 BOM 또는 Missing Component 미해소.
- 소비자 Event Contract 실패.
- Freeze 중 우회 쓰기 경로 존재.
- Rollback 검증 미완료.

## 7. Rollback

### Activation 전

PLM Shadow를 폐기 또는 격리하고 MDM을 계속 원본으로 사용한다. 운영 원본과 Event source를 변경하지 않았으므로 데이터 역이관은 필요 없다.

### Freeze 후 PLM 첫 운영 쓰기 전

PLM 쓰기를 비활성화하고 MDM Freeze를 해제한다. Event source를 MDM으로 유지하거나 원복하고 소비자 상태를 확인한다.

### PLM 첫 운영 쓰기 후

자동 Rollback을 금지한다. PLM 변경분을 Export하고 MDM 호환 형식으로 검증한 뒤 DGC 승인 하에 역이관한다. Event ID와 Business Key를 유지해 소비자 중복을 방지한다.

## 8. 증적

- Source Profile Report.
- Source-to-Target Mapping 승인본.
- Dry Run 1·2 결과와 오류 해소 기록.
- Reconciliation REC-PLM-001~010 결과.
- Freeze·Cutover 실행 로그.
- Event Contract·소비자 회귀 테스트 결과.
- Rollback 실행 결과.
- DGC Go·No-Go 승인 기록.

