export function EmptyState({ icon = '🔍', title, children }: { icon?: string; title: string; children?: React.ReactNode }) {
  return (
    <div className="empty-state">
      <div className="empty-state__icon">{icon}</div>
      <h3>{title}</h3>
      {children && <div className="text-muted mt-2">{children}</div>}
    </div>
  );
}
