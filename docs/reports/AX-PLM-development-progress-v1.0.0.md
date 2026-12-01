# AX-PLM 개발진척 리포트

| 항목 | 값 |
|---|---|
| 문서 ID | AXPLM-RPT-PROGRESS-001 |
| 버전·기준일 | v1.0.0 · 2026-12-01 |
| 문서 상태 | Draft — 현업·품질·보안·운영 승인 전 |
| 비교 기준 | [50주 개발계획](../00-development-plan.md)의 1차 운영 범위와 후속 릴리스 |
| 작성 근거 | 저장소 코드·문서·자동시험 및 제조사 공개 자료 |

## 1. 한눈에 보는 현재 위치

**현재 위치는 개발 단계의 수직 슬라이스 확장 구간이다.** 품목·리비전, EBOM, 변경 승인·릴리스, 문서 메타데이터, 검색, 주요 웹 작업공간은 코드로 연결되어 있다. 다만 문서 승인, 실제 외부 구성요소 통합, 온프레미스 AI, 이관 전체 대사, 성능·보안·DR·UAT, 파일럿 및 운영 인수는 완료 증거가 없다. 따라서 **Alpha/Beta 완료 또는 운영 가능 상태로 판정하지 않는다.** 계획의 `20주 수직 슬라이스`와 유사한 구현 범위라는 뜻이며, 실제 경과 주차·일정 달성률을 의미하지 않는다.

| 구분 | 현재 확인된 증거 | 최종 완료 조건 | 판정 |
|---|---|---|---|
| 코드·기능 | FastAPI/React 수직 슬라이스, DB 마이그레이션 0001~0008, OpenAPI·AsyncAPI | 1차 범위 기능과 예외·권한 흐름 완성 | 진행 중 |
| 자동시험 | 2026-12-01 API 기존 시험 **25개 통과**; 앞선 Web 빌드 및 화면 시험 **5개 통과** 기록 | 계약·통합·E2E·비기능·현업 UAT 증적 | 일부 통과 |
| 외부 구성요소 | Compose·Keycloak realm·NATS/검색/파일 워커 코드 | PostgreSQL·Keycloak/AD·MinIO·ClamAV·NATS·OpenSearch 실제 통합 | 미검증 |
| 운영 전환 | 계획서·런북 초안, 개발 실행 스크립트 | 2회 모의이관, 파일럿, DR 복구, 사업장 전개, 운영 인수 | 미착수/초안 |

**판정 규칙:** `구현`은 코드·화면이 존재한다는 뜻, `부분`은 핵심 흐름 일부만 존재한다는 뜻, `설계`는 문서·계약만 존재한다는 뜻, `미구현`은 해당 코드 증거가 없다는 뜻이다. 어느 판정도 실제 운영 환경 검증이나 승인까지 포함하지 않는다. 퍼센트 진척률은 승인된 작업 분해 구조와 완료 판정 기록이 없으므로 산정하지 않았다.

## 2. 1~9단계 계획 대비

| 단계 | 계획 기간·목표 게이트 | 현재 산출물·상태 | 게이트 차이 |
|---|---|---|---|
| 1 요구사항 정의 | 1~5주 · SRS/범위 승인 | [계획](../00-development-plan.md), [SRS](../01-srs.md), [추적표](../traceability.csv) 초안 | 이해관계자 서명·기준선 미확인 |
| 2 기능 정의 | 4~9주 · P0/P1 기능 추적 100% | [PRD/FS](../02-prd-fs.md) 및 상태·권한 설계 초안 | 전 요구사항의 기능·시험·승인 연결 검증 미완료 |
| 3 IA·아키텍처 | 7~11주 · IA/C4/ADR 승인 | [IA·아키텍처](../03-ia-architecture.md) 초안 | 사업장별 검토·아키텍처 승인 미확인 |
| 4 화면 설계 | 9~13주 · 역할별 사용성 검토 | [와이어프레임](../04-wireframes.md)과 실제 웹 작업공간 | 현업 역할별 사용성 시험·승인 없음 |
| 5 UI 디자인 | 11~16주 · Storybook·접근성 승인 | [디자인 시스템](../05-design-system.md), 컴포넌트/스토리 코드 | Storybook 빌드·WCAG 2.1 AA·Chrome/Edge 검증 없음 |
| 6 개발 | 13~38주 · 수직 슬라이스→Alpha→Beta | API·Web·마이그레이션·워커 구현 중 | AI·연계·이관·실환경 통합·보안 게이트 미완료 |
| 7 테스트 | 20~43주 · P0/P1 결함 0·UAT | [시험 계획](../07-test-plan.md), API 25개와 Web 5개 자동시험 통과 기록 | 통합/E2E/성능/보안/DR/AI 평가·UAT 미완료 |
| 8 배포·전환 | 36~48주 · 파일럿·전 사업장 전개 | [전환 계획](../08-deployment-transition.md), 개발 Compose·실행 배치 | 운영 인프라, 2회 모의이관, 파일럿·롤백 미완료 |
| 9 운영·개선 | 44~50주·상시 · 운영 인수 | [런북](../09-operations-runbook.md) 초안 | SLO 관측·백업/복구 재현·독립 운영자 인수 없음 |

