# AX-PLM G2-2 검수 보고서

검수일은 2026-07-18이며 최종 판정은 Pass다.

## 기준선 정합성

- 사용자 승인 DEC-PLM-G2-201~204를 구현했다.
- ADR-017의 PLM 원본 소유권과 G3 전 Shadow 원칙을 유지했다.
- R&D·MES·ERP·WMS 소유 데이터와 중앙 Package를 변경하지 않았다.

## 핵심 검수

1. Structure는 작성·제출·Review·Release 네 역할을 분리한다.
2. Parent Revision이 `IN_REVIEW`일 때만 Structure를 Release한다.
3. Parent Revision Release 후 Structure 변경을 차단한다.
4. Component Revision은 Structure Release 시 동일 Product의 Released Revision으로 고정한다.
5. Header Version, Line Sequence, Decimal 범위, 날짜, 직접·간접 순환을 검증한다.
6. 이전 Released Structure를 Supersede하고 DB Partial Unique Index로 Revision당 Released Structure 하나를 강제한다.
7. Revision Release 시 미완료 Structure를 차단하고 BOM Shadow Event를 동일 트랜잭션에 적재한다.
8. Where-used는 Product UUID와 회사 경계를 기준으로 Direct·Transitive 경로를 반환한다.

## 회귀검증

- Prisma Validate, 타입체크, 빌드와 테스트 35건이 통과했다.
- OpenAPI 32개 Operation, 내부 Reference 182개와 쓰기 멱등성 검증이 통과했다.
- WMS 타입체크가 통과했다.

## 단순성 검토

Ponytail 검토 결과는 `Lean already. Ship.`이다. 신규 의존성, 범용 Repository 계층, 실제 Broker Adapter와 미래 범위 추상화를 만들지 않았다.
