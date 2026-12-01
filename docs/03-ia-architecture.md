# 정보 구조 및 아키텍처 설계

- 문서 ID: AXPLM-IA-001
- 상태: Draft

## 1. 정보 구조

```text
AX-PLM
├─ 홈
│  ├─ 내 작업·승인
│  ├─ 변경 현황
│  └─ 연계·품질 알림
├─ 제품
│  ├─ 품목 검색
│  ├─ 품목·리비전 상세
│  ├─ EBOM·Where-used·비교
│  └─ 베이스라인
├─ 문서
│  ├─ 문서 검색
│  ├─ 버전·리비전
│  └─ 도면 미리보기(후속)
├─ 변경
│  ├─ ECR
│  ├─ ECO
│  └─ ECN
├─ AI 도우미
│  ├─ 권한 기반 검색
│  ├─ 문서 추출·요약
│  └─ 영향분석
├─ 연계
│  ├─ 이벤트·전송 상태
│  ├─ 오류·재처리
│  └─ 대사
└─ 관리
   ├─ 조직·역할 매핑
   ├─ 사업장·프로젝트
   ├─ 분류·속성·워크플로 정책
   └─ 감사·운영 상태
```

전역 검색에서 품목 상세, EBOM, 관련 문서, 변경 이력까지 최대 3회의 선택으로 접근해야 한다. 현재 사업장·프로젝트 컨텍스트와 데이터 분류는 모든 화면 상단에서 확인할 수 있어야 한다.

## 2. 컨테이너 구조

```mermaid
flowchart LR
  U[Browser] --> W[React Web]
  W --> K[Keycloak / AD]
  W --> A[FastAPI PLM API]
  A --> P[(PostgreSQL + pgvector)]
  A --> M[(MinIO)]
  A --> N[NATS JetStream]
  A --> O[OpenSearch]
  A --> V[vLLM Gateway]
  N --> X[Integration Workers]
  X --> E[ERP/MES REST or SFTP]
  T[OpenTelemetry] --> G[Prometheus/Grafana/Loki]
  A --> T
  W --> T
  X --> T
```

## 3. 백엔드 모듈 경계

- `identity`: OIDC 주체, 역할, 사업장·프로젝트 컨텍스트
- `parts`: Part Master, Revision, 분류별 속성
- `bom`: BOM Line, 전개, Where-used, Baseline, 효력
- `documents`: 문서 리비전, 파일 버전, 체크섬, 객체 저장
- `changes`: ECR/ECO/ECN, 승인, 상태 전이, 릴리스
- `audit`: append-only 감사 이벤트와 조회
- `search`: ACL 필터가 적용된 색인과 검색
- `ai`: 읽기 전용 검색·생성 오케스트레이션과 평가
- `integration`: Outbox, CloudEvents, 어댑터, 재처리·대사

모듈 간 쓰기는 공개 애플리케이션 서비스를 통해서만 수행한다. 데이터베이스 스키마는 단일 PostgreSQL을 사용하되 테이블과 코드 소유권을 모듈별로 구분한다.

## 4. 데이터·이벤트 흐름

```mermaid
sequenceDiagram
  actor Engineer as 설계자
  participant API as PLM API
  participant DB as PostgreSQL
  participant Bus as NATS
  participant Adapter as ERP/MES Adapter
  Engineer->>API: ECO 릴리스 + Idempotency-Key + If-Match
  API->>DB: 승인·상태·불변성 검증
  API->>DB: Revision/Baseline/Audit/Outbox 원자 저장
  API-->>Engineer: 200 + ETag + Event ID
  Bus->>DB: 미발행 Outbox 조회
  Bus->>Adapter: ReleasedProductPackage.v1
  Adapter->>Adapter: 멱등 처리·재시도·대사
```

## 5. 배포 토폴로지

- 중앙 센터: 3개 이상의 RKE2 애플리케이션 노드, PostgreSQL Patroni 3노드, MinIO 4노드, 이중 AI 추론 노드.
- DR: 별도 장애 도메인에 PostgreSQL 복제 또는 WAL 보관, 객체 복제, 불변 백업, 선언형 배포 설정을 보관한다.
- 사업장: 전용망/VPN으로 중앙 서비스에 접속한다. 중앙 원장을 보존하기 위해 WAN 단절 중 쓰기 확정은 지원하지 않는다.
- 네트워크: 기본 거부, TLS, 서비스별 네임스페이스·서비스계정, 운영 외부 egress 차단.
- 환경: 개발, 통합시험, UAT, 운영을 분리하고 운영 데이터의 개발 반출을 금지한다.

## 6. 아키텍처 결정

- ADR-001: 12개월 내 일관성과 운영 단순성을 위해 모듈형 모놀리스를 사용한다.
- ADR-002: PLM 업무 트랜잭션은 PostgreSQL, 파일 본문은 객체 저장소, 검색 파생본은 OpenSearch가 소유한다.
- ADR-003: 연계 유실 방지를 위해 Transactional Outbox를 사용한다.
- ADR-004: AI는 별도 읽기 전용 서비스 경계이며 PLM 쓰기 자격증명을 부여하지 않는다.
- ADR-005: DMS를 별도로 이중 운영하지 않고 PLM이 문서 메타데이터·권한·리비전을 직접 관리한다.
