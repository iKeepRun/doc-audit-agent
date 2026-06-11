/**
 * PlaybookSelector — 必选（只列 published）
 */
import { useQuery } from '@tanstack/react-query';
import { apiCall } from '@/api/client';
import type { PaginatedResponse, Playbook } from '@/api/types';

interface Props {
  value: string;
  onChange: (id: string) => void;
}

export function PlaybookSelector({ value, onChange }: Props) {
  const q = useQuery({
    queryKey: ['playbooks', 'published'],
    queryFn: () =>
      apiCall<PaginatedResponse<Playbook>>('GET /playbooks', {}, null, { status: 'published' }),
  });

  const list = q.data?.data ?? [];

  return (
    <div className="playbook-list">
      <label className={`playbook-list__item ${value === '' ? 'playbook-list__item--selected' : ''}`}>
        <input
          type="radio"
          name="pb"
          value=""
          checked={value === ''}
          onChange={() => onChange('')}
        />
        <div>
          <div className="text-bold">不选（仅解析不审核）</div>
        </div>
      </label>
      {list.map((p) => (
        <label
          key={p.id}
          className={`playbook-list__item ${value === p.id ? 'playbook-list__item--selected' : ''}`}
        >
          <input
            type="radio"
            name="pb"
            value={p.id}
            checked={value === p.id}
            onChange={() => onChange(p.id)}
          />
          <div className="flex-1">
            <div className="text-bold">{p.name}</div>
            <div className="text-sm text-muted">{p.description}</div>
            <div className="text-mono-sm">
              v{p.current_version_no} · 命中 {p.hit_count} 次
            </div>
          </div>
          <span className="badge badge--locked" title="R-8 已锁版本">🔒</span>
        </label>
      ))}
    </div>
  );
}
