import { useCallback, useEffect, useState } from 'react';
import { getIntegrationReconciliation, reprocessDelivery } from '../api';
import { ErrorNotice } from '../components/ErrorNotice';
import { MetricCard } from '../components/MetricCard';
import { StatusBadge } from '../components/StatusBadge';
import type { IntegrationReconciliation, IntegrationReconciliationItem, IntegrationTarget } from '../types';

const TARGETS: IntegrationTarget[] = ['ERP', 'MES'];

function targetStatus(value: string | undefined) {
  if (value === 'APPLIED') return <StatusBadge label="반영 완료" tone="success" />;
  if (value === 'REJECTED') return <StatusBadge label="거부" tone="danger" />;
  if (value === 'FAILED') return <StatusBadge label="실패" tone="danger" />;
  return <StatusBadge label="대기·미수신" tone="warning" />;
}

function needsReprocess(item: IntegrationReconciliationItem, target: IntegrationTarget): boolean {
  const mismatches = item.mismatches?.[target];
  // null은 0012 이전 기록: 재처리하면 필드 대사 기준을 새로 남길 수 있다.
  return item.targets[target] !== 'APPLIED' || mismatches === null || Boolean(mismatches?.length);
}

function formatValue(value: unknown): string {
  return value === null || value === undefined ? '없음' : typeof value === 'object' ? JSON.stringify(value) : String(value);
}

function TargetCell({ item, target, busy, onReprocess }: { item: IntegrationReconciliationItem; target: IntegrationTarget; busy: boolean; onReprocess: () => void }) {
  const detail = item.target_details?.[target];
  const mismatches = item.mismatches?.[target];
  return <td>
    {targetStatus(item.targets[target])}
    {detail && detail.attempts > 1 && <small className="target-attempts"> 시도 {detail.attempts}</small>}
    {detail?.last_error && <small className="target-error"> · {detail.last_error}</small>}
    {mismatches === null && <small className="target-unverified"> · 필드 대사 미기록</small>}
    {mismatches && mismatches.length > 0 && <ul className="mismatch-list" aria-label={`${target} 필드 불일치`}>{mismatches.map((mismatch) => <li key={mismatch.path}><code>{mismatch.path}</code> {formatValue(mismatch.expected)} → {formatValue(mismatch.actual)}</li>)}</ul>}
    {needsReprocess(item, target) && <button type="button" className="button button--quiet" disabled={busy} onClick={onReprocess}>{busy ? '재처리 중…' : `${target} 재처리`}</button>}
  </td>;
}

export function IntegrationsPage() {
  const [data, setData] = useState<IntegrationReconciliation | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [busyKey, setBusyKey] = useState<string | null>(null);
  const refresh = useCallback(async (signal?: AbortSignal) => {
    setLoading(true);
    try { setData(await getIntegrationReconciliation(signal)); setError(null); }
    catch (reason) {
      if (!(reason instanceof Error && reason.name === 'AbortError')) setError('연계 대사 현황을 불러오지 못했습니다. 관리자 또는 감사자 권한을 확인하세요.');
    } finally { setLoading(false); }
  }, []);
  useEffect(() => {
    const controller = new AbortController();
    void refresh(controller.signal);
    return () => controller.abort();
  }, [refresh]);
  const reprocess = async (eventId: string, target: IntegrationTarget) => {
    setBusyKey(`${eventId}:${target}`);
    try {
      await reprocessDelivery(eventId, target);
      await refresh();
    } catch {
      await refresh();
      setError(`${target} 재처리에 실패했습니다. 관리자 권한과 이벤트 상태를 확인하세요.`);
    } finally {
      setBusyKey(null);
    }
  };

  return <>
    <div className="page-heading"><div><p className="eyebrow">INTEGRATION RECONCILIATION</p><h1>연계 대사</h1><p>승인된 제품 릴리스 이벤트의 모의 ERP/MES 반영 상태와 업무 필드 일치 여부를 확인합니다.</p></div><button className="button button--quiet" type="button" disabled={loading} onClick={() => void refresh()}>{loading ? '조회 중…' : '새로고침'}</button></div>
    {error && <ErrorNotice message={error} />}
    {data && <>
      <div className="metrics"><MetricCard label="릴리스 이벤트" value={String(data.event_count)} detail="대사 대상" /><MetricCard label="대사 완료" value={String(data.reconciled_count)} detail="두 대상 반영·필드 일치" /><MetricCard label="미완료" value={String(data.pending_count)} detail="미수신·실패·불일치" /><MetricCard label="실패" value={String(data.failed_count ?? 0)} detail="대상별 적용 실패" /><MetricCard label="필드 불일치" value={String(data.mismatch_count ?? 0)} detail="PLM 원본과 다른 필드" /></div>
      <section className="panel list-workspace"><div className="panel__heading"><div><p className="eyebrow">RELEASE EVENTS</p><h2>제품 릴리스 이벤트</h2></div><span className="count-pill">{data.items.length}</span></div><div className="table-wrap"><table><thead><tr><th>발생 시각</th><th>이벤트 ID</th><th>ERP</th><th>MES</th><th>Payload SHA-256</th><th>대사</th></tr></thead><tbody>{data.items.length === 0 && <tr><td colSpan={6} className="table-state">대사할 제품 릴리스 이벤트가 없습니다.</td></tr>}{data.items.map((item) => <tr key={item.event_id}><td>{new Date(item.received_at).toLocaleString('ko-KR')}</td><td><code title={item.event_id}>{item.event_id.slice(0, 12)}…</code></td>{TARGETS.map((target) => <TargetCell key={target} item={item} target={target} busy={busyKey === `${item.event_id}:${target}`} onReprocess={() => void reprocess(item.event_id, target)} />)}<td><code title={item.payload_hash ?? '대상 미수신'}>{item.payload_hash ? `${item.payload_hash.slice(0, 16)}…` : '—'}</code></td><td><StatusBadge label={item.reconciled ? '완료' : '확인 필요'} tone={item.reconciled ? 'success' : 'warning'} /></td></tr>)}</tbody></table></div></section>
      <p className="footnotes">ERP·MES 상태와 필드 대사는 개발용 모의 소비자가 적용 시점에 보관한 값과 현재 PLM 원본을 비교한 결과입니다. 실제 외부 시스템 반영을 의미하지 않습니다.</p>
    </>}
  </>;
}
