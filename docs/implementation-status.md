# 구현 현황

- 기준일: 2026-12-07
- 현재 단계: 1차 릴리스 게이트 01 실 Compose 통합 완료 + `/documents`·`/admin` 작업공간 확장
- 검증 결과: Web TypeScript·Vite 빌드 성공 및 화면 시험 **9/9 통과**, 실 Compose 통합시험(**PostgreSQL 0001–0010·Keycloak·MinIO·ClamAV·NATS·OpenSearch**) **14/14 통과**, 실 Keycloak(`ax-enterprise`) OIDC 관통 **7/7 통과**
- 현재 우선 작업: [1차 릴리스 게이트 01 · 실제 구성요소 통합](release-gates/01-component-integration.md)

## 완료된 기반

- 1~9단계 개발·요구·기능·IA·화면·UI·시험·배포·운영 문서 초안
- 요구사항 ID와 기능·시험을 연결하는 추적표
- FastAPI·SQLAlchemy 기반 품목, 리비전, EBOM, ECR/ECO/ECN 수직 슬라이스
- BOM 순환 방지, 정전개·역전개, ETag 동시성 통제
- ECO 릴리스 시 Revision·Baseline·감사·Outbox의 단일 트랜잭션 처리
- `Idempotency-Key` 재호출 응답과 키 오용 차단
- 사업장·프로젝트 범위와 변경 객체까지 이어지는 권한 검사
- 문서 리비전, 파일 버전, SHA-256, 악성코드 검사 상태, 릴리스 불변성
- React 업무 셸, 실제 브라우저 경로 이동, 품목 검색·리비전 선택·EBOM/Where-used 작업공간
- 브라우저 OIDC Authorization Code + PKCE 로그인, 토큰 갱신, 로그아웃 및 개발 인증 모드
- 변경 목록·영향분석 상세·승인 Inbox 작업공간과 역할·사업장·프로젝트 컨텍스트 표시
- 품목 리비전과 문서 리비전을 연결하는 Digital Thread 관계 원장 및 문서·변경·감사 탭
- ECR Review·ECO Approval 진입 시 승인 작업 자동 생성, 역할별 Inbox, ETag·멱등 승인/반려
- PostgreSQL 마이그레이션, 개발 Compose, Keycloak realm, AsyncAPI 계약
- NATS JetStream Outbox dispatcher, 지수 백오프, 안정된 메시지 ID, DLQ 전환 단위 시험
- 파일 검사 완료 API의 `file_scanner` 서비스 계정 전용 권한 분리
- 변경 객체의 직접·상위·하위 BOM 영향분석과 ACL 필터
- CSV/XLSX 품목·리비전·BOM 이관 CLI, 원자적 반영, 멱등 재실행, 대사 JSON
- MinIO Presigned 업로드 세션, SHA-256 재검증, ClamAV 검사, 정상 파일 승격·격리본 삭제 워커
- GitLab API·계약·Web·Trivy·SBOM·컨테이너 빌드 품질 게이트 정의
- 순차 PostgreSQL 마이그레이션 실행기, 이력 간극·미등록 버전 차단 및 단위 시험
- 품목·문서 통합검색, Nori 한국어 분석 매핑, Outbox 기반 색인 워커와 전체 재색인 CLI
- OpenSearch 사전 ACL 필터와 PostgreSQL 권한 재검증, 장애 시 DB 메타데이터 검색 강등
- 개인 저장 검색 생성·조회·삭제 API와 검색 화면의 저장·재실행·삭제 동작
- 사용자별 저장 검색 생성·조회·삭제 API와 검색 화면의 저장·재실행·삭제 연결
- 통합검색 유형·분류 필터를 OpenSearch/DB 검색과 URL·저장 검색에 연결, PostgreSQL 마이그레이션 0009 추가
- 품목 Digital Thread 문서 탭에서 문서 리비전별 파일 버전, 크기, SHA-256 일부와 ClamAV 검사 결과 조회
- 문서 리비전 파일 업로드를 위한 소유자·ACL·세션 만료·릴리스 불변·크기·SHA-256 검증 API와 파일 검사 상태 확인 연결
- 승인 릴리스 이벤트를 받는 모의 ERP/MES 소비자, 이벤트·대상별 중복 방지 기록과 대사 요약 API
- BOM 정전개 API의 `as_of` 기준 효력일 필터와 응답 내 라인별 효력 시작·종료 표시
- BOM 대체품 그룹 및 우선순위 저장·정전개 표시를 위한 스키마와 DB 마이그레이션
- BOM 기준선 목록 조회와 Find Number 기반 Redline 비교·품목 화면 UI 연결, 대체품 그룹·우선순위 및 사람이 읽을 수 있는 품목번호/리비전 표시
- 100행 초과 EBOM에서 overscan 가상 스크롤, 고정 헤더와 행 선택 유지
- 독립 문서·도면 작업공간(`/documents`)과 문서·리비전 목록 API(`GET /api/v1/documents`, `GET /api/v1/documents/{id}/revisions`, project/site ACL 적용) 및 파일 업로드/ClamAV 검사 연결
- 운영 관리 작업공간(`/admin`) — 사업장(Site) 관리 및 감사 이벤트 조회 UI 연결
- 실제 Docker Compose 통합시험(PostgreSQL `0001–0010`·Keycloak·OpenSearch·NATS JetStream·MinIO·ClamAV) 14/14 통과 (`scripts/run-compose-integration.sh`)

## 아직 완료되지 않은 항목

- MinIO Object Lock·버전 정책과 실제 MinIO/ClamAV 통합시험
- OpenSearch·NATS 색인 워커의 실제 Compose 통합시험과 고급 조건 필터
- vLLM RAG, 근거 인용, 골든셋 평가 파이프라인
- 실제 NATS JetStream 통합시험, 외부 ERP/MES 연결·오류 재처리 및 업무 필드 대사
- 문서 파일·공유폴더 이관과 MinIO 체크섬 대사
- AD Federation·MFA·비상계정의 실제 Keycloak 통합 시험
- PostgreSQL·MinIO·NATS·OpenSearch 통합시험과 RKE2 HA/DR 구성
- 150명 부하·10,000라인 BOM·RPO/RTO 시험
- OIDC 브라우저·API·Keycloak을 묶은 실제 통합 시험과 AD Federation·MFA·비상계정 시험
- Chrome 업무 흐름은 SQLite 개발 API에서 검증됨. 실제 Keycloak OIDC 로그인과 Compose 연결을 포함한 Chrome 시험은 미완료

## 다음 구현 순서

1. 1차 릴리스 게이트 01의 실제 PostgreSQL·Keycloak·MinIO·ClamAV·NATS·OpenSearch Compose 통합시험과 OIDC 브라우저 검증
2. 검색 자동완성·저장 필터와 실제 OpenSearch/NATS 통합시험
3. Redline 변경 사양 확장과 브라우저 검증
4. 문서 파일·공유폴더 이관 및 대사 보고서
5. 근거 기반 온프레미스 RAG와 AI 골든셋
6. 성능·보안·DR 자동화
