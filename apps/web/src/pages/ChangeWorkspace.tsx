import { useEffect, useState } from 'react';
import { getChange, getChangeImpact } from '../api';
import { ErrorNotice } from '../components/ErrorNotice';
import { StatusBadge } from '../components/StatusBadge';
import type { Change, ChangeImpact } from '../types';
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
  useEffect(() => {
    const controller = new AbortController();
    Promise.all([getChange(changeId, controller.signal), getChangeImpact(changeId, controller.signal)])
      .then(([loadedChange, loadedImpact]) => { setChange(loadedChange); setImpact(loadedImpact); })
      .catch((reason: unknown) => {
        if (reason instanceof Error && reason.name !== 'AbortError') setError('변경 상세와 영향분석을 불러오지 못했습니다.');
      });
    return () => controller.abort();
  }, [changeId]);
  if (error) return <ErrorNotice message={error} />;
  if (!change || !impact) return <div className="panel table-state">변경 작업공간을 준비하는 중입니다.</div>;
  return <>
    <button className="breadcrumb" type="button" onClick={() => navigate('/changes')}>변경 / 작업공간</button>
    <div className="object-header"><div><p className="eyebrow">{change.change_type} WORKSPACE</p><h1>{change.change_number}</h1><p>{change.title}</p></div><StatusBadge label={change.state} tone={stateTone(change.state)} /></div>
    <div className="impact-metrics"><div><span>직접 영향</span><strong>{impact.counts.affected ?? 0}</strong></div><div><span>상위 사용처</span><strong>{impact.counts.upstream ?? 0}</strong></div><div><span>하위 구성품</span><strong>{impact.counts.downstream ?? 0}</strong></div></div>
    {impact.warnings.map((warning) => <ErrorNotice key={warning} message={warning} />)}
    <div className="content-grid"><section className="panel"><div className="panel__heading"><div><p className="eyebrow">IMPACT ANALYSIS</p><h2>영향 품목</h2></div></div><div className="table-wrap"><table><thead><tr><th>관계</th><th>품목번호</th><th>리비전</th><th>깊이</th></tr></thead><tbody>{impact.items.map((item) => <tr key={`${item.relation}-${item.revision_id}-${item.source_revision_id}`}><td>{relationLabel[item.relation] ?? item.relation}</td><td><button className="table-link" onClick={() => navigate(`/products/${item.part_id}`)}>{item.part_number}</button></td><td>{item.revision}</td><td>{item.depth}</td></tr>)}</tbody></table></div></section><aside className="panel details-panel"><p className="eyebrow">CHANGE DETAILS</p><h2>{change.change_number}</h2><dl><dt>유형</dt><dd>{change.change_type}</dd><dt>상태</dt><dd>{change.state}</dd><dt>작성자</dt><dd>{change.updated_by}</dd><dt>버전</dt><dd>{change.version}</dd></dl><hr /><h3>변경 사유</h3><p>{change.reason}</p></aside></div>
  </>;
}
