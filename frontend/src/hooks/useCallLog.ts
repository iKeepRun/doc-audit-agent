/**
 * 调试面板 hook（订阅 call log + 提供 toggle）
 */

import { useEffect, useState } from 'react';
import { onCallLog, getCallLog, type CallLog } from '@/api/realClient';

export function useCallLog() {
  const [logs, setLogs] = useState<CallLog[]>(getCallLog());
  const [open, setOpen] = useState(false);

  useEffect(() => {
    const off = onCallLog((log) => setLogs((prev) => [log, ...prev].slice(0, 100)));
    return () => { off(); };
  }, []);

  return { logs, open, setOpen };
}
