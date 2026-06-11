/**
 * M-08 Reclassify 弹窗（C-7 独立 endpoint）
 */
import { useState } from 'react';
import { useMutation } from '@tanstack/react-query';
import { apiCall } from '@/api/client';
import { useModalState, closeModal } from '@/lib/modalBus';
import { pushApiError, pushToast } from '@/components/layout/GlobalToaster';
import { Severity } from '@/api/enums';

export function ReclassifyModal() {
  const { key, params } = useModalState();
  if (key !== 'm08_reclassify') return null;
  const riskItemId: string = params.riskItemId;
  const fromSeverity: Severity = params.fromSeverity || Severity.HIGH;

  const [to, setTo] = useState<Severity>(Severity.MEDIUM);
  const [reason, setReason] = useState('');
  const charCount = reason.length;
  const canSubmit = charCount >= 10;

  const submit = useMutation({
    mutationFn: () =>
      apiCall('POST /risk-items/{id}/reclassify', { id: riskItemId }, {
        from_severity: fromSeverity,
        to_severity: to,
        reason,
      }),
    onSuccess: () => { pushToast('Reclassify 成功', 'success'); closeModal(); },
    onError: pushApiError,
  });

  return (
    <div className="modal-overlay" onClick={(e) => e.target === e.currentTarget && closeModal()}>
      <div className="modal modal--sm">
        <div className="modal__head">
          <h3 className="modal__title">🔄 Reclassify · 严重度变更 (C-7 独立 endpoint)</h3>
          <button className="modal__close" onClick={closeModal}>×</button>
        </div>
        <div className="modal__body">
          <div className="alert mb-3" style={{ background: '#fff8e6', border: '1px solid #fdb022', padding: 'var(--sp-2) var(--sp-3)', borderRadius: 'var(--r-sm)', fontSize: 12 }}>
            ⚠️ High → Medium/Low 必填理由 ≥10 字 (03 EX-5)
          </div>
          <div className="form-row">
            <label className="form-label">当前严重度</label>
            <div><span className={`sev sev--${fromSeverity}`}><span className="sev__dot" />{fromSeverity.toUpperCase()}</span></div>
          </div>
          <div className="form-row">
            <label className="form-label form-label--required">变更为</label>
            <select className="form-select" value={to} onChange={(e) => setTo(e.target.value as Severity)}>
              <option value={Severity.HIGH}>HIGH</option>
              <option value={Severity.MEDIUM}>MEDIUM</option>
              <option value={Severity.LOW}>LOW</option>
            </select>
          </div>
          <div className="form-row">
            <label className="form-label form-label--required">理由 (≥ 10 字)</label>
            <textarea className="form-textarea" value={reason} onChange={(e) => setReason(e.target.value)}
              placeholder="经与业务方确认，本公司此类合同历史偏离基线..." />
            <div className="form-hint"><span>{charCount}</span> / 10 字</div>
          </div>
        </div>
        <div className="modal__foot">
          <button className="btn btn--secondary" onClick={closeModal}>取消</button>
          <button className="btn btn--primary" disabled={!canSubmit || submit.isPending} onClick={() => submit.mutate()}>
            {submit.isPending ? '提交中…' : '确认变更'}
          </button>
        </div>
      </div>
    </div>
  );
}
