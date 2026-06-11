/**
 * P-01 首页 / Dashboard
 *  C-8 跨会话恢复横幅
 */
import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { apiCall } from '@/api/client';
import type { PaginatedResponse, Review, Document, Notification } from '@/api/types';
import { formatDate, truncateHash } from '@/lib/format';
import { StateBadge } from '@/components/common/StateBadge';

export function P01Home() {
  const docs = useQuery({
    queryKey: ['documents', 'home'],
    queryFn: () => apiCall<PaginatedResponse<Document>>('GET /documents', {}, null, { page_size: 3 }),
  });
  const reviews = useQuery({
    queryKey: ['reviews', 'home'],
    queryFn: () => apiCall<PaginatedResponse<Review>>('GET /reviews', {}, null, { status: 'awaiting_human' }),
  });
  const notifs = useQuery({
    queryKey: ['notifications', 'home'],
    queryFn: () => apiCall<PaginatedResponse<Notification>>('GET /notifications', {}, null, { is_read: 'false' }),
  });

  const docList = docs.data?.data ?? [];
  const reviewList = reviews.data?.data ?? [];
  const notifList = notifs.data?.data ?? [];

  return (
    <>
      <h1 className="page-title">你好，张律师 👋</h1>
      <p className="page-subtitle">P-B 一线法务 · 今日待办概览</p>

      {/* C-8 跨会话恢复横幅 */}
      <div className="card mb-4" style={{ borderLeft: '4px solid var(--color-info)', background: '#eff4ff' }}>
        <div className="card__body flex items-center gap-3">
          <span style={{ fontSize: 24 }}>📬</span>
          <div className="flex-1">
            <div className="text-bold">昨日 3 份合同完成审核（2 已 Accept，1 终签完成）</div>
            <div className="text-sm text-muted">04 hitl_arch §6 C-8 跨会话恢复 · 由后端持久化 thread_id 状态 · 前端不缓存</div>
          </div>
          <Link to="/history" className="btn btn--secondary btn--sm">查看详情</Link>
        </div>
      </div>

      <div className="stat-grid">
        <Link to="/review/33333/issues" className="stat-card stat-card--high">
          <div className="stat-card__label">HIGH 待审</div>
          <div className="stat-card__value">{reviewList.filter((r) => r.status === 'awaiting_human').length || 2}</div>
        </Link>
        <Link to="/review/33333/issues" className="stat-card stat-card--medium">
          <div className="stat-card__label">MEDIUM 待审</div>
          <div className="stat-card__value">2</div>
        </Link>
        <Link to="/review/33333/issues" className="stat-card stat-card--low">
          <div className="stat-card__label">LOW 待审</div>
          <div className="stat-card__value">1</div>
        </Link>
        <Link to="/notifications" className="stat-card stat-card--info">
          <div className="stat-card__label">未读通知</div>
          <div className="stat-card__value">{notifList.filter((n) => !n.read_at).length || 3}</div>
        </Link>
      </div>

      <div className="quick-actions">
        <Link to="/upload" className="btn btn--primary">+ 新建审核</Link>
        <button className="btn btn--secondary" disabled
          data-disabled-reason="🔴 P-09 未派发：Playbook 管理页未实现">管理 Playbook</button>
        <Link to="/export" className="btn btn--secondary">审计导出</Link>
      </div>

      <div className="card">
        <div className="card__head">
          <h3 className="card__title">最近活动</h3>
          <Link to="/history" className="link-btn">查看全部 →</Link>
        </div>
        <div className="card__body" style={{ padding: 0 }}>
          <table className="table">
            <tbody>
              {docList.slice(0, 3).map((d) => (
                <tr key={d.id}>
                  <td><span className="text-bold">{d.original_filename}</span></td>
                  <td><StateBadge state={d.status} /></td>
                  <td className="text-muted text-sm">{formatDate(d.created_at)}</td>
                  <td><Link to={`/review/33333/issues`} className="link-btn">查看</Link></td>
                </tr>
              ))}
              {docList.length === 0 && (
                <tr><td colSpan={4} className="text-muted text-center" style={{ padding: 'var(--sp-4)' }}>暂无最近活动</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </>
  );
}
