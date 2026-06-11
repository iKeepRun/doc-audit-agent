/**
 * ParseStepper — 4 步 stepper（OCR / 段落 / 表格 / 元数据）
 */
interface Step { name: string; status: 'done' | 'running' | 'pending' | 'failed'; detail: string; }
interface Props { steps?: Step[]; percent?: number; }

const DEFAULT: Step[] = [
  { name: '1. 安全检查',   status: 'done',    detail: 'R-7 扫描完成 · clean' },
  { name: '2. OCR 与版面', status: 'done',    detail: '30/30 页 · 1.2s' },
  { name: '3. 段落切分',   status: 'running', detail: '进行中 · 60%' },
  { name: '4. 表格 + 元数据', status: 'pending', detail: '排队' },
];

export function ParseStepper({ steps = DEFAULT, percent = 60 }: Props) {
  return (
    <>
      <div className="parse-stepper">
        {steps.map((s) => (
          <div
            key={s.name}
            className={`parse-stepper__step parse-stepper__step--${s.status}`}
          >
            <div className="parse-stepper__icon">
              {s.status === 'done' ? '✅' : s.status === 'running' ? '⏳' : s.status === 'failed' ? '❌' : '⏸️'}
            </div>
            <div className="parse-stepper__name">{s.name}</div>
            <div className="parse-stepper__status">{s.detail}</div>
          </div>
        ))}
      </div>
      <div className="progress-bar mt-3">
        <div className="progress-bar__fill" style={{ width: `${percent}%` }} />
      </div>
    </>
  );
}
