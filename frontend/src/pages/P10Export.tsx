/**
 * P-10 审计导出页
 */
import { useState } from 'react';
import { useQuery, useMutation } from '@tanstack/react-query';
import { apiCall } from '@/api/client';
import type { PaginatedResponse, ExportTask } from '@/api/types';
import { ExportFormat } from '@/api/enums';
import { StateBadge } from '@/components/common/StateBadge';
import { pushApiError, pushToast } from '@/components/layout/GlobalToaster';
import { formatBytes, formatDate } from '@/lib/format';

export function P10Export() {
  const list = useQuery({
    queryKey: ['exports'],
    queryFn: () => apiCall<PaginatedResponse<ExportTask>>('GET /exports'),
  });

  const create = useMutation({
    mutationFn: (formats: ExportFormat[]) =>
      apiCall('POST /exports', {}, { document_id: '12345', formats }),
    onSuccess: () => { pushToast('✓ 导出任务已创建', 'success'); list.refetch(); },
    onError: pushApiError,
  });

  const [formats, setFormats] = useState<ExportFormat[]>(['pdf', 'json']);
  const items = list.data?.data ?? [];

  return (
    <>
      <h1 className="page-title">审计导出</h1>
      <p className="page-subtitle">P-10 · UC-6 · 仅 P-A / P-D 可见</p>

      <div className="flex gap-2 mb-3 items-center">
        <span className="text-sm text-muted">新建导出：</span>
        {(['pdf', 'word', 'excel', 'json'] as const).map((f) => (
          <label key={f} className="checkbox">
            <input type="checkbox" checked={formats.includes(f)} onChange={(e) => {
              setFormats((p) => e.target.checked ? [...p, f] : p.filter((x) => x !== f));
            }} />
            <span>{f.toUpperCase()}</span>
          </label>
        ))}
        <button className="btn btn--primary" onClick={() => create.mutate(formats)} disabled={formats.length === 0 || create.isPending}>
          + 新建导出
        </button>
        <button className="btn btn--secondary">导出失败报告</button>
      </div>

      <div className="card">
        <div className="card__head">
          <h3 className="card__title">导出任务</h3>
          <span className="text-muted text-sm">SSE: GET /exports/{'{id}'}/status/stream</span>
        </div>
        <div className="card__body" style={{ padding: 0 }}>
          <table className="table">
            <thead><tr><th>ID</th><th>文档</th><th>格式</th><th>状态</th><th>大小</th><th>开始</th><th>过期</th><th>操作</th></tr></thead>
            <tbody>
              {items.map((e) => (
                <tr key={e.id}>
                  <td><code>{e.id}</code></td>
                  <td><code>{e.document_id}</code></td>
                  <td><span className="badge badge--outline">{e.format.toUpperCase()}</span></td>
                  <td><StateBadge state={e.status} /></td>
                  <td>{e.file_size ? formatBytes(e.file_size) : '—'}</td>
                  <td className="text-sm text-muted">{formatDate(e.started_at)}</td>
                  <td className="text-sm text-muted">{formatDate(e.expires_at)}</td>
                  <td>
                    {e.status === 'succeeded' ? (
                      <a href={e.file_url || '#'} className="link-btn">下载</a>
                    ) : e.status === 'running' ? (
                      <span className="heartbeat"><span className="heartbeat__pulse" /> 监听中</span>
                    ) : (
                      <button className="btn btn--ghost btn--sm">重试</button>
                    )}
                  </td>
                </tr>
              ))}
              {items.length === 0 && (
                <tr><td colSpan={8} className="text-muted text-center" style={{ padding: 'var(--sp-4)' }}>暂无导出任务</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </>
  );
}
