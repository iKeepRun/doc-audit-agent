/**
 * Modal 总线 — 跨页面打开弹窗的事件总线
 */
import { useEffect, useState } from 'react';

export type ModalKey =
  | 'm06_accept'
  | 'm07_edit'
  | 'm08_reclassify'
  | 'm09_disclaimer'
  | 'm_comment'
  | 'm_trace'
  | 'm_undo';

type ModalState =
  | { key: null; params?: any }
  | { key: Exclude<ModalKey, null>; params: any };

let listeners: Array<(s: ModalState) => void> = [];
let current: ModalState = { key: null };

function emit() {
  for (const cb of listeners) cb(current);
}

export function openModal(key: Exclude<ModalKey, null>, params: any = {}) {
  current = { key, params };
  emit();
}

export function closeModal() {
  current = { key: null };
  emit();
}

export function openTraceModal() { openModal('m_trace'); }

export function useModalState(): ModalState {
  const [s, setS] = useState<ModalState>(current);
  useEffect(() => {
    listeners.push(setS);
    return () => {
      const i = listeners.indexOf(setS);
      if (i >= 0) listeners.splice(i, 1);
    };
  }, []);
  return s;
}
