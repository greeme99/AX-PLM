# AX-PLM 개발문서 인덱스

모든 승인 요구사항은 `REQ-*` 식별자를 사용하며 `traceability.csv`에서 기능, API, 시험, 릴리스 증적까지 연결합니다. 문서의 상태는 초안(`Draft`), 검토(`Review`), 승인(`Approved`), 폐기(`Obsolete`) 중 하나로 관리합니다.

현재 코드 구현과 검증 범위는 [구현 현황](implementation-status.md)과 [1차 릴리스 게이트 01](release-gates/01-component-integration.md)에서 확인합니다. 전체 계획 대비 단계·모듈·벤치마크 비교는 [버전별 개발진척 리포트](reports/README.md)에서 확인합니다.

| 단계 | 문서 | 상태 | 승인 책임 |
|---|---|---|---|
| 1 요구사항 | [개발계획서](00-development-plan.md), [SRS](01-srs.md), [용어집](glossary.md), `traceability.csv` | Draft | PO·품질·보안·현업 대표 |
| 2 기능 | [PRD/FS](02-prd-fs.md) | Draft | PO·PLM 도메인 오너 |
| 3 정보·기술 구조 | [IA/아키텍처](03-ia-architecture.md) | Draft | UX·아키텍처·보안 책임자 |
| 4 화면 | [와이어프레임](04-wireframes.md) | Draft | 역할별 현업 대표 |
| 5 UI | [디자인 시스템](05-design-system.md) | Draft | PO·UX·접근성 담당 |
| 6 개발 | [개발 가이드](06-development-guide.md) | Draft | 기술 책임자·보안 책임자 |
| 7 테스트 | [시험 계획](07-test-plan.md) | Draft | QA·PO·보안 책임자 |
| 8 배포 | [배포·전환 계획](08-deployment-transition.md) | Draft | 변경승인위원회 |
| 9 운영 | [운영 런북](09-operations-runbook.md) | Draft | 서비스 오너·SRE |

보조 실행 문서: [데이터 이관 가이드](data-migration-guide.md), [구현 현황](implementation-status.md), [개발진척 리포트](reports/README.md), `contracts/openapi.json`, `contracts/asyncapi.yml`.

## 문서 변경 규칙

1. 요구사항 변경은 SRS와 추적표를 먼저 갱신합니다.
2. 공개 API, 이벤트, 데이터 모델의 변경은 ADR과 계약 시험을 동반합니다.
3. 승인 문서의 변경은 변경 사유와 승인자를 기록합니다.
4. 소스코드 병합 조건은 관련 요구사항 ID, 자동화 시험, 보안 검사를 포함하는 것입니다.
