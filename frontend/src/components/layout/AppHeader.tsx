/**
 * AppHeader — 顶部导航 + Persona 头像 + 通知铃铛
 */
import { NavLink, useLocation } from 'react-router-dom';
import { usePersona } from '@/hooks/usePersona';
import { Persona } from '@/api/enums';
import { useQuery } from '@tanstack/react-query';
import { apiCall } from '@/api/client';
import type { PaginatedResponse } from '@/api/types';

const NAV_ITEMS = [
  { to: '/',                label: '首页',     navKey: 'home' },
  { to: '/upload',          label: '上传',     navKey: 'upload' },
  { to: '/history',         label: '历史',     navKey: 'history' },
  { to: '/playbook',        label: 'Playbook', navKey: 'playbook', tag: '未开发' },
  { to: '/export',          label: '审计导出', navKey: 'export' },
];

function personaLabel(p?: string): string {
  switch (p) {
    case Persona.P_A: return 'P-A 法务总监';
    case Persona.P_B: return 'P-B 一线法务';
    case Persona.P_C: return 'P-C 业务 owner';
    case Persona.P_D: return 'P-D 合规/审计';
    default: return p || '—';
  }
}

export function AppHeader() {
  const { me } = usePersona();
  const location = useLocation();

  const unread = useQuery({
    queryKey: ['notifications-unread'],
    queryFn: async () => {
      const r = await apiCall<PaginatedResponse<any>>('GET /notifications', {}, null, { is_read: 'false' });
      return r.data?.length ?? 0;
    },
    refetchInterval: 30_000,
  });

  return (
    <header className="app-header">
      <div className="app-header__inner">
        <NavLink to="/" className="app-header__brand">
          <span className="app-header__logo">⚖️</span>
          <span className="app-header__name">Doc Audit Agent</span>
        </NavLink>

        <nav className="app-header__nav">
          {NAV_ITEMS.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              data-nav={item.navKey}
              className={({ isActive }) => (isActive ? 'active' : '')}
            >
              {item.label}
              {item.tag && <span className="tag-warn">{item.tag}</span>}
            </NavLink>
          ))}
          <NavLink to="/notifications" data-nav="notifications">
            通知
            {(unread.data ?? 0) > 0 && (
              <span className="badge badge--danger">{unread.data}</span>
            )}
          </NavLink>
        </nav>

        <div className="app-header__user">
          <span className={`persona-chip persona-chip--${me?.persona_role || 'p_b'}`}>
            {(me?.persona_role || 'p_b').toUpperCase().replace('P_', 'P-')}
          </span>
          <span className="user-name">{me?.display_name || '—'}</span>
          <button
            className="btn btn--ghost btn--sm"
            disabled
            data-disabled-reason="🔴 严格未开发：POST /auth/sso-callback 未实现（08 §AUTH-?）"
            title="🔴 严格未开发：POST /auth/sso-callback 未实现"
          >
            SSO
          </button>
        </div>
      </div>
    </header>
  );
}
