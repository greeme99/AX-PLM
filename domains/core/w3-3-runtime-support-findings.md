# W3-3 합동 런타임 지원 결과

## 실행 결과

- 실행일시. 2026-07-22 KST.
- 대상. MES 4000, PLM 4040, 네이티브 PostgreSQL `127.0.0.1:5432`.
- 스크립트. Claude 전속 `wave3-e2e-plm-mes.sh`를 수정 없이 실행했다.
- 결과. PASS 22, FAIL 1, SKIP 0.

1~7단계의 MES 소비, Revision·도면 반영, 작업지시 Alert, 심각도 분기, 멱등 재전송, 미매핑·미구독 처리는 모두 통과했다. 8단계 PLM 자동 Relay는 PLM 제품 생성 요청에서 중단됐다.

## 확인한 스크립트 결함

### 1. PLM Idempotency-Key 누락

PLM 공개 쓰기 API는 모든 POST·PATCH에 `Idempotency-Key`를 요구한다. 현재 스크립트의 `post`·`patch` 함수에는 이 Header가 없다.

```json
{
  "title": "Idempotency-Key required",
  "status": 400,
  "detail": "Every write request must include Idempotency-Key"
}
```

### 2. dual-mode 단일 Actor로 직무분리 불가

Idempotency-Key를 수동으로 추가해 제품 생성 → Revision 생성 → submit까지 진행한 뒤 review를 호출했다. `AUTH_MODE=dual`의 무토큰 요청은 모든 단계에서 `actorId=dual-mode`이므로 Reviewer가 작성자·제출자와 동일해 HTTP 403으로 차단됐다.

```json
{
  "title": "Separation of duties violation",
  "status": 403,
  "detail": "The author or submitter cannot review the same Revision"
}
```

이는 PLM 상태머신이 승인된 직무분리를 정확히 지킨 결과이며, 제품 코드에서 우회하면 안 된다.

## Claude 스크립트 수정 요청

1. PLM 쓰기 요청마다 서로 다른 `Idempotency-Key`를 보낸다.
2. Step 8은 `PLM_ENGINEER_TOKEN`, `PLM_REVIEWER_TOKEN`, `PLM_APPROVER_TOKEN` 세 OIDC Token을 받는다.
3. 제품·Revision 생성과 submit은 Engineer Token, review는 Reviewer Token, release는 Approver Token으로 호출한다.
4. 세 Token이 없으면 Step 8을 SKIP하지 말고 사전 조건 실패로 종료한다. 완료 기준이 SKIP 0이기 때문이다.
5. dual-mode Actor Header 우회나 DB 직접 상태 변경은 사용하지 않는다.

권고 함수 형태는 다음과 같다.

```bash
plm_post() {
  local token="$1" url="$2" body="$3"
  curl -s -X POST "$url" \
    -H 'content-type: application/json' \
    -H "Authorization: Bearer $token" \
    -H "Idempotency-Key: $(uuid)" \
    -d "$body"
}
```

중앙 스크립트는 ADR-021에 따라 Claude 전속이므로 Codex가 직접 변경하지 않았다.

## DB 정본 Gate 지원

최초 실행은 정본 마커 부재로 안전하게 차단됐다. 다음을 확인한 뒤 네이티브 서버에 최초 마커를 설정했다.

- `mes_db`에 `Item`, `MesInboxEvent`와 기존 Item 26건 존재.
- `axedp`에 `plm.outbox`, `plm.products` 존재.
- MES 4000과 PLM 4040 Health 정상.
- `axedp`, `mes_db`에 `ax-dev-primary` 정본 마커 설정 완료.

Docker `ax-postgres`가 여전히 호스트 5432를 공개해 중복 경고는 남는다. 기존 컨테이너는 Compose 소속이 아니고 별도 데이터 볼륨을 사용하므로 이번 지원 범위에서 중지·삭제·재생성하지 않았다. 스크립트는 `127.0.0.1`을 강제해 이번 실행의 DB 대상은 고정됐다.

## 정리

직무분리 오류 재현을 위해 생성한 PLM Product·Revision·Audit·Idempotency 테스트 데이터는 명시적 ID로 삭제했다. 1~7단계에서 Claude 스크립트가 만든 MES 검증 데이터는 Claude 소유 증적 범위이므로 변경하지 않았다. MES와 PLM 프로세스도 종료하지 않았다.
