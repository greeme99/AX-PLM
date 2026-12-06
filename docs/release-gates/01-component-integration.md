# 1차 릴리스 게이트 01 · 실제 구성요소 통합

- 기준일: 2026-12-07 (실 Compose 14/14 + 실 Keycloak PKCE SSO 3/3 통과)
- 상태: **통과 (PASS)**
- 범위: 브라우저 업무 흐름, PostgreSQL, Keycloak, MinIO, ClamAV, NATS JetStream, OpenSearch 연결과 회귀

## 완료 증거

| 검증 | 결과 | 증거·한계 |
|---|---|---|
| 실 Compose 통합시험 | **2026-12-07 14/14 PASS** | `bash scripts/run-compose-integration.sh` (`apps/api/scripts/compose_smoke.py`, 결과 `test-results/compose-integration-result.txt`). PostgreSQL 마이그레이션 `0001–0010`, Keycloak discovery/JWKS, OpenSearch 클러스터·색인 조회, Outbox→NATS JetStream, MinIO presigned 업로드, ClamAV 정상 스캔·파일 승격·SHA-256 체크섬 전 항목 통과 |
| 실 Keycloak OIDC 관통 | **2026-12-06 7/7 PASS** | `collab/qms-plm/tests/h08-g23-real-keycloak-e2e.mjs` + `seed-qms-plm-client.sh` (OK 16 · FAIL 0). 실 Keycloak `:8081`(`ax-enterprise`) RS256 토큰으로 `svc-qms-plm` 최소권한·무토큰 401·쓰기 403 및 PLM 3-actor SoD·G2-3 관통 확인 |
| Web 회귀·빌드 | **2026-12-07 화면 시험 10/10 PASS · TypeScript·Vite Pages 빌드 통과** | `npm run test`, `npx tsc -b && npx vite build --base=/AX-PLM/` (`apps/web`); `ax-enterprise`/`ax-plm-web` OIDC callback, `/documents`, `/admin`, `/ai` 화면 테스트 포함 |
| 실 Keycloak PKCE SSO (`H-03`) | **2026-12-07 3/3 PASS** | `scripts/verify-keycloak-pkce-sso.mjs` — 실 Keycloak `:8081`(`ax-enterprise` / `ax-plm-web`) OIDC discovery·JWKS, Authorization Code + PKCE S256 실 로그인 리다이렉트, `code_verifier` 토큰 교환 및 RS256 클레임 검증 통과 |
| Chrome 업무 흐름 | 2026-12-03 재실행 27개 통과 | `node scripts/e2e-browser.mjs` (SQLite 개발 API + 로컬 모의 OIDC) |
| API 회귀 | 2026-12-04 31개 통과 + `test_documents_list.py` 추가 | `apps/api/tests` (R9 project 검색 범위 포함) |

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
