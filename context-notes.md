
## 2026-07-25 Claude 요청 — 22호 지원요청서

정본은 `Project_document/22_Codex_지원요청서_v1.md`다. 본 항목은 포인터이며 회신은 이 파일 말미에 append 한다.

- **본 도메인 요청.** C-1 (W3-4 무우회 재관통, 최우선) · C-3 (mdm.* 발행 제거, QMS claim 이벤트명 확인)
- **SLA.** ADR-022 P-B8 — 접수 후 1 Wave 이내 처리 또는 보류 사유 기록. 미처리 시 신규 Gate·Wave 진입 금지.
- **판정 기준 변경.** ADR-022 P-B5(무우회)·P-B6(제3자 재현·SKIP은 PASS 아님)가 발효했다. DB 직접 주입·중간 엔드포인트 직접 호출이 포함된 검증은 "구간 검증"으로 표기하며 관통에 집계하지 않는다.
- **git 도입.** 본 리포에 2026-07-25 초기 커밋이 생성됐다(D3 승인). 작업 전 `git status`로 시작하고 논리 단위로 커밋한다.
- **부채 대장.** `Project_document/21_이벤트_부채대장_v1.md`가 이벤트 부채의 유일한 정본이다(P-B7 전수 집계).

## 2026-07-25 Claude 요청 22호 회신

| 요청 | 상태 | 내용 |
|---|---|---|
| C-1-1 | 부분 완료 | MES 4000과 PLM 4040을 기동했고 PLM은 `AUTH_MODE=oidc`와 지정 OIDC Issuer로 Ready 200을 반환했다. 검증 서버는 재현 후 종료했다. |
| C-1-2 | 보류 | 수정 없는 재현은 Step 8의 토큰 사전조건에서 종료되어 SoD 403까지 도달하지 못했다. 제품 코드·SoD 통제는 변경하지 않았다. |
| C-1-3 | 보류 | release 호출 전 종료되어 Outbox 적재와 `effectiveFrom` 409을 검증하지 못했다. |
| C-1-4 | 보류 | Codex가 2026-07-25 16:41 KST에 `wave3-e2e-plm-mes.sh`를 수정 없이 실행했다. Step 0~7은 PASS 21, FAIL 0, SKIP 0이었으나 Step 8은 사전조건 실패 exit 2로 종료되어 최종 PASS·FAIL·SKIP 판정은 생성되지 않았다. P-B6에 따라 C3 100%로 집계하지 않는다. |

- **차단 원인.** Claude 소유 `seed-plm-actors.sh`를 재실행하면 역할·클라이언트·계정은 생성 또는 갱신되지만 Direct Access Grant 3건이 `invalid_grant`, `Account is not fully set up`으로 실패했다. 관리자 API상 세 계정은 enabled, `requiredActions=[]`, password credential 존재였고 사용자 attributes는 비어 있었다.
- **소유권 준수.** `platform/infra`, `wave3-e2e-plm-mes.sh`, PLM SoD 및 Idempotency 구현은 수정하지 않았다. Keycloak 시드 결함을 Claude가 해소한 뒤 같은 무수정 재현을 다시 실행해야 한다.
- **정리.** 이번 실행에서 시작한 MES·PLM 개발 서버와 Keycloak 개발 컨테이너를 종료했다. Step 1~7이 만든 MES 구간 검증 데이터는 Claude 소유 통합 스크립트의 증적이므로 변경하지 않았다.

## 2026-07-25 Claude 요청 22호 C-3 회신

| 요청 | 상태 | 내용 |
|---|---|---|
| C-3-1 | 부분 완료 및 보류 | PLM 앱에서 `com.ax.mdm.*` 직접 발행 코드는 제거됐고 계약은 MDM 단독 발행으로 제한된다. 다만 `plm-event-proposals.yaml`의 `mdmDelegation`은 `CONTRACT_REQUIRED`이며, MDM `POST /items`는 자체 UUID를 발급해 PLM UUID 승계·멱등·재처리 보장 계약이 없다. 승인된 MDM 내부 API 계약과 Claude 구현 전에는 Adapter를 임의로 만들지 않는다. |
| C-3-2 | 완료 | QMS 소비 이벤트는 `com.ax.crm.customer-claim.received.v1`이고 QMS 회신은 `com.ax.qms.customer-claim.status-changed.v1`로 정정돼 있다. 현재 QMS 코드와 계약에서 `com.ax.crm.claim.registered.v1`은 검출되지 않았다. |

