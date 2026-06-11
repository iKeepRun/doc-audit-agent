/**
 * P-12 通知中心（5 种类型 + 全部已读）
 */
import { useState } from 'react';
import { useQuery, useMutation } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { apiCall } from '@/api/client';
import type { PaginatedResponse, Notification } from '@/api/types';
import { pushToast } from '@/components/layout/GlobalToaster';
import { formatDate } from '@/lib/format';

const ICON: Record<string, string> = {
  hitl_triggered: '🚨', parse_completed: '✅', review_failed: '❌',
  sign_completed: '✓', sla_warning: '⏱',
};

const LINK: Record<string, string> = {
  hitl_triggered: '/review/33333/issues',
  parse_completed: '/history',
  review_failed: '/history',
  sign_completed: '/export',
  sla_warning: '/review/33333/issues',
};

export function P12Notifications() {
  const [filter, setFilter] = useState<'all' | 'unread'>('all');
  const list = useQuery({
    queryKey: ['notifications'],
    queryFn: () => apiCall<PaginatedResponse<Notification>>('GET /notifications'),
  });

  const markAll = useMutation({
    mutationFn: () => apiCall('POST /notifications/read-all', {}, {}),
    onSuccess: () => { pushToast('✓ 全部已读', 'success'); list.refetch(); },
  });

  const items = (list.data?.data ?? []).filter((n) => filter === 'all' || !n.read_at);

  return (
    <>
      <h1 className="page-title">通知中心</h1>
      <p className="page-subtitle">P-12 · 5 种类型 · SSE 实时推送</p>

      <div className="flex items-center justify-between mb-3">
        <div className="flex gap-2">
          <span className={`filter-pill ${filter === 'all' ? 'filter-pill--active' : ''}`} onClick={() => setFilter('all')}>全部 ({list.data?.data?.length || 5})</span>
          <span className={`filter-pill ${filter === 'unread' ? 'filter-pill--active' : ''}`} onClick={() => setFilter('unread')}>未读 ({list.data?.data?.filter((n) => !n.read_at).length || 4})</span>
          <span className="filter-pill">HITL 触发</span>
        </div>
        <button className="btn btn--secondary btn--sm" onClick={() => markAll.mutate()}>全部标已读</button>
      </div>

      <div className="notif-list">
        {items.map((n) => (
          <Link
            to={LINK[n.type] || '/history'}
            key={n.id}
            className={`notif-item ${!n.read_at ? 'notif-item--unread' : ''}`}
          >
            <span className="notif-item__icon">{ICON[n.type] || '📌'}</span>
            <div className="notif-item__body">
              <div className="notif-item__title">{n.type} · {n.payload?.filename || `review ${n.payload?.review_id}`}</div>
              <div className="notif-item__summary">{JSON.stringify(n.payload)}</div>
              <div className="notif-item__time">{formatDate(n.created_at)}</div>
            </div>
            {!n.read_at && <span className="badge badge--danger">NEW</span>}
          </Link>
        ))}
        {items.length === 0 && (
          <div className="empty-state">
            <div className="empty-state__icon">🔔</div>
            <div>暂无通知</div>
          </div>
        )}
      </div>
    </>
  );
}
