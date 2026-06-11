/**
 * DebugPanel — 右下角 50 端点调用记录
 */
import { useCallLog } from '@/hooks/useCallLog';
import { USE_REAL } from '@/api/realClient';

export function DebugPanel() {
  const { logs, open, setOpen } = useCallLog();

  return (
    <>
      <button
        id="debug-toggle"
        className="debug-toggle"
        title="打开 Mock API 调试面板"
        onClick={() => setOpen(true)}
      >
        ⚙️
      </button>
      {open && (
        <aside className="debug-panel">
          <div className="debug-panel__head">
            <h3>Mock API 调试面板 · {USE_REAL ? 'REAL' : 'MOCK'}</h3>
            <button className="btn btn--ghost btn--sm" onClick={() => setOpen(false)}>×</button>
          </div>
          <div className="debug-panel__body">
            {logs.length === 0 ? (
              <p className="debug-empty">路由变更时，Mock API 调用会记录在这里。</p>
            ) : (
              logs.map((e, i) => {
                const dataStr = e.data ? JSON.stringify(e.data, null, 2).slice(0, 200) : '';
                return (
                  <div key={i} className="debug-entry">
                    <div className="debug-entry__head">
                      <span className={`debug-entry__method debug-entry__method--${e.method === 'SSE' ? '--sse' : e.method.toLowerCase()}`}>
                        {e.method}
                      </span>
                      <span className="debug-entry__path">{e.path}</span>
                      <span className={`debug-entry__status debug-entry__status--${e.status === 200 ? '200' : e.status === 404 ? '404' : 'dev'}`}>
                        {e.status}
                      </span>
                    </div>
                    <div className="debug-entry__data">{dataStr}</div>
                  </div>
                );
              })
            )}
          </div>
        </aside>
      )}
    </>
  );
}
