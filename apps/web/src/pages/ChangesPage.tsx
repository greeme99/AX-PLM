import { useEffect, useState } from 'react';
import { decideApproval, getApprovalInbox, getChanges } from '../api';
import { StatusBadge } from '../components/StatusBadge';
import type { ApprovalInboxItem, Change } from '../types';
import { ErrorNotice } from '../components/ErrorNotice';
import { stateTone } from '../ui';

export function ChangesPage({ navigate }: { navigate: (path: string) => void }) {
  const [changes, setChanges] = useState<Change[]>([]);
  const [approvals, setApprovals] = useState<ApprovalInboxItem[]>([]);
  const [activeApproval, setActiveApproval] = useState<ApprovalInboxItem | null>(null);
  const [decisionReason, setDecisionReason] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const load = (signal?: AbortSignal) => Promise.all([getChanges(signal), getApprovalInbox(signal)])
    .then(([page, inbox]) => { setChanges(page.items); setApprovals(inbox); });
  useEffect(() => {
    const controller = new AbortController();
    load(controller.signal)
      .catch((reason: unknown) => {
        if (reason instanceof Error && reason.name !== 'AbortError') setError('변경 목록을 불러오지 못했습니다.');
      });
    return () => controller.abort();
  }, []);
  const submitDecision = async (decision: 'Approve' | 'Reject') => {
    if (!activeApproval || decisionReason.trim().length < 3) return;
    setSubmitting(true);
    setError(null);
    try {
      await decideApproval(activeApproval, decision, decisionReason.trim());
      setActiveApproval(null);
      setDecisionReason('');
      await load();
    } catch {
      setError('승인 결정을 저장하지 못했습니다. 최신 상태를 다시 확인하세요.');
    } finally {
      setSubmitting(false);
    }
  };
  return <>
    <div className="page-heading"><div><p className="eyebrow">ENGINEERING CHANGE</p><h1>변경 작업공간</h1><p>ECR·ECO·ECN의 상태와 영향 대상을 확인합니다.</p></div></div>
    {error && <ErrorNotice message={error} />}
    <section className="panel list-workspace"><div className="panel__heading"><div><p className="eyebrow">MY WORKLIST</p><h2>승인 Inbox</h2></div><span className="count-pill">{approvals.length}</span></div><div className="table-wrap"><table><thead><tr><th>변경번호</th><th>단계</th><th>제목</th><th>상태</th><th>작업</th></tr></thead><tbody>{approvals.length === 0 && <tr><td colSpan={5} className="table-state">현재 처리할 승인 작업이 없습니다.</td></tr>}{approvals.map((approval) => <tr key={approval.id}><td><button className="table-link" onClick={() => navigate(`/changes/${approval.change_id}`)}>{approval.change_number}</button></td><td>{approval.stage}</td><td>{approval.change_title}</td><td><StatusBadge label={approval.status} tone="warning" /></td><td><button className="button button--quiet" onClick={() => setActiveApproval(approval)}>결정</button></td></tr>)}</tbody></table></div>{activeApproval && <div className="decision-panel"><strong>{activeApproval.change_number} 승인 결정</strong><textarea aria-label="승인 사유" value={decisionReason} onChange={(event) => setDecisionReason(event.target.value)} placeholder="판단 근거를 3자 이상 입력하세요." /><div><button className="button button--quiet" disabled={submitting || decisionReason.trim().length < 3} onClick={() => void submitDecision('Reject')}>반려</button><button className="button button--primary" disabled={submitting || decisionReason.trim().length < 3} onClick={() => void submitDecision('Approve')}>승인</button></div></div>}</section>
    <section className="panel list-workspace"><div className="panel__heading"><div><p className="eyebrow">CHANGE RECORD</p><h2>전체 변경</h2></div></div><div className="table-wrap"><table><thead><tr><th>번호</th><th>유형</th><th>제목</th><th>상태</th><th>수정자</th></tr></thead><tbody>{!error && changes.length === 0 && <tr><td colSpan={5} className="table-state">등록된 변경이 없습니다.</td></tr>}{changes.map((change) => <tr key={change.id}><td><button className="table-link" onClick={() => navigate(`/changes/${change.id}`)}>{change.change_number}</button></td><td>{change.change_type}</td><td>{change.title}</td><td><StatusBadge label={change.state} tone={stateTone(change.state)} /></td><td>{change.updated_by}</td></tr>)}</tbody></table></div></section>
  </>;
}