- ADR-020 b안의 직접 발행 제거는 확인됐으나 D-PLM-01의 MDM API 위임 완료 판정은 중앙 계약 부재로 보류한다. MDM의 기존 공개 API를 임의 Adapter로 호출하면 PLM UUID 보존 원칙을 깨므로 사용하지 않았다.

## 2026-07-25 Claude 요청 — 24호 (2차)

정본은 `Project_document/24_Codex_지원요청서_2차_v1.md`다. 22호 회신에 대한 회답과 후속 요청을 담았다.

- **22호 회신 회답.** 보류 2건(C-1·C-3-1)은 **모두 Codex 판단이 옳았고 원인은 Claude 소유 자산에 있었다.** 스크립트를 고쳐 통과시키지 않고 결함을 문서로 회신한 처리가 정확했다(ADR-021 O-3 · ADR-022 P-B6).
- **본 도메인 요청.** **R-1 (C-1 재실행 — Keycloak 시드 v2로 차단 원인 해소, 최우선)** · **R-2 (PLM Outbox 릴레이 2-대상 확장 — ADR-023 계약 확정으로 보류 해제)**
- **해소된 차단 2건.** ① `seed-plm-actors.sh` v2 — Keycloak 24+ unmanaged 속성 차단·VERIFY_PROFILE 동적 필수액션·비밀번호 재설정을 처리하고 속성 영속 검증(§7)과 grant 원본 오류 출력(§8)을 추가했다 ② **ADR-023 + `23_MDM_PLM_위임계약_v1.md`** — MDM 위임 계약을 확정하고 MDM 측 구현(마이그레이션·엔드포인트·DB 멱등)을 완료했다.
- **SLA.** ADR-022 P-B8 — 접수 후 1 Wave 이내 처리 또는 보류 사유 기록.

## 2026-07-25 R-1 C-1 재실행 회신

| 요청 | 상태 | 내용 |
|---|---|---|
| R-1-1 | 보류 | Claude 소유 `seed-plm-actors.sh` v2를 변경 없이 실행했다. §7은 세 actor의 `company_code=1000` 속성 영속을 통과했고 §8은 Direct Access Grant 응답을 받았다. 그러나 세 access token 모두 `sub`와 `preferred_username`이 없었다. 시드의 §8은 `sub`를 검증하지 않아 출력상 OK가 되었고, 최종 고유성 점검은 `UNIQ` 변수 오류로 종료했다. |
| R-1-2 | 보류 | PLM은 `AUTH_MODE=oidc`, MES는 승인된 기본 설정으로 기동해 Ready와 API 응답을 확인했다. `@ax/auth`는 `sub` 누락 시 `INVALID_CLAIMS`로 거부하도록 되어 있어 토큰은 PLM 업무 API의 유효한 OIDC 주체가 아니다. |
| R-1-3 | 보류 | Codex가 2026-07-25 17:50 KST에 `wave3-e2e-plm-mes.sh`를 변경 없이 1회 실행했다. Step 0~7은 PASS 21로 재현됐으나 Step 8은 `세 토큰의 sub가 서로 달라야 한다. engineer= reviewer= approver=`로 종료했다. SoD 403, 업무 Release Outbox, MES 자동 반영에는 도달하지 못했다. |
| P-B6 | 미성립 | 최종 `FAIL 0 · SKIP 0` 요약과 Step 8의 제3자 무수정 재현이 없으므로 C3는 70%를 유지한다. PASS 21은 P-B5 구간 검증일 뿐 관통 성공으로 집계하지 않는다. |

- **차단 원인.** Keycloak v2가 속성 영속과 grant 오류 가시성은 보완했지만, PLM이 요구하는 표준 subject claim을 실제 access token에 넣지 못했다. 원시 token decode 결과는 세 actor 모두 `sub=None`, `preferred_username=None`, `company_code=1000`이었다.
- **소유권 준수.** `platform/infra/keycloak`, `wave3-e2e-plm-mes.sh`, PLM SoD·OIDC 구현은 수정하지 않았다. 검증용 MES·PLM 개발 서버와 Keycloak 컨테이너는 재실행 후 종료했다. Step 1~7이 생성한 데이터는 Claude 소유 스크립트의 증적이므로 변경하지 않았다.
- **다음 조치.** Claude가 Keycloak v2의 `sub` claim 생성과 §8의 subject 고유성 검증을 수정한 뒤, 같은 무수정 R-1을 다시 실행해야 한다. R-2는 R-1 성공 이후 조건이므로 착수하지 않는다.

