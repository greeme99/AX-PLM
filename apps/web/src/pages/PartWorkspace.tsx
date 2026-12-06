import { Fragment, useEffect, useMemo, useState, type UIEvent } from 'react';
import { compareBomBaselines, getBomBaselines, getBomExplosion, getDigitalThread, getPart, getPartRevisions, getWhereUsed } from '../api';
import { ErrorNotice } from '../components/ErrorNotice';
import { DocumentFileList } from '../components/DocumentFileList';
import { StatusBadge } from '../components/StatusBadge';
import type { BomBaseline, BomNode, BomRedline, DigitalThread, Part, Revision } from '../types';
import { stateTone } from '../ui';

function formatQuantity(value: string): string {
  return value.includes('.') ? value.replace(/0+$/, '').replace(/\.$/, '') : value;
}

type BomColumns = { rev: boolean; alternate: boolean; state: boolean };

function BomTable({
  nodes,
  columns,
  onSelect,
}: {
  nodes: BomNode[];
  columns: BomColumns;
  onSelect: (node: BomNode) => void;
}) {
  const rowHeight = 46;
  const viewportHeight = 552;
  const overscan = 8;
  const [scrollTop, setScrollTop] = useState(0);
  const virtualized = nodes.length > 100;
  const start = virtualized ? Math.max(0, Math.floor(scrollTop / rowHeight) - overscan) : 0;
  const end = virtualized ? Math.min(nodes.length, Math.ceil((scrollTop + viewportHeight) / rowHeight) + overscan) : nodes.length;
  const visibleRows = useMemo(() => nodes.slice(start, end), [nodes, start, end]);
  const colSpan = 4 + (columns.rev ? 1 : 0) + (columns.alternate ? 1 : 0) + (columns.state ? 1 : 0);
  const onScroll = (event: UIEvent<HTMLDivElement>) => setScrollTop(event.currentTarget.scrollTop);
  const renderRow = (node: BomNode) => (
    <tr key={`${node.line_id}-${node.depth}`} onClick={() => onSelect(node)}>
      <td>{node.find_number}</td>
      <td><span className="tree-indent" style={{ width: `${Math.max(0, node.depth - 1) * 18}px` }} />{node.depth > 1 ? '└ ' : ''}<strong>{node.part_number}</strong></td>
      {columns.rev && <td>{node.revision}</td>}
      <td>{node.part_name}</td>
      <td>{formatQuantity(node.cumulative_quantity)} {node.unit}</td>
      {columns.alternate && <td>{node.alternate_group ? <span title={`우선순위 ${node.alternate_priority}`}>{node.alternate_group} · {node.alternate_priority}</span> : '—'}</td>}
      {columns.state && <td><StatusBadge label={node.state} tone={stateTone(node.state)} /></td>}
    </tr>
  );
  return <div className={`table-wrap structure-table${virtualized ? ' structure-table--virtual' : ''}`} onScroll={virtualized ? onScroll : undefined} style={virtualized ? { maxHeight: viewportHeight, overflowY: 'auto' } : undefined}><table><thead><tr><th>Find</th><th>품목번호</th>{columns.rev && <th>Rev</th>}<th>품명</th><th>수량</th>{columns.alternate && <th>대체 그룹</th>}{columns.state && <th>상태</th>}</tr></thead><tbody>{nodes.length === 0 && <tr><td colSpan={colSpan} className="table-state">표시할 구조가 없습니다.</td></tr>}{virtualized && start > 0 && <tr aria-hidden="true" className="virtual-spacer"><td colSpan={colSpan} style={{ height: start * rowHeight, padding: 0, border: 0 }} /> </tr>}{visibleRows.map(renderRow)}{virtualized && end < nodes.length && <tr aria-hidden="true" className="virtual-spacer"><td colSpan={colSpan} style={{ height: (nodes.length - end) * rowHeight, padding: 0, border: 0 }} /></tr>}</tbody></table></div>;
}

