import { authHeaders } from './auth';
import type {
  AiAnswer,
  ApiError,
  ApprovalInboxItem,
  AuditEvent,
  BomNode,
  Change,
  ChangeImpact,
  ChangePage,
  DigitalThread,
  DocumentFileVersion,
  DocumentPage,
  DocumentRecord,
  DocumentRevisionRecord,
  FileUploadSession,
  IntegrationReconciliation,
  Part,
  PartPage,
  Revision,
  SearchResult,
  SearchFilters,
  SavedSearch,
  SiteRecord,
  BomRedline,
  BomBaseline,
} from './types';

export class AxPlmApiError extends Error {
  constructor(
    message: string,
    public readonly code: string,
    public readonly correlationId: string,
  ) {
    super(message);
  }
}

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? '';

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: { Accept: 'application/json', ...authHeaders(), ...init.headers },
  });
  if (!response.ok) {
    let body: ApiError;
    try {
      body = (await response.json()) as ApiError;
    } catch {
      body = { code: 'HTTP_ERROR', message: response.statusText, correlation_id: response.headers.get('X-Correlation-ID') ?? '' };
    }
    throw new AxPlmApiError(body.message, body.code, body.correlation_id);
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

export function getParts(signal?: AbortSignal): Promise<PartPage> {
  return request('/api/v1/parts?limit=100', { signal });
}

export function getPart(partId: string, signal?: AbortSignal): Promise<Part> {
  return request(`/api/v1/parts/${partId}`, { signal });
}

export function getPartRevisions(partId: string, signal?: AbortSignal): Promise<Revision[]> {
  return request(`/api/v1/parts/${partId}/revisions`, { signal });
}

export function getBomExplosion(revisionId: string, signal?: AbortSignal): Promise<BomNode[]> {
  return request(`/api/v1/revisions/${revisionId}/bom/explosion`, { signal });
}

export function getWhereUsed(revisionId: string, signal?: AbortSignal): Promise<BomNode[]> {
  return request(`/api/v1/revisions/${revisionId}/bom/where-used`, { signal });
}

export function getChanges(signal?: AbortSignal): Promise<ChangePage> {
  return request('/api/v1/changes?limit=100', { signal });
}

export function getChange(changeId: string, signal?: AbortSignal): Promise<Change> {
  return request(`/api/v1/changes/${changeId}`, { signal });
}

export function getChangeImpact(changeId: string, signal?: AbortSignal): Promise<ChangeImpact> {
  return request(`/api/v1/changes/${changeId}/impact`, { signal });
}

export function getApprovalInbox(signal?: AbortSignal): Promise<ApprovalInboxItem[]> {
  return request('/api/v1/approvals/inbox', { signal });
}

export function decideApproval(
  approval: ApprovalInboxItem,
  decision: 'Approve' | 'Reject',
  reason: string,
): Promise<{ id: string; status: string; version: number }> {
  return request(`/api/v1/approvals/${approval.id}/decisions`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'If-Match': `"${approval.version}"`,
      'Idempotency-Key': crypto.randomUUID(),
    },
    body: JSON.stringify({ decision, reason }),
  });
}

export function getDigitalThread(revisionId: string, signal?: AbortSignal): Promise<DigitalThread> {
  return request(`/api/v1/revisions/${revisionId}/digital-thread`, { signal });
}

export function getDocumentFiles(revisionId: string, signal?: AbortSignal): Promise<DocumentFileVersion[]> {
  return request(`/api/v1/document-revisions/${revisionId}/files`, { signal });
}

export function createDocumentUpload(revisionId: string, file: File, sha256: string): Promise<FileUploadSession> {
  return request(`/api/v1/document-revisions/${revisionId}/upload-sessions`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ file_name: file.name, expected_sha256: sha256, expected_size_bytes: file.size, content_type: file.type || 'application/octet-stream' }),
  });
}

export async function uploadDocumentContent(sessionId: string, file: File): Promise<void> {
  const response = await fetch(`${API_BASE_URL}/api/v1/file-upload-sessions/${sessionId}/content`, {
    method: 'PUT', body: file, headers: { ...authHeaders(), 'Content-Type': file.type || 'application/octet-stream' },
  });
  if (!response.ok) {
    let message = '파일 업로드에 실패했습니다.';
    try { const body = await response.json() as ApiError; message = body.message || message; } catch { /* Keep a safe fallback message. */ }
    throw new AxPlmApiError(message, 'FILE_UPLOAD_FAILED', response.headers.get('X-Correlation-ID') ?? '');
  }
}