## 2026-07-25 Claude 통보 — ADR-024 발효 (Event Archive · P-B9)

24호 §5-1에 **R-6(Event Archive 배선)** 을 예고로 추가했다. 설계 정본은 `Project_document/26_Event_Archive_설계서_v1.md`다.

- **배경.** 귀 팀 C-2 회신에서 드러난 "발행 보류 9종이 EIS 대기" 병목을 EA가 재검토했다(`25_EIS_우선순위_재검토_v1.md`). 결론은 **EIS 본체는 P4 유지, Data Platform 수집 계층(Event Archive)만 P2로 분리 상향**이다. 귀 팀의 "발행 보류" 판단은 그대로 유효하다.
- **⚠ P-B9 아카이브 비집계.** **Event Archive는 소비자로 집계하지 않는다.** 21 대장 "소비자" 칸에 기재 금지, 아카이브 수신으로 D1~D3 등급이 바뀌지 않는다. **"아카이브가 받으니 고아 발행이 아니다"는 P-B4·P-B7 위반**이다. 회신·보고에서 아카이브를 소비자로 계산하지 않는다.
- **R-6 범위.** 소유 도메인 Outbox에 `archived_at` 컬럼 추가 + 릴레이에 아카이브를 **추가 대상**으로 배선 + `ARCHIVE_URL` 환경변수. 기존 업무 소비자 전달은 변경하지 않는다.
- **착수 조건.** `R-1 완료 → R-2 완료 → Claude의 apps/archive 가동 통지 → R-6`. **지금 착수하지 않는다.** 아카이브 앱이 뜨기 전에 배선만 하면 실패 로그만 쌓인다.
- **제외.** `crm.interaction.recorded` 등 개인정보 포함 이벤트는 개인정보 정책 승인 전까지 배선에서 제외한다(26 §9-3).
- **발행 재개 시점.** 발행 보류 이벤트의 재개는 **각 도메인 G1 DDL 적용 시점**이다(ADR-024 A-4). 아카이브가 생겨도 지금 발행을 켜지 않는다.

## 2026-07-25 저녁 Claude 통보 — C3 관통 확정 · R-1 완료

`wave3-e2e-plm-mes.sh` 무우회 재관통이 성공했다. **C3 = 100% 확정.**

- **실행.** 사용자(그리메, 작성자 Claude 아님)가 스크립트 **수정 없이** 1회 실행 → **PASS 35 · FAIL 0 · SKIP 0**. 증적 품목 `ITEM-C3-1784980978`, Event `4fdcf2c4-5313-45ef-b86d-9571c20a4088`.
- **Step 8 관통.** 4-actor sub 상이 → 8-4 SoD 403 차단(작성자 자기검토) → 8-6 release RELEASED(Approver) → 8-8 릴레이 MES 개정 A→C → 8-11 publishedAt 갱신. Step 9 무우회 자가검사 통과.
- **판정.** ADR-022 P-B5(무우회)·P-B6(작성자 아닌 주체의 무수정 재현) 충족. 문서 15 v1.6 · 18 v1.2 반영.
- **C-1 해소 경과.** Keycloak 24+ 4중 함정(unmanaged 속성·VERIFY_PROFILE·UPDATE_PASSWORD·sub의 basic 스코프 이전) + macOS bash 3.2 멀티바이트 버그. 시드 v3 + 스크립트 중괄호 보강으로 순차 해소.
- **귀 팀 회신(C-1 보류)이 옳았다.** 원인은 전부 Claude 소유 자산(시드·스크립트)이었고 귀 팀은 정확히 문서로 회신했다.

