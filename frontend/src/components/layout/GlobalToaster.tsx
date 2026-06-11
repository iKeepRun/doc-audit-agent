/**
 * GlobalToaster — 错误码统一出口
 */
import { useEffect, useState } from 'react';
import { ApiError, describeError } from '@/lib/errors';

interface ToastItem { id: number; message: string; kind: 'error' | 'success' | 'info'; }

const listeners: ((t: ToastItem) => void)[] = [];

export function pushToast(message: string, kind: ToastItem['kind'] = 'info') {
  const item: ToastItem = { id: Date.now() + Math.random(), message, kind };
  for (const cb of listeners) cb(item);
}

export function pushApiError(err: unknown) {
  if (err instanceof ApiError) {
    pushToast(`${err.code}: ${err.message || describeError(err.code)}`, 'error');
  } else if (err instanceof Error) {
    pushToast(err.message, 'error');
  }
}

export function GlobalToaster() {
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  useEffect(() => {
    const cb = (t: ToastItem) => {
      setToasts((prev) => [...prev, t]);
      setTimeout(() => setToasts((prev) => prev.filter((x) => x.id !== t.id)), 6000);
    };
    listeners.push(cb);
    return () => {
      const i = listeners.indexOf(cb);
      if (i >= 0) listeners.splice(i, 1);
    };
  }, []);

  return (
    <div className="toast-container">
      {toasts.map((t) => (
        <div key={t.id} className={`toast toast--${t.kind}`} role="status">
          {t.message}
        </div>
      ))}
    </div>
  );
}
