# UI 디자인 시스템

- 문서 ID: AXPLM-UI-001
- 상태: Draft

## 1. 시각 원칙

- 고밀도 제조 데이터를 빠르게 판독할 수 있는 절제된 업무 UI를 사용한다.
- 상태 전달에 색상만 사용하지 않고 텍스트, 아이콘, ARIA 레이블을 함께 제공한다.
- 위험·승인·릴리스 작업은 일관된 위치와 확인 절차를 사용한다.
- 화면 장식보다 품목번호, 리비전, 상태, 효력, 변경 근거를 우선한다.

## 2. 디자인 토큰

| 토큰 | 값 | 용도 |
|---|---|---|
| `--color-brand-600` | `#155EEF` | 주요 작업, 링크 |
| `--color-neutral-950` | `#101828` | 본문 |
| `--color-neutral-100` | `#F2F4F7` | 구분 배경 |
| `--color-success-700` | `#027A48` | 완료·Released |
| `--color-warning-700` | `#B54708` | 검토·주의 |
| `--color-danger-700` | `#B42318` | 오류·반려·파괴적 작업 |
| `--space-unit` | `4px` | 4배수 간격 |
| `--radius-control` | `6px` | 입력·버튼 |
| `--font-sans` | system sans-serif | 폐쇄망·외부 폰트 무의존 |

본문 최소 14px, 주요 업무 텍스트 대비 4.5:1 이상, 포커스 링 대비 3:1 이상을 적용한다.

## 3. 필수 컴포넌트

- AppShell, Breadcrumb, ContextSelector, GlobalSearch
- Button, IconButton, TextField, Select, DateField, QuantityField
- StatusBadge, RevisionBadge, DataClassificationBadge
- DataTable, VirtualBomTree, BomDiff, FilterBar
- DocumentUploader, FileVersionList, ChecksumDisplay
- WorkflowTimeline, ApprovalPanel, AuditTimeline
- Citation, ConfidenceIndicator, AiAnswerPanel
- InlineAlert, EmptyState, ErrorState, ConfirmDialog, Toast

각 Storybook 스토리는 기본, 로딩, 비어 있음, 오류, 권한 없음, 키보드 포커스 상태를 포함한다. 접근성 자동 검사를 PR 게이트로 실행한다.

## 4. 반응형과 브라우저

- 기준 화면은 1920×1080이며 1366px 이상에서 전체 업무 기능을 제공한다.
- 768~1365px에서는 탐색 메뉴를 축소하지만 BOM 열 정보는 사용자 선택으로 유지한다.
- 모바일은 승인 알림·조회만 최적화하며 대형 BOM 편집은 지원 대상이 아니다.
- 조직에서 승인한 Chrome·Edge 최신 두 버전을 지원한다.
