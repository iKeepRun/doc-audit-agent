import { classNames } from '@/lib/format';

const COLOR: Record<string, string> = {
  pending: 'info', parsing: 'info', parsed: 'info', reviewing: 'info',
  in_progress: 'info', awaiting_human: 'warn',
  completed: 'success', accepted: 'success',
  rejected: 'danger', viewed: 'info', edited: 'warn',
  open: 'gray', commented: 'info', reclassified: 'warn',
  failed: 'danger', parsing_failed: 'danger', cancelled: 'gray',
  aborted: 'danger', revoked: 'danger',
  queued: 'info', running: 'info', succeeded: 'success', expired: 'gray',
  published: 'success', draft: 'warn', deprecated: 'gray',
  clean: 'success', suspicious: 'warn', injection_detected: 'danger', timeout: 'danger',
  sent: 'info', read: 'gray', pending_send: 'gray',
  active: 'success', suspended: 'warn', offboarded: 'danger',
};

export function StateBadge({ state, label }: { state: string; label?: string }) {
  const color = COLOR[state] || 'gray';
  return <span className={classNames('badge', `badge--${color}`)}>{label || state}</span>;
}
