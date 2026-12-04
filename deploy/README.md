# 배포 구성

`compose.yml`은 개발·통합시험용 단일 호스트 구성입니다. 운영용 HA 토폴로지가 아니며 운영에서는 RKE2, Patroni PostgreSQL, 분산 객체 저장소, 별도 DR을 사용해야 합니다.

## 개발 실행

1. `.env.example`을 저장소 루트의 `.env`로 복사하고 모든 기본 암호를 변경합니다.
2. `docker compose -f deploy/compose.yml config`로 설정을 검증합니다.
3. `docker compose -f deploy/compose.yml up --build`로 실행합니다.
4. Web `http://localhost:8080`, API `http://localhost:8000/docs`, Keycloak `http://localhost:8081`을 확인합니다.
5. 파일 업로드 후 `file-scanner` 로그에서 SHA-256·ClamAV 검사와 격리 영역 정리가 완료되는지 확인합니다.

개발 Compose는 편의를 위해 API 개발 인증과 Keycloak 개발 모드를 사용합니다. 운영에 그대로 사용해서는 안 됩니다.

## 실제 구성요소 통합시험

Docker Engine과 Compose가 있는 Windows PowerShell 환경에서 저장소 루트의 `./scripts/run-compose-integration.ps1`을 실행합니다. 실행기는 고유 Compose 프로젝트와 빈 로컬 포트를 사용하고, 종료 시 시험용 볼륨까지 정리합니다. PostgreSQL 8개 마이그레이션, Keycloak 공개 키, NATS·OpenSearch 검색 투영, MinIO·ClamAV 파일 경로를 확인합니다. 결과는 `test-results/compose-integration-result.txt`, 실패 시 로그는 `test-results/compose-integration-logs.txt`에 남습니다. `-KeepRunning`을 지정하면 서비스를 유지하며 접속 주소를 표시합니다.

현재 시험 스크립트의 통과 기록은 없으며, 인증은 Keycloak 연결까지만 확인합니다. 완료 기준과 남은 OIDC 검증은 [게이트 01 문서](../docs/release-gates/01-component-integration.md)를 참조합니다.

개발 Compose의 `mock-integration-adapter`는 `com.axplm.product.released.v1` 이벤트를 소비해 ERP·MES 모의 대상별 적용 기록을 저장합니다. `GET /api/v1/integrations/reconciliation`은 관리자·감사자에게 이벤트별 두 대상의 반영 여부와 동일 payload 해시를 제공합니다. 이 모의 기록은 실제 ERP/MES 연결이나 외부 업무 데이터 반영을 의미하지 않습니다.

## 운영 필수 차이

- API 인증을 `oidc`로 설정하고 개발 헤더를 차단합니다.
- Web 빌드의 `VITE_AUTH_MODE=oidc`, 공개 Keycloak URL·realm·client ID를 운영 주소로 고정합니다. 이 값들은 공개 설정이며 client secret을 넣지 않습니다.
- Web CSP의 `connect-src`에는 승인된 내부 Keycloak Origin만 허용하고, 개발용 `http://localhost:8081`은 제거합니다.
- TLS 인증서, NetworkPolicy, Pod Security, 비밀 중앙관리, egress 기본 거부를 적용합니다.
- DB·객체·NATS·검색·AI를 다중 노드로 구성하고 장애·복구 시험을 수행합니다.
- 이미지 tag가 아니라 승인된 digest로 배포합니다.
- 외부 반입물은 내부 미러에서만 가져오며 SBOM, 해시, 서명, 라이선스를 검증합니다.
- MinIO 버킷에는 버전 관리와 Object Lock 보존 정책을 적용하고, ClamAV 시그니처는 승인된 오프라인 반입 절차로 갱신합니다.
