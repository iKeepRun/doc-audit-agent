/**
 * P-03 解析进度（单文件）
 *  4 步 stepper + SSE + 实时日志
 */
import { useParams, useNavigate } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { useState } from 'react';
import { apiCall } from '@/api/client';
import { useSSE } from '@/hooks/useSSE';
import { ParseStepper } from '@/components/upload/ParseStepper';
import { HeartbeatIndicator } from '@/components/common/HeartbeatIndicator';
import type { Document } from '@/api/types';
import { useEffect } from 'react';

export function P03ParseProgress() {
  const { docId } = useParams<{ docId: string }>();
  const navigate = useNavigate();
  const [step, setStep] = useState(1);
  const [percent, setPercent] = useState(20);
  const [log, setLog] = useState<string[]>([]);

  const docQ = useQuery({
    queryKey: ['document', docId],
    queryFn: () => apiCall<{ data: Document }>('GET /documents/{id}', { id: docId }),
  });

  useSSE(docId ? `/documents/${docId}/parse-status` : null, {
    step_update: (d: any) => {
      setStep(d.step);
      setPercent(d.percent);
      setLog((prev) => [...prev.slice(-19), `[${d.step_name}] ${d.status} ${d.percent}%`]);
    },
    document_status: (d: any) => {
      if (d.status === 'parsed' || d.status === 'parsing_failed') {
        setLog((prev) => [...prev.slice(-19), `status → ${d.status}`]);
        setTimeout(() => navigate(`/review/33333/issues`), 1500);
      }
    },
  });

  // 5s 自动推进（mock fallback）
  useEffect(() => {
    const t = setInterval(() => {
      setPercent((p) => Math.min(100, p + 10));
    }, 5000);
    return () => clearInterval(t);
  }, []);

  const doc = docQ.data?.data;
  const steps = [
    { name: '1. 安全检查',   status: (step > 1 ? 'done' : step === 1 ? 'done' : 'pending') as 'done' | 'running' | 'pending' | 'failed', detail: 'R-7 扫描完成 · clean' },
    { name: '2. OCR 与版面', status: (step > 2 ? 'done' : step === 2 ? 'running' : 'pending') as 'done' | 'running' | 'pending' | 'failed', detail: `${step >= 2 ? '30/30 页 · 1.2s' : '排队'}` },
    { name: '3. 段落切分',   status: (step > 3 ? 'done' : step === 3 ? 'running' : 'pending') as 'done' | 'running' | 'pending' | 'failed', detail: `${step >= 3 ? '进行中' : '排队'}` },
    { name: '4. 表格 + 元数据', status: (step > 4 ? 'done' : step === 4 ? 'running' : 'pending') as 'done' | 'running' | 'pending' | 'failed', detail: '排队' },
  ];

  return (
    <>
      <h1 className="page-title">解析进度</h1>
      <p className="page-subtitle">
        {doc ? `${doc.original_filename} · ${(doc.byte_size / 1024).toFixed(0)} KB · ${doc.page_count} 页` : `docId=${docId}`}
      </p>

      <div className="card mb-4">
        <div className="card__body">
          <div className="flex items-center gap-3 mb-2">
            <strong>{doc?.original_filename || '加载中…'}</strong>
            {doc && <span className="badge badge--info">{doc.status}</span>}
            {doc?.playbook_version_id && <span className="text-muted text-sm">Playbook MSA v3.2 (🔒)</span>}
          </div>
          <div className="text-mono-sm">sha256: {truncateH(doc?.sha256, 16)}…</div>
        </div>
      </div>

      <ParseStepper steps={steps} percent={percent} />

      <div className="card mt-3">
        <div className="card__head">
          <h3 className="card__title">实时日志（LangSmith 风格）</h3>
          <HeartbeatIndicator />
        </div>
        <div className="card__body" style={{ padding: 'var(--sp-2)' }}>
          <div className="log-stream" style={{ minHeight: 120 }}>
            {log.length === 0 && <div className="log-stream__line">等待 SSE 事件…</div>}
            {log.map((line, i) => <div key={i} className="log-stream__line">{line}</div>)}
          </div>
        </div>
      </div>

      <div className="flex gap-2 mt-3">
        <button className="btn btn--secondary" onClick={() => alert('取消: POST /documents/{id}/parse-cancel')}>⏸ 取消</button>
        <button className="btn btn--secondary" onClick={() => alert('查看完整 trace — P-05 状态树')}>ⓘ Trace</button>
      </div>
    </>
  );
}

function truncateH(s?: string, n = 16): string {
  return s ? s.slice(0, n) : '—';
}
