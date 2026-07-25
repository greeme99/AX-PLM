# DOMAIN CONTEXT (core)

이 파일은 Planner/Executor/Evaluator 3-Agent가 공통으로 참조하는 도메인 정의.

## 프로젝트 상태

사용자·Claude가 G0 도메인·전환·API·Event·R&D 계약과 E2E 시나리오를 최종 승인했다. ADR-017을 기준선으로 2026-07-18 G1 공통 골격 구현에 착수했다. 업무 Aggregate 수직기능은 G2에서 승인된 계약을 따라 구현한다.

## 도메인 목표

제품구조, Revision, 설계변경의 단일 원본을 관리하고 R&D·ERP·MES·PP/MRP·QMS가 승인된 API와 Event로 동일한 제품 정의를 소비하게 한다.

## 범위

### [포함]

- 제품구조와 EBOM 원본 관리.
- 품목 Revision과 유효기간 관리.
- 설계변경 요청·승인·시행 이력의 원본 관리.
- R&D와 후속 도메인에 PLM 데이터 조회 API·Event 제공.
- MDM이 임시 보유한 품목·EBOM 원천의 P3 이관 준비.

### [제외 - 기존 기능 연동 금지]

- R&D 과제, 시험, 기술문서, NPI 실행 원본 관리.
- R&D 소유 코드·DB 스키마·계약의 직접 수정.
- MES의 MBOM, Routing, 작업장, 설비 원본 관리.
- ERP의 발주속성·원가속성 원본 관리.
- 다른 도메인 DB Foreign Key, 직접 JOIN, Dual Write.
- `AX-Platform/platform/packages` 직접 수정.

## 폴더 배치 (신규 파일 전용 위치)

- 설계·계약·승인·증적은 `AX-PLM/domains/core`에 둔다.
- 제품 코드는 G0 승인 후 `AX-Platform/platform/apps/plm`에 둔다.
- 중앙 공통 패키지는 직접 수정하지 않고 변경요청을 Platform Team에 전달한다.

## DB 스키마 규칙

- PostgreSQL 논리 스키마는 `plm`을 사용한다.
- MDM Item UUID를 Product ID로 승계하고 재발급하지 않는다.
- 외부 도메인 ID는 값으로만 보존하고 DB Foreign Key와 직접 JOIN을 금지한다.
- Released Revision·EBOM·Baseline은 불변이며 변경은 새 Revision과 ECO로 기록한다.
- Transactional Outbox, 요청 멱등성, 소비 Event 멱등성, 감사로그를 같은 도메인 경계에 둔다.
- G3 Cutover 전 MDM이 운영 원본이며 PLM은 Shadow 데이터만 사용한다.

## 성공 지표 (전체)

- 제품구조·Revision·설계변경의 PLM 원본 소유권이 계약과 구현에서 유지된다.
- R&D는 과제·시험·기술문서·NPI 실행을 소유하고 PLM 데이터는 소비만 한다.
- MDM→PLM 원천 전환이 Freeze·Dry Run·Reconciliation 절차로 설계된다.
- 소비 도메인이 PLM DB를 직접 읽지 않고 승인된 API·Event만 사용한다.

## 후속 Gate 항목

- ECR·ECO와 Revision·EBOM 상태전이·직무분리의 G2 구현 상세 확인.
- Engineering Document 외부 저장소 제품 선정과 운영 URI 정책의 G2 확인.
- 기존 MDM 품목·EBOM Cutover 시간창과 DGC Go·No-Go 일정의 G3 확정.
- 신규 PLM Event 3종의 Platform Team 중앙 Catalog 등록.
