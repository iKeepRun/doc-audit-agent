/**
 * RuleLogicPanel — R-1 强制引用（懒加载）
 */
import { useQuery } from '@tanstack/react-query';
import { apiCall } from '@/api/client';
import { useState } from 'react';
import type { RuleLogic } from '@/api/types';

export function RuleLogicPanel({ riskItemId }: { riskItemId: string }) {
  const [open, setOpen] = useState(false);
  const q = useQuery({
    queryKey: ['rule-logic', riskItemId],
    queryFn: () => apiCall<{ data: RuleLogic }>('GET /risk-items/{id}/rule-logic', { id: riskItemId }),
    enabled: open,
  });

  if (!open) {
    return (
      <button className="btn btn--secondary btn--block" onClick={() => setOpen(true)}>
        加载 Rule Logic（R-1 强制引用）
      </button>
    );
  }

  if (q.isLoading) return <div className="text-muted">Rule Logic 加载中…</div>;

  const rl = q.data?.data;
  if (!rl) return <div className="text-muted">无 Rule Logic 数据</div>;

  return (
    <div className="rule-logic">
      <div className="rule-logic__head">
        <span>📋 RULE LOGIC (R-1 强制 · 不可关闭)</span>
        <span className="badge badge--info">{rl.template_version}</span>
      </div>
      <div className="rule-logic__body">
        <h4 className="text-bold text-sm mb-2">引用法规</h4>
        {rl.citations.map((c, idx) => (
          <div key={idx} className="citation">
            <span className="citation__type">{c.ref_type}</span>
            <div className="citation__label">{c.ref_label}</div>
            <div className="citation__snippet">{c.snippet}</div>
          </div>
        ))}
        <h4 className="text-bold text-sm mb-2 mt-3">推理路径</h4>
        <ol className="reasoning-path">
          {rl.reasoning_path.map((s) => (
            <li key={s.step_no} className="reasoning-path__item">
              <span className="reasoning-path__num">{s.step_no}</span>
              <div>
                <span className="reasoning-path__step">{s.step_type}</span>
                <span className="reasoning-path__io">in: {s.input} → out: {s.output}</span>
                <div className="reasoning-path__conclusion">✓ {s.conclusion}</div>
              </div>
            </li>
          ))}
        </ol>
      </div>
    </div>
  );
}
