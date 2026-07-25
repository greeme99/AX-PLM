# AX-PLM G0 승인 체크리스트

| Decision ID | 승인 항목 | 결정안 | 상태 |
|---|---|---|---|
| DEC-PLM-001 | 도메인 형태 | 독립 AX-PLM Core Domain | 승인. 상위 방법론·사용자·Claude |
| DEC-PLM-002 | 핵심 Owner | 제품구조·Revision·설계변경은 PLM 원본 | 승인. 사용자·Claude |
| DEC-PLM-003 | R&D 경계 | R&D는 과제·시험·기술문서·NPI 실행, PLM 데이터 소비 | 승인. 사용자·Claude |
| DEC-PLM-004 | 코드 위치 | `AX-Platform/platform/apps/plm` | 승인. 사용자·Claude 개발계획 승인 |
| DEC-PLM-005 | 1차 MVP | Product·Revision·EBOM·ECR/ECO·문서 메타·R&D 연계 | 승인. 사용자·Claude 개발계획 승인 |
| DEC-PLM-006 | NPI Governance | R&D 실행, PLM Product Release Gate·Baseline | 승인. 사용자·Claude 개발계획 승인 |
| DEC-PLM-007 | MDM Event 발행 경계 | `com.ax.mdm.*`는 MDM만 발행하고 PLM은 MDM 내부 API로 위임 | 승인. 06 ADR-020이 기존 호환안을 대체 |
| DEC-PLM-008 | Aggregate·상태전이 | Product·Revision·Structure·EngineeringChange·Document | 승인. 사용자·Claude |
| DEC-PLM-009 | 원천 전환 | UUID 유지, Shadow·Freeze·Reconciliation·Rollback | 승인. 사용자·Claude |
| DEC-PLM-010 | 신규 PLM Event | Revision Release·Engineering Change 승인·완료 | 방향 승인. 중앙 등록은 Platform Team 수행 |
| DEC-PLM-011 | Engineering Document | 메타데이터·외부 URI·Checksum만 PLM 관리 | 승인. 사용자·Claude |
| DEC-PLM-012 | 직무분리 | 요청자 자기 승인 금지, reviewer·approver 분리 | 승인. 사용자·Claude |

## G0 승인 조건

- [x] DEC-PLM-001~006 사용자·Claude 승인.
- [x] DEC-PLM-008·009·011·012 사용자·Claude 승인.
- [x] DEC-PLM-010 Platform Team 계약 등록 방향 승인. 중앙 Catalog 반영은 별도 Platform Team 작업.
- [x] OpenAPI 3.1과 Event·R&D 계약 후보 정적 검증 통과. `g0-contract-validation-evidence.md`.
- [x] 데이터 소유권 위반과 Dual Write 없음 설계 검증. G3 전 MDM 원본·PLM Shadow로 고정.
- [x] E2E-PLM-001~010 책임·기대결과 승인.
- [x] 미결 질문 해소 또는 G1 정책 파라미터 이월 승인.
- [x] 사용자·Claude의 G0 최종 승인.

G0 최종 승인에 따라 `AX-Platform/platform/apps/plm`의 G1 공통 골격 구현을 허용한다. 중앙 Event Catalog는 Platform Team 소유이므로 직접 변경하지 않는다.

## 개발계획 승인 기록

2026-07-18 사용자와 Claude가 제품 코드 배치, 1차 MVP 범위, NPI Governance 경계를 포함한 `g0-development-plan.md`를 승인하고 G0 상세설계 착수를 지시했다.

2026-07-18 사용자와 Claude가 G0 상세설계·계약·E2E 시나리오를 최종 승인했고, 사용자가 G1 골격 착수를 승인했다.
