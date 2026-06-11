/**
 * P-04 批量解析进度
 */
import { useParams, Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { apiCall } from '@/api/client';
import { BatchProgressMatrix, type BatchDoc } from '@/components/upload/BatchProgressMatrix';
import { pushApiError, pushToast } from '@/components/layout/GlobalToaster';

const SAMPLE: BatchDoc[] = [
  { id: '12350', original_filename: 'MSA_001.docx', status: 'parsed', page_count: 25, byte_size: 2100000, ocr_confidence: 0.96, progress: 100, duration: '2:18' },
  { id: '12351', original_filename: 'MSA_002.docx', status: 'parsed', page_count: 30, byte_size: 2450000, ocr_confidence: 0.94, progress: 100, duration: '2:45' },
  { id: '12352', original_filename: 'MSA_003.docx', status: 'parsed', page_count: 28, byte_size: 2300000, ocr_confidence: 0.92, progress: 100, duration: '2:31' },
  { id: '12353', original_filename: 'MSA_004.docx', status: 'parsing', page_count: 35, byte_size: 2800000, ocr_confidence: 0.88, progress: 67, duration: '1:42' },
  { id: '12354', original_filename: 'MSA_005.pdf',  status: 'parsing_failed', page_count: 0, byte_size: 0, ocr_confidence: 0, progress: 0, duration: '0:08', error_msg: 'E_PARSE_OCR_UNREADABLE：扫描件模糊' },
];

export function P04BatchProgress() {
  const { batchId } = useParams<{ batchId: string }>();
  const batchQ = useQuery({
    queryKey: ['batch', batchId],
    queryFn: () => apiCall('GET /batches/{id}', { id: batchId }),
  });
  const batch = batchQ.data?.data as any;

  return (
    <>
      <h1 className="page-title">批量解析进度</h1>
      <p className="page-subtitle">{batch?.batch_name || `Batch ${batchId}`} · {SAMPLE.filter(d => d.status === 'parsed').length}/{SAMPLE.length}</p>

      <div className="card mb-4">
        <div className="card__body flex items-center gap-4">
          <div className="flex-1">
            <div className="text-sm text-muted">整体进度</div>
            <div className="progress-bar mt-1">
              <div className="progress-bar__fill" style={{ width: `${(SAMPLE.filter(d => d.status === 'parsed').length / SAMPLE.length) * 100}%` }} />
            </div>
          </div>
          <div className="text-right">
            <div><span className="badge badge--success">✓ {SAMPLE.filter(d => d.status === 'parsed').length} 完成</span></div>
            <div className="mt-1"><span className="badge badge--warn">● {SAMPLE.filter(d => d.status === 'parsing').length} 进行中</span></div>
            <div className="mt-1"><span className="badge badge--danger">✕ {SAMPLE.filter(d => d.status === 'parsing_failed').length} 失败</span></div>
          </div>
        </div>
      </div>

      <div className="card">
        <div className="card__head">
          <h3 className="card__title">Portfolio 矩阵</h3>
          <div className="flex gap-2">
            <button className="btn btn--secondary btn--sm">⏸ 全部暂停</button>
            <button className="btn btn--secondary btn--sm">✕ 取消全部</button>
          </div>
        </div>
        <div className="card__body" style={{ padding: 0 }}>
          <BatchProgressMatrix docs={SAMPLE} onRetry={(id) => alert(`重试 ${id}`)} onView={(id) => alert(`查看 ${id}`)} />
        </div>
      </div>

      {SAMPLE.some(d => d.status === 'parsing_failed') && (
        <div className="card mt-3" style={{ borderLeft: '4px solid var(--color-danger)' }}>
          <div className="card__body flex items-center gap-2">
            <span style={{ fontSize: 24 }}>⚠️</span>
            <div className="flex-1">
              <div className="text-bold">{SAMPLE.filter(d => d.status === 'parsing_failed').length} 份解析失败</div>
              <div className="text-sm text-muted">失败行可点击 [重试] / [跳过] / [改人工接管]</div>
            </div>
            <Link to={`/review/batch/${batchId}/failures`} className="btn btn--secondary btn--sm">进入 P-06 失败聚合 →</Link>
          </div>
        </div>
      )}
    </>
  );
}
