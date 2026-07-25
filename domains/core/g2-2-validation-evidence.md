# AX-PLM G2-2 검증 증적

검증일은 2026-07-18이며 판정은 Pass다.

## 구현 범위

- ProductStructure Header·Line과 DB 제약.
- Draft 전체 Line 교체와 낙관적 Version.
- Engineer 제출, Reviewer 증적, Approver Release.
- Component Revision Release 시점 고정.
- 직접·간접 순환과 회사 경계 검증.
- Released Structure Supersede와 불변성.
- Product 기준 Direct·Transitive Where-used.
- Parent Revision Release와 BOM Shadow Event 원자 연계.

## 검증 결과

| 검증 | 결과 |
|---|---|
| Prisma Generate | Pass |
| Prisma Validate | Pass |
| TypeScript 타입체크 | Pass |
| NestJS 빌드 | Pass |
| Node 테스트 | 35 Pass, 0 Fail |
| OpenAPI Operation | 32개 |
| OpenAPI 내부 Reference | 182개, 누락 0개 |
| 쓰기 Idempotency-Key | 누락 0개 |
| WMS 비간섭 타입체크 | Pass |
| Learning Loop | Pass |

## 경계 확인

- `AX-Platform/platform/packages`는 변경하지 않았다.
- 다른 시스템 소스와 DB Schema는 변경하지 않았다.
- Broker 발행, MDM Cutover, ECR·ECO, Engineering Document는 추가하지 않았다.
- 운영 DB Migration 적용은 수행하지 않았으며 Migration 파일과 Prisma Schema 정합성만 검증했다.
- Git 저장소가 없어 커밋은 생성하지 않았다.

## 실행 참고

워크스페이스의 `pnpm` Shim은 pnpm 9 실행 파일 부재로 실행되지 않았다. 의존성 재설치나 사용자 홈 수정을 하지 않고 앱의 기존 로컬 실행 파일로 Prisma Validate, 타입체크, 빌드와 테스트를 수행했다.