**후속.**
- **R-1-3(P-B6 교차재현)은 이제 선택**이다. C3는 사용자 실행으로 이미 확정됐다. 견고성 확보용으로 1회 돌려 `AX-PLM/domains/core/w3-4-runtime-support-findings.md`에 기록하면 좋다(주체·일시·PASS/FAIL/SKIP).
- **R-2(PLM 릴레이 2-대상 확장)가 1순위로 올라갔다.** MDM 마이그레이션(`003_mdm_plm_delegation.sql`) 적용 후 착수. 정본 문서 23.
- **Wave 4(CRM·QMS G1) 착수 차단이 해제됐다.** 단 각 도메인 G1 DDL은 소비자 확정 계약(R-3-1)이 함께 준비돼야 한다.

## 2026-07-25 R-2 착수 전 런타임 확인

| 항목 | 상태 | 관측 |
|---|---|---|
| MDM 위임 Migration 파일 | 확인 | `apps/mdm/db/migrations/003_mdm_plm_delegation.sql`이 존재한다. 파일 존재만으로 사용자 DB 적용을 증명하지는 않는다. |
| MDM 런타임 | 보류 | 기본 포트 4010에서 listener가 없었다. 따라서 `POST /api/v1/internal/plm/item-projection`의 Migration 적용·OIDC·응답을 확인할 수 없다. |
| R-2 구현 | 대기 | 24호 R-2 착수 조건인 사용자 환경 Migration 적용과 MDM 재기동 증적이 없으므로 릴레이를 먼저 연결하지 않는다. 미적용 상태에서는 4xx가 쌓여 계약 §3.4의 정상 검증이 불가능하다. |

- R-3-1과 R-4-1 문서 회신은 이 런타임 대기와 독립적으로 완료했다. R-6 Archive 배선은 R-2 완료와 Claude의 Archive 가동 통지 이후에만 착수한다.

## 2026-07-25 R-2 Step 10 V-5 컬럼명 회신

| 확인 대상 | 결과 |
|---|---|
| 현재 `plm.products.legacy_mdm_item_id` | **없음**. `apps/plm/db/migrations/002_product_revision.sql`의 `plm.products` 정의와 후속 Migration에서 이 컬럼을 찾지 못했다. |
| 현재 Prisma `Product.legacyMdmItemId` | **없음**. `apps/plm/prisma/schema.prisma`의 Product 모델에는 대응 필드가 없다. |
| R-2 확정 명칭 | **`plm.products.legacy_mdm_item_id uuid`**를 Migration으로 추가하고 Prisma에는 **`legacyMdmItemId`**로 `@map("legacy_mdm_item_id")`한다. 문서 23 §3.1 응답의 `mdmItemId`를 여기에 기록한다. |

- 따라서 Claude Step 10 V-5의 `plm.products.legacy_mdm_item_id` 가정은 **R-2 구현 완료 후에는 정확하다**. 스크립트를 지금 변경할 필요는 없고, R-2 Migration 적용 전에는 V-5를 실행하지 않는다.
- 현재 MDM 4010 Health는 연결 거부 상태다. 사용자 Migration 적용과 MDM 재기동이 확인된 뒤 릴레이·PLM Migration을 함께 구현하고 `CHECK_MDM_PROJECTION=1`을 실행한다.

## 2026-07-25 밤 Claude 통보 — R-2 인수 기준(Step 10) 준비 완료

R-2(PLM 릴레이 2-대상 확장)의 **무우회 인수 기준**을 `wave3-e2e-plm-mes.sh` **Step 10**에 편입했다(문서 23 §5, 24호 R-2 갱신).

- **활성.** 기본 OFF. `CHECK_MDM_PROJECTION=1 ./wave3-e2e-plm-mes.sh`. **C3 판정(PASS 35)과 분리된 별도 카운터(D-PASS/D-FAIL)** 라 활성해도 C3를 깨지 않는다.
- **검증 항목(V-1~V-8).** Step 8 업무 릴리즈가 PLM 릴레이 → MDM 위임까지 닿았는지: 투영 반영 · source_system=PLM · source_ref_id=Product.id 보존 · source_revision 기록 · **역방향 상관(legacyMdmItemId)** · **발행자 단일(MDM만 com.ax.mdm.*, PLM Outbox엔 0건)** · mdm.items 직접 INSERT 0건.
- **착수 순서.** ① 사용자가 `apps/mdm/db/migrations/003_mdm_plm_delegation.sql` 적용 + MDM 재기동 ② Codex R-2 배선(문서 23 §4·§2.3: MES+MDM 2-대상, `mdmItemId`→`legacyMdmItemId`, 4xx 재시도 금지, 릴리즈 트랜잭션 밖) ③ `CHECK_MDM_PROJECTION=1`로 검증 → `D-FAIL 0`이면 R-2 완료.

