/**
 * AppLayout — 顶层布局：R-6 红线 + Header + Page + Footer + Debug
 */
import { Outlet, useLocation } from 'react-router-dom';
import { AIDisclaimerBar } from './AIDisclaimerBar';
import { AppHeader } from './AppHeader';
import { FooterTrace } from './FooterTrace';
import { GlobalToaster } from './GlobalToaster';
import { DebugPanel } from '@/components/debug/DebugPanel';
import { ModalRoot } from '@/components/action/ModalRoot';

export function AppLayout() {
  const { pathname } = useLocation();
  const isHome = pathname === '/' || pathname === '';
  const isModal = false; // 预留：弹窗覆盖模式

  return (
    <>
      <AIDisclaimerBar />
      {!isHome && !isModal && <AppHeader />}
      <main className="page-body">
        <Outlet />
      </main>
      {!isHome && !isModal && <FooterTrace />}
      <ModalRoot />
      <GlobalToaster />
      <DebugPanel />
    </>
  );
}
