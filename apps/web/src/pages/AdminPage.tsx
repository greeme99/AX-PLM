import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { createSite, getAuditEvents, getSites } from '../api';
import { ErrorNotice } from '../components/ErrorNotice';
import { MetricCard } from '../components/MetricCard';
import type { AuditEvent, SiteRecord } from '../types';

export function AdminPage() {
  const [sites, setSites] = useState<SiteRecord[]>([]);
  const [events, setEvents] = useState<AuditEvent[]>([]);
  const [code, setCode] = useState('');
  const [name, setName] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState('');
  const [loading, setLoading] = useState(false);

  const refresh = useCallback(async (signal?: AbortSignal) => {
    setLoading(true);
    try {
      const [siteList, auditList] = await Promise.all([getSites(signal), getAuditEvents(signal)]);
      setSites(siteList);
      setEvents(auditList);
      setError(null);
    } catch (reason: unknown) {
      if (!(reason instanceof Error && reason.name === 'AbortError')) {
        setError('관리 정보를 불러오지 못했습니다. 관리자 또는 감사자 권한을 확인하세요.');
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void refresh(controller.signal);
    return () => controller.abort();
  }, [refresh]);

  const submitSite = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setLoading(true);
    try {
      const created = await createSite({ code: code.trim(), name: name.trim() });
      setCode('');
      setName('');
      setNotice(`사업장 ${created.code} (${created.name})을 등록했습니다.`);
      await refresh();
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : '사업장 등록에 실패했습니다.');
    } finally {
      setLoading(false);
    }
  };

  return <>
    <div className="page-heading">
      <div>
        <p className="eyebrow">ADMINISTRATION & AUDIT</p>
        <h1>운영 관리</h1>
        <p>사업장(Site) 마스터와 전사 변경 감사 이력을 조회합니다.</p>
      </div>
      <button className="button button--quiet" type="button" disabled={loading} onClick={() => void refresh()}>
        {loading ? '조회 중…' : '새로고침'}
      </button>
    </div>
    {error && <ErrorNotice message={error} />}
    {notice && <p className="document-files-message" role="status">{notice}</p>}
    <div className="metrics">
      <MetricCard label="등록 사업장" value={String(sites.length)} detail="ACL 격리 단위" />
      <MetricCard label="최근 감사 이벤트" value={String(events.length)} detail="최대 100건 조회" />
    </div>

    <div className="split-workspace">
      <section className="panel list-workspace">
        <div className="panel__heading"><div><p className="eyebrow">SITES</p><h2>사업장 관리</h2></div><span className="count-pill">{sites.length}</span></div>
        <form className="filter-bar" onSubmit={(event) => void submitSite(event)}>
          <input aria-label="사업장 코드" required value={code} onChange={(e) => setCode(e.target.value)} placeholder="코드 (예: PLANT-01)" />
          <input aria-label="사업장명" required value={name} onChange={(e) => setName(e.target.value)} placeholder="사업장명" />
          <button className="button button--primary" disabled={loading} type="submit">사업장 등록</button>
        </form>
        <div className="table-wrap">
          <table>
            <thead><tr><th>코드</th><th>사업장명</th><th>ID</th></tr></thead>
            <tbody>
              {sites.length === 0 && <tr><td colSpan={3} className="table-state">등록된 사업장이 없습니다.</td></tr>}
              {sites.map((site) => (
                <tr key={site.id}><td><strong>{site.code}</strong></td><td>{site.name}</td><td><code>{site.id.slice(0, 12)}…</code></td></tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="panel list-workspace">
        <div className="panel__heading"><div><p className="eyebrow">AUDIT TRAIL</p><h2>감사 이벤트</h2></div><span className="count-pill">{events.length}</span></div>
        <div className="table-wrap">
          <table>
            <thead><tr><th>일시</th><th>작업</th><th>대상</th><th>사용자</th></tr></thead>
            <tbody>
              {events.length === 0 && <tr><td colSpan={4} className="table-state">감사 이벤트가 없습니다.</td></tr>}
              {events.map((ev) => (
                <tr key={ev.id}>
                  <td>{new Date(ev.created_at).toLocaleString('ko-KR')}</td>
                  <td><strong>{ev.action}</strong></td>
                  <td>{ev.entity_type}</td>
                  <td>{ev.actor}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  </>;
}
