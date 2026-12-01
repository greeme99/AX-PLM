export type StatusTone = 'neutral' | 'info' | 'success' | 'warning' | 'danger';

interface StatusBadgeProps {
  label: string;
  tone?: StatusTone;
}

export function StatusBadge({ label, tone = 'neutral' }: StatusBadgeProps) {
  return (
    <span className={`status-badge status-badge--${tone}`} aria-label={`상태: ${label}`}>
      <span className="status-badge__dot" aria-hidden="true" />
      {label}
    </span>
  );
}
