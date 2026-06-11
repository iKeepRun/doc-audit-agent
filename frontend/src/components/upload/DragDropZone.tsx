import { apiCall } from '@/api/client';
import { useNavigate } from 'react-router-dom';
import { pushApiError, pushToast } from '@/components/layout/GlobalToaster';
import { useState } from 'react';

interface Props {
  onUpload?: (docId: string) => void;
}

export function DragDropZone({ onUpload }: Props) {
  const navigate = useNavigate();
  const [busy, setBusy] = useState(false);

  async function handleUpload() {
    setBusy(true);
    try {
      const res = await apiCall<{ data: { document_id: string } }>(
        'POST /documents',
        {},
        {
          original_filename: 'MSA_v3.docx',
          mime_type: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
          byte_size: 2457600,
          sha256: '8f3a2b9c4d5e6f7a8b9c0d1e2f3a4b5c6d7e8f9a0b1c2d3e4f5a6b7c8d9e0f1a',
          object_key: 'uploads/2026-06-10/abc.docx',
          playbook_version_id: '42',
          language: 'zh-CN',
          opt_in_train: false,
        }
      );
      pushToast(`文档已上传: ${res.data.document_id}`, 'success');
      onUpload?.(res.data.document_id);
      navigate(`/upload/progress/${res.data.document_id}`);
    } catch (e) {
      pushApiError(e);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="dropzone" onClick={handleUpload} role="button" tabIndex={0}>
      <div className="dropzone__icon">📁</div>
      <div className="dropzone__title">{busy ? '上传中…' : '拖拽文件到此处，或点击选择'}</div>
      <div className="dropzone__hint">支持 PDF / DOCX / DOC / TXT · 单文件 ≤ 50 MB</div>
    </div>
  );
}
