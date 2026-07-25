# AX-PLM G2-2 EBOM 개발계획

구현 상태는 Implemented / Validated다.

2026-07-18 프로젝트 책임자인 사용자가 DEC-PLM-G2-201~204 권고안을 승인했다. Claude는 토큰 부족으로 비가동 중이므로 사용자 승인 기준으로 착수하고 구현·검증 결과를 `context-notes.md`에 남겨 복귀 시 검토받는다.

## 목표

특정 Parent Revision의 EBOM Header·Line을 작성·검토·Release하고 순환·유효기간·Component Revision 정합성을 보장한다. G3 Cutover 전 Event는 Shadow Outbox에만 기록한다.

## 범위

### 포함

- ProductStructure Version과 Line 전체 교체 방식의 Draft 작성·수정.
- 제출·Reviewer 검토·Approver Release와 감사 증적.
- 직접·간접 순환, Sequence 중복, 수량·Scrap Rate 정밀도 검증.
- Released 구조 불변, 이전 Current 구조 Supersede, 유효기간 정합성.
- Component Product·Revision 검증과 Where-used.
- `com.ax.mdm.bom.released.v1` 호환 Shadow Event.

### 제외

- MBOM·Routing·작업장·설비.
- Variant·Option·Configuration Rule Engine.
- ECR·ECO와 문서 Baseline.
- 실제 Broker 발행과 중앙 Event Catalog 변경.
- MDM Cutover와 운영 Event source 전환.

## 최소 데이터 모델

| 모델 | 핵심 필드·제약 |
|---|---|
| ProductStructure | UUID, parentRevisionId, structureVersion, 상태, 유효기간, 작성·제출·Review·Release 증적, previousStructureId, version |
| ProductStructureLine | UUID, structureId, sequence unique, componentProductId, componentRevisionId, quantity Decimal(15,6), scrapRate Decimal(5,4), note |

ProductStructure와 Line은 PLM 내부 FK를 사용한다. MES MBOM·Routing 등 외부 도메인에는 FK와 직접 쓰기를 만들지 않는다.

## API 기준

기존 OpenAPI의 다음 Operation을 구현한다.

- `listRevisionStructures`, `createRevisionStructure`.
- `getStructure`, `updateStructure`, `releaseStructure`.
- 승인된 식별자로 보완한 `getWhereUsed`.

제출·Review 증적 Operation은 승인 후 Contract에 추가한다.

## 구현 전 결정 요청

### DEC-PLM-G2-201. Structure Lifecycle 증적

권고안은 `POST /structures/{id}/submit`과 `POST /structures/{id}/review`를 추가하는 방식이다. Engineer가 제출하고 작성자·제출자와 다른 Reviewer가 완료 증적을 남기며, 세 역할과 다른 Approver만 Release한다. 상태 Enum은 `DRAFT → IN_REVIEW → RELEASED → SUPERSEDED`를 유지한다.

### DEC-PLM-G2-202. Parent Revision과 EBOM Release 순서

권고안은 EBOM을 Parent Revision이 `IN_REVIEW`일 때만 Release하고, Parent Revision Release 이후에는 Structure 생성·수정·Release를 금지하는 방식이다. Revision Release 시 연결된 Structure가 있으면 정확히 하나가 RELEASED여야 하며 그 시점에 BOM Shadow Event를 함께 Outbox에 기록한다. EBOM이 없는 Leaf Revision은 Release를 허용한다.

### DEC-PLM-G2-203. Component Revision 고정

권고안은 Draft Line에서 `componentRevisionId` 생략을 허용하되 Structure Release 시 Component Product의 Current RELEASED Revision으로 고정하는 방식이다. 명시한 Revision은 같은 Component Product의 RELEASED 상태여야 한다. Current Released Revision이 없으면 Release를 409로 차단한다.

### DEC-PLM-G2-204. Where-used 식별자

권고안은 기존 `/structures/{id}/where-used`를 `/products/{id}/where-used`로 정정하는 방식이다. Line의 `componentProductId`를 기준으로 회사 경계 안의 상위 Product·Revision·Structure 경로를 반환하며 다른 회사 데이터는 제외한다.

## 주요 불변식

1. `parentRevisionId + structureVersion`은 유일하다.
2. Structure 안의 Sequence는 유일하고 같은 Component의 다른 Sequence 사용은 허용한다.
3. Quantity는 0보다 크고 Decimal(15,6)을 유지한다.
4. Scrap Rate는 0 이상 1 이하 Decimal(5,4)을 유지한다.
5. Parent Product가 자신을 직접·간접 Component로 포함할 수 없다.
6. effectiveTo는 effectiveFrom보다 빠를 수 없다.
7. Released Structure는 상태 Supersede 외에 수정하지 않는다.
8. Parent Revision Release 후 Structure 변경을 금지한다.

## 완료 조건

1. 회사가 다른 Structure 직접 접근은 404다.
2. 순환·Sequence 중복·Component Revision 불일치는 409다.
3. 작성자·제출자·Reviewer·Approver 직무분리가 적용된다.
4. Released 구조 수정은 409다.
5. Revision Release와 BOM Shadow Event는 같은 Transaction에 기록된다.
6. Where-used는 회사 경계 안의 모든 상위 경로를 반환한다.
7. Prisma Validate, 타입체크, 테스트, 빌드와 WMS 비간섭 검증이 통과한다.
