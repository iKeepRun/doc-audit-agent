/**
 * UploadEntries — 5 个上传入口（5 → 3 active + 2 🔴 禁用）
 */
import { DragDropZone } from './DragDropZone';

interface Entry {
  icon: string;
  label: string;
  sub: string;
  active: boolean;
  tag: '未开发' | null;
  reason?: string;
}

const ENTRIES: Entry[] = [
  { icon: '🖱️', label: '点击选择',    sub: '本地文件',     active: true,  tag: null },
  { icon: '📧', label: '邮件导入',    sub: '从邮箱拉取',   active: false, tag: '未开发',  reason: '🔴 严格未开发：POST /security/scan-email 未实现（08 §S2-?）' },
  { icon: '🔌', label: 'API 上传',    sub: '外部系统',     active: true,  tag: null },
  { icon: '📝', label: 'Word 插件',   sub: '从 Word 内联', active: false, tag: '未开发',  reason: '🔴 严格未开发：POST /word-addin/upload 未实现（08 §S1-?）' },
  { icon: '🔄', label: '复用历史',   sub: 'sha256 去重',  active: true,  tag: null },
];

export function UploadEntries() {
  return (
    <div className="upload-entries">
      {ENTRIES.map((e) =>
        e.label === '点击选择' ? (
          <DragDropZone key={e.label} />
        ) : (
          <button
            key={e.label}
            className="upload-entry"
            disabled={!e.active}
            data-disabled-reason={e.reason}
            title={e.active ? `${e.label}：${e.sub}` : e.reason}
          >
            <span className="upload-entry__icon">{e.icon}</span>
            <div>
              <div className="upload-entry__label">
                {e.label}
                {e.tag && <span className="tag-missing">{e.tag}</span>}
              </div>
              <div className="upload-entry__sub">{e.sub}</div>
            </div>
          </button>
        )
      )}
    </div>
  );
}
