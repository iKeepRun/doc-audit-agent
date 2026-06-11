/**
 * SSE 订阅 hook（fetch + ReadableStream，绕过 EventSource 不支持自定义 header）
 */

import { useEffect, useRef } from 'react';
import { apiSSE } from '@/api/client';

type Handler<T = any> = (data: T) => void;
type Handlers = Record<string, Handler>;

export function useSSE<T = any>(path: string | null, handlers: Handlers) {
  const ref = useRef(handlers);
  ref.current = handlers;

  useEffect(() => {
    if (!path) return;
    const ctl = new AbortController();
    apiSSE(path, {
      step_update:     (d) => ref.current.step_update?.(d),
      document_status: (d) => ref.current.document_status?.(d),
      agent_step:      (d) => ref.current.agent_step?.(d),
      heartbeat:       (d) => ref.current.heartbeat?.(d),
    }).catch(err => {
      if (err?.name !== 'AbortError') console.error('[useSSE]', err);
    });
    return () => ctl.abort();
  }, [path]);
}