계획 마일스톤 5/12/20/30/38/43/46/48/50주는 **계획상 주차**다. 실제 착수일과 승인 기록이 없으므로 달력 날짜나 지연 주수로 변환하지 않는다.

## 3. 모듈·주요 기능별 현재와 완료 목표

| 모듈 | 현재 구현·증거 | 최종 목표와 남은 일 | 기능 상태 / 검증 상태 |
|---|---|---|---|
| 공통 플랫폼·권한 | FastAPI API, 개발 인증/OIDC PKCE, 역할·사업장·프로젝트 범위 검사, Keycloak realm | 실제 AD/LDAP Federation, MFA·비상계정, 계정 이동/퇴직, 브라우저–API–Keycloak 통합 시험 | 부분 / 단위 수준 |
| 품목·리비전 | Part Master/Revision, 상태·불변성, ETag·멱등 명령, 감사 | 대량 품목 표준화·중복 탐지, 사업장별 정책·현업 데이터 검증 | 구현 / 단위 수준 |
| EBOM·베이스라인 | 순환 방지, 정·역전개, `as_of` 효력일, 대체품 그룹·우선순위, 기준선·Redline, 100행 초과 화면 가상 스크롤 | 10,000라인 p95 5초 시험, 복합 효력/구성 규칙과 대량 변경 작업 완성 | 부분 / 단위 수준 |
| 문서·도면·파일 | 문서 리비전, 파일 버전·SHA-256, 업로드 세션, MinIO/ClamAV 워커 코드 | Object Lock·버전 정책, 실제 파일 저장/검사 통합, 도면 미리보기·CAD Check-in/Out | 부분 / 실환경 미검증 |
| ECR/ECO/ECN·승인 | 상태 흐름, 역할별 Inbox, 영향분석, ECO 릴리스 단일 트랜잭션, 감사·Outbox | 복잡한 결재선·직무분리·대량 BOM 변경, 현업 예외 시나리오·E2E 승인 | 부분 / 단위 수준 |
| 검색·Digital Thread | 품목/문서 검색, Nori 매핑, ACL 선필터+DB 재검증, 저장 검색, 관계 탐색 | OpenSearch/NATS 실제 통합, 파일 본문 색인, 고급 필터·자동완성·검색 성능 | 부분 / 실환경 미검증 |
| AI 보조 | AI 안전 경계 및 보류 응답 코드·정책 | 내부 vLLM/RAG, 권한 기반 근거 인용·문서/리비전/위치, 골든셋 90%·유보 검증 | 설계/제한 코드 / 미검증 |
| ERP/MES 연계 | Outbox/JetStream dispatcher, 재시도·DLQ 단위 시험, 이벤트 계약 | 1차 REST·SFTP/CSV 모의 어댑터, 멱등·역순·장애·일일 대사; R2 실제 연결 | 부분 / 단위 수준 |
| 데이터 이관 | CSV/XLSX 품목·BOM CLI, 원자 반영·멱등 재실행·대사 JSON | 문서·공유폴더·파일 이관, 2회 모의이관, 건수·관계·SHA-256 100% 대사 | 부분 / 제한 시험 |
| 웹 UI/UX | 대시보드, 품목/BOM/변경/승인/검색 작업공간, Storybook 컴포넌트, Web 빌드·5개 시험 기록 | Chrome/Edge 실제 업무 흐름, 접근성, 디자인 승인, 통합 오류·AI 패널 완성 | 부분 / 제한 시험 |
| 운영·배포 | 개발 Compose, 배치 실행, 마이그레이션 실행기, GitLab CI 게이트 정의 | RKE2 HA·Patroni·분산 저장소·DR, 실제 CI 실행 증적, SLO/관측성·오프라인 운영 | 설계/개발 환경 / 미검증 |

