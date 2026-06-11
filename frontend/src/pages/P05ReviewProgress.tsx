/**
 * P-05 审核中页（LangSmith 风格状态树 + 心跳）
 */
import { useParams, Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { apiCall } from '@/api/client';
import { AgentStepTree } from '@/components/review/AgentStepTree';
import { HeartbeatIndicator } from '@/components/common/HeartbeatIndicator';
import { useSSE } from '@/hooks/useSSE';
import { useState } from 'react';
import type { Review } from '@/api/types';

const INITIAL_NODES = [
  { name: 'review_root', status: 'success' as const, meta: 'claude-sonnet-4.5 · 0.0 ms' },
  { name: 'parse_ocr', status: 'success' as const, meta: '1230 ms · 2450 tokens' },
  { name: 'review_rule_match', status: 'success' as const, meta: '2340 ms · 1820 tokens' },
  { name: 'review_risk_score', status: 'running' as const, meta: '1560 ms · 980 tokens' },
  { name: 'redline', status: 'pending' as const, meta: 'queued' },
  { name: 'cite', status: 'pending' as const, meta: 'queued' },
];

export function P05ReviewProgress() {
  const { reviewId } = useParams<{ reviewId: string }>();
  const reviewQ = useQuery({
    queryKey: ['review', reviewId],
    queryFn: () => apiCall<{ data: Review }>('GET /reviews/{id}', { id: reviewId }),
  });
  const [nodes, setNodes] = useState(INITIAL_NODES);
  const [progress, setProgress] = useState(65);

  useSSE(reviewId ? `/reviews/${reviewId}/trace/sse` : null, {
    agent_step: (d: any) => {
      setNodes((prev) => prev.map((n) => n.name === d.step_type ? { ...n, status: d.status, meta: `${d.latency_ms} ms · ${d.token_count} tokens` } : n));
      setProgress((p) => Math.min(100, p + 5));
    },
  });

  const review = reviewQ.data?.data;
  const highCount = 2, medCount = 1, lowCount = 0;

  return (
    <>
      <h1 className="page-title">审核中</h1>
      <p className="page-subtitle">{review?.playbook_version_label || `Review ${reviewId}`} · 锁版本 v3.2 · SLA 剩余 {review?.sla_remaining_hours ?? 22}h</p>

      <div className="card mb-4">
        <div className="card__head">
          <h3 className="card__title">审核任务摘要</h3>
          <HeartbeatIndicator />
        </div>
        <div className="card__body">
          <div className="text-sm text-muted">Review ID: <code>{reviewId}</code> · Thread: <code>{review?.thread_id}</code></div>
          <div className="progress-bar mt-2"><div className="progress-bar__fill" style={{ width: `${progress}%` }} /></div>
          <div className="flex items-center justify-between text-sm text-muted mt-1">
            <span>已识别 3 个 issue · 红 {highCount} · 黄 {medCount} · 绿 {lowCount}</span>
            <span>剩余约 1 分钟</span>
          </div>
        </div>
      </div>

      <div className="card mb-4">
        <div className="card__head">
          <h3 className="card__title">Agent 步骤树（LangSmith 风格）</h3>
          <span className="text-muted text-sm">SSE: GET /reviews/{reviewId}/trace/sse</span>
        </div>
        <div className="card__body" style={{ padding: 'var(--sp-2)' }}>
          <AgentStepTree nodes={nodes} />
        </div>
      </div>

      <div className="flex gap-2">
        <Link to={`/review/${reviewId}/issues`} className="btn btn--primary">→ 进入 Issue 列表</Link>
        <button className="btn btn--secondary" disabled
          data-disabled-reason="❓ R 派生：POST /reviews/{id}/cancel 端点未在 08 列出。需 08 阶段补 S4-5。">取消审核</button>
      </div>
    </>
  );
}
