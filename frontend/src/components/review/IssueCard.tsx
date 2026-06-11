/**
 * IssueCard — 风险条款列表行
 */
import { useQuery } from '@tanstack/react-query';
import { apiCall } from '@/api/client';
import { SeverityBadge } from '@/components/common/SeverityBadge';
import { StateBadge } from '@/components/common/StateBadge';
import { classNames } from '@/lib/format';
import type { PaginatedResponse, RiskItem } from '@/api/types';

interface Props {
  reviewId: string;
  selectedId: string | null;
  onSelect: (id: string) => void;
}

const SEV_ORDER: Record<string, number> = { high: 0, medium: 1, low: 2 };

export function IssueList({ reviewId, selectedId, onSelect }: Props) {
  const q = useQuery({
    queryKey: ['risk-items', reviewId],
    queryFn: () =>
      apiCall<PaginatedResponse<RiskItem>>('GET /risk-items', {}, null, { review_id: reviewId }),
  });

  const items = (q.data?.data ?? []).slice().sort(
    (a, b) => (SEV_ORDER[a.severity] ?? 9) - (SEV_ORDER[b.severity] ?? 9) || a.clause_index - b.clause_index
  );

  if (q.isLoading) return <div className="text-muted">加载中…</div>;

  return (
    <div>
      {items.map((i) => (
        <div
          key={i.id}
          className={classNames('issue-card', selectedId === i.id && 'issue-card--active')}
          onClick={() => onSelect(i.id)}
        >
          <div className="issue-card__head">
            <SeverityBadge severity={i.severity} />
            <span className="issue-card__title">{i.rule_title}</span>
            <span className="issue-card__meta">§{i.clause_index}</span>
          </div>
          <div className="issue-card__summary">{i.summary}</div>
          <div className="issue-card__footer">
            <StateBadge state={i.status} />
            <span>·</span>
            <span>置信度 {i.agent_confidence}</span>
            <span>·</span>
            <span>引用 ×{i.citation_count}</span>
            <div className="flex-1" />
            <span className="text-muted">{i.risk_type_label}</span>
          </div>
        </div>
      ))}
    </div>
  );
}