코드 위치: [API](../../apps/api/src/axplm), [API 시험](../../apps/api/tests), [Web](../../apps/web/src), [배포](../../deploy), [현재 구현 메모](../implementation-status.md). 계획의 모든 기능에 대해 구현/시험/릴리스 증적이 완결된 상태는 아니다.

## 4. 벤치마크 비교와 AX-PLM 차이

비교는 제품의 **공개 제조사 설명**과 현재 AX-PLM 저장소 증거를 대조한 것이다. 제조사 기능은 계약 구성·버전·추가 모듈에 따라 달라질 수 있으며, 동일 조건의 실사용 성능이나 총소유비용 비교는 수행하지 않았다. 아래 `공개`는 제조사가 설명한 기능이고, `미확인`은 자료에서 명확히 확인하지 못했다는 뜻이다.

| 비교 축 | Teamcenter 공개 범위 | Aone PLM 공개 범위 | FabeHUB 공개 범위 | AX-PLM 현재 → 목표·우선순위 |
|---|---|---|---|---|
| 부품·BOM/공용화 | 전자부품 라이브러리, 구성/변형·BOM 변경 [S1][S2] | 부품·다단계 BOM·ECO [S3] | Part/BOM·도면·변경 [S4] | 기본 Part/EBOM 구현 → 중복/공용부품 탐색과 복합 구성 규칙 **P1** |
| 설계변경·추적 | 규칙 기반 변경·영향분석·Redline·다중 BOM 변경 [S2] | 모델링 가능한 결재선·워크플로 [S3] | 설계변경·승인·품질 변경 [S4] | ECO 원자 릴리스·기초 Redline → 다중 BOM 변경/승인 예외·E2E **P0/P1** |
| ECAD–MCAD/CAD | ECAD·MCAD 연결과 전자 라이브러리 [S1] | CAD Add-in·도면 배포 [S3] | CAD 데이터 등록·EBOM 생성·썸네일 [S5] | 메타데이터 중심, CAD 연동 없음 → 1차 외 후속 R1.1 뷰어/변환, 연동 요구는 별도 범위 결정 **후속** |
| 품질·심사 | 품질/제조 영역과 연결된 제품 정보 [S6] | QMS/FMEA·환경규제 설명 [S3] | PLM+QMS, APQP·부적합·4M·개선 [S4] | 문서통제·감사 중심 → APQP/PPAP 등은 요구사항 재정의 후 별도 릴리스 **후속** |
| 검색·업무 UI | 대시보드·Digital Thread·시각화 강화 [S6] | 제품정보·문서·프로젝트/품질 모듈 [S3] | 검색·업무 현황·도면 조회 [S4][S5] | 제품·변경 작업공간과 검색 일부 구현 → 실제 브라우저 사용성·대형 BOM·접근성 **P0/P1** |
| AI | Teamcenter Copilot·BOM Agent 설명 [S6] | 공개 자료에서 AI 기능 미확인 [S3] | 공개 자료에서 AI 기능 미확인 [S4] | 온프레미스 AI 미구현 → 권한·근거·유보를 갖춘 검색·요약 보조 **P0** |
| 온프레미스·연계 | 배포/라이선스·연계는 구성별 확인 필요 | ERP 연동·마이그레이션 서비스 설명 [S3] | 연동·마이그레이션 지원 설명 [S4] | 자체 OSS 온프레미스 목표; 실제 AD·ERP/MES·HA/DR 검증 미완료 **P0** |

**선정 판단:** Teamcenter는 폭넓은 기능의 비교 기준, Aone PLM은 국내 중견 제조의 부품/BOM·유연한 워크플로 비교 기준, FabeHUB는 PLM–QMS 결합과 품질 심사 비교 기준으로 적절하다. 이것은 도입 추천 순위나 AX-PLM 대비 객관적 우위 판정이 아니라, 공개 자료 기반의 개발 벤치마크 선정이다. 사용자가 제시한 Aone 고객 사례는 [제조사 고객 목록][S3]에서 일부 확인된다. FabeHUB의 `약 70% 절감`은 제조사 홍보 수치이므로 검증된 총소유비용 차이로 사용하지 않는다. PPAP·IATF 16949 기본 기능은 확인한 공식 페이지/브로셔에 명시되지 않아 이 표의 확정 기능으로 적지 않았다.

## 5. 최종 목표까지 우선 작업과 완료 증거

