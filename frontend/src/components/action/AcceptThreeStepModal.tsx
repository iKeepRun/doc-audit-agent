/**
 * M-06 Accept 三步弹窗
 *  C-1: 3 步 = 1 次 POST（不拆 3 次）
 *  C-2: Step 1 不可跳（ruleLogic 未加载时 disabled）
 *  C-3: Step 2 ≥3 秒计时
 *  C-4: Step 1 就收 signature + disclaimer_ack
 */
import { useState, useEffect } from 'react';
import { useMutation, useQuery } from '@tanstack/react-query';
import { apiCall } from '@/api/client';
import { useModalState, closeModal } from '@/lib/modalBus';
import { pushApiError, pushToast } from '@/components/layout/GlobalToaster';
import type { ReviewActionResponse, RuleLogic } from '@/api/types';
import { Severity } from '@/api/enums';
import { SeverityBadge } from '@/components/common/SeverityBadge';

export function AcceptThreeStepModal() {
  const { key, params } = useModalState();
  if (key !== 'm06_accept') return null;
  const riskItemId: string = params.riskItemId;

  const [step, setStep] = useState<1 | 2 | 3>(1);
  const [countdown, setCountdown] = useState(3);
  const [signature, setSignature] = useState('');
  const [disclaimerAck, setDisclaimerAck] = useState(false);
  const [viewedRule, setViewedRule] = useState(false);

  const ruleLogic = useQuery({
    queryKey: ['rule-logic', riskItemId],
    queryFn: () => apiCall<{ data: RuleLogic }>('GET /risk-items/{id}/rule-logic', { id: riskItemId }),
  });

  const submit = useMutation({
    mutationFn: () =>
      apiCall<{ data: ReviewActionResponse }>('POST /risk-items/{id}/review-actions', { id: riskItemId }, {
        type: 'accept',
        signature,
        disclaimer_ack: disclaimerAck,
        rule_logic_snapshot_hash: '0x' + riskItemId.padStart(4, '0'),
      }),
    onSuccess: (res) => {
      pushToast(`Accept 成功！30s 内可撤销 (review_action_id=${res.data.review_action_id})`, 'success');
      closeModal();
    },
    onError: (e) => pushApiError(e),
  });

  // C-3: Step 2 计时
  useEffect(() => {
    if (step !== 2) return;
    setCountdown(3);
    const t = setInterval(() => {
      setCountdown((c) => {
        if (c <= 1) { clearInterval(t); return 0; }
        return c - 1;
      });
    }, 1000);
    return () => clearInterval(t);
  }, [step]);

  // C-2: 必看 Rule Logic
  const canNextFromStep1 = !!ruleLogic.data && !!signature && disclaimerAck && viewedRule;

  function close() {
    closeModal();
  }

  return (
    <div className="modal-overlay" onClick={(e) => e.target === e.currentTarget && close()}>
      <div className="modal modal--lg">
        <div className="modal__head">
          <h3 className="modal__title">✅ Accept · 三步确认 (C-1 硬约束：1 次 API 调用)</h3>
          <button className="modal__close" onClick={close}>×</button>
        </div>
        <div className="three-step-progress">
          <span className={`three-step-progress__step ${step === 1 ? 'three-step-progress__step--active' : step > 1 ? 'three-step-progress__step--done' : ''}`}>1. 查看 Rule Logic</span>
          <span className="three-step-progress__sep">→</span>
          <span className={`three-step-progress__step ${step === 2 ? 'three-step-progress__step--active' : step > 2 ? 'three-step-progress__step--done' : ''}`}>2. 二次确认 + 签名</span>
          <span className="three-step-progress__sep">→</span>
          <span className={`three-step-progress__step ${step === 3 ? 'three-step-progress__step--active' : ''}`}>3. 完成</span>
        </div>

        <div className="modal__body">
          {step === 1 && (
            <>
              <h4 className="text-bold mb-2">Step 1 · 查看 Rule Logic + 收集必填字段</h4>
              <p className="text-sm text-muted mb-3">C-2 硬约束：rule logic 加载完后才能勾选</p>
              {ruleLogic.isLoading ? (
                <div className="text-muted">Rule Logic 加载中…</div>
              ) : ruleLogic.data ? (
                <div className="rule-logic mb-3">
                  <div className="rule-logic__head">
                    <span>📋 RULE LOGIC (R-1 强制)</span>
                    <SeverityBadge severity={Severity.HIGH} />
                  </div>
                  <div className="rule-logic__body">
                    {ruleLogic.data.data.citations.map((c, i) => (
                      <div key={i} className="citation">
                        <span className="citation__type">{c.ref_type}</span>
                        <div className="citation__label">{c.ref_label}</div>
                        <div className="citation__snippet">{c.snippet}</div>
                      </div>
                    ))}
                  </div>
                </div>
              ) : (
                <div className="text-warn">⚠ Rule Logic 加载失败（可能后端未实现 S8-1）</div>
              )}

              <div className="form-row">
                <label className="form-label form-label--required">律师签名 (C-4: Step 1 就收)</label>
                <input className="form-input" value={signature}
                  onChange={(e) => setSignature(e.target.value)}
                  placeholder="张律师 / 我确认接受该风险" />
              </div>
              <label className="checkbox">
                <input type="checkbox" checked={viewedRule} onChange={(e) => setViewedRule(e.target.checked)} />
                <span>我已查看并理解 rule logic (R-1 必勾)</span>
              </label>
              <label className="checkbox">
                <input type="checkbox" checked={disclaimerAck} onChange={(e) => setDisclaimerAck(e.target.checked)} />
                <span>我确认：本决策由我独立做出，AI 意见仅作参考 (R-6 + EX-9)</span>
              </label>
            </>
          )}

          {step === 2 && (
            <>
              <h4 className="text-bold mb-2">Step 2 · 二次确认 + 签名 (C-3 强制 3s 计时)</h4>
              <p className="text-sm text-muted mb-3">
                请在 <span className="countdown-circle">{countdown}</span> 秒后点击确认
              </p>
              <div className="rule-logic mb-3">
                <div className="rule-logic__body">
                  <h5 className="text-bold mb-2">已收集的 payload (C-4 验证)</h5>
                  <pre className="text-mono-sm" style={{ background: 'var(--color-bg)', padding: 'var(--sp-2)', borderRadius: 'var(--r-sm)' }}>
{`{
  "type": "accept",
  "signature": "${signature}",
  "disclaimer_ack": ${disclaimerAck}
}`}
                  </pre>
                  <div className="text-sm text-muted">↑ 这些字段将在 Step 3 一次性提交（不拆 3 次调用）</div>
                </div>
              </div>
            </>
          )}

          {step === 3 && (
            <h4 className="text-bold text-success">✅ Step 3 · 完成</h4>
          )}
        </div>

        <div className="modal__foot">
          <button className="btn btn--secondary" onClick={close}>取消</button>
          {step === 1 && (
            <button className="btn btn--primary" disabled={!canNextFromStep1}
              data-disabled-reason="🔒 C-2: 必须查看完 Rule Logic + 勾选 2 个 checkbox + 输入签名"
              onClick={() => setStep(2)}>下一步 →</button>
          )}
          {step === 2 && (
            <>
              <button className="btn btn--secondary" onClick={() => setStep(1)}>← 返回 Step 1</button>
              <button className="btn btn--success" disabled={countdown > 0 || submit.isPending}
                data-disabled-reason="🔒 C-3: 必须等 3 秒计时走完"
                onClick={() => submit.mutate()}>
                {submit.isPending ? '提交中…' : '✓ 确认 Accept'}
              </button>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
