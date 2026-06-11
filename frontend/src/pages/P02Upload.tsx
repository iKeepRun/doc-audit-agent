/**
 * P-02 上传页（UC-1 单份 / UC-2 批量入口）
 *  5 入口（4 🔴 禁用）+ Playbook 选择 + R-5 opt-in
 */
import { useState } from 'react';
import { DragDropZone } from '@/components/upload/DragDropZone';
import { UploadEntries } from '@/components/upload/UploadEntries';
import { PlaybookSelector } from '@/components/upload/PlaybookSelector';

export function P02Upload() {
  const [playbookId, setPlaybookId] = useState('');
  const [optIn, setOptIn] = useState(false);
  const [approverId, setApproverId] = useState('');

  return (
    <>
      <h1 className="page-title">新建审核</h1>
      <p className="page-subtitle">P-02 上传页 · UC-1 单份 / UC-2 批量</p>

      <div className="stepper-breadcrumb mb-4">
        <div className="stepper-breadcrumb__item stepper-breadcrumb__item--active"><span className="stepper-breadcrumb__num">1</span> 新建</div>
        <span className="stepper-breadcrumb__sep">→</span>
        <div className="stepper-breadcrumb__item"><span className="stepper-breadcrumb__num">2</span> 上传</div>
        <span className="stepper-breadcrumb__sep">→</span>
        <div className="stepper-breadcrumb__item"><span className="stepper-breadcrumb__num">3</span> 解析</div>
        <span className="stepper-breadcrumb__sep">→</span>
        <div className="stepper-breadcrumb__item"><span className="stepper-breadcrumb__num">4</span> 审核</div>
        <span className="stepper-breadcrumb__sep">→</span>
        <div className="stepper-breadcrumb__item"><span className="stepper-breadcrumb__num">5</span> 完成</div>
      </div>

      <div className="tabs mb-3">
        <div className="tabs__item tabs__item--active">单文件</div>
        <div className="tabs__item" onClick={() => alert('批量上传切换 — 由 Teammate 1 §3.2 实现')}>批量 (≤ 100 份)</div>
      </div>

      <div className="upload-grid">
        <div>
          <DragDropZone />

          <h3 className="mt-4 mb-2 text-bold">更多入口</h3>
          <UploadEntries />

          <h3 className="mt-4 mb-2 text-bold">R-5 训练 opt-in</h3>
          <label className="checkbox">
            <input type="checkbox" checked={optIn} onChange={(e) => setOptIn(e.target.checked)} />
            <span>同意将本合同用于 AI 训练（需法务总监审批）</span>
          </label>
          {optIn && (
            <div className="form-row mt-2">
              <label className="form-label form-label--required">审批人 ID (R-5' 派生：opt-in 必带 approver)</label>
              <input className="form-input" value={approverId} onChange={(e) => setApproverId(e.target.value)} placeholder="P-A 法务总监 reviewer_id" />
            </div>
          )}
          <div className="form-hint">默认关闭。R-5' 派生：opt-in=true 时后端必带 approver 字段。</div>
        </div>

        <div>
          <h3 className="mb-2 text-bold">选择 Playbook <span className="text-warn">*</span></h3>
          <PlaybookSelector value={playbookId} onChange={setPlaybookId} />

          <h3 className="mt-4 mb-2 text-bold">历史合同（sha256 去重）</h3>
          <div className="card">
            <div className="card__body" style={{ padding: 'var(--sp-2)' }}>
              <table className="table">
                <tbody>
                  <tr>
                    <td><span className="text-mono-sm">MSA_XX.docx</span></td>
                    <td className="text-sm text-muted">2 天前</td>
                    <td><button className="btn btn--ghost btn--sm" onClick={() => alert('复用：跳 P-02 并预填 Playbook')}>复用</button></td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>

          <DragDropZone />
        </div>
      </div>
    </>
  );
}
