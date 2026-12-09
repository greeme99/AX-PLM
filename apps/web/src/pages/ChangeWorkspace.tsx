import { useEffect, useState } from 'react';
import { compareRevisions, getChange, getChangeImpact, getPartRevisions } from '../api';
import { ErrorNotice } from '../components/ErrorNotice';
import { RedlinePanel } from '../components/RedlinePanel';
import { StatusBadge } from '../components/StatusBadge';
import type { BomRedline, Change, ChangeImpact } from '../types';
import { stateTone } from '../ui';

const relationLabel: Record<string, string> = {
  affected: '직접 영향',
  upstream: '상위 사용처',
  downstream: '하위 구성품',
};

export function ChangeWorkspace({ changeId, navigate }: { changeId: string; navigate: (path: string) => void }) {
  const [change, setChange] = useState<Change | null>(null);
  const [impact, setImpact] = useState<ChangeImpact | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [redline, setRedline] = useState<BomRedline | null>(null);
  const [redlineError, setRedlineError] = useState<string | null>(null);
  useEffect(() => {
    const controller = new AbortController();
    Promise.all([getChange(changeId, controller.signal), getChangeImpact(changeId, controller.signal)])
      .then(([loadedChange, loadedImpact]) => { setChange(loadedChange); setImpact(loadedImpact); })
      .catch((reason: unknown) => {
        if (reason instanceof Error && reason.name !== 'AbortError') setError('변경 상세와 영향분석을 불러오지 못했습니다.');
      });
    return () => controller.abort();
  }, [changeId]);
  const openRedline = async (partId: string, revisionId: string) => {
    setRedlineError(null);
    try {
      const revisions = await getPartRevisions(partId);
      const target = revisions.find((item) => item.id === revisionId);
      const previous = revisions
        .filter((item) => item.id !== revisionId && (item.state === 'Released' || item.state === 'Superseded') && (!target || item.created_at < target.created_at))
        .sort((a, b) => b.created_at.localeCompare(a.created_at))[0];
      if (!previous) { setRedline(null); setRedlineError('비교할 이전 릴리스 리비전이 없습니다.'); return; }
      setRedline(await compareRevisions(previous.id, revisionId));
    } catch {
      setRedline(null);
      setRedlineError('Redline을 불러오지 못했습니다. 변경 대상 리비전이 릴리스된 뒤 비교할 수 있습니다.');
    }
  };
  if (error) return <ErrorNotice message={error} />;
  if (!change || !impact) return <div className="panel table-state">변경 작업공간을 준비하는 중입니다.</div>;
  return <>
    <button className="breadcrumb" type="button" onClick={() => navigate('/changes')}>변경 / 작업공간</button>
    <div className="object-header"><div><p className="eyebrow">{change.change_type} WORKSPACE</p><h1>{change.change_number}</h1><p>{change.title}</p></div><StatusBadge label={change.state} tone={stateTone(change.state)} /></div>
    <div className="impact-metrics"><div><span>직접 영향</span><strong>{impact.counts.affected ?? 0}</strong></div><div><span>상위 사용처</span><strong>{impact.counts.upstream ?? 0}</strong></div><div><span>하위 구성품</span><strong>{impact.counts.downstream ?? 0}</strong></div></div>
    {impact.warnings.map((warning) => <ErrorNotice key={warning} message={warning} />)}
    <div className="content-grid"><section className="panel"><div className="panel__heading"><div><p className="eyebrow">IMPACT ANALYSIS</p><h2>영향 품목</h2></div></div><div className="table-wrap"><table><thead><tr><th>관계</th><th>품목번호</th><th>리비전</th><th>깊이</th><th>Redline</th></tr></thead><tbody>{impact.items.map((item) => <tr key={`${item.relation}-${item.revision_id}-${item.source_revision_id}`}><td>{relationLabel[item.relation] ?? item.relation}</td><td><button className="table-link" onClick={() => navigate(`/products/${item.part_id}`)}>{item.part_number}</button></td><td>{item.revision}</td><td>{item.depth}</td><td>{item.relation === 'affected' ? <button className="table-link" onClick={() => void openRedline(item.part_id, item.revision_id)}>Redline 열기</button> : '—'}</td></tr>)}</tbody></table></div></section><aside className="panel details-panel"><p className="eyebrow">CHANGE DETAILS</p><h2>{change.change_number}</h2><dl><dt>유형</dt><dd>{change.change_type}</dd><dt>상태</dt><dd>{change.state}</dd><dt>작성자</dt><dd>{change.updated_by}</dd><dt>버전</dt><dd>{change.version}</dd></dl><hr /><h3>변경 사유</h3><p>{change.reason}</p></aside></div>
    {redlineError && <ErrorNotice message={redlineError} />}
    {redline && <RedlinePanel redline={redline} title="리비전 변경" />}
  </>;
}
