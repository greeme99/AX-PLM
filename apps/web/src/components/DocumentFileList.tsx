import { useEffect, useState, type ChangeEvent } from 'react';
import { createDocumentUpload, getDocumentFiles, getUploadSession, uploadDocumentContent } from '../api';
import { authHeaders } from '../auth';
import type { DocumentFileVersion } from '../types';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? '';

const scanLabels: Record<DocumentFileVersion['scan_status'], string> = {
  CLEAN: '검사 통과',
  INFECTED: '감염 격리',
  ERROR: '검사 오류',
};

function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

type PreviewState = { file: DocumentFileVersion; url: string; text?: string } | null;

export function DocumentFileList({ revisionId }: { revisionId: string }) {
  const [files, setFiles] = useState<DocumentFileVersion[] | null>(null);
  const [failed, setFailed] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [message, setMessage] = useState('');
  const [preview, setPreview] = useState<PreviewState>(null);

  const closePreview = () => {
    setPreview((current) => {
      if (current?.url) URL.revokeObjectURL(current.url);
      return null;
    });
  };

  useEffect(() => () => closePreview(), [revisionId]);

  const openPreview = async (file: DocumentFileVersion) => {
    closePreview();
    setMessage('파일 미리보기를 불러오는 중입니다.');
    try {
      const response = await fetch(
        `${API_BASE_URL}/api/v1/document-revisions/${revisionId}/files/${file.id}/content`,
        { headers: authHeaders() },
      );
      if (!response.ok) throw new Error('파일 미리보기를 불러오지 못했습니다.');
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const isText = file.content_type.startsWith('text/') || /\.(txt|csv|json|svg|step|stp|stl|obj)$/i.test(file.file_name);
      const text = isText ? (await blob.text()).slice(0, 4000) : undefined;
      setPreview({ file, url, text });
      setMessage('');
    } catch (error) {
      setMessage(error instanceof Error ? error.message : '미리보기를 열지 못했습니다.');
    }
  };

  const refresh = async () => {
    const items = await getDocumentFiles(revisionId);
    setFiles(items);
    setFailed(false);
  };

  useEffect(() => {
    const controller = new AbortController();
    getDocumentFiles(revisionId, controller.signal)
      .then((items) => { setFiles(items); setFailed(false); })
      .catch((error: unknown) => {
        if (error instanceof Error && error.name !== 'AbortError') setFailed(true);
      });
    return () => controller.abort();
  }, [revisionId]);

  const upload = async (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    event.target.value = '';
    if (!file) return;
    if (file.size < 1 || file.size > 100 * 1024 * 1024) {
      setMessage('파일은 1 byte 이상 100 MB 이하여야 합니다.');
      return;
    }
    setUploading(true);
    setMessage('파일 해시를 계산하고 업로드합니다.');
    try {
      const digest = await crypto.subtle.digest('SHA-256', await file.arrayBuffer());
      const sha256 = Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, '0')).join('');
      const session = await createDocumentUpload(revisionId, file, sha256);
      await uploadDocumentContent(session.id, file);
      setMessage('업로드 완료. 악성코드 검사를 기다립니다.');
      for (let attempt = 0; attempt < 40; attempt += 1) {
        await new Promise((resolve) => window.setTimeout(resolve, 1500));
        const status = await getUploadSession(session.id);
        if (status.status === 'CLEAN') {
          await refresh();
          setMessage('파일 검사 통과, 문서에 등록했습니다.');
          return;
        }
        if (status.status === 'INFECTED') { setMessage('악성코드가 감지되어 파일을 격리했습니다.'); return; }
        if (status.status === 'ERROR') { setMessage(status.error || '파일 무결성 검사에 실패했습니다.'); return; }
        if (status.status === 'EXPIRED') { setMessage('업로드 세션이 만료되었습니다. 다시 시도하세요.'); return; }
      }
      setMessage('검사가 진행 중입니다. 잠시 후 파일 이력을 새로고침하세요.');
    } catch (error) {
      setMessage(error instanceof Error ? error.message : '파일 업로드에 실패했습니다.');
    } finally {
      setUploading(false);
    }
  };

  return <div className="document-files">
    <div className="document-files-toolbar"><strong>파일 버전</strong><label className="button button--quiet">{uploading ? '업로드 중…' : '파일 업로드'}<input type="file" disabled={uploading} onChange={(event) => void upload(event)} /></label><button className="button button--quiet" type="button" disabled={uploading} onClick={() => void refresh().catch(() => setFailed(true))}>새로고침</button></div>
    {message && <p className="document-files-message" role="status">{message}</p>}
    {failed ? <span className="document-files-state">파일 이력을 불러오지 못했습니다.</span> : files === null ? <span className="document-files-state">파일 이력을 확인하는 중입니다.</span> : files.length === 0 ? <span className="document-files-state">등록된 파일이 없습니다.</span> : <ul className="document-file-list">{files.map((file) => <li key={file.id}>
      <strong>{file.file_name}</strong>
      <span>v{file.version} · {formatSize(file.size_bytes)}</span>
      <code title={file.sha256}>SHA-256 {file.sha256.slice(0, 12)}…</code>
      <span className={`file-scan file-scan--${file.scan_status.toLowerCase()}`}>{scanLabels[file.scan_status]}</span>
      {file.scan_status === 'CLEAN' && (
        <button className="button button--quiet" type="button" onClick={() => void openPreview(file)}>미리보기</button>
      )}
    </li>)}</ul>}
    {preview && (
      <div className="panel" style={{ marginTop: '0.75rem' }} role="region" aria-label="도면·파일 미리보기">
        <div className="panel__heading">
          <div><p className="eyebrow">INLINE PREVIEW</p><h3>{preview.file.file_name} (v{preview.file.version})</h3></div>
          <div style={{ display: 'flex', gap: '0.5rem' }}>
            <a className="button button--quiet" href={preview.url} download={preview.file.file_name}>다운로드</a>
            <button className="button button--quiet" type="button" onClick={closePreview}>닫기</button>
          </div>
        </div>
        {preview.file.content_type.startsWith('image/') ? (
          <img src={preview.url} alt={preview.file.file_name} style={{ maxWidth: '100%', maxHeight: '360px', objectFit: 'contain' }} />
        ) : preview.file.content_type === 'application/pdf' ? (
          <iframe title={preview.file.file_name} src={preview.url} style={{ width: '100%', height: '380px', border: '1px solid #d9e1ed' }} />
        ) : preview.text !== undefined ? (
          <pre style={{ maxHeight: '320px', overflow: 'auto', padding: '0.75rem', background: '#f8fafc', fontSize: '0.8rem' }}>{preview.text}</pre>
        ) : (
          <p className="footnotes">브라우저 직접 렌더링 미지원 형식({preview.file.content_type})입니다. 다운로드 버튼을 사용하세요.</p>
        )}
      </div>
    )}
  </div>;
}
