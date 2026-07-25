# AX-PLM G1 검증 증적

## 검증 대상

- 제품 코드 위치는 `AX-Platform/platform/apps/plm`이다.
- G1 범위는 공통 인프라 골격이며 Product·Revision·EBOM·ECR/ECO 업무 수직기능은 제외한다.
- 중앙 Platform Package와 Claude 소유 자산은 변경하지 않는다.

## 통과 결과

2026-07-18 다음 검증을 수행했다.

| 검증 | 결과 |
|---|---|
| Node 정적 경계 테스트 | 6건 통과, 실패 0건 |
| Prisma 모델 경계 | Outbox·ProcessedEvent·IdempotencyRecord·AuditLog 4개 확인 |
| Prisma 논리 스키마 | 4개 모델 모두 `plm` 확인 |
| SQL Migration 테이블 | 공통 인프라 4개 테이블 확인 |
| 업무 Aggregate 비포함 | Product·Revision·BOM·EngineeringChange 모델·모듈 없음 |
| Outbox 안전성 | Log-only, Broker 승인 전 `publishedAt` 갱신·HTTP 전송 없음 |
| 인증 안전성 | Production Dual Mode 차단, `plm` 역할 경계 확인 |
| Prisma Client 생성 | Prisma Client 6.19.3 생성 성공 |
| Prisma Validate | Schema 유효성 통과 |
| TypeScript 타입체크 | 오류 없이 통과 |
| 전체 PLM 테스트 | 10건 통과, 실패 0건 |
| NestJS 빌드 | 오류 없이 통과 |
| Prisma Client 격리 | `apps/plm/node_modules/.prisma-plm/client` 사용 확인 |
| WMS 비간섭 회귀검증 | WMS Prisma 재생성 후 타입체크 통과 |
| Workspace 의존성 복구 | 전체 10개 프로젝트 설치와 실행 도구 링크 복구 |

실행 명령은 다음과 같다.

```text
node --test tests/g1-boundary.test.mjs
ruby Prisma 정적 경계 검사
ruby SQL Migration 정적 경계 검사
```

## 완료 명령

- `pnpm --filter @ax/plm prisma:generate`
- `pnpm --filter @ax/plm prisma:validate`
- `pnpm --filter @ax/plm typecheck`
- `pnpm --filter @ax/plm test`
- `pnpm --filter @ax/plm build`

모든 PLM 명령이 종료 코드 0으로 통과했다. Prisma Validate에는 `.env.example`과 같은 로컬 검증용 `DATABASE_URL`을 주입했으며 실제 DB 연결이나 Migration 적용은 수행하지 않았다.

## Platform Team 후속 개선 항목

workspace 전체 의존성 설치와 실행 도구 링크 복구는 완료됐다. 교차 타입체크 중 WMS와 ERP가 기본 `@prisma/client` 생성 위치를 공유해 마지막으로 생성한 Domain Schema가 다른 앱 타입에 영향을 주는 기존 구조가 확인됐다. PLM은 앱 전용 Prisma Client로 격리해 이 충돌에 참여하지 않는다. ERP·WMS의 기존 구조는 Platform Team 소유이므로 수정하지 않았으며, 앱별 Prisma Client 출력 격리를 별도 개선 항목으로 전달해야 한다.
