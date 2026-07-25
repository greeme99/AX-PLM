# AX-PLM G0 계약 정적검증 증적

## 검증 대상

- `contracts/openapi.yaml`.
- `contracts/plm-event-proposals.yaml`.
- `contracts/rd-npi-integration.yaml`.

## 검증일

2026-07-18.

## 검증 결과

| 검증 | 결과 |
|---|---|
| YAML 파싱 | 3개 파일 통과 |
| OpenAPI 버전 | `3.1.0` 통과 |
| operationId | 29개 존재, 중복 0건 |
| 쓰기 멱등성 | POST·PATCH 18개 전부 Idempotency-Key 선언 |
| 경로 파라미터 | 누락 0건 |
| 내부 `$ref` | 고유 Reference 39개 전부 해석 |
| Event type | 호환 4종·신규 3종, 중복 0건 |
| Event 전달정책 | at-least-once·Transactional Outbox·DLQ 필수 통과 |
| R&D 연계 | 상호작용 3개, ID 중복 0건 |
| 소유권 | PLM ProductBaseline·R&D NpiExecution 분리 통과 |
| Acceptance Criteria | 5개 존재 |

## 오류와 조치

첫 검증 명령은 macOS Ruby 2.6에서 지원하지 않는 `YAML.load_file(..., aliases: true)` 옵션과 미설치 Node `yaml` 모듈로 실패했다. 계약 파일 오류가 아니었으며 Ruby 2.6 기본 YAML 파서와 객체 순회 검증으로 대체했다.

대체 검증에서 세 YAML과 모든 구조 검사가 통과했다.

## 판정

G0 후보 계약은 정적 구조 기준을 통과했다. 상태전이·직무분리·Engineering Document 저장정책과 신규 Event의 승인 후 Baseline으로 승격할 수 있다.
