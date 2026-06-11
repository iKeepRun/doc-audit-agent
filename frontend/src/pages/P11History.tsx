/**
 * P-11 历史合同列表
 */
import { useQuery } from '@tanstack/react-query';
import { apiCall } from '@/api/client';
import type { PaginatedResponse, Document } from '@/api/types';
import { StateBadge } from '@/components/common/StateBadge';
import { truncateHash, formatDate, formatBytes } from '@/lib/format';

export function P11History() {
  const list = useQuery({
    queryKey: ['documents', 'history'],
    queryFn: () => apiCall<PaginatedResponse<Document>>('GET /documents'),
  });
  const items = list.data?.data ?? [];

  return (
    <>
      <h1 className="page-title">历史合同</h1>
      <p className="page-subtitle">P-11 · R-10 单/批隔离：只显示单文件态</p>

      <div className="card mb-3">
        <div className="card__body">
          <div className="flex gap-2 items-center">
            <input type="text" className="form-input" placeholder="按文件名 / hash / 终签人搜索" style={{ maxWidth: 320 }} />
            <select className="form-select" style={{ maxWidth: 160 }}>
              <option>所有状态</option><option>parsed</option><option>completed</option>
            </select>
            <select className="form-select" style={{ maxWidth: 160 }}>
              <option>所有时间</option><option>近 7 天</option><option>近 30 天</option>
            </select>
          </div>
        </div>
      </div>

      <div className="card">
        <div className="card__body" style={{ padding: 0 }}>
          <table className="table">
            <thead><tr><th>文件名</th><th>sha256</th><th>大小</th><th>页数</th><th>Playbook</th><th>状态</th><th>时间</th><th>操作</th></tr></thead>
            <tbody>
              {items.map((d) => (
                <tr key={d.id}>
                  <td><span className="text-mono-sm">{d.original_filename}</span></td>
                  <td><code className="text-mono-sm">{truncateHash(d.sha256, 12)}</code></td>
                  <td>{formatBytes(d.byte_size)}</td>
                  <td>{d.page_count || '—'}</td>
                  <td><span className="badge badge--locked">🔒 v3.2</span></td>
                  <td><StateBadge state={d.status} /></td>
                  <td className="text-sm text-muted">{formatDate(d.created_at)}</td>
                  <td>
                    <button className="btn btn--ghost btn--sm" onClick={() => alert('复用：跳 P-02 并预填')}>复用</button>
                    <a href={`/review/33333/issues`} className="btn btn--ghost btn--sm">查看</a>
                    <button className="btn btn--ghost btn--sm">下载</button>
                  </td>
                </tr>
              ))}
              {items.length === 0 && (
                <tr><td colSpan={8} className="text-muted text-center" style={{ padding: 'var(--sp-4)' }}>暂无历史合同</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </>
  );
}
