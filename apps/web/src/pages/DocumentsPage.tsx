import { useEffect, useMemo, useState, type FormEvent } from 'react';
import { createDocument, createDocumentRevision, getDocumentRevisions, getDocuments } from '../api';
import { DocumentFileList } from '../components/DocumentFileList';
import { ErrorNotice } from '../components/ErrorNotice';
import { StatusBadge } from '../components/StatusBadge';
import type { DocumentRecord, DocumentRevisionRecord } from '../types';
import { stateTone } from '../ui';

export function DocumentsPage() {
  const [documents, setDocuments] = useState<DocumentRecord[]>([]);
  const [query, setQuery] = useState('');
  const [selected, setSelected] = useState<DocumentRecord | null>(null);
  const [revisions, setRevisions] = useState<DocumentRevisionRecord[]>([]);
  const [selectedRevisionId, setSelectedRevisionId] = useState('');
  const [docNumber, setDocNumber] = useState('');
  const [title, setTitle] = useState('');
  const [classification, setClassification] = useState('DRAWING');
  const [revCode, setRevCode] = useState('A');
  const [revDesc, setRevDesc] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState(false);

  const loadDocuments = async (signal?: AbortSignal) => {
    try {
      const page = await getDocuments(signal);
      setDocuments(page.items);
      setError(null);
    } catch (reason: unknown) {
      if (reason instanceof Error && reason.name !== 'AbortError') {
        setError('문서 목록을 불러오지 못했습니다.');
      }
    }
  };

  useEffect(() => {
    const controller = new AbortController();
    void loadDocuments(controller.signal);
    return () => controller.abort();
  }, []);

  useEffect(() => {
    if (!selected) {
      setRevisions([]);
      setSelectedRevisionId('');
      return;
    }
    const controller = new AbortController();
    getDocumentRevisions(selected.id, controller.signal)
      .then((items) => {
        setRevisions(items);
        setSelectedRevisionId((prev) => (items.some((r) => r.id === prev) ? prev : items[0]?.id ?? ''));
      })
      .catch((reason: unknown) => {
        if (reason instanceof Error && reason.name !== 'AbortError') {
          setError('문서 리비전을 불러오지 못했습니다.');
        }
      });
    return () => controller.abort();
  }, [selected]);

  const visible = useMemo(() => {
    const term = query.trim().toLowerCase();
    return term
      ? documents.filter((doc) => `${doc.document_number} ${doc.title} ${doc.classification}`.toLowerCase().includes(term))
      : documents;
  }, [documents, query]);

  const submitDocument = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const created = await createDocument({ document_number: docNumber.trim(), title: title.trim(), classification: classification.trim() });
      setDocNumber('');
      setTitle('');
      setNotice(`문서 ${created.document_number}을 등록했습니다.`);
      await loadDocuments();
      setSelected(created);
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : '문서 등록에 실패했습니다.');
    } finally {
      setBusy(false);
    }
  };

  const submitRevision = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!selected) return;
    setBusy(true);
    setError(null);
    try {
      const created = await createDocumentRevision(selected.id, { revision: revCode.trim(), description: revDesc.trim() || undefined });
      setRevDesc('');
      setNotice(`${selected.document_number} Rev.${created.revision}을 생성했습니다.`);
      const items = await getDocumentRevisions(selected.id);
      setRevisions(items);
      setSelectedRevisionId(created.id);
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : '문서 리비전 생성에 실패했습니다.');
    } finally {
      setBusy(false);
    }
  };

  const activeRevision = revisions.find((r) => r.id === selectedRevisionId) ?? null;

  return <>
    <div className="page-heading">
      <div>
        <p className="eyebrow">DOCUMENTS & DRAWINGS</p>
        <h1>문서·도면 관리</h1>
        <p>설계문서 리비전, SHA-256 무결성 검증 및 ClamAV 악성코드 검사 상태를 관리합니다.</p>
      </div>
    </div>
    {error && <ErrorNotice message={error} />}
    {notice && <p className="document-files-message" role="status">{notice}</p>}

    <div className="split-workspace">
      <section className="panel list-workspace">
        <div className="panel__heading">
          <div><p className="eyebrow">REGISTER</p><h2>문서 목록</h2></div>
          <span className="count-pill">{visible.length}</span>
        </div>
        <form className="filter-bar" onSubmit={(event) => void submitDocument(event)}>
          <input aria-label="신규 문서번호" required value={docNumber} onChange={(e) => setDocNumber(e.target.value)} placeholder="문서번호 (예: DWG-2026-001)" />
          <input aria-label="문서 제목" required value={title} onChange={(e) => setTitle(e.target.value)} placeholder="제목" />
          <input aria-label="문서 분류" required value={classification} onChange={(e) => setClassification(e.target.value)} placeholder="분류" />
          <button className="button button--primary" disabled={busy} type="submit">문서 등록</button>
        </form>
        <div className="filter-bar">
          <input aria-label="문서 검색" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="문서번호, 제목, 분류 검색" />
          <span>{visible.length}건</span>
        </div>
        <div className="table-wrap">
          <table>
            <thead><tr><th>문서번호</th><th>제목</th><th>분류</th><th>사업장</th></tr></thead>
            <tbody>
              {visible.length === 0 && <tr><td colSpan={4} className="table-state">등록된 문서가 없습니다.</td></tr>}
              {visible.map((doc) => (
                <tr key={doc.id} className={selected?.id === doc.id ? 'is-selected' : undefined}>
                  <td><button className="table-link" type="button" onClick={() => setSelected(doc)}>{doc.document_number}</button></td>
                  <td>{doc.title}</td>
                  <td>{doc.classification}</td>
                  <td>{doc.site_id ?? '공통'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <aside className="panel details-panel">
        <p className="eyebrow">DOCUMENT REVISIONS & FILES</p>
        {selected ? <>
          <h2>{selected.document_number} · {selected.title}</h2>
          <form className="filter-bar" onSubmit={(event) => void submitRevision(event)}>
            <input aria-label="리비전 코드" required value={revCode} onChange={(e) => setRevCode(e.target.value)} placeholder="Rev (예: A)" />
            <input aria-label="리비전 설명" value={revDesc} onChange={(e) => setRevDesc(e.target.value)} placeholder="설명 (선택)" />
            <button className="button button--quiet" disabled={busy} type="submit">리비전 추가</button>
          </form>
          <div className="table-wrap">
            <table>
              <thead><tr><th>Rev</th><th>상태</th><th>설명</th></tr></thead>
              <tbody>
                {revisions.length === 0 && <tr><td colSpan={3} className="table-state">리비전이 없습니다.</td></tr>}
                {revisions.map((rev) => (
                  <tr key={rev.id} className={selectedRevisionId === rev.id ? 'is-selected' : undefined}>
                    <td><button className="table-link" type="button" onClick={() => setSelectedRevisionId(rev.id)}>Rev.{rev.revision}</button></td>
                    <td><StatusBadge label={rev.state} tone={stateTone(rev.state)} /></td>
                    <td>{rev.description ?? '-'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {activeRevision && <div style={{ marginTop: '1rem' }}><DocumentFileList revisionId={activeRevision.id} /></div>}
          {revisions.length >= 2 && (
            <div style={{ marginTop: '1rem', borderTop: '1px solid #e2e8f0', paddingTop: '0.75rem' }}>
              <p className="eyebrow">REVISION COMPARE</p>
              <div className="table-wrap" style={{ marginTop: '0.5rem' }}>
                <table>
                  <thead><tr><th>속성</th><th>최신 (Rev.{revisions[0].revision})</th><th>이전 (Rev.{revisions[1].revision})</th></tr></thead>
                  <tbody>
                    <tr><td>상태</td><td>{revisions[0].state}</td><td>{revisions[1].state}</td></tr>
                    <tr><td>버전</td><td>v{revisions[0].version}</td><td>v{revisions[1].version}</td></tr>
                    <tr><td>설명</td><td>{revisions[0].description ?? '—'}</td><td>{revisions[1].description ?? '—'}</td></tr>
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </> : <p>왼쪽 목록에서 문서를 선택하면 리비전과 첨부 파일 버전을 관리할 수 있습니다.</p>}
      </aside>
    </div>
  </>;
}
