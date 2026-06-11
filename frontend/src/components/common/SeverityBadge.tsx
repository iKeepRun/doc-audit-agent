import { Severity } from '@/api/enums';

export function SeverityBadge({ severity, label }: { severity: Severity; label?: string }) {
  return (
    <span className={`sev sev--${severity}`}>
      <span className="sev__dot" />
      {label || severity.toUpperCase()}
    </span>
  );
}
