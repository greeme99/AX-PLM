# W3-4 런타임 지원 교차재현 기록

## 2026-07-25 R-1-3 선택 교차재현

| 항목 | 결과 |
|---|---|
| 실행 주체 | Codex |
| 실행 시각 | 2026-07-25 21:16 KST |
| 기준선 | Claude 소유 `wave3-e2e-plm-mes.sh` 무수정 |
| 인증 준비 | `seed-plm-actors.sh` v3 §7·§8 `OK 41 · FAIL 0`, Engineer·Reviewer·Approver `sub` 상이 |
| 런타임 | 기존 사용자 기동 MES 4000 및 OIDC PLM 4040 Ready 확인 후 사용 |
| 최종 결과 | **PASS 35 · FAIL 0 · SKIP 0** |

### 관통 확인

- Step 8-4에서 Engineer의 자기 Review가 HTTP 403으로 차단됐다.
- Step 8-6에서 Approver가 Revision을 RELEASED로 전이했다.
- Step 8-7에서 업무 Release가 PLM Outbox를 적재했다.
- Step 8-8~11에서 PLM 릴레이가 MES 품목 Revision을 A에서 C로 자동 반영하고 Inbox와 `publishedAt` 갱신을 확인했다.
- Step 9에서 Outbox 직접 INSERT 0건을 확인했다. Step 2·5·6·7의 MES 직접 호출은 구간 검증이며 Step 8 관통 경로에 포함되지 않는다.

### 판정

Codex가 통합 스크립트 작성자가 아닌 실행 주체로 무수정 재현했다. 이 기록은 사용자 실행으로 이미 확정된 C3의 추가 견고성 증적이며, 통합 스크립트·Keycloak 시드·PLM 및 MES 코드는 수정하지 않았다.
