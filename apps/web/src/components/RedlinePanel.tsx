import { useState } from 'react';
import { downloadRedlineCsv } from '../api';
import type { BomRedline } from '../types';
import { ErrorNotice } from './ErrorNotice';

type Filter = 'all' | 'added' | 'removed' | 'modified' | 'moved';

const changeLabel = { added: '추가', removed: '삭제', modified: '수정', moved: '재배번' } as const;
const fieldLabel: Record<string, string> = {
  child_revision_id: '품목',
  quantity: '수량',
  unit: '단위',
  alternate_group: '대체 그룹',
  alternate_priority: '대체 우선순위',
  reference_designators: '참조지정자',
  effective_from: '효력 시작',
  effective_to: '효력 종료',
  find_number: 'Find Number',
};

type Side = NonNullable<BomRedline['items'][number]['before']>;

function describe(side: Side | null): string {
  return side ? `${side.part_number} Rev ${side.revision} · ${side.quantity} ${side.unit}` : '—';
}

export function RedlinePanel({ redline, title = '기준선 변경' }: { redline: BomRedline; title?: string }) {
  const [filter, setFilter] = useState<Filter>('all');
  const [exportError, setExportError] = useState<string | null>(null);
  const visible = redline.items.filter((item) => filter === 'all' || item.change === filter);
  const exportCsv = async () => {
    setExportError(null);
    try {
      const url = URL.createObjectURL(await downloadRedlineCsv(redline));
      const link = document.createElement('a');
      link.href = url;
      link.download = 'bom-redline.csv';
      link.click();
      URL.revokeObjectURL(url);
    } catch {
      setExportError('Redline CSV를 내보내지 못했습니다.');
    }
  };
  const pick = (name: Filter, label: string, count: number) => <button type="button" aria-pressed={filter === name} onClick={() => setFilter(name)}>{label} {count}</button>;
  return <section className="panel redline-panel">
    <div className="panel__heading"><div><p className="eyebrow">BOM REDLINE</p><h2>{title}</h2></div><button type="button" className="button button--quiet" onClick={() => void exportCsv()}>CSV 내보내기</button></div>
    {exportError && <ErrorNotice message={exportError} />}
    <div className="redline-counts">{pick('all', '전체', redline.items.length)}{pick('added', '추가', redline.counts.added)}{pick('removed', '삭제', redline.counts.removed)}{pick('modified', '수정', redline.counts.modified)}{pick('moved', '재배번', redline.counts.moved ?? 0)}</div>
    <div className="table-wrap"><table><thead><tr><th>Find</th><th>변경</th><th>변경 속성</th><th>이전 구성</th><th>현재 구성</th><th>대체품</th><th>참조지정자·효력</th></tr></thead><tbody>
      {visible.length === 0 && <tr><td colSpan={7} className="table-state">{redline.items.length === 0 ? '기준선 간 변경이 없습니다.' : '선택한 변경 유형이 없습니다.'}</td></tr>}
      {visible.map((item) => <tr key={`${item.previous_find_number ?? ''}>${item.find_number}`} className={`redline-row redline-row--${item.change}`}>
        <td>{item.previous_find_number ? `${item.previous_find_number} → ${item.find_number}` : item.find_number}</td>
        <td>{changeLabel[item.change]}</td>
        <td>{item.changed_fields.map((field) => fieldLabel[field] ?? field).join(', ')}</td>
        <td>{describe(item.before)}</td>
        <td>{describe(item.after)}</td>
        <td>{item.before?.alternate_group ?? '—'}{item.before?.alternate_priority ? ` (${item.before.alternate_priority})` : ''}{item.before && item.after && (item.before.alternate_group !== item.after.alternate_group || item.before.alternate_priority !== item.after.alternate_priority) ? ` → ${item.after.alternate_group ?? '—'}${item.after.alternate_priority ? ` (${item.after.alternate_priority})` : ''}` : ''}</td>
        <td>{[item.before, item.after].map((side) => side && (side.reference_designators || side.effective_from || side.effective_to) ? `${side.reference_designators ?? '—'} · ${side.effective_from?.slice(0, 10) ?? '—'}~${side.effective_to?.slice(0, 10) ?? '—'}` : '—').join(' → ')}</td>
      </tr>)}
    </tbody></table></div>
  </section>;
}
