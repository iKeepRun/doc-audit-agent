/**
 * P-07 Issue 列表（三栏布局）
 *  左栏：导航；中栏：IssueCard 列表；右栏：Rule Logic + 原文 + 5 动作
 */
import { useParams, Link, useNavigate } from 'react-router-dom';
import { useState } from 'react';
import { IssueList } from '@/components/review/IssueCard';
import { RuleLogicPanel } from '@/components/review/RuleLogicPanel';
import { openModal } from '@/lib/modalBus';
import { Severity } from '@/api/enums';

export function P07Issues() {
  const { reviewId } = useParams<{ reviewId: string }>();
  const navigate = useNavigate();
  const [selected, setSelected] = useState<string | null>(null);

  return (
    <>
      <h1 className="page-title">Issue 列表</h1>
      <p className="page-subtitle">Review {reviewId} · SLA 剩余 22h</p>

      <div className="issues-layout">
        <aside className="issues-side">
          <div className="issues-side__item issues-side__item--active">📋 我的待办</div>
          <div className="issues-side__item">📦 共享给我</div>
          <div className="issues-side__item" onClick={() => alert('P-09 Playbook 管理页未派发')}>⚙️ Playbook 管理</div>
          <div style={{ borderTop: '1px solid var(--color-border)', margin: 'var(--sp-2) 0' }}></div>
          <div className="text-sm text-muted" style={{ padding: '0 var(--sp-3)' }}>SLA</div>
          <div className="text-bold" style={{ padding: '0 var(--sp-3)' }}>⏱ 22h 后到期</div>
          <div className="text-sm text-muted mt-2" style={{ padding: '0 var(--sp-3)' }}>R-9: 24h→48h aborted</div>
        </aside>

        <div className="issues-list">
          <div className="issues-list__head">
            <span className="filter-pill filter-pill--active">全部 (6)</span>
            <span className="filter-pill" onClick={() => alert('过滤 HIGH')}>HIGH (2)</span>
            <span className="filter-pill" onClick={() => alert('过滤 MED')}>MED (2)</span>
            <span className="filter-pill" onClick={() => alert('过滤 LOW')}>LOW (1)</span>
            <span className="filter-pill" onClick={() => alert('过滤 closed')}>关闭 (1)</span>
            <div className="flex-1"></div>
            <span className="text-sm text-muted">排序: severity ↓, clause ↑</span>
          </div>
          <div className="issues-list__body">
            <IssueList reviewId={reviewId!} selectedId={selected} onSelect={setSelected} />
          </div>
        </div>

        <div className="issues-detail">
          {selected ? (
            <>
              <div className="issues-detail__head">
                <div className="text-bold mb-2">RiskItem #{selected}</div>
                <RuleLogicPanel riskItemId={selected} />
              </div>
              <div className="issues-detail__body">
                <h4 className="text-bold text-sm mb-2">📄 原文（带 citation 高亮）</h4>
                <div className="clause-text">
                  7.3 赔偿 任何一方违约给对方造成损失的，应当承担赔偿责任。
                  <span className="clause-cite clause-cite--active" title="命中 Issue #{selected}">
                    赔偿责任上限为 100 万元
                  </span>。
                </div>
              </div>
              <div className="action-bar">
                <button className="btn btn--primary" onClick={() => openModal('m06_accept', { riskItemId: selected })}>✅ Accept</button>
                <button className="btn btn--secondary" onClick={() => openModal('m07_edit', { riskItemId: selected })}>✏️ Edit</button>
                <button className="btn btn--secondary" onClick={() => {
                  const reason = prompt('请输入拒绝理由 (R-4 必填):');
                  if (reason) alert(`Reject with reason: ${reason}`);
                }}>❌ Reject</button>
                <button className="btn btn--secondary" onClick={() => openModal('m08_reclassify', { riskItemId: selected, fromSeverity: Severity.HIGH })}>🔄 Reclassify</button>
                <button className="btn btn--ghost" onClick={() => openModal('m_comment', { riskItemId: selected })}>💬 Comment</button>
                <div className="flex-1"></div>
                <button className="btn btn--ghost btn--sm" disabled
                  data-disabled-reason="🔴 P-09 未派发：Playbook 管理页未实现。问问 AI 走 UC-5 域，本原型未实现。">💬 问问 AI</button>
              </div>
            </>
          ) : (
            <div className="empty-state">
              <div className="empty-state__icon">👈</div>
              <div>选择左侧 Issue 加载详情</div>
            </div>
          )}
        </div>
      </div>
    </>
  );
}
