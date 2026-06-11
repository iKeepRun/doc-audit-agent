/**
 * FooterTrace — R-3 AuditTrace 入口（永远可见）
 */
import { truncateHash } from '@/lib/format';
import { openTraceModal } from '@/lib/modalBus';

export function FooterTrace() {
  return (
    <footer className="app-footer">
      <div className="app-footer__inner">
        <span className="app-footer__item">
          <span className="label">文档 hash</span>
          <code>8f3a2b9c…</code>
        </span>
        <span className="app-footer__item">
          <span className="label">Playbook</span>
          <code>MSA v3.2</code>
          <span className="badge badge--locked" title="R-8 已锁版本">🔒 v3.2</span>
        </span>
        <span className="app-footer__item">
          <span className="label">Trace</span>
          <button
            className="link-btn"
            title="查看完整 AuditTrace（不可删除，R-3）"
            onClick={() => openTraceModal()}
          >
            ⓘ Trace
          </button>
        </span>
        <span className="app-footer__item app-footer__item--right">
          <span className="env-tag">dev</span>
          <span className="env-tag">tenant: t_abc123</span>
        </span>
      </div>
    </footer>
  );
}
