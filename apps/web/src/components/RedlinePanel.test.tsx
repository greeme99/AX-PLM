import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { RedlinePanel } from './RedlinePanel';
import type { BomRedline } from '../types';

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

const line = { child_revision_id: 'r1', part_number: 'RL-C1', revision: 'A', quantity: '1', unit: 'EA', alternate_group: null, alternate_priority: 0 };
const redline: BomRedline = {
  revision_id: 'rev-a',
  comparison_revision_id: 'rev-b',
  counts: { added: 0, removed: 0, modified: 1, moved: 1 },
  items: [
    { find_number: '0010', change: 'modified', changed_fields: ['reference_designators', 'effective_from'], before: { ...line, reference_designators: 'R1' }, after: { ...line, reference_designators: 'R1,R2', effective_from: '2026-01-01T00:00:00+00:00' } },
    { find_number: '0025', previous_find_number: '0020', change: 'moved', changed_fields: ['find_number'], before: line, after: line },
  ],
};

describe('RedlinePanel', () => {
  it('shows spec changes and a moved find number, and filters by change type', () => {
    render(<RedlinePanel redline={redline} title="리비전 변경" />);

    expect(screen.getByText('참조지정자, 효력 시작')).toBeTruthy();
    expect(screen.getByText('0020 → 0025')).toBeTruthy();
    expect(screen.getByText('R1 · —~— → R1,R2 · 2026-01-01~—')).toBeTruthy();

    fireEvent.click(screen.getByRole('button', { name: '재배번 1' }));
    expect(screen.queryByText('참조지정자, 효력 시작')).toBeNull();
    expect(screen.getByText('0020 → 0025')).toBeTruthy();
  });

  it('exports the revision comparison as CSV through the authorized endpoint', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockResolvedValue(new Response('find_number', { status: 200 }));
    Object.assign(URL, { createObjectURL: vi.fn(() => 'blob:x'), revokeObjectURL: vi.fn() });
    vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => undefined);

    render(<RedlinePanel redline={redline} />);
    fireEvent.click(screen.getByRole('button', { name: 'CSV 내보내기' }));

    await waitFor(() => expect(fetchMock).toHaveBeenCalled());
    expect(String(fetchMock.mock.calls[0][0])).toBe('/api/v1/revisions/rev-a/compare/rev-b/export.csv');
  });
});
