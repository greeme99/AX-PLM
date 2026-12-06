import { cleanup, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import WorkspaceApp from './WorkspaceApp';

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  window.history.replaceState({}, '', '/');
});

describe('AX-PLM workspace', () => {
  it('renders the operational dashboard and parts from the API', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      new Response(
        JSON.stringify({
          items: [
            {
              id: 'part-1',
              part_number: 'PCB-001',
              name: 'Main PCB',
              classification: 'PCB',
              site_id: null,
              project_id: 'AX-100',
              version: 1,
            },
          ],
          next_cursor: null,
        }),
        { status: 200, headers: { 'Content-Type': 'application/json' } },
      ),
    );

    render(<WorkspaceApp />);
    await waitFor(() => expect(screen.getByRole('heading', { name: '제품 데이터 운영 현황' })).toBeInTheDocument());
    expect(screen.getByText('AI는 데이터를 변경하거나 승인하지 않습니다.')).toBeInTheDocument();
    await waitFor(() => expect(screen.getByText('PCB-001')).toBeInTheDocument());
  });

  it('shows a clear degraded state when the API is unavailable', async () => {
    vi.spyOn(globalThis, 'fetch').mockRejectedValue(new Error('offline'));
    render(<WorkspaceApp />);
    await waitFor(() => expect(screen.getByRole('alert')).toBeInTheDocument());
    expect(screen.getByText(/API에 연결할 수 없습니다/)).toBeInTheDocument();
  });

  it('renders the approval inbox and change list workspace', async () => {
    window.history.replaceState({}, '', '/changes');
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input);
      const body = url.includes('/approvals/inbox')
        ? [{
            id: 'approval-1', change_id: 'change-1', stage: 'Approval', status: 'Pending',
            assignee_role: 'approver', assignee_id: null, version: 1, decision_reason: null,
            created_at: '2026-11-05T00:00:00Z', decided_at: null, decided_by: null,
            change_number: 'ECO-2026-0001', change_type: 'ECO', change_title: 'PCB 변경',
            change_state: 'Approval',
          }]
        : { items: [{
            id: 'change-1', change_number: 'ECO-2026-0001', change_type: 'ECO',
            title: 'PCB 변경', reason: '부품 변경', state: 'Approval', affected_revision_ids: ['rev-1'],
            version: 3, updated_at: '2026-11-05T00:00:00Z', updated_by: 'manager',
          }] };
      return new Response(JSON.stringify(body), { status: 200, headers: { 'Content-Type': 'application/json' } });
    });
    render(<WorkspaceApp />);
    await waitFor(() => expect(screen.getByRole('heading', { name: '승인 Inbox' })).toBeInTheDocument());
    expect(screen.getAllByText('ECO-2026-0001').length).toBeGreaterThan(0);
  });

  it('renders the API-backed digital thread tabs in the part workspace', async () => {
    window.history.replaceState({}, '', '/products/part-1');
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input);
      let body: unknown = [];
      if (url.endsWith('/api/v1/parts/part-1')) body = { id: 'part-1', part_number: 'PCB-001', name: 'Main PCB', classification: 'PCB', site_id: null, project_id: null, version: 1 };
      else if (url.includes('/parts/part-1/revisions')) body = [{ id: 'rev-1', part_master_id: 'part-1', revision: 'A', state: 'InWork', description: null, attributes: {}, version: 1, created_at: '', updated_at: '' }];
      else if (url.includes('/digital-thread')) body = { revision_id: 'rev-1', documents: [], changes: [], audit_events: [] };
      return new Response(JSON.stringify(body), { status: 200, headers: { 'Content-Type': 'application/json' } });
    });
    render(<WorkspaceApp />);
    await waitFor(() => expect(screen.getByRole('heading', { level: 1, name: /PCB-001/ })).toBeInTheDocument());
    expect(screen.getByRole('tab', { name: '문서' })).toBeInTheDocument();
    expect(screen.getByText('Digital Thread')).toBeInTheDocument();
  });

  it('renders unified part and document search results', async () => {
    window.history.replaceState({}, '', '/search?q=PCB');
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => new Response(JSON.stringify(
      String(input).endsWith('/api/v1/search/saved') ? [] : {
        mode: 'opensearch',
        items: [
          { object_type: 'PartMaster', id: 'part-1', number: 'PCB-001', title: 'Main PCB', classification: 'PCB', site_id: null, project_id: null },
          { object_type: 'Document', id: 'doc-1', number: 'DWG-001', title: 'PCB 도면', classification: 'DRAWING', site_id: null, project_id: null },
        ],
      }
    ), { status: 200, headers: { 'Content-Type': 'application/json' } }));
    render(<WorkspaceApp />);
    await waitFor(() => expect(screen.getByRole('heading', { name: '통합검색' })).toBeInTheDocument());
    expect(screen.getByText('OpenSearch')).toBeInTheDocument();
    expect(screen.getByText('DWG-001')).toBeInTheDocument();
  });

  it('renders the documents workspace with document list and registration', async () => {
    window.history.replaceState({}, '', '/documents');
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input);
      const body = url.includes('/api/v1/documents')
        ? { items: [{ id: 'doc-1', document_number: 'DWG-2026-001', title: '제어보드 도면', classification: 'DRAWING', site_id: null, project_id: null, version: 1 }], next_cursor: null }
        : [];
      return new Response(JSON.stringify(body), { status: 200, headers: { 'Content-Type': 'application/json' } });
    });
    render(<WorkspaceApp />);
    await waitFor(() => expect(screen.getByRole('heading', { name: '문서·도면 관리' })).toBeInTheDocument());
    expect(screen.getByText('DWG-2026-001')).toBeInTheDocument();
  });

  it('renders the admin workspace with sites and audit events', async () => {
    window.history.replaceState({}, '', '/admin');
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input);
      const body = url.includes('/api/v1/sites')
        ? [{ id: 'site-1', code: 'PLANT-01', name: '본사 공장' }]
        : [{ id: 'ev-1', actor: 'admin', action: 'SITE_CREATED', entity_type: 'Site', entity_id: 'site-1', reason: null, created_at: '2026-12-07T00:00:00Z' }];
      return new Response(JSON.stringify(body), { status: 200, headers: { 'Content-Type': 'application/json' } });
    });
    render(<WorkspaceApp />);
    await waitFor(() => expect(screen.getByRole('heading', { name: '운영 관리' })).toBeInTheDocument());
    expect(screen.getByText('PLANT-01')).toBeInTheDocument();
    expect(screen.getByText('SITE_CREATED')).toBeInTheDocument();
  });

  it('renders the AI assistant workspace with grounded citations', async () => {
    window.history.replaceState({}, '', '/ai');
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      new Response(
        JSON.stringify({
          answer: '권한 범위 내 근거 1건을 확인했습니다: PCB-001(Main PCB).',
          status: 'answered',
          confidence: 0.85,
          model_version: 'onprem-rag',
          citations: [{ object_type: 'PartMaster', id: 'part-1', number: 'PCB-001', title: 'Main PCB', classification: 'PCB' }],
          correlation_id: 'corr-ai-1',
        }),
        { status: 200, headers: { 'Content-Type': 'application/json' } },
      ),
    );
    render(<WorkspaceApp />);
    await waitFor(() => expect(screen.getByRole('heading', { name: 'AI 도우미' })).toBeInTheDocument());
    expect(screen.getByText(/승인·릴리스·통제 데이터 변경/)).toBeInTheDocument();
  });
});