export function PartWorkspace({ partId, navigate }: { partId: string; navigate: (path: string) => void }) {
  const [part, setPart] = useState<Part | null>(null);
  const [revisions, setRevisions] = useState<Revision[]>([]);
  const [revisionId, setRevisionId] = useState('');
  const [tab, setTab] = useState('bom');
  const [bom, setBom] = useState<BomNode[]>([]);
  const [whereUsed, setWhereUsed] = useState<BomNode[]>([]);
  const [digitalThread, setDigitalThread] = useState<DigitalThread | null>(null);
  const [baselines, setBaselines] = useState<BomBaseline[]>([]);
  const [compareBaselineId, setCompareBaselineId] = useState('');
  const [redline, setRedline] = useState<BomRedline | null>(null);
  const [compareError, setCompareError] = useState<string | null>(null);
  const [comparing, setComparing] = useState(false);
  const [redlineFilter, setRedlineFilter] = useState<'all' | 'added' | 'removed' | 'modified'>('all');
  const [selectedNode, setSelectedNode] = useState<BomNode | null>(null);
  const [showColumnPicker, setShowColumnPicker] = useState(false);
  const [showBomFilter, setShowBomFilter] = useState(false);
  const [bomFilter, setBomFilter] = useState('');
  const [columns, setColumns] = useState<BomColumns>({ rev: true, alternate: true, state: true });
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    const controller = new AbortController();
    Promise.all([getPart(partId, controller.signal), getPartRevisions(partId, controller.signal)])
      .then(([loadedPart, loadedRevisions]) => { setPart(loadedPart); setRevisions(loadedRevisions); setRevisionId(loadedRevisions[0]?.id ?? ''); })
      .catch((reason: unknown) => {
        if (reason instanceof Error && reason.name !== 'AbortError') setError('품목 상세를 불러오지 못했습니다.');
      });
    return () => controller.abort();
  }, [partId]);
  useEffect(() => {
    if (!revisionId) return;
    const controller = new AbortController();
    Promise.all([
      getBomExplosion(revisionId, controller.signal),
      getWhereUsed(revisionId, controller.signal),
      getDigitalThread(revisionId, controller.signal),
      getBomBaselines(revisionId, controller.signal),
    ])
      .then(([downstream, upstream, thread, loadedBaselines]) => {
        setBom(downstream);
        setWhereUsed(upstream);
        setDigitalThread(thread);
        setBaselines(loadedBaselines);
        setCompareBaselineId('');
        setRedline(null);
        setSelectedNode(null);
      })
      .catch((reason: unknown) => {
        if (reason instanceof Error && reason.name !== 'AbortError') setError('제품 구조를 불러오지 못했습니다.');
      });
    return () => controller.abort();
  }, [revisionId]);
  if (error) return <ErrorNotice message={error} />;
  if (!part) return <div className="panel table-state">품목 작업공간을 준비하는 중입니다.</div>;
  const revision = revisions.find((item) => item.id === revisionId);
  const loadRedline = async () => {
    const ordered = [...baselines].sort((a, b) => a.created_at.localeCompare(b.created_at));
    if (ordered.length < 2) { setCompareError('비교하려면 기준선이 2개 이상 필요합니다.'); return; }
    const source = ordered.find((item) => item.id === compareBaselineId) ?? ordered[0];
    const target = ordered[ordered.length - 1];
    if (!source || !target || source.id === target.id) { setCompareError('최신 기준선과 다른 기준선을 선택하세요.'); return; }
    setCompareError(null);
    setComparing(true);
    try {
      setRedline(await compareBomBaselines(source.id, target.id));
      setRedlineFilter('all');
    } catch {
      setCompareError('기준선 비교를 불러오지 못했습니다.');
      setRedline(null);
    } finally {
      setComparing(false);
    }
  };
  const visibleRedline = redline?.items.filter((item) => redlineFilter === 'all' || item.change === redlineFilter) ?? [];
  const filterNodes = (nodes: BomNode[]) => {
    const term = bomFilter.trim().toLowerCase();
    return term
      ? nodes.filter((n) => `${n.find_number} ${n.part_number} ${n.part_name} ${n.state} ${n.alternate_group ?? ''}`.toLowerCase().includes(term))
      : nodes;
  };
  const tabs = [['details', '기본정보'], ['bom', 'EBOM'], ['where-used', 'Where-used'], ['documents', '문서'], ['changes', '변경'], ['audit', '감사']];
  return <><button className="breadcrumb" type="button" onClick={() => navigate('/products')}>제품 / 품목 검색</button><div className="object-header"><div><p className="eyebrow">PART WORKSPACE</p><h1>{part.part_number} <span>/ Rev {revision?.revision ?? '-'}</span></h1><p>{part.name}</p></div><div className="object-actions"><button className="button button--quiet" disabled={baselines.length < 2} onClick={() => void loadRedline()}>기준선 비교</button><button className="button button--quiet" type="button" onClick={() => navigate('/changes')}>ECR 생성</button><button className="button button--primary" type="button" onClick={() => navigate('/changes')}>검토 제출</button></div></div><div className="configuration-bar"><label>리비전 <select value={revisionId} onChange={(event) => setRevisionId(event.target.value)}>{revisions.map((item) => <option key={item.id} value={item.id}>{item.revision} · {item.state}</option>)}</select></label><span>구성 규칙: 최신 작업/릴리스</span><span>효력일: 현재</span><span>사업장: {part.site_id ?? '미지정'}</span>{revision && <StatusBadge label={revision.state} tone={stateTone(revision.state)} />}</div>{baselines.length > 1 && <div className="redline-toolbar"><label>비교 기준선 <select value={compareBaselineId} onChange={(event) => setCompareBaselineId(event.target.value)}>{baselines.slice().sort((a,b) => a.created_at.localeCompare(b.created_at)).slice(0,-1).map((baseline) => <option key={baseline.id} value={baseline.id}>{new Date(baseline.created_at).toLocaleString('ko-KR')} · {baseline.checksum.slice(0,8)}</option>)}</select></label><span>최신 기준선과 선택 기준선을 비교합니다.</span><button className="button button--primary" disabled={comparing} onClick={() => void loadRedline()}>{comparing ? "비교 중…" : "비교 실행"}</button></div>}{compareError && <ErrorNotice message={compareError} />}{redline && <section className="panel redline-panel"><div className="panel__heading"><div><p className="eyebrow">BOM REDLINE</p><h2>기준선 변경</h2></div></div><div className="redline-counts"><button type="button" aria-pressed={redlineFilter === "all"} onClick={() => setRedlineFilter("all")}>전체 {redline.items.length}</button><button type="button" aria-pressed={redlineFilter === "added"} onClick={() => setRedlineFilter("added")}>추가 {redline.counts.added}</button><button type="button" aria-pressed={redlineFilter === "removed"} onClick={() => setRedlineFilter("removed")}>삭제 {redline.counts.removed}</button><button type="button" aria-pressed={redlineFilter === "modified"} onClick={() => setRedlineFilter("modified")}>수정 {redline.counts.modified}</button></div><div className="table-wrap"><table><thead><tr><th>Find</th><th>변경</th><th>변경 속성</th><th>이전 구성</th><th>현재 구성</th><th>대체품</th></tr></thead><tbody>{visibleRedline.length === 0 && <tr><td colSpan={6} className="table-state">{redline.items.length === 0 ? "기준선 간 변경이 없습니다." : "선택한 변경 유형이 없습니다."}</td></tr>}{visibleRedline.map((item) => <tr key={item.find_number} className={`redline-row redline-row--${item.change}`}><td>{item.find_number}</td><td>{item.change === 'added' ? '추가' : item.change === 'removed' ? '삭제' : '수정'}</td><td>{item.changed_fields.map((field) => field === 'child_revision_id' ? '품목' : field === 'quantity' ? '수량' : field === 'unit' ? '단위' : field === 'alternate_group' ? '대체 그룹' : field === 'alternate_priority' ? '대체 우선순위' : field).join(', ')}</td><td>{item.before ? `${item.before.part_number} Rev ${item.before.revision} · ${item.before.quantity} ${item.before.unit}` : '—'}</td><td>{item.after ? `${item.after.part_number} Rev ${item.after.revision} · ${item.after.quantity} ${item.after.unit}` : '—'}</td><td>{item.before?.alternate_group ?? '—'}{item.before?.alternate_priority ? ` (${item.before.alternate_priority})` : ''}{item.before && item.after && (item.before.alternate_group !== item.after.alternate_group || item.before.alternate_priority !== item.after.alternate_priority) ? ` → ${item.after.alternate_group ?? '—'}${item.after.alternate_priority ? ` (${item.after.alternate_priority})` : ''}` : ''}</td></tr>)}</tbody></table></div></section>}<div className="workspace-tabs" role="tablist">{tabs.map(([id, label]) => <button key={id} role="tab" aria-selected={tab === id} className={tab === id ? 'active' : ''} onClick={() => setTab(id)}>{label}</button>)}</div><div className="work-mode-layout"><section className="panel structure-workspace"><div className="structure-toolbar"><strong>{tab === 'where-used' ? '상위 사용처' : tab === 'bom' ? '제품 구조' : tabs.find(([id]) => id === tab)?.[1]}</strong><div><button className="button button--quiet" type="button" aria-pressed={showColumnPicker} onClick={() => setShowColumnPicker((v) => !v)}>열 설정</button><button className="button button--quiet" type="button" aria-pressed={showBomFilter} onClick={() => setShowBomFilter((v) => !v)}>필터</button></div></div>{showColumnPicker && <div className="filter-bar" role="group" aria-label="BOM 열 설정"><label><input type="checkbox" checked={columns.rev} onChange={(e) => setColumns({ ...columns, rev: e.target.checked })} /> Rev</label><label><input type="checkbox" checked={columns.alternate} onChange={(e) => setColumns({ ...columns, alternate: e.target.checked })} /> 대체 그룹</label><label><input type="checkbox" checked={columns.state} onChange={(e) => setColumns({ ...columns, state: e.target.checked })} /> 상태</label></div>}{showBomFilter && <div className="filter-bar"><input aria-label="BOM 구조 필터" value={bomFilter} onChange={(e) => setBomFilter(e.target.value)} placeholder="품목번호, 품명, 상태, 대체그룹 필터" />{bomFilter && <button className="button button--quiet" type="button" onClick={() => setBomFilter('')}>초기화</button>}</div>}{tab === 'bom' && <BomTable nodes={filterNodes(bom)} columns={columns} onSelect={setSelectedNode} />}{tab === 'where-used' && <BomTable nodes={filterNodes(whereUsed)} columns={columns} onSelect={setSelectedNode} />}{tab === 'details' && <dl className="property-grid"><dt>품목번호</dt><dd>{part.part_number}</dd><dt>품명</dt><dd>{part.name}</dd><dt>분류</dt><dd>{part.classification}</dd><dt>프로젝트</dt><dd>{part.project_id ?? '공통'}</dd><dt>설명</dt><dd>{revision?.description ?? '설명 없음'}</dd></dl>}{tab === 'documents' && <div className="table-wrap"><table><thead><tr><th>관계</th><th>문서번호</th><th>Rev</th><th>제목</th><th>상태</th></tr></thead><tbody>{digitalThread?.documents.length === 0 && <tr><td colSpan={5} className="table-state">연결된 문서가 없습니다.</td></tr>}{digitalThread?.documents.map((document) => <Fragment key={document.relation_id}><tr key={`${document.relation_id}-document`}><td>{document.relation_type}</td><td><strong>{document.document_number}</strong></td><td>{document.revision}</td><td>{document.title}</td><td><StatusBadge label={document.state} tone={stateTone(document.state)} /></td></tr><tr key={`${document.relation_id}-files`}><td colSpan={5} className="document-files-cell"><DocumentFileList revisionId={document.document_revision_id} /></td></tr></Fragment>)}</tbody></table></div>}{tab === 'changes' && <div className="table-wrap"><table><thead><tr><th>변경번호</th><th>유형</th><th>제목</th><th>상태</th></tr></thead><tbody>{digitalThread?.changes.length === 0 && <tr><td colSpan={4} className="table-state">관련 변경이 없습니다.</td></tr>}{digitalThread?.changes.map((change) => <tr key={change.id}><td><button className="table-link" onClick={() => navigate(`/changes/${change.id}`)}>{change.change_number}</button></td><td>{change.change_type}</td><td>{change.title}</td><td><StatusBadge label={change.state} tone={stateTone(change.state)} /></td></tr>)}</tbody></table></div>}{tab === 'audit' && <div className="table-wrap"><table><thead><tr><th>일시</th><th>작업</th><th>사용자</th><th>사유</th></tr></thead><tbody>{digitalThread?.audit_events.length === 0 && <tr><td colSpan={4} className="table-state">표시 가능한 감사 이벤트가 없습니다.</td></tr>}{digitalThread?.audit_events.map((event) => <tr key={event.id}><td>{new Date(event.created_at).toLocaleString('ko-KR')}</td><td>{event.action}</td><td>{event.actor}</td><td>{event.reason ?? '-'}</td></tr>)}</tbody></table></div>}</section><aside className="panel details-panel"><p className="eyebrow">DETAILS MODE</p><h2>{selectedNode?.part_number ?? part.part_number}</h2>{selectedNode ? <dl><dt>리비전</dt><dd>{selectedNode.revision}</dd><dt>수량</dt><dd>{formatQuantity(selectedNode.cumulative_quantity)} {selectedNode.unit}</dd><dt>경로 깊이</dt><dd>{selectedNode.depth}</dd><dt>상태</dt><dd>{selectedNode.state}</dd></dl> : <p>구조의 행을 선택하면 속성과 관계를 한 화면에서 확인할 수 있습니다.</p>}<hr /><h3>Digital Thread</h3><ul className="relation-list"><li>관련 문서 <strong>{digitalThread?.documents.length ?? 0}</strong></li><li>관련 변경 <strong>{digitalThread?.changes.length ?? 0}</strong></li><li>감사 이벤트 <strong>{digitalThread?.audit_events.length ?? 0}</strong></li></ul></aside></div></>;
}
