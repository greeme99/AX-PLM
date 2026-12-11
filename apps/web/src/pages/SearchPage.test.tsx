import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import * as api from '../api';
import { SearchPage } from './SearchPage';
import type { SavedSearch } from '../types';

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

const empty = { items: [], mode: 'database' as const };

describe('SearchPage filters', () => {
  it('applies state, site, project and date filters to the URL and blocks an inverted range', async () => {
    vi.spyOn(api, 'getSavedSearches').mockResolvedValue([]);
    vi.spyOn(api, 'searchRecords').mockResolvedValue(empty);
    const navigate = vi.fn();
    render(<SearchPage query="power" filters={{}} navigate={navigate} />);

    fireEvent.change(screen.getByLabelText('상태 필터'), { target: { value: 'Released' } });
    fireEvent.change(screen.getByLabelText('사업장 필터'), { target: { value: 'S1' } });
    fireEvent.change(screen.getByLabelText('프로젝트 필터'), { target: { value: 'P1' } });
    fireEvent.change(screen.getByLabelText('수정일 시작'), { target: { value: '2026-03-01' } });
    fireEvent.change(screen.getByLabelText('수정일 끝'), { target: { value: '2026-02-01' } });
    expect(screen.getByRole('alert').textContent).toContain('늦습니다');
    expect((screen.getByRole('button', { name: '필터 적용' }) as HTMLButtonElement).disabled).toBe(true);

    fireEvent.change(screen.getByLabelText('수정일 끝'), { target: { value: '2026-03-31' } });
    fireEvent.click(screen.getByRole('button', { name: '필터 적용' }));
    const url = new URL(navigate.mock.calls[0][0], 'http://x');
    expect(url.pathname).toBe('/search');
    expect(Object.fromEntries(url.searchParams)).toEqual({
      q: 'power', state: 'Released', site_id: 'S1', project_id: 'P1', updated_from: '2026-03-01', updated_to: '2026-03-31',
    });
  });

  it('saves every filter and reopens a saved search with them', async () => {
    const saved: SavedSearch = {
      id: 's1', owner_id: 'u', name: '승인 문서', query: 'spec', created_at: '2026-01-01T00:00:00Z',
      filters: { object_type: 'Document', state: 'Released', updated_from: '2026-01-01' },
    };
    vi.spyOn(api, 'getSavedSearches').mockResolvedValue([saved]);
    vi.spyOn(api, 'searchRecords').mockResolvedValue(empty);
    const create = vi.spyOn(api, 'createSavedSearch').mockResolvedValue({ ...saved, id: 's2', name: 'new' });
    const navigate = vi.fn();
    render(<SearchPage query="spec" filters={{ state: 'Review' }} navigate={navigate} />);

    fireEvent.click(await screen.findByRole('button', { name: '승인 문서' }));
    const url = new URL(navigate.mock.calls[0][0], 'http://x');
    expect(Object.fromEntries(url.searchParams)).toEqual({ q: 'spec', object_type: 'Document', state: 'Released', updated_from: '2026-01-01' });

    fireEvent.change(screen.getByLabelText('저장 검색 이름'), { target: { value: 'new' } });
    fireEvent.click(screen.getByRole('button', { name: '현재 검색 저장' }));
    await waitFor(() => expect(create).toHaveBeenCalled());
    expect(create.mock.calls[0][2]).toMatchObject({ state: 'Review' });
  });
});
