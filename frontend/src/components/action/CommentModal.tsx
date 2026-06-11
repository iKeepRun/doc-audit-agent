/**
 * Comment 弹窗（C-6: 不构成决策，不修改 RiskItem.status）
 */
import { useState } from 'react';
import { useMutation } from '@tanstack/react-query';
import { apiCall } from '@/api/client';
import { useModalState, closeModal } from '@/lib/modalBus';
import { pushApiError, pushToast } from '@/components/layout/GlobalToaster';

export function CommentModal() {
  const { key, params } = useModalState();
  if (key !== 'm_comment') return null;
  const riskItemId: string = params.riskItemId;

  const [text, setText] = useState('');

  const submit = useMutation({
    mutationFn: () =>
      apiCall('POST /risk-items/{id}/review-actions', { id: riskItemId }, {
        type: 'comment',
        signature: 'n/a',
        disclaimer_ack: false,
        text,
      }),
    onSuccess: () => { pushToast('💬 留言已记录（Comment 不构成最终决策 — C-6）', 'success'); closeModal(); },
    onError: pushApiError,
  });

  return (
    <div className="modal-overlay" onClick={(e) => e.target === e.currentTarget && closeModal()}>
      <div className="modal modal--sm">
        <div className="modal__head">
          <h3 className="modal__title">💬 Comment · 留言</h3>
          <button className="modal__close" onClick={closeModal}>×</button>
        </div>
        <div className="modal__body">
          <div className="alert mb-3" style={{ background: '#eff4ff', border: '1px solid var(--color-info)', padding: 'var(--sp-2) var(--sp-3)', borderRadius: 'var(--r-sm)', fontSize: 12 }}>
            ℹ️ Comment 在 LangChain 语义不构成决策 (C-6)。仅作为给后续律师的留言。
          </div>
          <div className="form-row">
            <label className="form-label form-label--required">留言内容</label>
            <textarea className="form-textarea" value={text} onChange={(e) => setText(e.target.value)}
              placeholder="我已读，业务方说没问题" />
          </div>
          <div className="form-row">
            <label className="form-label">签名 (Comment 不需要 disclaimer_ack)</label>
            <input className="form-input" value="n/a" disabled />
          </div>
        </div>
        <div className="modal__foot">
          <button className="btn btn--secondary" onClick={closeModal}>取消</button>
          <button className="btn btn--primary" onClick={() => submit.mutate()} disabled={!text || submit.isPending}>
            {submit.isPending ? '提交中…' : '提交留言'}
          </button>
        </div>
      </div>
    </div>
  );
}
