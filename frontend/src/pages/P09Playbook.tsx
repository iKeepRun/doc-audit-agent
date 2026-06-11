/**
 * P-09 Playbook 管理（未派发 — 占位页）
 */
import { Link } from 'react-router-dom';

export function P09Playbook() {
  return (
    <>
      <h1 className="page-title">Playbook 管理 <span className="tag-warn">未派发</span></h1>
      <p className="page-subtitle">P-09 · UC-3 · 仅 P-A 法务总监可写</p>

      <div className="empty-state">
        <div className="empty-state__icon">⚙️</div>
        <h3 className="mb-2">P-09 Playbook 管理页在本次前端实现计划中未派发</h3>
        <p className="text-muted mb-3">
          原因：UC-3 Playbook 管理属 10_后端实现计划先行（Playbook 服务先实现）<br />
          前端 09 阶段仅在 P-02 上传页复用 &lt;PlaybookSelector&gt; 组件（由 T3 提供）
        </p>
        <Link to="/upload" className="btn btn--primary">← 返回上传页（使用 PlaybookSelector）</Link>
      </div>
    </>
  );
}
