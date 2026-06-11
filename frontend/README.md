# Doc Audit Agent — Frontend

> React 18 + TypeScript + Vite 实现。基于 `artifacts/prototype/` 原型 100% 重建。
> 集成后端 `backend/`（FastAPI 50 端点） + 离线 Mock fallback。

## 启动

```bash
cd frontend
cp .env.example .env   # 默认指向 http://127.0.0.1:8765/api/v1
npm install
npm run dev
# 浏览器打开 http://127.0.0.1:5173
```

## 模式切换

| 模式 | 配置 | 用途 |
|---|---|---|
| **真实后端** | `.env`: `VITE_BACKEND_URL=http://127.0.0.1:8765/api/v1` | 联调 / E2E |
| **Mock 离线** | `.env`: `VITE_BACKEND_URL=`（空） | 独立演示 |

## 路由表（hash 模式）

| URL | 页面 | 状态 |
|---|---|---|
| `#/` | P-01 首页 | ✅ |
| `#/upload` | P-02 上传 | ✅ |
| `#/upload/progress/:docId` | P-03 解析进度 | ✅ |
| `#/upload/batch/:batchId/progress` | P-04 批量解析 | ✅ |
| `#/review/:reviewId/progress` | P-05 审核中 | ✅ |
| `#/review/:reviewId/issues` | P-07 Issue 列表 | ✅ |
| `#/review/:reviewId/sign` | P-08 终签 | ✅ |
| `#/playbook` | P-09 Playbook 管理 | ⚠️ 未派发（占位） |
| `#/export` | P-10 审计导出 | ✅ |
| `#/history` | P-11 历史合同 | ✅ |
| `#/notifications` | P-12 通知中心 | ✅ |

## 技术栈

- **React 18.3** + **TypeScript 5.6** + **Vite 5**
- **React Router 6**（hash 模式）
- **TanStack Query v5**（服务端状态）
- **原生 fetch**（HTTP）+ 自封装 `apiCall`（real ↔ mock 切换）
- **fetch + ReadableStream**（SSE 客户端，绕过 EventSource 不支持 header）
- **CSS Modules + design tokens**（迁移自 prototype styles.css）

## 目录结构

```
src/
├── api/         # 客户端（real + mock + 类型 + 枚举 + SSE）
├── lib/         # 工具（errors / format / modalBus）
├── hooks/       # React hooks（useSSE / usePersona / useCallLog）
├── styles/      # 设计系统（tokens / reset / globals）
├── components/
│   ├── layout/    # AIDisclaimerBar / AppHeader / FooterTrace / GlobalToaster
│   ├── common/    # StateBadge / SeverityBadge / HeartbeatIndicator / EmptyState
│   ├── upload/    # DragDropZone / UploadEntries / PlaybookSelector / ParseStepper / BatchProgressMatrix
│   ├── review/    # AgentStepTree / IssueCard / RuleLogicPanel
│   ├── action/    # 5 弹窗 + ModalRoot（AcceptThreeStepModal / EditDiffModal / ReclassifyModal / CommentModal / TraceModal）
│   └── debug/     # DebugPanel（50 端点调用记录）
├── pages/       # 12 页面（P01-P12 + NotFound）
├── App.tsx
├── main.tsx
└── routes.tsx
```

## C-1~C-8 硬约束

| 约束 | 落地位置 |
|---|---|
| **C-1** Accept 三步 = 1 次 POST | `AcceptThreeStepModal` §1.1.3 — Step 3 单次 `submit.mutate()` |
| **C-2** Step 1 不可跳 | `canNextFromStep1` 必须 `ruleLogic.data && signature && disclaimerAck && viewedRule` |
| **C-3** Step 2 ≥3 秒 | `useEffect` 计时器，按钮 `countdown > 0` 时 disabled |
| **C-4** signature 第一步就收 | Step 1 收签名 + disclaimer_ack，不后补 |
| **C-5** 终签 2 checkbox + hash | `P08Sign` 块 2 — `ackDisclaimer && ackHash` 才可签 |
| **C-6** Comment 不构成决策 | `CommentModal` 提示语 + signature='n/a' + disclaimer_ack=false |
| **C-7** Reclassify 独立 | `ReclassifyModal` → `POST /risk-items/{id}/reclassify`（不走 review-actions） |
| **C-8** 跨会话恢复 | P-01 顶部横幅，由后端持久化 thread_id，前端不缓存 |

## 🔴 4 个严格未开发端点

按用户原话"不伪造功能"：

| 端点 | UI 位置 |
|---|---|
| `POST /auth/sso-callback` | AppHeader "SSO" 按钮 — disabled + 🔴 tooltip |
| `POST /word-addin/upload` | P-02 "Word 插件" 入口 — disabled + 🔴 tooltip |
| `POST /security/scan-email` | P-02 "邮件导入" 入口 — disabled + 🔴 tooltip |
| `GET /reviewers` | P-01 "管理 Playbook" 按钮 — disabled + 🔴 tooltip |

点击触发 `ApiError('E_NOT_IMPLEMENTED', 501)`，GlobalToaster 弹出 🔴 提示，**不**假装成功。

## 开发工具

```bash
npm run dev         # 启动 dev server (http://127.0.0.1:5173)
npm run typecheck   # tsc --noEmit
npm run build       # tsc -b && vite build
npm run preview     # 预览 production 构建
```

## 已知限制

- **CORS**：开发用 Vite proxy（`/api → http://127.0.0.1:8765`），生产由后端 CORS 处理
- **P-09 Playbook 管理**：未派发（前端仅在 P-02 复用 `<PlaybookSelector>`）
- **真实 agnes LLM**：未在前端调用（后端 stub）
- **SSE 自动重连**：MVP 暂未实现

## 版本

v1.0 · 2026-06-11
