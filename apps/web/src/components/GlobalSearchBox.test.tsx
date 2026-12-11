import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import * as api from '../api';
import { GlobalSearchBox } from './GlobalSearchBox';

beforeEach(() => vi.useFakeTimers());
afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.restoreAllMocks();
});

const items = [
  { object_type: 'PartMaster' as const, id: 'p1', number: 'SUG-100', title: 'Power board' },
  { object_type: 'Document' as const, id: 'd1', number: 'SUG-DOC', title: 'Power spec' },
];

async function typeQuery(value: string) {
  const input = screen.getByLabelText('통합검색');
  fireEvent.focus(input);
  fireEvent.change(input, { target: { value } });
  await act(async () => { await vi.advanceTimersByTimeAsync(300); });
  return input;
}

describe('GlobalSearchBox', () => {
  it('debounces, skips short input, and picks a suggestion with the keyboard', async () => {
    const suggest = vi.spyOn(api, 'suggestRecords').mockResolvedValue({ items });
    const navigate = vi.fn();
    render(<GlobalSearchBox navigate={navigate} />);

    await typeQuery('S');
    expect(suggest).not.toHaveBeenCalled();

    const input = await typeQuery('SUG');
    expect(suggest).toHaveBeenCalledTimes(1);
    expect(screen.getAllByRole('option')).toHaveLength(2);

    fireEvent.keyDown(input, { key: 'ArrowDown' });
    fireEvent.keyDown(input, { key: 'ArrowDown' });
    expect(screen.getAllByRole('option')[1].getAttribute('aria-selected')).toBe('true');
    fireEvent.submit(input.closest('form')!);
    expect(navigate).toHaveBeenCalledWith('/search?q=SUG-DOC');
    await act(async () => { await vi.advanceTimersByTimeAsync(300); });
    expect(suggest).toHaveBeenCalledTimes(1);
    expect(screen.queryAllByRole('option')).toHaveLength(0);
  });

  it('ArrowUp from no selection goes to the last suggestion', async () => {
    vi.spyOn(api, 'suggestRecords').mockResolvedValue({ items });
    render(<GlobalSearchBox navigate={vi.fn()} />);
    const input = await typeQuery('SUG');
    fireEvent.keyDown(input, { key: 'ArrowUp' });
    expect(screen.getAllByRole('option')[1].getAttribute('aria-selected')).toBe('true');
  });

  it('opens a part directly and falls back to full search on Enter without selection', async () => {
    vi.spyOn(api, 'suggestRecords').mockResolvedValue({ items });
    const navigate = vi.fn();
    render(<GlobalSearchBox navigate={navigate} />);

    const input = await typeQuery('SUG');
    fireEvent.mouseDown(screen.getAllByRole('option')[0]);
    expect(navigate).toHaveBeenCalledWith('/products/p1');

    await typeQuery('Power');
    fireEvent.keyDown(input, { key: 'Escape' });
    expect(screen.queryAllByRole('option')).toHaveLength(0);
    fireEvent.submit(input.closest('form')!);
    expect(navigate).toHaveBeenLastCalledWith('/search?q=Power');
  });

  it('hides suggestions when the request fails', async () => {
    vi.spyOn(api, 'suggestRecords').mockRejectedValue(new Error('boom'));
    render(<GlobalSearchBox navigate={vi.fn()} />);
    await typeQuery('SUG');
    expect(screen.queryAllByRole('option')).toHaveLength(0);
  });
});
