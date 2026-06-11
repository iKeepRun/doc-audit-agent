/**
 * BatchProgressMatrix — 批量上传矩阵（行=合同，4 状态色码）
 */
import { classNames } from '@/lib/format';

export interface BatchDoc {
  id: string;
  original_filename: string;
  status: 'parsed' | 'parsing' | 'parsing_failed';
  page_count: number;
  byte_size: number;
  ocr_confidence: number;
  progress: number;
  duration: string;
  error_msg?: string;
}

interface Props {
  docs: BatchDoc[];
  onRetry?: (id: string) => void;
  onView?: (id: string) => void;
}

export function BatchProgressMatrix({ docs, onRetry, onView }: Props) {
  return (
    <table className="batch-matrix">
      <thead>
        <tr>
          <th>文件名</th><th>大小</th><th>状态</th>
          <th>OCR 置信度</th><th>进度</th><th>耗时</th><th>操作</th>
        </tr>
      </thead>
      <tbody>
        {docs.map((d) => (
          <tr key={d.id} className={classNames(d.status === 'parsing_failed' && 'row-failed')}>
            <td><span className="text-mono-sm">{d.original_filename}</span></td>
            <td>{(d.byte_size / 1024).toFixed(0)} KB</td>
            <td>
              <span className={classNames(
                'badge',
                d.status === 'parsed' && 'badge--success',
                d.status === 'parsing' && 'badge--info',
                d.status === 'parsing_failed' && 'badge--danger'
              )}>
                {d.status === 'parsed' ? '已解析' : d.status === 'parsing' ? '解析中' : '失败'}
              </span>
              {d.error_msg && <div className="text-sm text-danger mt-1">{d.error_msg}</div>}
            </td>
            <td>{d.ocr_confidence ? d.ocr_confidence.toFixed(2) : '—'}</td>
            <td>
              <span className="progress-mini">
                <span className="progress-mini__fill" style={{ width: `${d.progress}%` }} />
              </span>
              {d.progress}%
            </td>
            <td>{d.duration}</td>
            <td>
              {d.status === 'parsing_failed' ? (
                <button className="btn btn--secondary btn--sm" onClick={() => onRetry?.(d.id)}>重试</button>
              ) : d.status === 'parsed' ? (
                <button className="btn btn--primary btn--sm" onClick={() => onView?.(d.id)}>查看</button>
              ) : (
                <button className="btn btn--ghost btn--sm" disabled>查看</button>
              )}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
