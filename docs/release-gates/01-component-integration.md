# 1차 릴리스 게이트 01 · 실제 구성요소 통합

- 기준일: 2026-12-02 (재실행)
- 상태: **진행 중 · 게이트 미통과**
- 범위: 브라우저 업무 흐름, PostgreSQL, Keycloak, MinIO, ClamAV, NATS JetStream, OpenSearch 연결과 회귀

## 완료 증거

| 검증 | 결과 | 증거·한계 |
|---|---|---|
| Chrome 업무 흐름 | 2026-12-03 재실행 27개 통과 | `node scripts/e2e-browser.mjs`, `test-results/browser-e2e-result.json`, 화면 캡처. 격리된 SQLite API와 로컬 OIDC 모의 제공자로 PKCE 로그인·제품·EBOM·Where-used·검색·변경 영향·로그아웃을 검사함 |
| API 회귀 | 2026-12-03 재실행 30개 통과 | `apps/api/.venv/Scripts/python.exe -m pytest apps/api/tests`; 실제 PostgreSQL 대신 시험 DB 사용. OIDC API 5개 케이스 포함 |
| Web 회귀·빌드 | 2026-12-03 화면 시험 7개·TypeScript 검사·빌드 통과 | `npm run test`, `npm run build` (`apps/web`); OIDC callback 2개 케이스 포함 |
| Docker-free OIDC 시험 | API 5개·Web 2개·Chrome 27개 확인 통과 | API는 테스트 RS256 키와 고정 JWKS 조회로 Bearer·서명·issuer/audience·역할 허용/거부를 확인함. Web 단위시험과 Chrome 시험은 로컬 모의 제공자로 PKCE·callback·세션·로그아웃을 확인함. 실제 Keycloak 토큰/Chrome SSO는 미검증 |
| Compose 통합시험 준비 | 코드·설정 점검 완료, 실행 불가 | 재실행 환경에서 Docker CLI를 찾지 못해 실행하지 못함. Engine 상태는 확인하지 못함. `scripts/run-compose-integration.ps1`은 별도 프로젝트를 만들고 SQL 마이그레이션, 인증 서버 공개 키, Outbox→JetStream→OpenSearch, MinIO 업로드→ClamAV 검사→파일 승격을 확인하도록 구성됨 |

## 통과 전 필수 확인

1. Docker Engine과 Compose를 사용할 수 있는 검증 환경에서 `./scripts/run-compose-integration.ps1`을 실행하고 전체 PASS 로그를 보존한다. 재실행 환경에서 Docker CLI를 찾지 못해 실제 서비스 연결은 검증되지 않았다.
2. Docker-free OIDC 시험은 통과했으나 실제 Keycloak 토큰의 API 권한·거부 흐름과 실제 Keycloak 기반 Chrome SSO는 미검증이다. 로컬 `8081` discovery 확인도 403으로 실패했다.
3. PostgreSQL에서 동시 쓰기·잠금·릴리스 원자성, 검색 ACL, 파일 검사 오류와 중복 이벤트 처리까지 실제 구성요소로 회귀한다.
4. 통합 실패와 P0/P1 결함을 0건으로 정리하고 시험 결과 및 결함대장을 연결한다.

## 실행 방법

```powershell
node scripts/e2e-browser.mjs
./scripts/run-compose-integration.ps1
```

Compose 실행기는 충돌을 피하려고 빈 로컬 포트와 고유 프로젝트명을 사용한다. 기본 실행은 결과를 `test-results/compose-integration-result.txt`에 저장하고 시험용 컨테이너·볼륨을 정리한다. 문제가 생기면 같은 폴더에 서비스 로그를 남긴다. `-KeepRunning`을 주면 확인용 서비스를 유지하고 화면·API·인증 서버 주소를 표시한다.

이 문서는 01번 작업의 증거만 기록한다. 02번 필수 업무 기능 마감은 이 게이트의 실제 통합 결과가 확보된 뒤 진행한다.