| 순서 | 작업 묶음 | 완료 증거·게이트 | 계획 연결 |
|---:|---|---|---|
| 1 | 검색·BOM·변경의 브라우저 E2E와 실제 Compose 통합 | PostgreSQL/Keycloak/MinIO/ClamAV/NATS/OpenSearch 연결 시험, 회귀시험 재현, P0/P1 결함 0 | 개발·시험 |
| 2 | 1차 필수 기능 마감: 저장 검색 필터, Redline 예외, 파일 통제, 표준 모의 연계 | OpenAPI/AsyncAPI 계약, 멱등·역순·장애·대사 시험, 감사 추적 | 개발·시험 |
| 3 | 근거 기반 온프레미스 AI | ACL 누출 0, 근거·리비전 표기 100%, 골든셋 정답/근거 적합도 각 90% 이상 | 개발·시험 |
| 4 | 문서/파일 이관과 품질·성능 검증 | 2회 모의이관, 체크섬·관계 100%, 150명/10,000라인 기준, 보안·접근성 통과 | 시험·전환 |
| 5 | 운영 전환 | RPO 5분/RTO 30분 재현, 파일럿 2주 병행, 사업장별 전개, 독립 운영자 인수 | 전환·운영 |

계획 후속 범위는 [R1.1 3D CAD 뷰어, R1.2 RoHS/REACH, R1.3 EOL/대체재, R2 실제 ERP/MES](../00-development-plan.md)로 유지한다. 벤치마크에서 확인된 APQP/PPAP, ECAD–MCAD, 다중 BOM 편집은 1차 범위에 자동 편입하지 않는다. PO와 현업이 가치·비용·일정을 재평가해 릴리스 범위를 승인해야 한다.

## 6. 증거·판정의 한계

- API 시험: `apps/api`의 기존 가상환경에서 `PYTHONPATH=src`로 `pytest -q` 실행, **25개 통과**(2026-12-01). 이는 SQLite 기반 자동시험이며 PostgreSQL 등 실제 구성요소 통합의 증거가 아니다.
- Web 빌드·5개 시험은 [구현 현황](../implementation-status.md)에 기록된 결과를 인용했다. 이 리포트 작성 중 다시 실행한 결과는 아니다.
- 저장소에 `.git`이 없어 Git 커밋·태그·CI 실행 이력은 확인할 수 없다. 문서와 CI 파일의 존재만으로 승인 또는 배포 완료를 뜻하지 않는다.
- 승인 기록, 실제 착수일·완료일, 현업 UAT, 성능·복구 성적서가 없어 일정 진척률과 운영 준비율을 수치화하지 않았다.

## 7. 외부 자료

- [S1] [Siemens, Teamcenter electronics library](https://blogs.sw.siemens.com/teamcenter/electronics-library-collaboration/)
- [S2] [Siemens, Teamcenter Change Management fact sheet](https://blogs.sw.siemens.com/wp-content/uploads/sites/14/2023/11/Siemens-SW-Teamcenter-Change-Management-Fact-Sheet.pdf) 및 [Multi-BOM Edit](https://blogs.sw.siemens.com/teamcenter/teamcenter-multi-bom-edits/)
- [S3] [싱글톤소프트, Aone PLM 공식 사이트](https://www.singleton.co.kr/)
- [S4] [유라IT솔루션, FabeHUB 공식 소개](https://www.yurasolution.com/solution/sub05.jsp)
- [S5] [유라IT솔루션, FabeHUB 브로셔](https://www.yurasolution.com/file/FabeHUB.pdf)
- [S6] [Siemens, Teamcenter 2606 소개](https://blogs.sw.siemens.com/teamcenter/teamcenter-2606/) 및 [최근 기능 소개](https://blogs.sw.siemens.com/teamcenter/new-in-teamcenter/)

## 8. 버전 이력

| 버전 | 날짜 | 변경 내용 | 작성/승인 |
|---|---|---|---|
| v1.0.0 | 2026-12-01 | 1~9단계·모듈·목표 차이·3개 상용 제품 비교·우선 작업 최초 작성 | 작성: Codex / 승인: 대기 |

다음 개정은 새 버전 파일로 저장하고 [보고서 인덱스](README.md)의 최신 버전과 [변경 이력](CHANGELOG.md)을 함께 갱신한다. 과거 버전 파일은 수정하지 않는다.

[S1]: https://blogs.sw.siemens.com/teamcenter/electronics-library-collaboration/
[S2]: https://blogs.sw.siemens.com/wp-content/uploads/sites/14/2023/11/Siemens-SW-Teamcenter-Change-Management-Fact-Sheet.pdf
[S3]: https://www.singleton.co.kr/
[S4]: https://www.yurasolution.com/solution/sub05.jsp
[S5]: https://www.yurasolution.com/file/FabeHUB.pdf
[S6]: https://blogs.sw.siemens.com/teamcenter/teamcenter-2606/