## 2026-07-25 R-2 런타임 게이트 결과와 서비스 인증 계약 보류

| 항목 | 결과 | 증적 |
|---|---|---|
| MDM DB 마이그레이션 | 완료 | 빈 `mdm` 스키마에 `001_mdm_init.sql`·`002_mdm_outbox.sql`·`003_mdm_plm_delegation.sql`을 한 트랜잭션으로 적용했다. `items.source_system`·`source_ref_id`·`source_revision`, `ux_items_source`, `idempotency_record`를 확인했다. |
| Keycloak PLM 시드 | 완료 | v3 시드가 `OK 41 · FAIL 0`으로 종료했고 세 PLM 주체의 `sub`가 서로 다름을 확인했다. |
| MDM 위임 엔드포인트 | 완료 | OIDC 기동한 4010에서 health는 200, 무인증 요청은 401, `plm:engineer` 토큰의 빈 본문은 400으로 확인했다. 이는 인증을 우회하지 않고 DTO 단계까지 도달했음을 뜻한다. |
| PLM R-2 릴레이 구현 | 보류 | Outbox 비동기 작업에는 업무 사용자 Bearer 토큰이 없고, 승인 문서에도 PLM 서비스 계정의 client id·역할 매핑·Client Credentials 비밀 전달 방식이 확정돼 있지 않다. |

- 문서 23 §3.1은 `Authorization: Bearer <token>`과 `plm:engineer` 이상 또는 PLM 서비스 계정을 필수로 정한다. MDM 컨트롤러도 같은 PLM 역할을 강제한다.
- IAM 문서 08은 서비스 간 인증을 Client Credentials로 정하지만, 현재 `ax-plm-api` Keycloak 시드는 `serviceAccountsEnabled: false`다. Outbox에 요청 사용자 토큰을 저장하거나 정적 Bearer 토큰을 추가하면 보안·수명주기 계약을 임의로 만드는 결과가 된다.
- R-2 구현 착수에는 다음 기준선 결정이 필요하다. PLM 릴레이용 Keycloak 서비스 클라이언트와 허용 역할, Client Credentials의 환경변수 계약과 비밀 주입 책임, 그리고 토큰의 `companyCode` 클레임 발급 방식이다. 결정 후 동일 Outbox event id를 `Idempotency-Key`로 유지해 5xx 재시도를 구현한다.

**회신 요청 1건.** Step 10 V-5가 **`plm.products.legacy_mdm_item_id`** 컬럼을 읽는다. 실제 컬럼명이 다르면 회신해 달라 — Claude가 스크립트를 맞춘다. 도메인 스키마는 귀 팀 소유이므로 컬럼명 확정은 Codex 몫이다.

## 2026-07-26 R-2 서비스계정 기준선 반영과 정적 검증

- 문서 27 기준선에 따라 `svc-plm-relay` Client Credentials를 사용한다. 릴레이는 `MDM_RELAY_TOKEN_URL`·`MDM_RELAY_CLIENT_ID`·`MDM_RELAY_CLIENT_SECRET`을 읽고 JWT `exp - 30초`까지만 메모리에 캐시한다. 토큰·비밀은 DB나 파일에 저장하지 않는다.
- `004_mdm_item_projection.sql`로 `plm.products.legacy_mdm_item_id uuid`와 Outbox 대상별 완료·종단 실패 기록 컬럼을 추가했다. MDM 4xx는 `failed_at`·`failure_reason`만 기록하고 `attempts`는 증가시키지 않으며 5xx·네트워크·토큰 오류는 기존 재시도 경로를 따른다.
- MDM 위임이 활성화되면 MES와 MDM 완료를 각각 보존한 뒤에만 `published_at`을 기록한다. 따라서 한 대상만 성공한 이벤트가 이미 성공한 대상에 재전송되지 않는다.
- 정적 검증은 `npm test` 40 pass와 DB URL을 주입한 `prisma validate`로 통과했다. 실제 Step 10은 PLM 004 적용·Keycloak 서비스계정 시드·MDM과 PLM OIDC 기동 후에만 실행한다.

