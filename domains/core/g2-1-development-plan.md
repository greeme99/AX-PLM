# AX-PLM G2-1 Product·Revision 개발계획

구현 상태는 Completed / Evaluator Review Ready다.

## 목표

Product와 ItemRevision의 생성·조회·수정·검토·Release를 하나의 최소 수직기능으로 구현한다. G3 Cutover 전 운영 MDM은 그대로 유지하고 PLM 데이터와 Outbox는 Shadow 검증에만 사용한다.

## 범위

### 포함

- Product 생성·목록·상세·낙관적 Version 수정.
- ItemRevision 생성·목록·상세·Draft 수정·검토 제출.
- Reviewer 검토 완료 증적과 Approver Release.
- 이전 Current Revision의 원자적 Supersede.
- 회사 경계, 감사로그, 멱등성, Shadow Outbox.
- OpenAPI·Domain·Service 테스트.

### 제외

- EBOM과 Where-used.
- ECR·ECO와 Engineering Document.
- 실제 Event Broker 전송과 중앙 Event Catalog 변경.
- MDM 운영 쓰기 차단, Cutover, Dual Write.
- R&D 원본 데이터 저장.

## 최소 데이터 모델

| 모델 | 핵심 필드·제약 |
|---|---|
| Product | UUID, companyCode+productCode unique, Product Type, UOM, Lifecycle, currentRevisionId 값 참조, version |
| ItemRevision | UUID, productId FK, productId+revisionCode unique, 설계속성, 상태, 검토·Release 증적, supersedesRevisionId 값 참조, version |

Product와 Revision 사이만 같은 PLM Aggregate 경계의 FK를 사용한다. 외부 도메인 ID에는 FK를 만들지 않는다.

## API 기준

기존 `contracts/openapi.yaml`의 다음 Operation을 구현한다.

- `listProducts`, `createProduct`, `getProduct`, `updateProduct`.
- `listProductRevisions`, `createProductRevision`, `getRevision`, `updateRevision`.
- `submitRevision`, `releaseRevision`.

Reviewer 증적을 위한 최소 보완 Operation은 승인 후 OpenAPI에 추가한다.

## 구현 전 결정 요청

2026-07-18 사용자와 Claude가 DEC-PLM-G2-001~003 권고안을 승인하고 G2-1 구현 착수를 지시했다.

### DEC-PLM-G2-001. 업무 역할 연결

권고안은 `@ax/auth`의 `hasRole`을 사용해 `plm:engineer`, `plm:reviewer`, `plm:approver`를 정확 역할로 검사하는 방식이다. 공통 `viewer/operator/supervisor/admin` 계층은 운영·관리 호환용으로 유지하고 중앙 Package는 수정하지 않는다.

상태는 Approved다.

### DEC-PLM-G2-002. Revision Review 완료 증적

권고안은 `POST /revisions/{id}/review`를 추가하고 상태는 `IN_REVIEW`로 유지하면서 `reviewedBy`, `reviewedAt`, `reviewComment`를 기록하는 방식이다. Release는 Reviewer 증적이 있을 때만 `plm:approver`가 실행한다. 새 `REVIEWED` 상태를 추가하지 않아 승인된 상태 Enum을 유지한다.

상태는 Approved다.

### DEC-PLM-G2-003. Product Lifecycle 상태전이

권고안은 `DRAFT → ACTIVE`, `ACTIVE ↔ INACTIVE`, `INACTIVE → OBSOLETE`만 허용하고 `OBSOLETE`는 종료 상태로 두는 방식이다. 최초 Revision Release가 Product를 `ACTIVE`로 전환하며, `OBSOLETE` 전환은 G2-3 참조검사가 구현되기 전 비활성화한다.

상태는 Approved다.

## 완료 조건

1. 회사가 다른 Product 직접 접근은 404이며 목록에서 제외된다.
2. 같은 회사의 Product Code와 Product·Revision 조합 중복은 409다.
3. Version 불일치는 409다.
4. Released Revision 수정은 409다.
5. Reviewer 증적 없는 Release와 Approver 권한 없는 Release는 차단된다.
6. Release·이전 Revision Supersede·Product Current Revision·감사·Outbox가 원자 처리된다.
7. G3 전 Event는 Log-only Shadow에 남고 외부 발행 완료 처리되지 않는다.
8. Prisma Validate, 타입체크, 테스트, 빌드와 WMS 비간섭 검증이 통과한다.
