/**
 * 真实后端 API 客户端（来自 docs/08_API规范/api_spec-v1.0.md）
 * 与 prototype 的 _callReal 行为一致
 */

import { ApiError } from '@/lib/errors';

const BACKEND_URL = (import.meta.env.VITE_BACKEND_URL || '').replace(/\/+$/, '');
export const USE_REAL = !!BACKEND_URL;
export const DEMO_TENANT = 't_demo';

const TOKEN_KEY = 'jwt';
export const tokenStore = {
  get: (): string | null => sessionStorage.getItem(TOKEN_KEY),
  set: (token: string) => sessionStorage.setItem(TOKEN_KEY, token),
  clear: () => sessionStorage.removeItem(TOKEN_KEY),
};

function buildPath(pathTemplate: string, params: Record<string, any> = {}): string {
  let p = pathTemplate;
  for (const [k, v] of Object.entries(params)) {
    p = p.replace(`{${k}}`, String(v));
  }
  return p;
}

function buildQuery(query: Record<string, any> | null | undefined): string {
  if (!query) return '';
  const usp = new URLSearchParams();
  for (const [k, v] of Object.entries(query)) {
    if (v != null) usp.set(k, String(v));
  }
  const s = usp.toString();
  return s ? `?${s}` : '';
}

export interface CallLog {
  ts: string;
  method: string;
  path: string;
  status: number;
  duration?: number;
  data?: any;
}

const callLog: CallLog[] = [];
type Listener = (log: CallLog) => void;
const listeners = new Set<Listener>();
export const onCallLog = (cb: Listener) => {
  listeners.add(cb);
  return () => listeners.delete(cb);
};
export const getCallLog = () => [...callLog];
function emit(log: CallLog) {
  callLog.unshift(log);
  if (callLog.length > 100) callLog.pop();
  for (const cb of listeners) cb(log);
}

export async function realCall<T = any>(
  methodPath: string,
  params: Record<string, any> = {},
  body: any = null,
  query: Record<string, any> | null = null
): Promise<T> {
  const [method, ...parts] = methodPath.split(' ');
  const path = buildPath(parts.join(' '), params);
  const url = `${BACKEND_URL}${path}${buildQuery(query)}`;

  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    'X-Tenant-Id': DEMO_TENANT,
  };
  const token = tokenStore.get();
  if (token) headers['Authorization'] = `Bearer ${token}`;

  const init: RequestInit = { method, headers };
  if (body && method !== 'GET') init.body = JSON.stringify(body);

  const t0 = Date.now();
  const res = await fetch(url, init);
  const elapsed = Date.now() - t0;

  let data: any = null;
  if (res.status !== 204) {
    const text = await res.text();
    try {
      data = text ? JSON.parse(text) : null;
    } catch {
      data = { raw: text };
    }
  }

  emit({ ts: new Date().toISOString(), method, path, status: res.status, duration: elapsed, data });

  if (!res.ok) {
    const code = data?.detail?.code || data?.error?.code || data?.code || `HTTP_${res.status}`;
    const msg = data?.detail?.message || data?.error?.message || data?.message || `HTTP ${res.status}`;
    throw new ApiError(code, msg, res.status, data);
  }
  return data as T;
}

// =============================================================
// 真实 SSE（fetch + ReadableStream，绕过 EventSource 不支持 header）
// =============================================================
export async function realSSE<T = any>(
  path: string,
  handlers: Record<string, (data: T) => void>
): Promise<void> {
  const url = `${BACKEND_URL}${path}`;
  const headers: Record<string, string> = {
    'X-Tenant-Id': DEMO_TENANT,
    Accept: 'text/event-stream',
  };
  const token = tokenStore.get();
  if (token) headers['Authorization'] = `Bearer ${token}`;

  const res = await fetch(url, { headers });
  if (!res.ok || !res.body) {
    throw new ApiError(`HTTP_${res.status}`, `SSE failed: HTTP ${res.status}`, res.status, null);
  }
  emit({ ts: new Date().toISOString(), method: 'SSE', path, status: res.status });

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buf = '';
  let lastEvent = 'message';

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buf += decoder.decode(value, { stream: true });
    const lines = buf.split('\n');
    buf = lines.pop() ?? '';
    for (const line of lines) {
      if (line.startsWith('event:')) lastEvent = line.slice(6).trim();
      else if (line.startsWith('data:')) {
        const data = line.slice(5).trim();
        if (!data) continue;
        try { handlers[lastEvent]?.(JSON.parse(data)); }
        catch { handlers[lastEvent]?.(data as any); }
      } else if (line === '') lastEvent = 'message';
    }
  }
}
