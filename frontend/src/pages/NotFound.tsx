/**
 * 404 NotFound
 */
import { Link, useLocation } from 'react-router-dom';

export function NotFound() {
  return (
    <div className="empty-state">
      <div className="empty-state__icon">🔍</div>
      <h3>404 · 页面未找到</h3>
      <p className="text-muted">当前路由: <code>{window.location.hash || location.pathname}</code></p>
      <Link to="/" className="btn btn--primary mt-3">← 返回首页</Link>
    </div>
  );
}
