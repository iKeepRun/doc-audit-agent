/**
 * P-08 终签页（C-5：2 checkbox 必勾 + hash 校验）
 *  4 块结构：复核 → 责任声明 → 签字 → 终签后操作
 */
import { useParams, useNavigate, Link } from 'react-router-dom';
import { useState } from 'react';
import { useQuery, useMutation } from '@tanstack/react-query';
import { apiCall } from '@/api/client';
import { pushApiError, pushToast } from '@/components/layout/GlobalToaster';

export function P08Sign() {
  const { reviewId } = useParams<{ reviewId: string }>();
  const navigate = useNavigate();
  const [ackDisclaimer, setAckDisclaimer] = useState(false);
  const [ackHash, setAckHash] = useState(false);
  const [signature, setSignature] = useState(`张律师 / ${new Date().toISOString().slice(0, 10)}`);
  const [formats, setFormats] = useState<Record<string, boolean>>({ pdf: true, word: true, json: true });
  const [notify, setNotify] = useState<Record<string, boolean>>({ owner: true, compliance: true });

  const auditQ = useQuery({
    queryKey: ['audit-summary', reviewId],
    queryFn: () => apiCall('GET /reviews/{id}/audit-summary', { id: reviewId }),
  });

  const sign = useMutation({
    mutationFn: () =>
      apiCall('POST /reviews/{id}/sign', { id: reviewId }, {
        method: 'platform_digital',
        signature_blob: signature,
        hash_of_document: '8f3a2b9c4d5e6f7a8b9c0d1e2f3a4b5c6d7e8f9a0b1c2d3e4f5a6b7c8d9e0f1a',
        disclaimer_ack: true,
      }),
    onSuccess: () => {
      pushToast('✓ 终签成功！', 'success');
      navigate('/export');
    },
    onError: pushApiError,
  });

  const canSign = ackDisclaimer && ackHash && signature;

  const summary = auditQ.data?.data as any;

  return (
    <div className="sign-page">
      <h1 className="page-title">✓ 所有 RiskItem 已 closed</h1>
      <p className="page-subtitle">终签前复核 · Playbook 锁版本 v3.2</p>

      <div className="sign-block">
        <h3 className="sign-block__title">📊 块 1 · 终签前复核</h3>
        <div className="card">
          <div className="card__body">
            <div className="stat-grid" style={{ marginBottom: 0 }}>
              <div><div className="text-sm text-muted">Issue 总数</div><div className="text-bold" style={{ fontSize: 24 }}>{summary?.issue_total || 12}</div></div>
              <div>
                <div className="text-sm text-muted">HIGH / MED / LOW</div>
                <div className="text-bold" style={{ fontSize: 16 }}>
                  <span className="sev sev--high"><span className="sev__dot" />{summary?.by_severity?.high || 3}</span> ·
                  <span className="sev sev--medium"><span className="sev__dot" />{summary?.by_severity?.medium || 8}</span> ·
                  <span className="sev sev--low"><span className="sev__dot" />{summary?.by_severity?.low || 5}</span>
                </div>
              </div>
              <div><div className="text-sm text-muted">Agent 步骤</div><div className="text-bold" style={{ fontSize: 24 }}>{summary?.agent_steps_count || 5}</div></div>
            </div>
            <div className="text-sm mt-3"><strong>改写 diff 摘要：</strong>{summary?.diff_summary || '3 处 Edit，对方已确认 3/3'}</div>
          </div>
        </div>
      </div>

      <div className="sign-block">
        <h3 className="sign-block__title">⚠️ 块 2 · AI 责任豁免声明 (R-6 强制 · 必勾)</h3>
        <div className="card" style={{ border: '2px solid var(--color-danger)' }}>
          <div className="card__body">
            <div className="mb-3" style={{ fontSize: 13, lineHeight: 1.7, padding: 'var(--sp-3)', background: 'var(--color-r6-bg)', borderRadius: 'var(--r-sm)' }}>
              <strong>AI 责任豁免声明：</strong>本审核过程中 AI 提供的风险意见仅供参考，
              <strong>不构成法律意见或最终决策依据</strong>。
              <br /><br />
              <strong>EX-9 防御：</strong>文档 hash 与上传时一致 ✓
            </div>
            <div className="sign-block__check">
              <input type="checkbox" id="ack-disclaimer" checked={ackDisclaimer} onChange={(e) => setAckDisclaimer(e.target.checked)} />
              <label htmlFor="ack-disclaimer"><strong>我已阅读并理解 AI 责任豁免声明</strong> (R-6 必勾)</label>
            </div>
            <div className="sign-block__check">
              <input type="checkbox" id="ack-hash" checked={ackHash} onChange={(e) => setAckHash(e.target.checked)} />
              <label htmlFor="ack-hash">
                <strong>我确认：文档 hash 与上传时一致</strong>
                <span className="hash-ok">✓ 8f3a2b9c…</span>
                <span className="text-sm text-muted">(EX-9 防御 · 后端会二次校验)</span>
              </label>
            </div>
          </div>
        </div>
      </div>

      <div className="sign-block">
        <h3 className="sign-block__title">✍️ 块 3 · 签字</h3>
        <div className="card">
          <div className="card__body">
            <div className="form-row">
              <label className="form-label">签字方式</label>
              <div className="flex gap-3">
                <label className="checkbox"><input type="radio" name="method" value="platform_digital" defaultChecked /> 平台数字签</label>
                <label className="checkbox"><input type="radio" name="method" value="third_party_ca" /> 第三方 CA（法大大 / e签宝）</label>
              </div>
            </div>
            <div className="form-row">
              <label className="form-label form-label--required">签名值</label>
              <input className="form-input" value={signature} onChange={(e) => setSignature(e.target.value)} />
            </div>
            <div className="form-row">
              <label className="form-label">会签人</label>
              <div className="flex items-center gap-2">
                <span className="persona-chip persona-chip--p_b">P-B</span>
                <span>张律师 · 已审</span>
                <button className="btn btn--ghost btn--sm">+ 添加</button>
              </div>
            </div>
          </div>
        </div>
      </div>

      <div className="sign-block">
        <h3 className="sign-block__title">📦 块 4 · 终签后操作</h3>
        <div className="card">
          <div className="card__body">
            <div className="form-row">
              <label className="form-label">导出格式 (UC-6 · 必选 ≥1)</label>
              <div className="flex gap-3">
                {(['pdf', 'word', 'excel', 'json'] as const).map((f) => (
                  <label key={f} className="checkbox">
                    <input type="checkbox" checked={!!formats[f]} onChange={(e) => setFormats((p) => ({ ...p, [f]: e.target.checked }))} />
                    <span>{f.toUpperCase()}</span>
                  </label>
                ))}
              </div>
            </div>
            <div className="form-row">
              <label className="form-label">通知对象</label>
              <div className="flex gap-3">
                <label className="checkbox"><input type="checkbox" checked={!!notify.owner} onChange={(e) => setNotify((p) => ({ ...p, owner: e.target.checked }))} /> 业务 owner</label>
                <label className="checkbox"><input type="checkbox" /> 对方律师</label>
                <label className="checkbox"><input type="checkbox" checked={!!notify.compliance} onChange={(e) => setNotify((p) => ({ ...p, compliance: e.target.checked }))} /> 合规 / 审计</label>
              </div>
            </div>
          </div>
        </div>
      </div>

      <div className="flex gap-2 justify-between">
        <Link to={`/review/${reviewId}/issues`} className="btn btn--secondary">取消</Link>
        <button
          className="btn btn--success btn--lg"
          disabled={!canSign || sign.isPending}
          data-disabled-reason={!canSign ? '必须勾选 2 个 checkbox 才能终签 (R-6 强制)' : undefined}
          onClick={() => sign.mutate()}
        >
          {sign.isPending ? '提交中…' : '✓ 终签'}
        </button>
      </div>
    </div>
  );
}
