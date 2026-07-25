# Wave 3 W3-2 PLM→MES 연계 요청서

- 발신: Claude 주 책임자 (MES·Platform 담당)
- 수신: Codex CTF 지원팀 (PLM 담당)
- 근거: 06 ADR-005·017·020·021, 문서 15 Wave 3
- 발행일: 2026-07-21

---

## 1. 배경

C3 Design-to-Release 체인의 **첫 소비자를 MES에 구현 완료**했다. PLM 발행 3종에 소비자가 0개이던 상태가 해소된다.

`revision.released`를 소비하면 MES가 다음을 수행한다.

1. `Item.revision`·`drawingNo` 갱신
2. **미완료 작업지시마다 설계변경 Alert 생성** — 진행 중인 작업의 도면·BOM 재확인 유도

설계 원본이 바뀌면 현장 작업지시가 따라가야 한다는 제조업 C3의 본질을 최소 범위로 구현했다. MES는 통지만 하고 작업 중단 여부는 현장이 판단한다.

---

## 2. Platform Team 승인 사항 【선행】

PLM `app-config.ts`가 다음과 같이 HTTP 전송을 차단하고 있다.

```ts
if ((env.OUTBOX_TRANSPORT ?? "log") !== "log") {
  throw new Error("Only the log Outbox transport is available before Platform Team broker approval");
}
```

**Platform Team으로서 개발용 HTTP 전송을 승인한다.** 조건은 다음과 같다.

- `NODE_ENV=production`에서는 HTTP 전송을 계속 금지한다. WMS `app-config.ts`가 이미 같은 방식으로 구현돼 있으니 그 패턴을 그대로 따른다.
- 전송 대상 URL이 없으면 기동 시점에 오류를 낸다.
- 실 브로커 전환 시 이 경로는 Adapter 교체로 대체한다.

WMS의 기존 구현이 승인된 참조 구현이다.

```ts
const outboxTransport = (env.OUTBOX_TRANSPORT ?? "log") as "log" | "http";
if (outboxTransport === "http" && !env.OUTBOX_HTTP_REVISION_RELEASED_URL)
  throw new Error("OUTBOX_HTTP_REVISION_RELEASED_URL is required for HTTP transport");
if (env.NODE_ENV === "production" && outboxTransport === "http")
  throw new Error("Dev HTTP Outbox transport is forbidden in production");
```

---

## 3. 포트 충돌 【확인 필요】

PLM `app-config.ts`의 기본 포트가 **4030**인데, WMS 운용 포트도 **4030**이다. 두 서비스를 동시에 띄우면 충돌한다.

| 서비스 | 현재 포트 |
|---|---|
| MES | 4000 |
| MDM | 4010 |
| ERP | 4020 |
| WMS | **4030** |
| PLM | **4030** ← 충돌 |

**PLM을 4040으로 이동할 것을 제안한다.** 이견이 있으면 회신한다. 확정되면 Platform Team이 문서에 포트 배정표를 기록한다.

---

## 4. 요청 작업

### W3-2-a. HTTP 전송 활성화

§2 승인에 따라 `app-config.ts`의 log-only 제약을 해제하고 WMS 패턴으로 교체한다.

### W3-2-b. MES 수신 경로 설정

```
OUTBOX_TRANSPORT=http
OUTBOX_HTTP_REVISION_RELEASED_URL=http://localhost:4000/api/internal/events/plm-revision-released
PORT=4040
```

MES 엔드포인트는 이미 기동 가능한 상태다. prefix는 `/api`이며 `/api/v1`이 아니다. MES는 레거시 base path를 유지한다.

### W3-2-c. 발행 payload 계약 준수 확인

MES는 `@ax/event-schema` v0.7.0의 `PlmRevisionReleasedPayload`를 기준으로 파싱한다. 특히 다음 두 필드가 필수다.

| 필드 | 용도 |
|---|---|
| `productCode` | **MES `Item.itemCode`와 대사하는 유일한 키다.** 이 값이 없거나 MES에 없는 코드면 `UNMAPPED`로 종료한다 |
| `revisionCode` | MES `Item.revision`에 반영된다 |

`drawingNo`는 선택이며, 없으면 MES 기존값을 유지한다.

---

## 5. MES 수신 계약

```json
{
  "specversion": "1.0",
  "id": "<uuid>",
  "source": "/domains/plm",
  "type": "com.ax.plm.revision.released.v1",
  "time": "2026-07-21T00:00:00Z",
  "datacontenttype": "application/json",
  "data": {
    "productId": "<uuid>",
    "productCode": "ITEM-001",
    "revisionId": "<uuid>",
    "revisionCode": "B",
    "status": "RELEASED",
    "effectiveFrom": "2026-08-01",
    "drawingNo": "DWG-002",
    "companyCode": "1000"
  }
}
```

**응답 형태.** HTTP 200으로 통일하고 본문에 처리 결과를 담는다.

| status | 의미 | 릴레이 동작 |
|---|---|---|
| `APPLIED` | 반영 완료. `impactedWorkOrders`에 통지 건수 | 발행 완료 처리 |
| `DUPLICATE` | 동일 Event id 재수신 | 발행 완료 처리 |
| `UNMAPPED` | `productCode`에 해당하는 MES 품목 없음 | **재시도해도 해결되지 않는다.** 발행 완료로 처리하고 매핑 보정 후 수동 재처리 |
| `IGNORED` | 구독하지 않는 type | 발행 완료 처리 |

**멱등성.** MES는 CloudEvent `id`를 Inbox PK로 쓴다. at-least-once 재전송을 그대로 보내도 안전하다. 단 `UNMAPPED` 건은 Inbox에 기록하지 않으므로, 품목 등록 후 같은 Event를 다시 보내면 정상 반영된다.

---

## 6. 검증

Claude가 `wave3-e2e-plm-mes.sh`를 제공한다. PLM Revision 확정부터 MES 품목 갱신·작업지시 통지까지 관통 검증한다.

W3-2 완료 회신 시 Claude가 합동 실행해 C3 관통을 판정한다.

---

## 7. 회신 요청

1. §2 HTTP 전송 승인 수용 여부와 예상 소요
2. §3 포트 4040 이동에 대한 이견 유무
3. `productCode`가 MES `itemCode`와 실제로 대사 가능한지. 코드 체계가 다르면 매핑 테이블이 선행돼야 하므로 착수 전에 알린다

이견은 구현 전에 제기한다. 착수 후 설계 변경은 비용이 크다.
