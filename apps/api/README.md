# AX-PLM API

FastAPI와 SQLAlchemy로 구현한 AX-PLM 코어 수직 슬라이스입니다. 로컬 단위 시험은 SQLite, 통합·운영 환경은 PostgreSQL을 사용합니다.

개발 헤더 인증은 `AXPLM_AUTH_MODE=development`에서만 동작합니다.

- `X-User-ID`: 개발 사용자 ID
- `X-Roles`: 쉼표로 구분한 역할
- `X-Site-IDs`, `X-Project-IDs`: 개발용 접근 범위

운영에서는 `AXPLM_AUTH_MODE=oidc`와 Keycloak issuer/audience를 설정해야 합니다.

## 품목·BOM 이관

운영 데이터에는 먼저 `--dry-run`을 실행하고 생성된 대사 JSON을 데이터 오너가 승인해야 합니다.

```powershell
axplm-migrate `
  --parts ..\..\docs\templates\migration-parts.csv `
  --bom ..\..\docs\templates\migration-bom.csv `
  --actor migration.operator `
  --report migration-report.json `
  --dry-run
```

CSV와 XLSX를 지원합니다. XLSX는 `parts`, `bom` 시트를 우선 사용하며 시트가 없으면 활성 시트를 읽습니다. 상세 절차는 `docs/data-migration-guide.md`를 따릅니다.