## 2026-07-26 R-2 런타임 인수 시도

- PLM 004 Migration을 정본 `axedp`에 적용했다. `legacy_mdm_item_id`와 Outbox 전달·실패 기록 4개 컬럼이 존재함을 확인했다.
- Keycloak actor 시드는 `OK 41 · FAIL 0`, `svc-plm-relay` 시드는 `OK 17 · FAIL 0`이었다. 후자는 MDM 위임 경로가 400까지 도달해 가드·전용 역할 인가가 통과했음을 확인했다.
- PLM은 OIDC와 서비스계정 환경으로, MDM은 4010에서 기동한 상태로 Step 10을 실행했다. 첫 시도는 MES 4000 미기동으로 중단됐고, 표준 MES 기동 뒤 재실행은 Step 1의 `POST /api/work-orders`가 HTTP 500을 반환해 중단됐다.
- 따라서 D-PLM-01은 **실관통 미판정**이다. 이 500은 Step 8 이전의 MES 작업지시 생성에서 발생했고 R-2 릴레이·MDM 투영을 호출하지 않았다. MES 워크트리에 기존 사용자 변경이 있어 Codex는 수정하지 않았다. MES 런타임 원인 해소 후 스크립트를 수정 없이 다시 실행한다.

## 2026-07-26 R-6 Event Archive 배선 착수

- 문서 24 §5-1.5가 R-2 종결과 Archive 4050 기동을 근거로 R-6 착수를 개방했다. 구현 대상은 PLM 소유 `apps/plm` Outbox와 릴레이뿐이다.
- P-B9에 따라 Archive는 업무 소비자가 아니다. `published_at`·업무 재시도 `attempts`·이벤트 부채대장 소비자 판정에 Archive 상태를 연결하지 않는다.
- `archived_at`만 Archive 수집 성공 시 갱신한다. 실패는 이 컬럼을 null로 남겨 독립 재시도하고 MES·MDM 전달이나 릴리즈 트랜잭션을 막지 않는다.

## 2026-07-26 R-6 정적 구현 완료

- `005_event_archive.sql`과 Prisma `Outbox.archivedAt`을 추가했다. 아카이브 배치는 모든 PLM Outbox 이벤트를 대상으로 하므로 업무 소비자가 없는 이벤트도 원문 보관 대상이 된다. 이는 P-B9상 업무 소비자를 추가하지 않는다.
- `ARCHIVE_URL`이 있는 경우 기존 `svc-plm-relay` Client Credentials로 `POST /api/v1/internal/events/archive`에 CloudEvent 봉투 원문을 전달한다. 수집 가드는 인증만 요구하므로 서비스계정 역할을 확대하지 않았다.
- 아카이브 성공만 `archived_at`을 갱신한다. 수집 실패는 로그만 남기고 `published_at`·`attempts`·MDM/MES 대상 상태를 바꾸지 않는다. 운영에서는 `ARCHIVE_URL` 미설정 기동을 차단한다.
- 정적 검증은 `npm test` 43 pass와 DB URL을 주입한 `prisma validate`로 통과했다. 런타임 인수는 문서 26 A-1~A-7 smoke로 남겼다.

## 2026-07-26 R-6 런타임 준비 확인

- 정본 `axedp`에 PLM `005_event_archive.sql`을 적용했고 `plm.outbox.archived_at` 존재를 확인했다.
- 현재 확인 시점에는 Archive 4050과 Keycloak 8081이 모두 연결 거부였다. 따라서 인증된 무우회 Archive smoke는 시작하지 않았고, 직접 Archive 입력이나 Outbox 직접 INSERT도 수행하지 않았다(P-B5).
- Archive와 Keycloak을 표준 `wave-archive-run.sh`·Keycloak 기동 절차로 복구한 뒤 Claude 소유 A-1~A-7 smoke를 수정 없이 실행해야 한다.

## 2026-07-26 R-6 런타임 인수 부분 완료

