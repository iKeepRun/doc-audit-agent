/**
 * AIDisclaimerBar — R-6 红线（永远可见，不可关闭）
 */
export function AIDisclaimerBar() {
  return (
    <div className="ai-disclaimer" role="alert" aria-live="polite">
      <span className="ai-disclaimer__icon">⚠️</span>
      <span className="ai-disclaimer__text">
        <strong>AI 审核意见仅供参考，不构成法律意见或最终决策依据。</strong>
        <span className="ai-disclaimer__meta">R-6 红线 · 必须人工复核</span>
      </span>
    </div>
  );
}
