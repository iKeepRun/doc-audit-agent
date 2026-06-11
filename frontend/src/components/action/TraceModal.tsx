/**
 * Trace Modal — P-07 底部 ⓘ Trace 入口
 */
import { useQuery } from '@tanstack/react-query';
import { apiCall } from '@/api/client';
import { useModalState, closeModal } from '@/lib/modalBus';
import { formatDate } from '@/lib/format';
import type { Review } from '@/api/types';

interface AgentStep {
  step_id: string;
  step_type: string;
  status: 'success' | 'running' | 'failed';
  model_version: string;
  latency_ms: number;
  token_count: number;
  started_at: string;
  ended_at: string;
}

export function TraceModal() {
  const { key, params } = useModalState();
  if (key !== 'm_trace') return null;
  const reviewId: string = params.reviewId || '33333';

  const reviewQ = useQuery({
    queryKey: ['review', reviewId],
    queryFn: () => apiCall<{ data: Review }>('GET /reviews/{id}', { id: reviewId }),
  });
  const traceQ = useQuery({
    queryKey: ['trace', reviewId],
    queryFn: () => apiCall<{ data: { agents: AgentStep[]; span_count: number; started_at: string; ended_at: string } }>('GET /reviews/{id}/trace', { id: reviewId }),
  });

  return (
    <div className="modal-overlay" onClick={(e) => e.target === e.currentTarget && closeModal()}>
      <div className="modal modal--lg">
        <div className="modal__head">
          <h3 className="modal__title">ⓘ 完整 AuditTrace (R-3 必留 · 不可删除)</h3>
          <button className="modal__close" onClick={closeModal}>×</button>
        </div>
        <div className="modal__body">
          <div className="text-sm text-muted mb-3">
            Review: <code>{reviewId}</code> ·{' '}
            {reviewQ.data && `${formatDate(traceQ.data?.data.started_at)} → ${formatDate(traceQ.data?.data.ended_at)}`}
          </div>
          <div className="agent-tree">
            {(traceQ.data?.data.agents ?? []).map((a) => (
              <div key={a.step_id} className="agent-tree__node">
                <span className={`agent-tree__icon agent-tree__icon--${a.status}`}>
                  {a.status === 'success' ? '✓' : a.status === 'running' ? '↻' : '✕'}
                </span>
                <span className="agent-tree__name">{a.step_type}</span>
                <span className="agent-tree__meta">
                  {a.model_version} · {a.latency_ms} ms · {a.token_count} tokens
                </span>
              </div>
            ))}
          </div>
        </div>
        <div className="modal__foot">
          <button className="btn btn--secondary" onClick={closeModal}>关闭</button>
        </div>
      </div>
    </div>
  );
}
