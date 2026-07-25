# W3-2 PLM→MES HTTP Relay 증적

## 구현 범위

- PLM 기본 포트 4040.
- 개발 전용 `OUTBOX_TRANSPORT=http`.
- 대상 URL `OUTBOX_HTTP_REVISION_RELEASED_URL` 필수.
- Production HTTP Transport 기동 차단.
- `com.ax.plm.revision.released.v1`만 MES로 전달.
- HTTP 실패 시 attempts 증가·미발행 유지.
- HTTP 2xx 성공 시 publishedAt 기록.
- 요청 Timeout 5초.

## 정적·회귀 검증

| 검증 | 결과 |
|---|---|
| Prisma schema validate | 통과 |
| TypeScript typecheck | 통과 |
| Nest build | 통과 |
| Node tests | 38건 통과, 실패 0 |
| 기본 포트 | 4040 |
| URL 누락 | 기동 설정 오류 |
| Production HTTP | 기동 설정 오류 |

## 성공 런타임

- PLM `GET http://127.0.0.1:4040/api/v1/health` HTTP 200.
- PLM이 `POST /api/internal/events/plm-revision-released`로 CloudEvent 원문을 전달했다.
- Event ID `019f84b0-0000-7000-8000-000000000032`.
- Payload 필수 대사값 `productCode=ITEM-W3-2`, `revisionCode=B`.
- 선택값 `drawingNo=DWG-W3-2` 포함.
- Outbox 최종 상태 `attempts=0`, `publishedAt IS NOT NULL`.
- Claude가 기동한 실제 MES 4000 Listener에도 후속 Revision Event가 HTTP 200으로 전달됐다.

## 실패·필터 런타임

- 연결되지 않은 4099 대상에서 Revision Event의 `attempts >= 1`, `publishedAt IS NULL`을 확인했다.
- `com.ax.plm.engineering-change.approved.v1`은 MES 대상 필터에서 제외돼 `attempts=0`, `publishedAt IS NULL`을 유지했다.
- Readiness는 `transport=http`, DB up, 비대상 pending 1건을 보고했다.

## 정리와 인계

검증용 Outbox Event 4건을 삭제하고 PLM 4040과 Mock MES 테스트 프로세스를 종료했다. 중앙 Package·MES 코드·Platform Infra는 수정하지 않았다. Claude는 `wave3-e2e-plm-mes.sh`로 Revision Release부터 MES Item·작업지시 Alert까지 합동 관통을 판정한다.
