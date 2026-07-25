# AX-PLM G0 End-to-End 시나리오

## E2E-PLM-001. Product·Revision Release

- 시작 조건. MDM에서 승계한 Product UUID가 PLM Shadow에 존재한다.
- 흐름. Engineer가 새 Revision을 작성하고 Reviewer 검토 후 Approver가 Release한다.
- 기대결과. Released Revision은 불변이고 Baseline·Outbox·감사로그가 원자 기록된다.

## E2E-PLM-002. EBOM Release와 소비자 호환

- 시작 조건. Parent·Component Product와 Revision이 유효하다.
- 흐름. EBOM 작성 → 순환검증 → 검토 → Release → Parent Revision Release → `com.ax.plm.revision.released.v1` 발행.
- 기대결과. PLM은 `com.ax.mdm.*`를 발행하지 않는다. 품목·BOM 반영은 승인된 MDM 내부 API Adapter가 연결된 뒤 MDM이 자기 Event를 발행한다.

## E2E-PLM-003. 순환 BOM 차단

- 시작 조건. A→B→C 구조가 존재한다.
- 흐름. C에 A를 Component로 추가한다.
- 기대결과. HTTP 409로 차단되고 구조·Outbox·감사 승인기록이 생성되지 않는다.

## E2E-PLM-004. R&D NPI 변경요청

- 시작 조건. R&D NPI Task가 Released Product Baseline을 참조한다.
- 흐름. R&D가 상관키와 사유로 ECR을 생성하고 PLM이 영향분석·승인을 수행한다.
- 기대결과. PLM은 R&D Task ID와 Snapshot만 저장하고 과제·시험·문서 원본을 복제하지 않는다.

## E2E-PLM-005. ECR→ECO→새 Baseline

- 시작 조건. Released Revision·EBOM과 승인된 ECR이 존재한다.
- 흐름. ECO 생성 → 승인 → 시행 Action 완료 → 새 Revision·EBOM 검증 → ECO 완료.
- 기대결과. 새 Baseline Release와 이전 Revision Supersede가 원자 처리되고 변경이력이 완결된다.

## E2E-PLM-006. 직무분리와 회사 경계

- 시작 조건. 요청자·검토자·승인자와 다른 회사 사용자가 존재한다.
- 흐름. 요청자의 자기 승인, 권한 없는 승인, 타 회사 조회·승인을 시도한다.
- 기대결과. 자기 승인과 권한 부족은 403, 타 회사 문서 직접 접근은 404이며 업무 Side Effect가 없다.

## E2E-PLM-007. 요청 멱등성과 동시 Release

- 시작 조건. IN_REVIEW Revision이 존재한다.
- 흐름. 같은 Idempotency-Key를 재전송하고 다른 Key로 동시 Release를 시도한다.
- 기대결과. 같은 요청은 동일 응답을 재생하고 동시 Release는 한 건만 성공하며 중복 Baseline·Event가 없다.

## E2E-PLM-008. Outbox 장애복구

- 시작 조건. 승인된 Revision Release가 Outbox에 기록된다.
- 흐름. Mock Broker가 최초 실패 후 성공을 반환한다.
- 기대결과. 같은 Event ID로 재시도되고 업무 Release는 유지되며 성공 후 publishedAt이 기록된다.

## E2E-PLM-009. MDM Shadow Dry Run

- 시작 조건. 고정된 MDM Item·EBOM Snapshot이 존재한다.
- 흐름. PLM Shadow 이관을 두 번 실행하고 REC-PLM-001~010을 대사한다.
- 기대결과. Product UUID가 유지되고 두 실행 결과가 동일하며 운영 MDM은 변경되지 않는다.

## E2E-PLM-010. Freeze·Cutover·Rollback

- 시작 조건. Dry Run과 소비자 Contract Test가 통과했다.
- 흐름. MDM 쓰기 Freeze → Delta 이관 → PLM 활성화 → source 전환 → 검증 실패를 주입해 Rollback Runbook 실행.
- 기대결과. 승인 시점별 Rollback 규칙이 지켜지고 Dual Write와 Event 중복이 발생하지 않는다.
