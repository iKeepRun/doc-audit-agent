/**
 * 统一 API 调用入口（real ↔ mock 自动切换）
 */

import { USE_REAL, realCall, realSSE } from './realClient';
import { mockCall, mockSSE } from './mockClient';

export const apiCall = USE_REAL ? realCall : mockCall;
export const apiSSE = USE_REAL ? realSSE : mockSSE;
export { USE_REAL, DEMO_TENANT, tokenStore } from './realClient';

if (USE_REAL) {
  console.log('[api] using REAL backend:', import.meta.env.VITE_BACKEND_URL);
} else {
  console.log('[api] using MOCK data (set VITE_BACKEND_URL to use real backend)');
}
