import { useCallback, useEffect, useState } from 'react';
import { getIntegrationReconciliation } from '../api';
import { ErrorNotice } from '../components/ErrorNotice';
import { MetricCard } from '../components/MetricCard';
import { StatusBadge } from '../components/StatusBadge';
import type { IntegrationReconciliation } from '../types';

function targetStatus(value: string | undefined) {
  if (value === 'APPLIED') return <StatusBadge label="반영 완료" tone="success" />;
  if (value === 'REJECTED') return <StatusBadge label="거부" tone="danger" />;
  return <StatusBadge label="대기·미수신" tone="warning" />;
}

export function IntegrationsPage() {
  const [data, setData] = useState<IntegrationReconciliation | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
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

  return <>
    <div className="page-heading"><div><p className="eyebrow">INTEGRATION RECONCILIATION</p><h1>연계 대사</h1><p>승인된 제품 릴리스 이벤트의 모의 ERP/MES 반영 상태를 확인합니다.</p></div><button className="button button--quiet" type="button" disabled={loading} onClick={() => void refresh()}>{loading ? '조회 중…' : '새로고침'}</button></div>
    {error && <ErrorNotice message={error} />}
    {data && <>
      <div className="metrics"><MetricCard label="릴리스 이벤트" value={String(data.event_count)} detail="대사 대상" /><MetricCard label="대상 전달" value={String(data.delivery_count)} detail="ERP·MES 수신 기록" /><MetricCard label="대사 완료" value={String(data.reconciled_count)} detail="두 대상 모두 반영" /><MetricCard label="미완료" value={String(data.pending_count)} detail="미수신 또는 대상 누락" /></div>
      <section className="panel list-workspace"><div className="panel__heading"><div><p className="eyebrow">RELEASE EVENTS</p><h2>제품 릴리스 이벤트</h2></div><span className="count-pill">{data.items.length}</span></div><div className="table-wrap"><table><thead><tr><th>발생 시각</th><th>이벤트 ID</th><th>ERP</th><th>MES</th><th>Payload SHA-256</th><th>대사</th></tr></thead><tbody>{data.items.length === 0 && <tr><td colSpan={6} className="table-state">대사할 제품 릴리스 이벤트가 없습니다.</td></tr>}{data.items.map((item) => <tr key={item.event_id}><td>{new Date(item.received_at).toLocaleString('ko-KR')}</td><td><code title={item.event_id}>{item.event_id.slice(0, 12)}…</code></td><td>{targetStatus(item.targets.ERP)}</td><td>{targetStatus(item.targets.MES)}</td><td><code title={item.payload_hash ?? '대상 미수신'}>{item.payload_hash ? `${item.payload_hash.slice(0, 16)}…` : '—'}</code></td><td><StatusBadge label={item.reconciled ? '완료' : '확인 필요'} tone={item.reconciled ? 'success' : 'warning'} /></td></tr>)}</tbody></table></div></section>
      <p className="footnotes">현재 ERP·MES 상태는 개발용 모의 소비자의 전달 증거입니다. 실제 외부 시스템 반영이나 업무 데이터 대사를 의미하지 않습니다.</p>
    </>}
  </>;
}
