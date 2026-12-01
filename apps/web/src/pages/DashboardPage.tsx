import { useEffect, useState } from 'react';
import { getParts } from '../api';
import { MetricCard } from '../components/MetricCard';
import type { Part } from '../types';
import { ErrorNotice } from '../components/ErrorNotice';

export function DashboardPage({ navigate }: { navigate: (path: string) => void }) {
  const [parts, setParts] = useState<Part[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    const controller = new AbortController();
    getParts(controller.signal)
      .then((page) => setParts(page.items))
      .catch((reason: unknown) => {
        if (reason instanceof Error && reason.name !== 'AbortError') {
          setError('API에 연결할 수 없습니다. 백엔드 상태와 상관관계 ID를 확인하세요.');
        }
      })
      .finally(() => setLoading(false));
    return () => controller.abort();
  }, []);
  return <>
    <div className="page-heading"><div><p className="eyebrow">ROLE WORKSPACE</p><h1>제품 데이터 운영 현황</h1><p>승인 대기와 변경 영향을 먼저 확인하세요.</p></div><button className="button button--primary" type="button" onClick={() => navigate('/products')}>제품 작업공간 열기</button></div>
    <section className="metrics" aria-label="핵심 지표"><MetricCard label="내 승인 대기" value="7" detail="24시간 초과 2건" accent="amber" /><MetricCard label="진행 중 ECO" value="18" detail="이번 주 4건 릴리스" /><MetricCard label="데이터 품질" value="98.7%" detail="필수 속성 누락 13건" accent="green" /><MetricCard label="연계 대기" value="3" detail="재처리 필요 1건" accent="violet" /></section>
    {error && <ErrorNotice message={error} />}
    <div className="content-grid">
      <section className="panel panel--wide"><div className="panel__heading"><div><p className="eyebrow">PRODUCT RECORD</p><h2>최근 품목</h2></div><button className="button button--quiet" type="button" onClick={() => navigate('/products')}>전체 보기</button></div><div className="table-wrap"><table><thead><tr><th>품목번호</th><th>품명</th><th>분류</th><th>사업장</th></tr></thead><tbody>{loading && <tr><td colSpan={4} className="table-state">품목을 불러오는 중입니다.</td></tr>}{!loading && parts.length === 0 && <tr><td colSpan={4} className="table-state">등록된 품목이 없습니다.</td></tr>}{parts.slice(0, 8).map((part) => <tr key={part.id}><td><button className="table-link" type="button" onClick={() => navigate(`/products/${part.id}`)}>{part.part_number}</button></td><td>{part.name}</td><td>{part.classification}</td><td>{part.site_id ?? '관리자 전용 미지정'}</td></tr>)}</tbody></table></div></section>
      <aside className="panel ai-panel"><div className="ai-panel__label">ON-PREMISE AI</div><h2>변경 영향 도우미</h2><p>현재 권한 범위의 승인된 근거만 사용합니다.</p><div className="ai-question">“IC-201 변경 시 영향을 받는 양산 BOM과 관련 도면을 찾아줘.”</div><button className="button button--inverse" type="button" onClick={() => navigate('/ai')}>AI 도우미 열기</button><p className="ai-panel__note">AI는 데이터를 변경하거나 승인하지 않습니다.</p></aside>
    </div>
  </>;
}