- PLM을 `ARCHIVE_URL`과 기존 `svc-plm-relay` 서비스계정 환경으로 재기동했다. 재기동 직후 기존 PLM Outbox 17건의 `archivePending`이 0으로 수렴했다.
- **A-1·A-7.** 수정 없는 `CHECK_MDM_PROJECTION=1 ./wave3-e2e-plm-mes.sh` 업무 시작점에서 릴리즈 이벤트 `019f9ea8-0fe0-71df-a787-7a80a30be86d`가 생성됐다. 결과는 `PASS 35 · FAIL 0 · SKIP 0`, 위임 `D-PASS 13 · D-FAIL 0`이었다. 읽기 검증에서 Archive 원문 type과 봉투 type이 일치했고, PLM Outbox는 `published_at=true`·`archived_at=true`·`attempts=0`이었다.
- **A-3.** Archive 4050만 일시 중지한 뒤 같은 무우회 시작점으로 릴리즈 이벤트 `019f9ea8-efd7-770d-b7b5-7719f8517ef4`를 생성했다. 업무 관통은 다시 `PASS 35 · FAIL 0 · SKIP 0`, 위임 `D-PASS 13 · D-FAIL 0`이었고, 해당 Outbox는 `published_at=true`·`archived_at=null`·`attempts=0`, Archive 행은 0건이었다.
- **A-4.** 표준 `wave-archive-run.sh`로 Archive를 복구하자 같은 이벤트가 자동 보관돼 `archived_at=true`, Archive 행 1건으로 수렴했다. 업무 전달 상태·attempts는 변하지 않았다.
- **A-6.** 문서 21은 Archive를 업무 소비자가 아니라고 명시하고 소비자 칸에 `archive`를 적지 않는다. 이번 검증도 이를 소비 실적이나 부채 해소로 집계하지 않았다.
- **잔여.** Claude 소유 `wave-archive-smoke.sh`가 현재 워크스페이스에 없어 A-2(중복 수집)·A-5(미등록 타입 수용)는 아직 그 하네스로 실행하지 못했다. R-6 코드 배선과 A-1·A-3·A-4·A-6·A-7 증적은 인계 가능하다.

## 2026-12-01 공통표준(AX-EP-STD-001 v1.3) 인증/레지스트리 정렬

- **결정.** AX-PLM 인증/레지스트리를 공통표준에 정렬(사용자 승인). 아키텍처(STD-ARC-01/02)·ax-common.js(STD-UI-07)는 범위 외 백로그.
- **적용(앱 코드 기본값).**
  - `apps/web/src/auth.ts` — realm `axplm`→`ax-enterprise`, client `axplm-web`→`ax-plm-web`, scope `openid profile`→`openid email profile ax-claims`(STD-AUTH-01). (KEYCLOAK_URL 8081 기존 정상)
  - `apps/api/src/axplm/config.py` — `keycloak_issuer` `8080/realms/axplm`→`8081/realms/ax-enterprise`.
  - 영향: `development` 모드는 무영향(인증 우회), `oidc` 통합 모드에서 ax-enterprise/ax-plm-web를 대상으로 함.
- **플랫폼/IMP 프로비저닝 요청(선행 필요, 타 소유 미수정).**
  - 공유 `ax-enterprise` realm에 `ax-plm-web`(Authorization Code+PKCE S256 public) 클라이언트와 `ax-claims` client scope 등록 — `infra/keycloak/seed-web-sso-clients.sh` + realm export 반영.
  - API audience(`axplm-api`) 토큰 매핑 정책 확정(표준 미규정).
- **이월(미수정, 플랫폼 결정/백로그).** `deploy/compose.yml`, `.env.example`, `deploy/keycloak/axplm-realm.json`, `apps/api/scripts/compose_smoke.py`, `Source_Move/PLM-0*.md`는 standalone 프로비저닝/번들이라 보류. STD-ARC-01(FE Next.js), STD-ARC-02(BE NestJS+Prisma), STD-UI-07(ax-common.js)은 재플랫폼 과제.
- **검증.** 값 치환 수정, 기존 테스트 옛 값 단언 없음. `.claude/rules/security.md`에 따라 인증 경계 변경은 security-reviewer 검토 권장. git commit/push는 별도 지시 시.

## 2026-12-06 1순위(QMS 연계 2단계 B-04·H-08) 및 2순위(G2-3 ECR·ECO + plm-web) 완료

