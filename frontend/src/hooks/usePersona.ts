/**
 * 当前用户 / persona hook（从 JWT 解码）
 */

import { useQuery } from '@tanstack/react-query';
import { apiCall } from '@/api/client';
import type { ReviewerMe } from '@/api/types';
import { Persona } from '@/api/enums';

const DEMO_LOGIN = { username: 'demo', password: 'demo' };

export function usePersona() {
  const me = useQuery({
    queryKey: ['reviewer-me'],
    queryFn: () => apiCall<{ data: ReviewerMe }>('GET /reviewers/me'),
    staleTime: 5 * 60_000,
    retry: false,
  });

  const login = async () => {
    const res = await apiCall<{ data: { access_token: string } }>(
      'POST /auth/login',
      {},
      DEMO_LOGIN
    );
    const { tokenStore } = await import('@/api/client');
    tokenStore.set(res.data.access_token);
  };

  return {
    me: me.data?.data,
    isLoading: me.isLoading,
    error: me.error,
    persona: me.data?.data?.persona_role ?? Persona.P_B,
    login,
  };
}
