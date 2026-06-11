/**
 * M-07 Edit / Diff 弹窗
 */
import { useState } from 'react';
import { useMutation } from '@tanstack/react-query';
import { apiCall } from '@/api/client';
import { useModalState, closeModal } from '@/lib/modalBus';
import { pushApiError, pushToast } from '@/components/layout/GlobalToaster';

export function EditDiffModal() {
  const { key, params } = useModalState();
  if (key !== 'm07_edit') return null;
  const riskItemId: string = params.riskItemId;

  const [edited, setEdited] = useState('赔偿责任上限不超过 50 万元');
  const [annotation, setAnnotation] = useState('与业务方达成一致');
  const [signature, setSignature] = useState('张律师 / 已修改');
  const [ack, setAck] = useState(true);

  const submit = useMutation({
    mutationFn: () =>
      apiCall('POST /risk-items/{id}/review-actions', { id: riskItemId }, {
        type: 'edit',
        signature,
        disclaimer_ack: ack,
        edited_text: edited,
        annotation,
        diff_hash: '0xc4d3' + riskItemId,
      }),
    onSuccess: () => { pushToast('Edit 提交成功！', 'success'); closeModal(); },
    onError: pushApiError,
  });

  return (
    <div className="modal-overlay" onClick={(e) => e.target === e.currentTarget && closeModal()}>
      <div className="modal modal--lg">
        <div className="modal__head">
          <h3 className="modal__title">✏️ Edit · 改写 + Diff</h3>
          <button className="modal__close" onClick={closeModal}>×</button>
        </div>
        <div className="modal__body">
          <div className="form-row">
            <label className="form-label form-label--required">改写后文本</label>
            <textarea className="form-textarea" value={edited} onChange={(e) => setEdited(e.target.value)} />
          </div>
          <div className="form-row">
            <label className="form-label">Diff 预览（02 §4.2 避坑 7：全量显示）</label>
            <div className="diff-view">
              <div className="diff-side">
                <div className="diff-side__head">原文</div>
                <div className="diff-line diff-line--removed">赔偿责任上限为 100 万元</div>
              </div>
              <div className="diff-side diff-side--right">
                <div className="diff-side__head">改后</div>
                <div className="diff-line diff-line--added">{edited}</div>
              </div>
            </div>
          </div>
          <div className="form-row">
            <label className="form-label">备注</label>
            <input className="form-input" value={annotation} onChange={(e) => setAnnotation(e.target.value)} />
          </div>
          <div className="form-row">
            <label className="form-label form-label--required">签名 (C-4 必填)</label>
            <input className="form-input" value={signature} onChange={(e) => setSignature(e.target.value)} />
          </div>
          <label className="checkbox">
            <input type="checkbox" checked={ack} onChange={(e) => setAck(e.target.checked)} />
            <span>我已查看 R-1 引用，AI 意见仅供参考，本决策由我独立做出 (R-6 + EX-9)</span>
          </label>
        </div>
        <div className="modal__foot">
          <button className="btn btn--secondary" onClick={closeModal}>取消</button>
          <button className="btn btn--primary" onClick={() => submit.mutate()} disabled={submit.isPending}>
            {submit.isPending ? '提交中…' : '提交改写'}
          </button>
        </div>
      </div>
    </div>
  );
}