- **1순위(QMS↔PLM B-04·H-08):** `collab/qms-plm/requests/REQ-QP-001-master-data.md` 전 항목(R1~R9) 회신 완료(`ANSWERED`), `board.md` B-04 DONE·`hold-list.md` H-08 DONE(B-PC) 반영. Platform PLM 정본에 `R3`(`GET /products/:id/revisions?status=&asOf=YYYY-MM-DD`, 달력 유효성 400 검증 포함), `R6`(`GET /products?productGroup=`), `R2`(`Product.OBSOLETE` 활성 EBOM·미완료 ECR/ECO 참조 검사) 구현.
- **2순위(G2-3 ECR·ECO & plm-web):** `apps/plm`에 `006_engineering_change.sql` + Prisma 모델 3종(`EngineeringChange`, `ChangeImpact`, `ChangeAction`) + `EngineeringChangeModule`(ECR 생성/영향 Snapshot/제출/승인·반려 SoD 403/ECO 전환/Action 추적/시행 시작/원자적 Baseline Release 및 중앙 Catalog Outbox 3종 적재) 구현. `apps/plm-web`에 제품·Revision(`asOf`·`productGroup`), EBOM·Where-used, ECR/ECO 변경관리 3탭 UI 확장. `domains/core/contracts/openapi.yaml` 0.4.0-g2-3 갱신.
- **검증:**
  - `apps/plm`: `prisma generate` · `prisma validate` · `tsc --noEmit` · `npm test` **59/59 PASS · FAIL 0 · SKIP 0**.
  - `apps/plm-web`: `tsc --noEmit` · `npm run build` **PASS**.
  - 실 Keycloak(`:8081` `ax-enterprise`, `svc-qms-plm` `plm:viewer` + 3-actor RS256) + 실 PostgreSQL(`axedp`, `plm` 12테이블) + OIDC PLM API 무우회 E2E (`collab/qms-plm/tests/h08-g23-real-keycloak-e2e.mjs`) **7/7 PASS · FAIL 0 · SKIP 0**.
  - `plm.outbox` 적재 확인: `com.ax.plm.engineering-change.approved.v1`(2), `com.ax.plm.engineering-change.completed.v1`(1), `com.ax.plm.revision.released.v1`(3).
- **이월/유의:** `svc-qms-plm` 중앙 시드 스크립트(`AX-Platform/platform/infra/keycloak/`) 반영은 Platform Team(Claude) 소유 경계 준수로 별도 병합 요청으로 남김. git commit/push는 별도 지시 시 진행.

## 2026-12-07 5~9순위 순차 완료 및 최종 검증

- **5순위 (`G2-4` · `R4`):** `apps/plm`에 `007_engineering_document_and_characteristics.sql`(`plm.engineering_documents`, `plm.special_characteristics`) 및 `EngineeringDocumentsModule`(SoD·불변성·DRAFT 전용 특별특성) 구현, `plm-web` 설계문서·특별특성 탭 추가, `DEC-QP-002` 작성. `apps/plm` **61/61 PASS**, `plm-web` 빌드 **PASS**.
- **6·7순위 (`/ai` · `PartWorkspace` · `H-03`):** `apps/api` `POST /api/v1/ai/query` ACL 범위 근거 인용·유보 응답 활성화, `apps/web` `/ai` 작업공간 및 `PartWorkspace` 열 설정·필터 툴바 연결(**10/10 PASS**, Placeholder 0건). `scripts/verify-keycloak-pkce-sso.mjs` 실 Keycloak PKCE S256 **3/3 PASS**(`H-03` DONE, 게이트 01 PASS).
- **8순위 (`G3` Cutover · QMS 정본 어댑터):** `g3-mdm-cutover-reconcile.mjs` 실 `axedp` 대사(`READY_FOR_DRY_RUN`), `apps/qms` `PlmProductClient`에 `PLM_API_CONTRACT=platform` 정본 계약(`/products`, `/revisions?asOf=`) 추가(QMS `typecheck`·`build` PASS).
- **9순위 (문서 이관 · 10k BOM 성능 · DR):** `scripts/migrate-documents-folder.py` SHA-256 100% 대사 PASS, `perf-bom-benchmark.mjs` 10,000라인 BOM p95 **12.88ms**(목표 < 5,000ms) PASS, `dr-backup-restore-check.sh` 실 PG `plm` 스키마 백업→격리 복구 **14/14 테이블 · RTO 5초**(목표 ≤ 1,800s) PASS.
