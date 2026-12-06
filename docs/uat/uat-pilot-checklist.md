# AX-PLM 현업 UAT · 파일럿 실행 체크리스트

- 대상 버전: AX-PLM v1.3.0 (Platform PLM 정본 + AX-PLM Web)
- 작성일: 2026-12-07

## 1. 역할별 UAT 시나리오

| ID | 역할 | 시나리오 | 기대 결과 (합격 기준) |
|---|---|---|---|
| UAT-01 | 설계자 (`plm:engineer`) | 신규 제품(`PRODUCT`) 및 부품(`COMPONENT`) 등록, Draft Revision 생성(`effectiveFrom` 지정) | HTTP 201, 회사 내 유일 코드 검증, 감사로그 기록 |
| UAT-02 | 설계자 (`plm:engineer`) | EBOM 라인 구성(수량 Decimal, Scrap Rate), 순환 참조 시도 차단 확인 | 정상 라인 201, 자기참조/간접순환 409 차단 |
| UAT-03 | 검토자 (`plm:reviewer`) | 작성자 본인 검토 시도(403 SoD) 확인 후 제3자 Reviewer 검토 완료 | 작성자 403, 제3자 Reviewer 200 및 검토 증적 보존 |
| UAT-04 | 승인자 (`plm:approver`) | EBOM 및 Revision 최종 릴리즈 → 이전 Revision 자동 `SUPERSEDED` 및 Outbox 발행 | 단일 트랜잭션 완료, MES/MDM/QMS/Redis Streams 전달 |
| UAT-05 | 설계자·승인자 | ECR 생성 → 영향대상 Snapshot → Approver 승인 → ECO 전환 → Action 완료 → ECO 완료·릴리즈 | 전 단계 상태전이·SoD 403·Outbox 3종 적재 확인 |
| UAT-06 | 설계자·품질 (`qms:engineer`) | 리비전 특별특성(CC/SC/KPC) 등록 → QMS에서 `R3(asOf)`·`R4` 조회 후 검사기준 생성 | QMS 검사기준 자동 연계, `R5` 릴리즈 이벤트 캐시 무효화 |
| UAT-07 | 설계자 | 설계문서 등록·파일 업로드(SHA-256·ClamAV)·인라인 미리보기·리비전 비교 | CLEAN 파일 미리보기 200 + `FILE_DOWNLOADED` 감사로그 |
| UAT-08 | 설계자 | 부품 RoHS/REACH 및 EOL 등록 → 상위 Revision EBOM 자동 롤업 및 공용부품 탐색 | `NON_COMPLIANT`/EOL 하위 부품 경고 리스트 정확 검출 |
| UAT-09 | 전 역할 | `/ai` 근거 기반 질의 실행 및 타 사업장/프로젝트 데이터 비노출 확인 | ACL 범위 내 인용만 반환, 승인/데이터 변경 불가 |
| UAT-10 | 운영자 | `dr-backup-restore-check.sh` 및 `/health/metrics` Prometheus 메트릭 확인 | DR 14+ 테이블 100% 복구(RTO ≤ 30분), Outbox 적체 0 |

## 2. 파일럿 종료(Go-Live) 판정 기준
- P0/P1 결함 0건, UAT-01~10 전원 서명 완료, 파일럿 2주 병행 기간 무중단·데이터 대사 100%.
