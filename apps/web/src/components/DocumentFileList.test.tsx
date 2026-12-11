import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import * as api from '../api';
import { DocumentFileList } from './DocumentFileList';
import type { DocumentCheckout, DocumentFileVersion, FileUploadSession } from '../types';

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

const file = (over: Partial<DocumentFileVersion> = {}): DocumentFileVersion => ({
  id: 'fv-1', document_revision_id: 'rev-1', upload_session_id: 's-1', version: 1, file_name: '도면.step',
  object_key: 'documents/x', sha256: 'a'.repeat(64), size_bytes: 2048, content_type: 'model/step',
  scan_status: 'CLEAN', created_at: '2026-12-09T00:00:00Z', created_by: 'alice', ...over,
});
const lock = (over: Partial<DocumentCheckout> = {}): DocumentCheckout => ({
  revision_id: 'rev-1', state: 'InWork', checked_out_by: null, checked_out_at: null, expires_at: null,
  held_by_me: false, can_force_release: false, ...over,
});
const failedUpload = (status: FileUploadSession['status'], error: string | null = null): FileUploadSession => ({
  id: `up-${status}`, file_name: `bad-${status}.step`, status, error, expires_at: '2026-12-09T00:00:00Z',
});

function mockData(files: DocumentFileVersion[], failures: FileUploadSession[], checkout: DocumentCheckout) {
  vi.spyOn(api, 'getDocumentFiles').mockResolvedValue(files);
  vi.spyOn(api, 'getFailedUploads').mockResolvedValue(failures);
  return vi.spyOn(api, 'getDocumentCheckout').mockResolvedValue(checkout);
}

describe('DocumentFileList', () => {
  it('shows distinct failure states and offers re-upload', async () => {
    mockData([file()], [failedUpload('INFECTED', 'EICAR'), failedUpload('ERROR'), failedUpload('EXPIRED')], lock());
    render(<DocumentFileList revisionId="rev-1" />);

    const list = await screen.findByLabelText('업로드 실패 내역');
    expect(list.textContent).toContain('감염 격리');
    expect(list.textContent).toContain('검사 오류');
    expect(list.textContent).toContain('세션 만료');
    expect(list.textContent).toContain('EICAR');
    expect(screen.getAllByRole('button', { name: '재업로드' })).toHaveLength(3);
  });

  it('downloads only clean versions', async () => {
    mockData([file(), file({ id: 'fv-2', scan_status: 'INFECTED', file_name: 'bad.step' })], [], lock());
    const download = vi.spyOn(api, 'downloadFileVersion').mockResolvedValue(new Blob(['STEP']));
    URL.createObjectURL = vi.fn(() => 'blob:x');
    URL.revokeObjectURL = vi.fn();
    vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => undefined);
    render(<DocumentFileList revisionId="rev-1" />);

    const buttons = await screen.findAllByRole('button', { name: '다운로드' });
    expect(buttons).toHaveLength(1);
    fireEvent.click(buttons[0]);
    await waitFor(() => expect(download).toHaveBeenCalledWith('fv-1'));
  });

  it('checks out, then checks in, and disables upload while another user holds the lock', async () => {
    mockData([], [], lock());
    const change = vi.spyOn(api, 'changeDocumentCheckout')
      .mockResolvedValueOnce(lock({ checked_out_by: 'alice', held_by_me: true, expires_at: '2026-12-10T00:00:00Z' }))
      .mockResolvedValueOnce(lock());
    render(<DocumentFileList revisionId="rev-1" />);

    fireEvent.click(await screen.findByRole('button', { name: '체크아웃' }));
    fireEvent.click(await screen.findByRole('button', { name: '체크인' }));
    await waitFor(() => expect(change).toHaveBeenNthCalledWith(2, 'rev-1', 'checkin'));
    expect(change).toHaveBeenNthCalledWith(1, 'rev-1', 'checkout');
  });

  it('blocks upload for others and lets only admins force release with a reason', async () => {
    mockData([], [], lock({ checked_out_by: 'bob', can_force_release: true, expires_at: '2026-12-10T00:00:00Z' }));
    const force = vi.spyOn(api, 'forceReleaseCheckout').mockResolvedValue(lock());
    vi.spyOn(window, 'prompt').mockReturnValue('  bob on leave ');
    const { container } = render(<DocumentFileList revisionId="rev-1" />);

    expect(await screen.findByText(/bob님이 체크아웃 중/)).toBeTruthy();
    expect(container.querySelector('input[type="file"]')?.hasAttribute('disabled')).toBe(true);
    expect(screen.queryByRole('button', { name: '체크아웃' })).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: '강제 해제' }));
    await waitFor(() => expect(force).toHaveBeenCalledWith('rev-1', 'bob on leave'));
  });

  it('still lists files when the failure or lock lookups fail', async () => {
    vi.spyOn(api, 'getDocumentFiles').mockResolvedValue([file()]);
    vi.spyOn(api, 'getFailedUploads').mockRejectedValue(new Error('boom'));
    vi.spyOn(api, 'getDocumentCheckout').mockRejectedValue(new Error('boom'));
    render(<DocumentFileList revisionId="rev-1" />);

    expect(await screen.findByText('도면.step')).toBeTruthy();
    expect(screen.queryByText('파일 이력을 불러오지 못했습니다.')).toBeNull();
  });

  it('ignores a late response for a previous revision', async () => {
    let resolveOld: (items: DocumentFileVersion[]) => void = () => undefined;
    const files = vi.spyOn(api, 'getDocumentFiles')
      .mockReturnValueOnce(new Promise((resolve) => { resolveOld = resolve; }))
      .mockResolvedValueOnce([file({ id: 'fv-new', file_name: '새 리비전.step' })]);
    vi.spyOn(api, 'getFailedUploads').mockResolvedValue([]);
    vi.spyOn(api, 'getDocumentCheckout').mockResolvedValue(lock());
    const { rerender } = render(<DocumentFileList revisionId="rev-old" />);
    rerender(<DocumentFileList revisionId="rev-new" />);

    expect(await screen.findByText('새 리비전.step')).toBeTruthy();
    resolveOld([file({ file_name: '이전 리비전.step' })]);
    await waitFor(() => expect(files).toHaveBeenCalledTimes(2));
    expect(screen.queryByText('이전 리비전.step')).toBeNull();
  });

  it('hides force release from non-admins and shows the server message on conflict', async () => {
    mockData([], [], lock());
    vi.spyOn(api, 'changeDocumentCheckout').mockRejectedValue(new Error('Document revision is checked out by another user'));
    render(<DocumentFileList revisionId="rev-1" />);

    expect(screen.queryByRole('button', { name: '강제 해제' })).toBeNull();
    fireEvent.click(await screen.findByRole('button', { name: '체크아웃' }));
    expect(await screen.findByText(/checked out by another user/)).toBeTruthy();
  });
});