export function getUploadSession(sessionId: string, signal?: AbortSignal): Promise<FileUploadSession> {
  return request(`/api/v1/file-upload-sessions/${sessionId}`, { signal });
}

export function getIntegrationReconciliation(signal?: AbortSignal): Promise<IntegrationReconciliation> {
  return request('/api/v1/integrations/reconciliation', { signal });
}

export function searchRecords(query: string, signal?: AbortSignal, filters: SearchFilters = {}): Promise<SearchResult> {
  const params = new URLSearchParams({ q: query, limit: '100' });
  if (filters.object_type) params.set('object_type', filters.object_type);
  if (filters.classification) params.set('classification', filters.classification);
  return request(`/api/v1/search?${params}`, { signal });
}

export function getSavedSearches(signal?: AbortSignal): Promise<SavedSearch[]> {
  return request('/api/v1/search/saved', { signal });
}

export function createSavedSearch(name: string, query: string, filters: SearchFilters): Promise<SavedSearch> {
  return request('/api/v1/search/saved', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name, query, filters: { object_type: filters.object_type || null, classification: filters.classification || null } }),
  });
}

export function deleteSavedSearch(id: string): Promise<void> {
  return request(`/api/v1/search/saved/${id}`, { method: 'DELETE' });
}

export function compareBomBaselines(baselineId: string, comparisonBaselineId: string, signal?: AbortSignal): Promise<BomRedline> {
  return request(`/api/v1/bom-baselines/${baselineId}/compare/${comparisonBaselineId}`, { signal });
}

export function compareRevisions(revisionId: string, comparisonRevisionId: string, signal?: AbortSignal): Promise<BomRedline> {
  return request(`/api/v1/revisions/${revisionId}/compare/${comparisonRevisionId}`, { signal });
}

export async function downloadRedlineCsv(redline: BomRedline): Promise<Blob> {
  const path = redline.revision_id
    ? `/api/v1/revisions/${redline.revision_id}/compare/${redline.comparison_revision_id}/export.csv`
    : `/api/v1/bom-baselines/${redline.baseline_id}/compare/${redline.comparison_baseline_id}/export.csv`;
  const response = await fetch(`${API_BASE_URL}${path}`, { headers: authHeaders() });
  if (!response.ok) throw new Error('CSV export failed');
  return response.blob();
}

export function getBomBaselines(revisionId: string, signal?: AbortSignal): Promise<BomBaseline[]> {
  return request(`/api/v1/revisions/${revisionId}/bom-baselines`, { signal });
}

export function getDocuments(signal?: AbortSignal): Promise<DocumentPage> {
  return request('/api/v1/documents?limit=100', { signal });
}

export function createDocument(payload: { document_number: string; title: string; classification: string }): Promise<DocumentRecord> {
  return request('/api/v1/documents', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'Idempotency-Key': crypto.randomUUID() },
    body: JSON.stringify(payload),
  });
}

export function getDocumentRevisions(documentId: string, signal?: AbortSignal): Promise<DocumentRevisionRecord[]> {
  return request(`/api/v1/documents/${documentId}/revisions`, { signal });
}

export function createDocumentRevision(documentId: string, payload: { revision: string; description?: string }): Promise<DocumentRevisionRecord> {
  return request(`/api/v1/documents/${documentId}/revisions`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'Idempotency-Key': crypto.randomUUID() },
    body: JSON.stringify(payload),
  });
}

export function getSites(signal?: AbortSignal): Promise<SiteRecord[]> {
  return request('/api/v1/sites', { signal });
}

export function createSite(payload: { code: string; name: string }): Promise<SiteRecord> {
  return request('/api/v1/sites', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}

export function getAuditEvents(signal?: AbortSignal): Promise<AuditEvent[]> {
  return request('/api/v1/audit-events?limit=100', { signal });
}

export function queryAi(question: string): Promise<AiAnswer> {
  return request('/api/v1/ai/query', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question }),
  });
}
