import { authHeaders } from './auth';
import type {
  ApiError,
  ApprovalInboxItem,
  BomNode,
  Change,
  ChangeImpact,
  ChangePage,
  DigitalThread,
  Part,
  PartPage,
  Revision,
  SearchResult,
  SavedSearch,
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

export function searchRecords(query: string, signal?: AbortSignal): Promise<SearchResult> {
  return request(`/api/v1/search?q=${encodeURIComponent(query)}&limit=100`, { signal });
}

export function getSavedSearches(signal?: AbortSignal): Promise<SavedSearch[]> {
  return request('/api/v1/search/saved', { signal });
}

export function createSavedSearch(name: string, query: string): Promise<SavedSearch> {
  return request('/api/v1/search/saved', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name, query }),
  });
}

export function deleteSavedSearch(id: string): Promise<void> {
  return request(`/api/v1/search/saved/${id}`, { method: 'DELETE' });
}

export function compareBomBaselines(baselineId: string, comparisonBaselineId: string, signal?: AbortSignal): Promise<BomRedline> {
  return request(`/api/v1/bom-baselines/${baselineId}/compare/${comparisonBaselineId}`, { signal });
}

export function getBomBaselines(revisionId: string, signal?: AbortSignal): Promise<BomBaseline[]> {
  return request(`/api/v1/revisions/${revisionId}/bom-baselines`, { signal });
}
