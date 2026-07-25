# AX-PLM G2-1 Product·Revision 검증 증적

## 구현 범위

- Product 생성·목록·상세·낙관적 Version 수정.
- Revision 생성·목록·상세·Draft 수정·검토 제출.
- Reviewer 완료 증적과 Approver Release.
- 회사 경계, 직무분리, Supersede, 감사, Shadow Outbox.

## 계약·데이터 검증

| 검증 | 결과 |
|---|---|
| OpenAPI YAML 파싱 | 통과 |
| OpenAPI Operation | 30개 확인 |
| 내부 Reference | 170개 해소 |
| 쓰기 Idempotency-Key | 19개 전부 확인 |
| Review 보완 Operation | `reviewRevision` 확인 |
| Prisma Generate·Validate | 통과 |
| Product 회사+Code Unique | 확인 |
| Revision Product+Code Unique | 확인 |
| PLM Prisma Client 격리 | 유지 |

## 실행 검증

| 검증 | 결과 |
|---|---|
| TypeScript 타입체크 | 통과 |
| Node 테스트 | 23건 통과, 실패 0건 |
| NestJS 빌드 | 통과 |
| WMS 비간섭 타입체크 | 통과 |
| 학습루프 구조 검증 | 통과 |

테스트는 Product 상태전이, OBSOLETE 보류, Released 불변, 유효일자, 작성자·제출자·Reviewer·Approver 분리, 제출 증적, 회사 경계 404, If-Match-Version 멱등성 Hash, Release Transaction의 Product Current·감사·Shadow Event를 포함한다.

## 비포함 확인

- EBOM·Where-used 모델과 API를 추가하지 않았다.
- ECR·ECO·Engineering Document를 추가하지 않았다.
- 실제 Broker Adapter와 외부 Event 전송을 추가하지 않았다.
- 중앙 `packages`와 WMS·ERP 소스를 수정하지 않았다.
- DB Migration 적용과 실제 PostgreSQL 통합시험은 수행하지 않았다.
