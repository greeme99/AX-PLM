# 데이터 이관 가이드

- 문서 ID: AXPLM-MIG-001
- 상태: Draft
- 적용 요구사항: REQ-MIG-001

## 1. 목적과 통제 원칙

이 문서는 기존 Excel·CSV 품목/리비전과 EBOM을 AX-PLM으로 반복 가능하게 이관하고, 원본과 대상의 건수·관계·체크섬을 검증하는 절차를 정의한다. 이관기는 승인 상태를 우회하지 않으며 모든 리비전을 `InWork`로 생성한다. `Review`·`Released` 상태는 정상 승인 워크플로로만 전환한다.

모든 실행은 먼저 `--dry-run`으로 검증하고, 데이터 오너가 오류 0건과 원본 체크섬을 확인한 뒤 실제 반영한다. 실제 반영은 한 트랜잭션으로 처리되어 한 행이라도 실패하면 신규 품목, 리비전, BOM을 전혀 남기지 않는다.

## 2. 입력 형식

입력은 UTF-8 CSV 또는 XLSX다. XLSX는 각각 `parts`, `bom` 시트를 우선 사용하고, 해당 시트가 없으면 활성 시트를 사용한다. 헤더는 영문 소문자를 권장하며 대소문자는 구분하지 않는다.

### 품목·리비전

| 필드 | 필수 | 설명 |
|---|---:|---|
| `part_number` | Y | 전사 고유 품목번호. 대문자로 정규화 |
| `name` | Y | 품목명 |
| `classification` | Y | 분류 코드. 대문자로 정규화 |
| `revision` | Y | 품목 내 고유 리비전 |
| `description` | N | 리비전 설명 |
| `attributes_json` | N | 추가 속성 JSON 객체 |
| `site_code` | N | 사전에 등록된 사업장 코드 |
| `project_id` | N | 프로젝트 접근 범위 |
| `state` | N | 비어 있거나 `InWork`만 허용 |

한 품목에 여러 리비전이 있으면 품목 필드를 반복한다. 같은 품목번호의 이름·분류·사업장·프로젝트가 행마다 다르면 전체 실행이 실패한다.

### EBOM

| 필드 | 필수 | 설명 |
|---|---:|---|
| `parent_part_number` | Y | 상위 품목번호 |
| `parent_revision` | Y | 상위 리비전 |
| `child_part_number` | Y | 하위 품목번호 |
| `child_revision` | Y | 하위 리비전 |
| `find_number` | Y | 상위 리비전 내 고유 순번 |
| `quantity` | Y | 0보다 큰 수량 |
| `unit` | N | 기본값 `EA` |
| `reference_designators` | N | 회로 참조기호 목록 |

템플릿은 `docs/templates/migration-parts.csv`, `docs/templates/migration-bom.csv`를 사용한다.

## 3. 실행 절차

API 가상환경을 활성화하고 스키마 마이그레이션이 끝난 대상 DB의 `AXPLM_DATABASE_URL`을 설정한다.

```powershell
axplm-migrate `
  --parts C:\migration\parts.xlsx `
  --bom C:\migration\bom.xlsx `
  --actor migration.operator `
  --report C:\migration\evidence\dry-run-report.json `
  --dry-run
```

오류가 0건이면 동일한 입력 파일과 실행 계정으로 `--dry-run`만 제거해 반영한다. 실제 반영 후 같은 명령을 재실행해도 동일 데이터는 재사용되어 중복 생성되지 않아야 한다.

```powershell
axplm-migrate `
  --parts C:\migration\parts.xlsx `
  --bom C:\migration\bom.xlsx `
  --actor migration.operator `
  --report C:\migration\evidence\commit-report.json
```

## 4. 자동 검증

이관기는 다음 조건을 반영 전에 검사한다.

- 필수 열·필수값과 JSON 속성 형식
- 알려지지 않은 사업장, 품목, 리비전 참조
- 같은 품목의 상충 정의와 같은 상위 리비전의 중복 순번
- 수량 0 이하, 자기참조, 기존 및 신규 데이터를 합친 BOM 순환
- 대상에 이미 존재하는 품목/BOM과 원본 필드의 불일치
- 승인 상태를 직접 주입하려는 입력

대사 보고서에는 실행 상태, UTC 생성시각, 정규화된 전체 원본의 SHA-256, 원본 행 수, 생성/재사용 건수가 포함된다. 실제 반영으로 생성된 모든 객체에는 같은 원본 체크섬을 참조하는 `migration.created` 감사 이벤트가 기록된다.

## 5. 승인 및 보관

모의이관마다 입력 원본, 대사 JSON, 오류 정제 내역, 실행 로그를 같은 증적 묶음으로 보관한다. 실제 전환은 다음 조건을 모두 만족해야 한다.

- 최소 2회 전체 모의이관 성공
- 원본-대상 필수 관계 100% 정합, 합의 필드 정확도 99.9% 이상
- 치명 오류 0건, 파일 이관은 별도 SHA-256 100% 일치
- 데이터 오너, 품질, 운영 책임자의 Go 승인

현재 CLI 범위는 품목·리비전·EBOM이다. 문서 파일과 공유폴더는 MinIO 검사 파이프라인이 완료된 뒤 같은 체크섬·감사 원칙으로 확장한다.
