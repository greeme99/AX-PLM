import type { StatusTone } from './components/StatusBadge';

export function stateTone(state: string): StatusTone {
  if (['Released', 'Published', 'CLEAN'].includes(state)) return 'success';
  if (['Review', 'Approval', 'Submitted'].includes(state)) return 'warning';
  if (['InWork', 'Draft', 'ImpactAnalysis'].includes(state)) return 'info';
  if (['Rejected', 'Cancelled', 'Obsolete'].includes(state)) return 'danger';
  return 'neutral';
}
