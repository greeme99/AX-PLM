import { useEffect, useState, type FormEvent } from 'react';
import { createSavedSearch, deleteSavedSearch, getSavedSearches, searchRecords } from '../api';
import { ErrorNotice } from '../components/ErrorNotice';
import type { SavedSearch, SearchFilters, SearchResult } from '../types';

export function SearchPage({ query, filters, navigate }: { query: string; filters: SearchFilters; navigate: (path: string) => void }) {
  const [result, setResult] = useState<SearchResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState<SavedSearch[]>([]);
  const [saveName, setSaveName] = useState('');
  const [saving, setSaving] = useState(false);
  const [objectType, setObjectType] = useState<SearchFilters['object_type']>(filters.object_type ?? '');
  const [classification, setClassification] = useState(filters.classification ?? '');
  useEffect(() => {
    const controller = new AbortController();
    getSavedSearches(controller.signal).then(setSaved).catch((reason: unknown) => {
      if (reason instanceof Error && reason.name !== 'AbortError') setError('저장 검색을 불러오지 못했습니다.');
    });
    return () => controller.abort();
  }, []);
  useEffect(() => {
    if (query.trim().length < 2) return;
    const controller = new AbortController();
    searchRecords(query, controller.signal, filters)
      .then(setResult)
      .catch((reason: unknown) => {
        if (reason instanceof Error && reason.name !== 'AbortError') setError('통합검색 결과를 불러오지 못했습니다.');
      });
    return () => controller.abort();
  }, [query, filters.object_type, filters.classification]);
  const modeLabel = result?.mode === 'opensearch' ? 'OpenSearch' : result?.mode === 'degraded-database' ? 'DB 대체검색' : 'DB 검색';
  const save = async () => {
    if (saving || query.trim().length < 2 || !saveName.trim()) return;
    setSaving(true);
    try {
      const selectedFilters = { object_type: objectType, classification };
      const created = await createSavedSearch(saveName.trim(), query.trim(), selectedFilters);
      setSaved((items) => [created, ...items]);
      setSaveName('');
      setError(null);
    } catch { setError('검색을 저장하지 못했습니다. 이름이 중복되는지 확인하세요.'); }
    finally { setSaving(false); }
  };
  const remove = async (id: string) => {
    try { await deleteSavedSearch(id); setSaved((items) => items.filter((item) => item.id !== id)); setError(null); }
    catch { setError('저장 검색을 삭제하지 못했습니다.'); }
  };
  const applyFilters = (event: FormEvent) => {
    event.preventDefault();
    const params = new URLSearchParams({ q: query.trim() });
    if (objectType) params.set('object_type', objectType);
    if (classification) params.set('classification', classification);
    navigate(`/search?${params.toString()}`);
  };
  const openSavedSearch = (item: SavedSearch) => {
    const params = new URLSearchParams({ q: item.query });
    if (item.filters?.object_type) params.set('object_type', item.filters.object_type);
    if (item.filters?.classification) params.set('classification', item.filters.classification);
    navigate(`/search?${params.toString()}`);
  };
  return <>
    <div className="page-heading"><div><p className="eyebrow">ENTERPRISE SEARCH</p><h1>통합검색</h1><p>“{query}”에 대한 품목·문서 결과입니다.</p></div>{result && <span className={`search-mode search-mode--${result.mode}`}>{modeLabel}</span>}</div>
    {error && <ErrorNotice message={error} />}
    {result?.mode === 'degraded-database' && <div className="alert alert--warning"><strong>검색 기능 저하</strong><span>OpenSearch 장애로 PostgreSQL 메타데이터 검색을 사용하고 있습니다.</span></div>}
    <section className="panel list-workspace" aria-label="검색 필터"><div className="panel__heading"><h2>검색 필터</h2></div><form className="search-filters" onSubmit={applyFilters}><label>유형<select aria-label="검색 유형" value={objectType} onChange={(event) => setObjectType(event.target.value as SearchFilters['object_type'])}><option value="">전체</option><option value="PartMaster">품목</option><option value="Document">문서</option></select></label><label>분류<input aria-label="분류 필터" value={classification} onChange={(event) => setClassification(event.target.value)} maxLength={50} placeholder="예: PCB, DRAWING" /></label><button className="button button--primary" type="submit" disabled={query.trim().length < 2}>필터 적용</button></form></section>
    <section className="panel list-workspace" aria-label="저장 검색"><div className="panel__heading"><h2>내 저장 검색</h2></div><form className="saved-search-form" onSubmit={(event) => { event.preventDefault(); void save(); }}><input aria-label="저장 검색 이름" value={saveName} onChange={(event) => setSaveName(event.target.value)} maxLength={100} placeholder="검색 이름" /><button className="button button--quiet" type="submit" disabled={saving || !saveName.trim() || query.trim().length < 2}>현재 검색 저장</button></form><ul className="saved-search-list">{saved.map((item) => <li key={item.id}><button className="table-link" type="button" onClick={() => openSavedSearch(item)}>{item.name}</button><span>{item.query}{item.filters?.object_type ? ` · ${item.filters.object_type === 'PartMaster' ? '품목' : '문서'}` : ''}{item.filters?.classification ? ` · ${item.filters.classification}` : ''}</span><button className="button button--quiet" type="button" aria-label={`${item.name} 삭제`} onClick={() => void remove(item.id)}>삭제</button></li>)}</ul></section>
    <section className="panel list-workspace"><div className="panel__heading"><div><p className="eyebrow">RESULTS</p><h2>검색 결과</h2></div><span className="count-pill">{result?.items.length ?? 0}</span></div><div className="table-wrap"><table><thead><tr><th>유형</th><th>번호</th><th>명칭</th><th>분류</th><th>사업장</th><th>프로젝트</th></tr></thead><tbody>{result && result.items.length === 0 && <tr><td colSpan={6} className="table-state">권한 범위에서 일치하는 결과가 없습니다.</td></tr>}{result?.items.map((item) => <tr key={`${item.object_type}-${item.id}`}><td>{item.object_type === 'PartMaster' ? '품목' : '문서'}</td><td>{item.object_type === 'PartMaster' ? <button className="table-link" onClick={() => navigate(`/products/${item.id}`)}>{item.number}</button> : <strong>{item.number}</strong>}</td><td>{item.title}</td><td>{item.classification}</td><td>{item.site_id ?? '공통'}</td><td>{item.project_id ?? '공통'}</td></tr>)}</tbody></table></div></section>
  </>;
}
