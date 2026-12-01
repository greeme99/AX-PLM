# 데이터베이스 마이그레이션

운영 환경은 애플리케이션의 자동 테이블 생성을 사용하지 않습니다. PostgreSQL 관리자 승인 후 마이그레이션 러너가 `schema_migrations`를 확인하여 아직 적용되지 않은 연속 버전만 적용합니다. 이미 적용된 SQL은 재실행하지 않으며 이력에 공백 또는 알 수 없는 버전이 있으면 중단합니다.

```powershell
axplm-db-migrate --database-url $env:AXPLM_DATABASE_URL --dry-run
axplm-db-migrate --database-url $env:AXPLM_DATABASE_URL
```

적용 전 백업·복구 가능성과 dry-run 결과를 확인하고, 적용 후 `schema_migrations`와 API 준비 상태를 검증합니다. 이미 적용된 마이그레이션을 수정하지 않고 새 버전 파일을 추가합니다. 각 파일은 자체 트랜잭션과 자신의 버전 기록을 포함해야 합니다.
