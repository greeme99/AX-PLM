import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import * as api from '../api';
import { IntegrationsPage } from './IntegrationsPage';
import type { IntegrationReconciliation } from '../types';

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

const now = '2026-12-09T00:00:00+00:00';
const pending: IntegrationReconciliation = {
  delivery_count: 2,
  event_count: 1,
  reconciled_count: 0,
  pending_count: 1,
  failed_count: 1,
  mismatch_count: 1,
  items: [{
    event_id: 'event-0001-abcdef',
    event_type: 'com.axplm.product.released.v1',
    payload_hash: 'a'.repeat(64),
    targets: { ERP: 'APPLIED', MES: 'FAILED' },
    target_details: { ERP: { attempts: 1, last_error: null, updated_at: now }, MES: { attempts: 2, last_error: 'TimeoutError', updated_at: now } },
    mismatches: { ERP: [{ path: 'baselines.b1.checksum', expected: 'x', actual: 'y' }], MES: [] },
    received_at: now,
    reconciled: false,
  }],
};
const done: IntegrationReconciliation = {
  ...pending, reconciled_count: 1, pending_count: 0, failed_count: 0, mismatch_count: 0,
  items: [{ ...pending.items[0], targets: { ERP: 'APPLIED', MES: 'APPLIED' }, mismatches: { ERP: [], MES: [] }, reconciled: true }],
};

describe('IntegrationsPage', () => {
  it('shows failures and field mismatches, and reprocesses a target', async () => {
    const load = vi.spyOn(api, 'getIntegrationReconciliation').mockResolvedValueOnce(pending).mockResolvedValueOnce(done);
    const reprocess = vi.spyOn(api, 'reprocessDelivery').mockResolvedValue({ event_id: 'event-0001-abcdef', target_system: 'MES', status: 'APPLIED', attempts: 3 });
    render(<IntegrationsPage />);

    expect((await screen.findAllByText('실패')).length).toBe(2); // 지표 카드 + MES 배지
    expect(screen.getByText(/TimeoutError/)).toBeTruthy();
    expect(screen.getByText('baselines.b1.checksum')).toBeTruthy();
    expect(screen.getByRole('button', { name: 'ERP 재처리' })).toBeTruthy();

    fireEvent.click(screen.getByRole('button', { name: 'MES 재처리' }));
    await waitFor(() => expect(reprocess).toHaveBeenCalledWith('event-0001-abcdef', 'MES'));
    await waitFor(() => expect(load).toHaveBeenCalledTimes(2));
    await waitFor(() => expect(screen.getAllByText('완료').length).toBeGreaterThan(0));
    expect(screen.queryByRole('button', { name: /재처리$/ })).toBeNull();
  });

  it('marks legacy deliveries as unverified and reports reprocess errors', async () => {
    vi.spyOn(api, 'getIntegrationReconciliation').mockResolvedValue({ ...pending, items: [{ ...pending.items[0], mismatches: { ERP: null, MES: [] } }] });
    vi.spyOn(api, 'reprocessDelivery').mockRejectedValue(new Error('403'));
    render(<IntegrationsPage />);

    expect(await screen.findByText(/필드 대사 미기록/)).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: 'MES 재처리' }));
    expect(await screen.findByText(/MES 재처리에 실패했습니다/)).toBeTruthy();
  });
});
