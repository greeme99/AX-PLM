# 1차 릴리스 게이트 01 · 실제 구성요소 통합

- 기준일: 2026-12-01
- 상태: **진행 중 · 게이트 미통과**
- 범위: 브라우저 업무 흐름, PostgreSQL, Keycloak, MinIO, ClamAV, NATS JetStream, OpenSearch 연결과 회귀

## 완료 증거

| 검증 | 결과 | 증거·한계 |
|---|---|---|
| Chrome 업무 흐름 | 19개 확인 통과 | `node scripts/e2e-browser.mjs`, `test-results/browser-e2e-result.json`, 화면 캡처. 격리된 SQLite 개발 API에서 대시보드, 품목, EBOM, Where-used, 검색, 변경 영향분석을 검사함 |
| API 회귀 | 25개 통과 | `apps/api/.venv/Scripts/python.exe -m pytest apps/api/tests`; 실제 PostgreSQL 대신 시험 DB 사용 |
| Web 회귀·빌드 | 화면 시험 5개와 빌드 통과 | `npm run test`, `npm run build` (`apps/web`) |
| Compose 통합시험 준비 | 코드·설정 점검 완료, 실행 전 | `scripts/run-compose-integration.ps1`이 별도 프로젝트를 생성해 SQL 마이그레이션, 인증 서버 공개 키, Outbox→JetStream→OpenSearch, MinIO 업로드→ClamAV 검사→파일 승격을 확인하도록 구성됨 |

## 통과 전 필수 확인

1. Docker Engine과 Compose를 사용할 수 있는 검증 환경에서 `./scripts/run-compose-integration.ps1`을 실행하고 전체 PASS 로그를 보존한다. 현재 작업 PC에는 Docker CLI와 실행 엔진이 없어 실제 서비스 연결은 검증되지 않았다.
2. Keycloak은 현재 realm 발견과 JWKS 응답까지만 시험하도록 구성되어 있다. 실제 OIDC 토큰을 사용한 API 권한·거부 흐름과 Chrome 로그인 시나리오를 추가하고 통과시킨다.
3. PostgreSQL에서 동시 쓰기·잠금·릴리스 원자성, 검색 ACL, 파일 검사 오류와 중복 이벤트 처리까지 실제 구성요소로 회귀한다.
4. 통합 실패와 P0/P1 결함을 0건으로 정리하고 시험 결과 및 결함대장을 연결한다.

## 실행 방법

```powershell
node scripts/e2e-browser.mjs
./scripts/run-compose-integration.ps1
```

Compose 실행기는 충돌을 피하려고 빈 로컬 포트와 고유 프로젝트명을 사용한다. 기본 실행은 결과를 `test-results/compose-integration-result.txt`에 저장하고 시험용 컨테이너·볼륨을 정리한다. 문제가 생기면 같은 폴더에 서비스 로그를 남긴다. `-KeepRunning`을 주면 확인용 서비스를 유지하고 화면·API·인증 서버 주소를 표시한다.

이 문서는 01번 작업의 증거만 기록한다. 02번 필수 업무 기능 마감은 이 게이트의 실제 통합 결과가 확보된 뒤 진행한다.
