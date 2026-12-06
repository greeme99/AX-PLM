# AX-PLM 개발진척 리포트 v1.3.0

| 항목 | 값 |
|---|---|
| 문서 ID | AXPLM-RPT-PROGRESS-001 |
| 버전·기준일 | **v1.3.0 · 2026-12-07** |
| 이전 버전 | v1.0.0~v1.2.0 (2026-12-01) |
| 현재 판정 | **1차 MVP · 게이트 01 통과 · G2-3/G2-4/R1.1~R1.3 핵심 기능 및 실환경 통합·성능·DR 검증 완료** |

## 1. v1.2.0 → v1.3.0 주요 진척 요약 (1~13순위 완결)

| 영역 | 완료 내용 | 실검증 증적 |
|---|---|---|
| **QMS↔PLM 기준정보 연계 (1·8·10순위)** | `B-02` `seed-qms-plm-client.sh`, `B-04` `REQ-QP-001` 전 항목 회신, `R2`(`OBSOLETE`), `R3`(`asOf`), `R4`(`DEC-QP-002` CC/SC/KPC), `R5`(캐시 무효화 이벤트), `R6`(`productGroup`), QMS `PLM_API_CONTRACT=platform` | `seed-qms-plm-client.sh` OK 16 · FAIL 0, `h08-g23-real-keycloak-e2e.mjs` **7/7 PASS**, `p10-qms-platform-plm-e2e.mjs` **3/3 PASS** |
| **Platform PLM 정본 G2-3 · G2-4 · R1.2/R1.3 (2·5·12순위)** | `006_engineering_change.sql`(ECR/ECO + 원자적 릴리즈 + Outbox 3종), `007_engineering_document_and_characteristics.sql`, `008_compliance_eol.sql`(RoHS/REACH EBOM 롤업 · EOL/공용부품) | `axedp` 006~008 적용, `apps/plm` **64/64 PASS**, `plm-web` 프로덕션 빌드 **PASS** |
| **1차 릴리스 게이트 01 (3·7순위)** | 실 Docker Compose(PostgreSQL 0001–0010·Keycloak·OpenSearch·NATS·MinIO·ClamAV) 및 실 Keycloak PKCE S256 SSO(`H-03`) | `run-compose-integration.sh` **14/14 PASS**, `verify-keycloak-pkce-sso.mjs` **3/3 PASS** |
| **AX-PLM 웹 작업공간 & R1.1 (4·6·7·11순위)** | `/documents`(인라인 미리보기·다운로드 감사·리비전 비교), `/admin`, `/ai`(ACL 근거 기반 질의), `PartWorkspace` 열 설정·필터 (Placeholder **0건**) | `apps/web` **10/10 PASS**, GitHub Pages 자동 배포 **success** |
| **이관·성능·DR·CI/CD (8·9·13순위)** | `G3` MDM→PLM 대사 CLI, 공유폴더 SHA-256 대사 CLI, 10,000라인 BOM 벤치마크, 실 PG DR 백업/복구, GitHub Actions CI, K8s HA 매니페스트 | `G3` `READY_FOR_DRY_RUN`, 체크섬 대사 **100%**, 10k BOM **p95 12.88ms**, DR **14/14 테이블 · RTO 5s** |
