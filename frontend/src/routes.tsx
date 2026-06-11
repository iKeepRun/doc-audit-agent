/**
 * 路由表（hash 模式，匹配 prototype 路由）
 */
import { lazy, Suspense } from 'react';
import { Routes, Route, Navigate } from 'react-router-dom';
import { AppLayout } from '@/components/layout/AppLayout';

const P01Home = lazy(() => import('@/pages/P01Home').then(m => ({ default: m.P01Home })));
const P02Upload = lazy(() => import('@/pages/P02Upload').then(m => ({ default: m.P02Upload })));
const P03ParseProgress = lazy(() => import('@/pages/P03ParseProgress').then(m => ({ default: m.P03ParseProgress })));
const P04BatchProgress = lazy(() => import('@/pages/P04BatchProgress').then(m => ({ default: m.P04BatchProgress })));
const P05ReviewProgress = lazy(() => import('@/pages/P05ReviewProgress').then(m => ({ default: m.P05ReviewProgress })));
const P07Issues = lazy(() => import('@/pages/P07Issues').then(m => ({ default: m.P07Issues })));
const P08Sign = lazy(() => import('@/pages/P08Sign').then(m => ({ default: m.P08Sign })));
const P09Playbook = lazy(() => import('@/pages/P09Playbook').then(m => ({ default: m.P09Playbook })));
const P10Export = lazy(() => import('@/pages/P10Export').then(m => ({ default: m.P10Export })));
const P11History = lazy(() => import('@/pages/P11History').then(m => ({ default: m.P11History })));
const P12Notifications = lazy(() => import('@/pages/P12Notifications').then(m => ({ default: m.P12Notifications })));
const NotFound = lazy(() => import('@/pages/NotFound').then(m => ({ default: m.NotFound })));

function PageFallback() {
  return <div className="empty-state"><div className="empty-state__icon">⏳</div>加载中…</div>;
}

export function AppRoutes() {
  return (
    <Routes>
      <Route element={<AppLayout />}>
        <Route index element={<Suspense fallback={<PageFallback />}><P01Home /></Suspense>} />
        <Route path="upload" element={<Suspense fallback={<PageFallback />}><P02Upload /></Suspense>} />
        <Route path="upload/progress/:docId" element={<Suspense fallback={<PageFallback />}><P03ParseProgress /></Suspense>} />
        <Route path="upload/batch/:batchId/progress" element={<Suspense fallback={<PageFallback />}><P04BatchProgress /></Suspense>} />
        <Route path="review/:reviewId/progress" element={<Suspense fallback={<PageFallback />}><P05ReviewProgress /></Suspense>} />
        <Route path="review/:reviewId/issues" element={<Suspense fallback={<PageFallback />}><P07Issues /></Suspense>} />
        <Route path="review/:reviewId/sign" element={<Suspense fallback={<PageFallback />}><P08Sign /></Suspense>} />
        <Route path="playbook" element={<Suspense fallback={<PageFallback />}><P09Playbook /></Suspense>} />
        <Route path="export" element={<Suspense fallback={<PageFallback />}><P10Export /></Suspense>} />
        <Route path="history" element={<Suspense fallback={<PageFallback />}><P11History /></Suspense>} />
        <Route path="notifications" element={<Suspense fallback={<PageFallback />}><P12Notifications /></Suspense>} />
        <Route path="*" element={<Suspense fallback={<PageFallback />}><NotFound /></Suspense>} />
      </Route>
    </Routes>
  );
}
