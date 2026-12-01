import { useEffect, useMemo, useState } from 'react';
import { getParts } from '../api';
import type { Part } from '../types';
import { ErrorNotice } from '../components/ErrorNotice';

export function ProductsPage({ navigate }: { navigate: (path: string) => void }) {
  const [query, setQuery] = useState(new URLSearchParams(window.location.search).get('q') ?? '');
  const [parts, setParts] = useState<Part[]>([]);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    const controller = new AbortController();
    getParts(controller.signal)
      .then((page) => setParts(page.items))
      .catch((reason: unknown) => {
        if (reason instanceof Error && reason.name !== 'AbortError') setError('품목 목록을 불러오지 못했습니다.');
      });
    return () => controller.abort();
  }, []);
  const visible = useMemo(() => {
    const term = query.trim().toLowerCase();
    return term ? parts.filter((part) => `${part.part_number} ${part.name} ${part.classification}`.toLowerCase().includes(term)) : parts;
  }, [parts, query]);
  return <><div className="page-heading"><div><p className="eyebrow">PRODUCT</p><h1>품목 검색</h1><p>품목을 선택하면 리비전과 전체 제품 구조를 확인할 수 있습니다.</p></div></div>{error && <ErrorNotice message={error} />}<section className="panel list-workspace"><div className="filter-bar"><input aria-label="품목 검색" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="품목번호, 품명, 분류 검색" /><span>{visible.length}개 결과</span></div><div className="table-wrap"><table><thead><tr><th>품목번호</th><th>품명</th><th>분류</th><th>사업장</th><th>프로젝트</th></tr></thead><tbody>{!error && visible.length === 0 && <tr><td colSpan={5} className="table-state">검색 조건에 맞는 품목이 없습니다.</td></tr>}{visible.map((part) => <tr key={part.id}><td><button className="table-link" type="button" onClick={() => navigate(`/products/${part.id}`)}>{part.part_number}</button></td><td>{part.name}</td><td>{part.classification}</td><td>{part.site_id ?? '미지정'}</td><td>{part.project_id ?? '공통'}</td></tr>)}</tbody></table></div></section></>;
}
