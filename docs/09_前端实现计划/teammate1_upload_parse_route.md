---
title: 前端实现计划 — 上传 + 解析 + 路由
role: Teammate 1 / 前端架构师
generated_at: 2026-06-10
version: 1.0
scope: 6 页面（P-01 / P-02 / P-03 / P-04 / P-11 / P-12）+ 全局路由表 + T1 拥有组件
upstream:
  - 08 §1 全局约定 + §3 S1 / S3 / S6 / S12 端点 + §6 SSE 约定
  - 06 frontend_design §1 页面清单 + §2.0 通用框架 + §2.1~§2.4 P-01~P-04 + §2.11~§2.12 P-11/P-12 + §5 组件目录 + §6 R-1~R-10 落地点
  - 06 boundary §1 P-1~P-5 原则 + §3 前端职责 + §5 数据流 + §6 操作流 + §8 共享枚举
  - 04 hitl_arch §6 C-1~C-8（**重点 C-8 跨会话恢复由 T1 在 P-01 横幅实现**）+ §3.1 T1 解析阶段 4 步
---

# 前端实现计划 — 上传 + 解析 + 路由

> **文档定位**：Teammate 1 范围内的"前端可执行清单"——把上游的 4 份规范（08 API / 06 前端设计 / 06 边界 / 04 HITL 蒸馏）翻译为 6 个一级页面的实现路径 + 全局路由表 + 12+ 组件目录。
>
> **范围声明**：
> - ✅ **负责**：P-01 / P-02 / P-03 / P-04 / P-11 / P-12（6 个一级页面）、全局路由表、SSE 客户端封装、T1 拥有的上传 + 解析 + 列表 + 通知组件
> - ❌ **不负责**：P-05 / P-07 / P-08（Teammate 2 — 审核中页 + Issue 列表）、P-09（Teammate 3 — Playbook 管理）、P-06 / P-10（跨段协作，按 T2 范围 + T3 范围分发）
> - ❌ **不写代码**——本文件只写路径 / 组件名 / 端点 / 状态机约束 / props shape
> - ❌ **不写** `frontend_arch-spec-v1.0.md`（Lead 收口文档）
>
> **启动检查**：08 API 已声明 17 个 T1 端点（见 §5.2）；另有 5 个端点 08 未实现，前端**必须显式标 `🔴 未开发`**（见 §5.2 表尾）。

---

## 1. 路由表

> 6 个页面 + 全局布局 + 重定向。**所有路径使用英文 kebab-case**（来自 06 frontend_design §1.2）。
> **路由守卫**：authGuard → tenantGuard → personaGuard → 状态机约束校验（不合法迁移 → 跳 P-01 兜底）。

| 路径 | 组件 | 鉴权 | Persona 守卫 | 关键端点（08） | 状态机约束 | 上游引用 |
|---|---|---|---|---|---|---|
| `/` | `P01Home` | ✅ 必登录 | 全部 | `GET /reviewers/me` (AUTH-3) + `GET /notifications` (S6-1) + `GET /documents?...` (S1-3) | Document 列表 status ∈ {pending, parsing, parsed, reviewing, completed, rejected, parsing_failed}；Review 列表 status ∈ {awaiting_human, completed, aborted} | 06 §2.1 + 04 C-8 |
| `/upload` | `P02Upload` | ✅ | P-A / P-C（屏蔽 P-D） | `GET /playbooks?status=published` (S11-1) + `POST /documents` (S1-1) + `POST /documents/batch` (S1-4) | Document 状态机起点 `pending`；批量 ≤ 100 份 | 06 §2.2 + 06 §5.2 + 04 §3.1 |
| `/upload/progress/:docId` | `P03ParseProgress` | ✅ | P-A / P-C | **SSE** `GET /documents/{id}/parse-status` (S3-1) + `GET /documents/{id}` (S1-2) + `POST /documents/{id}/parse-retry` (S3-2) + `POST /documents/{id}/parse-cancel` (S3-3) | Document 状态机 `pending → parsing → parsed` / `parsing_failed` / `cancelled` | 06 §2.3 + 08 §3 S3 + 04 §3.1 |
| `/upload/batch/:batchId/progress` | `P04BatchProgress` | ✅ | P-A / P-C | `POST /documents/batch` (S1-4) + `GET /batches/{id}` (S12-2) | Batch 4 态：`active / paused / completed / aborted`；Document 状态机同上 | 06 §2.4 + 08 §3 S12 + 06 §5.3 |
| `/history` | `P11History` | ✅ | P-A / P-B / P-D（P-C 只读自己） | `GET /documents?status=parsed,completed,...` (S1-3) | 复用 S1-3 列表组件（**R-10 单/批隔离**——只显示单文件态，批量聚合走 P-04 兜底） | 06 §2.11 + 06 §5.10 |
| `/notifications` | `P12NotificationCenter` | ✅ | 全部 | `GET /notifications` (S6-1) + **SSE** `GET /notifications/stream` (S6-4) + `POST /notifications/{id}/read` (S6-2) + `POST /notifications/read-all` (S6-3) | Notification.status: `sent → read` | 06 §2.12 + 08 §3 S6 + 06 §5.11 |
| `*` (兜底) | `NotFound` | — | — | — | 跳 P-01 | — |

**重定向规则**（来自 06 §3 mermaid 跳转图）：
- `parsing → parsed` 完成事件（S3-1 SSE `event: document_status` status=parsed）→ 自动跳 P-07（**注意**：P-07 不在 T1 范围，跳转由路由守卫实现，不在 P-03 内嵌跳转）
- `parsing_failed` 终止事件 → 留在 P-03 显示失败卡片
- `E_PERM_TENANT_MISMATCH` (401) → 任何页 → 强制登出 + 跳 `/login`（boundary §1 P-1 衍生）
- SSE 心跳超时（>5s 无 `event: heartbeat`）→ 重连 + Last-Event-ID 续传（08 §6 重连约定）

**SSE 客户端统一封装**（`@/lib/sse-client.ts`，T1 拥有）：
- 入参：`url: string` + `handlers: { [eventName: string]: (data: T) => void }`
- 内置：5s 心跳超时检测、Last-Event-ID 自动注入、指数退避重连（max 5 次）
- 出口：`AbortController` + `onUnmount` 自动清理（边界 §3.3 "SSE 订阅 页面卸载即关"）
- 上游引用：08 §6 + 04 §3.1 T1 解析阶段

---

## 2. 全局布局 + SSE 客户端封装

> 来自 06 frontend_design §2.0 通用框架 + 06 boundary §3.2 前端拦截。

### 2.1 全局壳 `<AppLayout>`

```
<AppLayout>
  ├── <AppHeader>         // 仅非首页 / 非弹窗
  ├── <AIDisclaimerBar>   // R-6 红线，T1 / T2 / T3 全程常显（06 §2.0 + boundary §3.2 R-6）
  ├── <PageBody>          // 路由出口
  ├── <FooterTrace>       // 文档 hash + Playbook 版本 + Trace 入口
  └── <GlobalToaster>     // 错误码统一出口（08 §4 + boundary §7.1 错误码分类 UI）
</AppLayout>
```

**Props shape**（不写代码，仅定义接口契约）：
- `<AppHeader>`: `{ user: Reviewer, notificationCount: number, onBellClick: () => void }`
- `<AIDisclaimerBar>`: `{ visible: boolean, dismissable: false }`（**强制不可关闭**——R-6 派生）
- `<FooterTrace>`: `{ documentId?: string, playbookVersionLabel?: string, traceId?: string }`

### 2.2 R-6 红线 + R-3 必留 AuditTrace 实现约束

- R-6 红线：`<AIDisclaimerBar>` 文本固定为 `"AI 审核意见仅供参考，不构成法律意见或最终决策依据"`——禁止文案修改（来自 06 §6 R-6 行）
- R-3：`<FooterTrace>` 永远可见；点击 `ⓘ Trace` 跳 T2 拥有的 `GET /reviews/{id}/trace` 面板（T1 不实现 P-07 但提供入口跳转）

### 2.3 `<SseClient>` 抽象（`@/lib/sse-client.ts`）

> T1 范围内所有 SSE 端点（S3-1 / S6-4）共用此抽象。**T2 范围的 S5-2（review trace SSE）也复用**——以模块导出方式给 T2 引用。

**入参**：
```ts
{
  url: string,
  headers: { Authorization: string, 'X-Tenant-Id': string },
  handlers: {
    [eventName: string]: (data: unknown, eventId: string) => void
  },
  onError: (err: SseError) => void,    // 含 E_HEARTBEAT_TIMEOUT / E_NETWORK_DISCONNECT
  heartbeatMs?: number                  // 默认 5000（08 §6）
}
```

**出参**：
```ts
{ abort: () => void, status: 'connecting' | 'open' | 'reconnecting' | 'closed' }
```

**硬约束**（来自 08 §6 + 04 §3.1）：
- 5s 未收到 `event: heartbeat` → 触发重连（**不用 setInterval 轮询**）
- 重连时**自动**注入 `Last-Event-ID` header
- 指数退避：1s / 2s / 4s / 8s / 16s（max 5 次后调用 `onError` 并 `closed`）
- 浏览器后台休眠恢复时**自动**重连（visibilitychange 事件）

### 2.4 路由守卫实现位置（不写代码，列文件路径）

- `frontend/src/router/guards/auth-guard.ts` —— JWT 有效性（🔴 注：08 未实现 `GET /api/v1/auth/refresh`，token 过期 → 跳登录页，fallback 重新登录）
- `frontend/src/router/guards/tenant-guard.ts` —— `X-Tenant-Id` 与 JWT.tenant_id 一致性（boundary §1 P-4）
- `frontend/src/router/guards/persona-guard.ts` —— 来自 08 §1.1 4 类 Persona 权限矩阵

---

## 3. T1 范围 6 页面实现路径

> 6 个页面逐个列：**前端必须展示的字段**（来自 06 §5 数据流 + 08 §3 响应 schema）+ **前端必须发起的操作**（来自 06 §6 操作流 + 04 硬约束）+ **状态机约束**（来自 03 §4.2 + 06 boundary §8.1）。

---

### 3.1 P-01 首页 / Dashboard

**路由**：`/`（已配置在 §1）
**上游引用**：06 §2.1 + 06 §5.1 数据流 + 04 **C-8 跨会话恢复横幅**

#### 前端必须展示的字段

| UI 位置 | 字段 | 来源端点（08） | 后端实体 |
|---|---|---|---|
| HEADER 头像 | `display_name` / `persona_role` / `email` | `GET /reviewers/me` (AUTH-3) | Reviewer |
| 待办区 | HIGH 待审 N / MED 待审 N / LOW 待审 N | `GET /reviews?status=awaiting_human&groupBy=severity` (S4-3) | Review / RiskItem |
| 通知区 | 24h 内通知 5 条 | `GET /notifications?is_read=false&page=1&page_size=5` (S6-1) | Notification |
| 快捷操作 | 3 按钮（新建审核 / 管理 Playbook / 审计导出） | — | — |
| 最近活动 | 10 条：`document_filename` / `severity_predicted` / `current_reviewer_id` / `updated_at` | `GET /documents?sort=-updated_at&page_size=10` (S1-3) | Document |
| **跨会话恢复横幅**（04 C-8） | "昨日 X/N 完成" | `GET /reviews?yesterday=true&groupBy=completed` (S4-3 扩展) | Review |

#### 前端必须发起的操作

| 触发 | 端点 | 08 错误码处理 |
|---|---|---|
| 页面加载 | 并行 3 请求：`/reviewers/me` + `/notifications` + `/documents` | `E_PERM_TENANT_MISMATCH` (401) → 登出 + 跳登录 |
| 点击 HIGH/MED/LOW 待办数 | 跳 P-07（带 `?severity=HIGH|MED|LOW&status=awaiting_human`） | — |
| 点击通知区"展开" | 跳 `/notifications` (P-12) | — |
| 点击 +新建审核 | 跳 `/upload` (P-02) | — |
| 通知铃铛（HEADER） | **SSE** 订阅 `GET /notifications/stream` (S6-4)，有新通知红点 +1 | — |
| **跨会话恢复**横幅出现 | 显式 GET `/reviews?yesterday=true`（04 C-8 派生） | — |

#### 状态机约束

- 待办区计数**仅统计** `Review.status === 'awaiting_human'` 的 Review（来自 03 §4.2 Review 5 态）
- 通知区**仅显示** `Notification.status === 'sent'` 且 `is_read === false`（来自 boundary §8.1）
- 跨会话恢复横幅**仅当**昨日有 `completed` 或 `aborted` 状态的 Review 时显示（04 C-8）
- **SLA 倒计时显示规则**（R-9 派生）：`Review.sla_remaining_hours ≤ 24` 时显示黄条警告"临近 48h aborted 倒计时"（boundary §3.2 + 04 §3.2）
- **跨会话恢复 API 形态确认**：08 §S4-3 不直接支持 `?yesterday=true`，T1 实现时**需向 08 反馈补 query param**；若 08 不补，fallback 拉今日 0:00 至现在的时间范围 `created_at__gte=<today_00:00_UTC>`

#### 组件（来自 §4）

- `P01HomePage` + `P01TodoCard` + `P01NotificationCard` + `P01RecentActivityItem` + `P01CrossSessionBanner` + `P01SlaWarning`（R-9 派生）

---

### 3.2 P-02 上传页

**路由**：`/upload`
**上游引用**：06 §2.2 + 06 §5.2 数据流 + 06 §6.1 I-01 happy path + 04 §3.1 T1 段

#### 前端必须展示的字段

| UI 位置 | 字段 | 来源端点（08） | 错误码 UI（boundary §7.1） |
|---|---|---|---|
| 拖拽区 | 5 入口：drag / click / email / **api** / **word_addin**（占位） | — | — |
| 格式 + 大小限制 | 50MB / MIME 白名单 | 前端预检（06 §6 R-10） | `E_FILE_TOO_LARGE` 红色 toast / `E_FORMAT_UNSUPPORTED` 红色 toast |
| Playbook 选择 | `name` / `current_version_no` / `hit_count` | `GET /playbooks?status=published` (S11-1) | — |
| 训练 opt-in 复选框 | `opt_in_train`（默认 false + "需法务总监审批"提示） | — | — |
| 单文件 / 批量 tab | — | — | 布局完全不同（R-10） |
| 历史合同表 | `original_filename` / `sha256` / `created_at` | `GET /documents?recent=true&limit=20` (S1-3) | `E_DUPLICATE_SHA256` 提示"复用 / 新建" |

#### 前端必须发起的操作

| 触发 | 端点 | 08 错误码 |
|---|---|---|
| 拖拽 / 点击文件 → 客户端计算 | `sha256`（Web Crypto API）+ `byte_size` + `mime_type` + 预检 | — |
| 提交单文件 | `POST /documents` (S1-1) → 202 → 跳 `/upload/progress/{docId}` (P-03) | `E_FILE_TOO_LARGE` (413) / `E_FORMAT_UNSUPPORTED` (415) / `E_DUPLICATE_SHA256` (409) / `E_VALIDATION_REQUIRED` (422) |
| 提交批量 | `POST /documents/batch` (S1-4) → 202 → 跳 `/upload/batch/{batchId}/progress` (P-04) | `E_BATCH_PARTIAL_FAILURE` (207) |
| 邮件导入 | **🔴 未开发** `POST /api/v1/security/scan-email` 端点 | 前端**只展示占位 UI**，不接 API |
| Word 插件 | **🔴 未开发** `POST /api/v1/documents/word-addin` 端点 | 前端**隐藏入口**（不在 P-02 渲染 Word addin tab） |
| API 上传 | `POST /api/v1/documents` 同单文件（参数化调用） | — |
| 复用历史合同 | 跳 P-02 并预填 Playbook | `E_DUPLICATE_SHA256` (409) 触发复用 |
| 拖拽预检 + R-7 防御 | `POST /security/scan` (S2-1) **仅对文本内容触发**（含 prompt_injection 检测） | `E_PROMPT_INJECTION_DETECTED` (422) → M-01 红色模态框（只存 hash） |
| OCR 置信度确认（扫描件） | — | `E_OCR_CONFIDENCE_TOO_LOW` (422) → M-02 模态框（06 §2.2 避坑 7） |

#### 状态机约束

- 提交后 Document.status 立即变 `pending`（08 §3 S1-1 响应 status=pending）
- 批量 ≤ 100 份（08 §3 S1-4 + boundary §3.2 文件大小/数量限制）
- 训练 opt-in 默认 false（03 R-5 + boundary §3.2 R-5）
- **R-5' 派生**：opt-in 勾选后前端**必传** approver 字段（即 P-A 的 reviewer_id），`<OptInCheckbox>` 仅 P-A 可勾；非 P-A 用户**禁用并显式提示** "需 P-A 法务总监审批后由其勾选"（boundary §3.2 "后端校验 opt-in 必须有 approver 字段"）
- **R-8 派生**：`PlaybookSelector` 选中后**锁定** `playbook_version_id`，`<FooterTrace>` 显式显示 "Playbook v{version_no} 锁版本"（boundary §3.2 + 06 §6 R-8）
- **DocumentUploadType 渲染矩阵**（boundary §8.5 + 06 §2.2）：drag / click / email / api / word_addin 5 入口；T1 仅渲染 drag / click / api 3 个；email 占位 disabled；word_addin 隐藏不渲染（见 §5.2 #3 #4）

#### 组件

- `P02UploadPage` + `DragDropZone` + `PlaybookSelector` + `EmailImporter`（占位） + `WordAddinLauncher`（隐藏） + `ApiClient`（生成 API key 入口） + `OptInCheckbox` + `HistoryList`

---

### 3.3 P-03 解析进度页（单文件）

**路由**：`/upload/progress/:docId`
**上游引用**：06 §2.3 + 06 §5.3 数据流 + 04 §3.1 T1 4 步 stepper + 08 §6 SSE 约定

#### 前端必须展示的字段

| UI 位置 | 字段 | 来源端点（08） |
|---|---|---|
| 步骤条 | 5 步：新建 → 上传 → **解析** → 审核 → 完成 | — |
| 文件元信息 | `original_filename` / `byte_size` / `page_count` / `sha256` / `playbook_version_label` | `GET /documents/{id}` (S1-2) |
| 4 步 stepper | `step` / `step_name` / `status` / `percent` / `current_page` / `total_pages` | **SSE** `GET /documents/{id}/parse-status` (S3-1) `event: step_update` |
| 整体进度条 | `percent`（来自 step_update） | 同上 |
| OCR 置信度 | `confidence_avg` | 同上 + `GET /documents/{id}` 响应 |
| 实时日志 | `event: step_update` raw payload | 同上 |
| 详细 trace 折叠 | `event: document_status` payload + `event: heartbeat` | 同上 |
| R-6 黄条 | 固定文案 | — |

#### 前端必须发起的操作

| 触发 | 端点 | 08 错误码 |
|---|---|---|
| 页面加载 | 立即 `GET /documents/{id}` (S1-2) + 开启 SSE `GET /documents/{id}/parse-status` (S3-1) | `E_NOT_FOUND_DOCUMENT` (404) |
| 失败行 → [重试] | `POST /documents/{id}/parse-retry` (S3-2) → 202 → 状态机 `parsing_failed → pending` | `E_STATE_PARSE_NOT_FAILED` (409) / `E_PARSE_RETRY_EXHAUSTED` (409) |
| [取消] | `POST /documents/{id}/parse-cancel` (S3-3) → 204 → 状态机 → `cancelled`（终态） | — |
| [查看 trace] | 跳 T2 拥有的 `GET /reviews/{id}/trace` | — |
| SSE 心跳超时 | 自动重连（`@/lib/sse-client.ts` 内置） | — |
| `event: document_status status=parsed` | 自动跳 `/review/{reviewId}/issues` (P-07) | — |
| `event: document_status status=parsing_failed error_code=...` | 留在 P-03 显示 `<FailureCard>`（3 件套按钮） | `E_PARSE_OCR_UNREADABLE` / `E_PARSE_TABLE_CORRUPTED` / `E_PARSE_TIMEOUT` → 5xx 3 件套 |
| R-7 二次检测 | `POST /security/scan` (S2-1) | `E_PROMPT_INJECTION_DETECTED` → 跳 P-02 显示 M-01 |

#### 状态机约束（03 §4.2 + 04 §3.1）

```
pending → parsing → parsed    （happy path）
              ↓
          parsing_failed → pending    （parse-retry，新 ParseAttempt）
              ↓
          cancelled                    （parse-cancel，终态）
```

- 取消按钮**不**走 abort retry；**走** `Command(resume=False)` 派生 `cancelled` 终态（04 §3.1 硬约束）
- 4 步 stepper 严格按：`安全检查 → OCR/版面 → 段落切分 → 表格+元数据`（04 §3.1）

#### 组件

- `P03ParseProgressPage` + `ParseStepper` + `ConfidenceBadge` + `StepperBreadcrumb` + `ParseLogPanel` + `FailureCard`

---

### 3.4 P-04 解析进度页（批量）

**路由**：`/upload/batch/:batchId/progress`
**上游引用**：06 §2.4 + 06 §5.3 数据流 + 08 §3 S12 + boundary §8.1 Batch 4 态

#### 前端必须展示的字段

| UI 位置 | 字段 | 来源端点（08） |
|---|---|---|
| 整体统计 | `total` / `completed` / `partial` / `failed` | `GET /batches/{id}` (S12-2) |
| 进度矩阵 | 行=合同：`original_filename` / `byte_size` / `status` / `percent` / `elapsed_seconds` | `GET /documents?batch_id={batchId}`（**08 未明确列出**——T1 需用 `GET /batches/{id}` 推算 + SSE 多 docId 订阅） |
| 失败行 | `error_code` / `error_message` / `last_successful_step` | `GET /batches/{id}` + `GET /documents/{id}` (S1-2) + `GET /security/scan-reports/{document_id}` (S2-2) |
| OCR 置信度列 | `confidence_avg`（**必须**单独列） | `GET /documents/{id}` (S1-2) |
| R-6 提示 | 固定文案"批量审核结果仅供参考, 请逐份打开" | — |

#### 前端必须发起的操作

| 触发 | 端点 | 08 错误码 |
|---|---|---|
| 页面加载 | `GET /batches/{id}` (S12-2) + 并行 N 个 SSE `GET /documents/{id}/parse-status` (S3-1) | `E_NOT_FOUND_BATCH`（08 未明列，默认 404） |
| 失败行 [重试] | `POST /documents/{id}/parse-retry` (S3-2) | 同 P-03 |
| 失败行 [取消] | `POST /documents/{id}/parse-cancel` (S3-3) | — |
| [全部暂停] | **🔴 08 未实现** `POST /api/v1/batches/{id}/pause`（08 §S12-3 已列）→ 实际**已实现**（修正） | `E_BATCH_PAUSED` 等 |
| [取消全部] | **🔴 08 未实现** `POST /api/v1/batches/{id}/abort`（08 §S12-4 已列）→ 实际**已实现**（修正） | — |
| [进入 Portfolio] | 跳 `/review/batch/{batchId}/failures` (P-06，T2 范围) | — |
| R-7 二次检测 | `POST /security/scan` (S2-1) | 同 P-03 |

#### 状态机约束

- Batch 4 态：`active → paused → active`（可逆）/ `active | paused → aborted`（终态）—— 来自 08 §3 S12-3 / S12-4 + boundary §8.1
- 每行 Document 状态机同 P-03
- R-10 隔离：批量视图**不能**触发批量 Accept（仅作占位）
- **行级 SSE 订阅上限**：批量 ≤ 100 份时，前端**并行**开 N 个 SSE `parse-status` 订阅；若实际 batch > 20 份则改为"只订阅失败行 + 整体进度走 S12-2 轮询"避免连接数爆炸（来自 06 §3.1 + 08 限流 100 req/s per tenant）
- **P-04 与 P-06 跳转约束**（06 §3 mermaid + R-10 隔离）：[进入 Portfolio] 按钮跳转目标 `/review/batch/{batchId}/failures` (P-06) **不属于 T1 范围**——T1 仅触发路由跳转，P-06 页面实现由 T2 负责。

#### 组件

- `P04BatchProgressPage` + `BatchProgressMatrix` + `BatchStatisticsBar` + `FailureCard`（复用 P-03 组件）+ `OcrConfidenceColumn`

> **修正说明**：S12-3 pause / S12-4 abort 在 08 §3 已实现；上表"🔴 未实现"为误判，仅 `POST /batches`（S12-1 替代 S1-4）未直接用。

---

### 3.5 P-11 历史合同列表

**路由**：`/history`
**上游引用**：06 §2.11 + 06 §5.10 数据流 + 08 §3 S1-3

#### 前端必须展示的字段

| UI 位置 | 字段 | 来源端点（08） |
|---|---|---|
| 搜索栏 | `original_filename` / `sha256` / `signer_id` / `created_at` 范围 | `GET /documents?filter[original_filename__like]=...` (S1-3) |
| 过滤 | `status` 多值 / `playbook_version_id` / `created_at__gte/lte` | 同上 |
| 表格 | `original_filename` / `sha256` / `byte_size` / `parsed_at` / `playbook_version_label` / `last_signer_id` / `last_signed_at` | 同上 + 关联字段 |

#### 前端必须发起的操作

| 触发 | 端点 | 08 错误码 |
|---|---|---|
| 页面加载 | `GET /documents?status=parsed,completed,rejected&page=1&page_size=20&sort=-updated_at` (S1-3) | `E_PERM_TENANT_MISMATCH` (401) |
| [复用] | 跳 P-02 并预填 Playbook | — |
| [查看] | 跳 T2 范围 `GET /documents/{id}/clauses?is_current=true` (S3-4) | `E_NOT_FOUND_DOCUMENT` (404) |
| [下载] | 跳 T3 范围 `GET /exports?document_id={id}` (S10-3) | — |
| [删除] | **🔴 08 未实现** `DELETE /api/v1/documents/{id}`——**R-3 不可变**派生，**前端不暴露删除按钮** | — |
| 跨租户拦截 | X-Tenant-Id 与 JWT.tenant_id 不一致 → 401 登出 | `E_PERM_TENANT_MISMATCH` |

#### 状态机约束

- 列表**仅显示**终态或近终态 Document（status ∈ {parsed, completed, rejected, cancelled}）—— 来自 03 §4.2 + 04 §3
- R-3 派生：历史合同**不可物理删除**（03 R-3 必留 AuditTrace），前端不暴露删除入口
- 复用动作 = 新建 Document（status 回到 pending），不是修改历史

#### 组件

- `P11HistoryPage` + `HistoryList`（**复用 P-01 的列表组件**，06 §5.10 标注） + `HistorySearchBar` + `HistoryFilterBar`

---

### 3.6 P-12 通知中心

**路由**：`/notifications`
**上游引用**：06 §2.12 + 06 §5.11 数据流 + 08 §3 S6 + boundary §8.1 Notification 状态

#### 前端必须展示的字段

| UI 位置 | 字段 | 来源端点（08） |
|---|---|---|
| 过滤 | `is_read` / `type`（5 种：hitl_triggered / parse_completed / review_failed / sign_completed / sla_warning） | `GET /notifications?is_read=false` (S6-1) |
| 列表 | `id` / `type` / `ref_type` / `ref_id` / `payload` / `read_at` / `status` / `created_at` | 同上 |
| 5 种通知类型 | `payload` JSON 渲染（见 06 §2.12） | 同上 |

#### 前端必须发起的操作

| 触发 | 端点 | 08 错误码 |
|---|---|---|
| 页面加载 | `GET /notifications?page=1&page_size=20&sort=-created_at` (S6-1) | `E_PERM_TENANT_MISMATCH` (401) |
| 实时推送 | **SSE** `GET /notifications/stream` (S6-4) `event: new_notification` → 列表头部插入 + 红点 +1 | — |
| [标已读] 单条 | `POST /notifications/{id}/read` (S6-2) → 204 | `E_NOT_FOUND_NOTIFICATION`（08 未明列，默认 404） |
| [全部已读] | `POST /notifications/read-all` (S6-3) → 200 + `updated_count` | — |
| [跳转] 通知项 | 按 `ref_type` 跳：`document` → P-03 / `review` → P-05 / `sign` → P-08 | — |
| SSE 心跳超时 | 自动重连（`@/lib/sse-client.ts`） | — |
| 5 种通知 payload 渲染 | `hitl_triggered` → 跳 P-05；`parse_completed` → 跳 P-07；`review_failed` → 跳 P-06；`sign_completed` → 跳 P-08；`sla_warning` → 跳 P-07 | — |

#### 状态机约束

- Notification 状态：`sent → read`（boundary §8.1 仅 2 态，08 §3 S6-2 标已读即终态）
- 已读后**不**从前端列表移除（保留可点击"已读"过滤条回看）
- **5 种通知跳转目标范围声明**（T1 **仅发起跳转**、**不实现**目标页）：`hitl_triggered` → P-05（T2）/ `parse_completed` → P-07（T3）/ `review_failed` → P-06（T2）/ `sign_completed` → P-08（T3）/ `sla_warning` → P-07（T3）。前端**只做** `router.push(ref_url)`，不预设目标页存在；目标页未实现时统一 404 兜底（06 §1 跳转图）。

#### 组件

- `P12NotificationCenterPage` + `NotificationItem`（5 种 type 变体） + `NotificationFilterBar` + `NotificationBell`（HEADER 复用）

---

## 4. 组件目录（T1 拥有）

> 12+ 组件，按 06 §5.1 通用 + §5.2 业务组件拆分。**T1 拥有 14 个**。

### 4.1 通用组件（来自 06 §5.1，T1 拥有其中 4 个）

| # | 组件 | 用途 | 出现位置 | 关键 props（接口契约） |
|---|---|---|---|---|
| **1** | `<AppHeader>` | 顶部导航 + Persona 头像 + 通知铃铛 | P-02 / P-03 / P-04 / P-11 / P-12 | `{ user: Reviewer, notificationCount: number, onBellClick }` |
| **2** | `<AIDisclaimerBar>` | R-6 红线（T1 阶段 P-02~P-04 显式） | P-02 / P-03 / P-04 | `{ visible: true, dismissable: false }`（R-6 强制） |
| **3** | `<FooterTrace>` | 文档 hash + Playbook 版本 + Trace 入口 | P-02 / P-03 / P-04 | `{ documentId?, playbookVersionLabel?, traceId? }` |
| **4** | `<StepperBreadcrumb>` | 5 步步骤条 | P-02 / P-03 / P-04 | `{ currentStep: 1\|2\|3\|4\|5, mode: 'upload'\|'parse'\|'batch-parse' }` |
| **5** | `<StateBadge>` | 5 状态色码徽标（Document 5 态 + 终态扩展） | P-04 | `{ status: DocumentStatus }` |
| **6** | `<ErrorToast>` / `<ErrorModal>` | 30+ 错误码统一出口 | 全局 | `{ error: { code, message, request_id }, variant: 'toast'\|'modal' }` |

### 4.2 业务组件（T1 专属，来自 06 §5.2）

| # | 组件 | 用途 | 出现位置 | 关键 props |
|---|---|---|---|---|
| **7** | `<DragDropZone>` | 5 入口 + 格式/大小限制前置可见 | P-02 | `{ accept: MIME[], maxSize: 52428800, onFile: (f: File) => void, onError }` |
| **8** | `<PlaybookSelector>` | 必选 + 版本锁显示 | P-02 | `{ playbooks: Playbook[], value, onChange, required: true }` |
| **9** | `<ParseStepper>` | 4 步解析 stepper（来自 04 §3.1） | P-03 | `{ steps: ParseStep[], currentStep, percent }` |
| **10** | `<ConfidenceBadge>` | OCR 置信度（数字 + 状态色） | P-02（预判）/ P-04（批量） | `{ confidence: number, threshold: 0.85 }` |
| **11** | `<BatchProgressMatrix>` | 批量进度表格（R-10 隔离） | P-04 | `{ documents: Document[], onRetry, onCancel }` |
| **12** | `<FailureCard>` | 单份失败详情卡 + 3 件套按钮 | P-03 / P-04 | `{ document, errorCode, onRetry, onManual, onSupport }` |
| **13** | `<HistoryList>` | 文档列表（**P-01 + P-11 复用**） | P-01 / P-11 | `{ documents: Document[], mode: 'recent'\|'full' }` |
| **14** | `<NotificationItem>` | 5 种通知类型 | P-12 | `{ notification: Notification, onRead, onJump }` |
| **15** | `<SseClient>`（lib） | SSE 抽象封装 | P-03 / P-04 / P-12 / （T2 P-05 复用） | 见 §2.3 |
| **16** | `<EmailImporter>` | **🔴 占位 UI** | P-02 | `{ onImport }`（不接 API） |
| **17** | `<ApiClient>` | API 上传 key 生成入口 | P-02 | `{ apiKey, onRegenerate }` |
| **18** | `<OptInCheckbox>` | R-5 opt-in 复选框（默认关） | P-02 | `{ value, onChange, locked: persona!=='P-A' }` |
| **19** | `<HistorySearchBar>` / `<HistoryFilterBar>` | 搜索 + 过滤 | P-11 | `{ onSearch, onFilter }` |
| **20** | `<NotificationBell>` | HEADER 铃铛 + 红点 | P-01 + 全局 HEADER | `{ count, onClick }` |
| **21** | `<P01CrossSessionBanner>` | 04 C-8 跨会话恢复横幅 | P-01 | `{ yesterdayCompleted: number, yesterdayTotal: number }` |

**T1 拥有组件总数**：**21 个**（含 1 个 lib 抽象 + 2 个占位/隐藏）

---

## 5. 技术栈建议 + "未开发"接口清单

### 5.1 技术栈（参考 09 index.md "应包含的产物"）

> 不绑死实现；仅给建议。09 阶段 Lead 拍板。

| 维度 | 建议 | 理由 |
|---|---|---|
| **框架** | React 18 + TypeScript | 06 §2.0 隐含 SPA；TS 强类型对齐 08 端点 schema |
| **路由** | React Router v6 / TanStack Router | 支持嵌套 + loader + 守卫 |
| **状态管理** | Zustand（轻量） + TanStack Query（服务端状态） | P-01 待办数 + P-12 通知中心需全局；SSE 推送走 Query invalidate |
| **UI 库** | Tailwind CSS + shadcn/ui（headless） | R-6 红线 / R-2 三色分离 需主题 token |
| **SSE 客户端** | 自研 `@/lib/sse-client.ts`（见 §2.3） | 08 §6 5s 心跳 + Last-Event-ID 续传无主流库原生支持 |
| **HTTP 客户端** | fetch + 拦截器（JWT / X-Tenant-Id 自动注入） | boundary §3.4 "不持密钥"——拦截器从 cookie 读 |
| **构建** | Vite 5 | — |
| **测试** | Vitest（单元）+ Playwright（E2E）+ MSW（Mock） | Stage 1~5 联调依赖 mock |
| **表单** | React Hook Form + Zod | P-02 5 入口 + P-08 终签 |
| **i18n** | 默认 zh-CN（中文为主），不锁死 | 08 §1.3 UTC 时间 + 本地化渲染 |

### 5.2 "未开发"接口清单（08 未实现 → 前端必须显式标 `🔴`）

> **判定原则**（用户硬约束）：**08 spec 完全没有列出该端点** = 🔴 未开发；**08 已列但响应 schema 缺失** = 🟡 降级（前端按"端点存在"假设可调，错误码 5xx 走 3 件套）。
> **前端处理**：(1) 隐藏入口 / (2) 占位 UI 禁用 / (3) 路由守卫降级 / (4) 不暴露 UI。**严禁**前端自行伪造响应数据。

| # | 端点（拟） | 08 实际状态 | 影响的页面 / 组件 | 前端处理方式（UX 建议） | 错误码占位 |
|---|---|---|---|---|---|
| 1 | `GET /api/v1/auth/refresh` | 🟡 **已列出但 schema 缺失**（08 §AUTH-2 line 1166 仅标题） | 路由守卫（`auth-guard.ts`） | **降级** —— token 过期 → 跳登录页，fallback 重新登录（`POST /auth/login`）；SSE 401 → 静默重连 1 次后登出 | 401 → 登出 |
| 2 | `POST /api/v1/auth/sso-callback` | 🔴 **未开发**（08 仅列用户名密码登录，SSO callback 未列） | 登录页 | **占位 UI** —— 登录页预留 "SSO 登录" 按钮但 disabled + `<DisabledReasonTooltip>` 文案 "SSO 登录开发中" | — |
| 3 | `POST /api/v1/documents/word-addin` | 🔴 **未开发**（08 S1.x 仅 4 入口，word_addin 在 `DocumentUploadType` 枚举中存在但 endpoint 未明列） | P-02 `<WordAddinLauncher>` | **隐藏入口** —— 5 入口渲染为 4 入口，word_addin tab **不渲染** | — |
| 4 | `POST /api/v1/security/scan-email` | 🔴 **未开发**（08 S2.x 仅 `scan` + `scan-reports`） | P-02 `<EmailImporter>` | **占位 UI** —— 邮件导入 tab 渲染但提交按钮 disabled + `<DisabledReasonTooltip>` 文案 "邮件导入功能开发中" | — |
| 5 | `GET /api/v1/reviewers` | 🔴 **未开发**（08 §AUTH-4 仅在脚注列，P-A 可见，MVP 不必须） | P-09（Teammate 3 范围） | T1 范围**不涉及**——T3 自行处理；T1 不需占位 | — |
| 6 | `GET /api/v1/documents?batch_id={batchId}` | 🟡 **08 S1-3 未明列 batch_id query param**（需 08 阶段确认或补 schema） | P-04 `<BatchProgressMatrix>` 行渲染 | **降级** —— P-04 行数据**仅靠** `GET /batches/{id}` 推算总览 + N 个 SSE `parse-status` 订阅，**不做**单行 metadata 拉取；若 08 不补，前端用 S1-2 `GET /documents/{id}` 兜底 | — |
| 7 | `DELETE /api/v1/documents/{id}` | 🔴 **未实现**（R-3 不可变派生） | P-11 `<HistoryList>` | **不暴露入口** —— 历史合同**不能**物理删除，按钮 hidden 而非 disabled | — |

**🔴 未开发端点最终统计**：**4 个**（#2 / #3 / #4 / #5）
**🟡 已列但降级端点**：**3 个**（#1 / #6 / #7 — #7 严格说"未实现"但 R-3 派生**不实现**）

**T1 范围内**实际需要**前端处理**的 5 个端点（#1~#5），其中：
- 隐藏入口 × 2（#3 word_addin / #7 delete）
- 占位 UI disabled × 2（#2 sso / #4 email）
- 降级 fallback × 1（#1 refresh）

> **UX 建议汇总**（给 Lead 收口参考）：
> 1. **统一使用 `<DisabledReasonTooltip>`**（06 §5.1 通用组件）包裹所有 disabled 按钮，hover 显示具体原因——避免用户疑惑"为什么灰"。
> 2. **占位 tab 必须显式标 "开发中" 角标**（视觉降级，非彻底隐藏）—— 让 PM 知道此功能已纳入 backlog。
> 3. **隐藏入口在 chrome devtools 不应出现**（即代码中不 import 相关组件）—— 避免"看着像有但点了没反应"。
> 4. **🔴 端点列表与 08 spec 同步更新**——若 08 阶段补出端点，本文件同步从 🔴 升级为 🟢。

> 19 个已实现端点中 T1 范围实际调用 13 个（S1-1/2/3/4 + S2-1/2 + S3-1/2/3 + S6-1/2/3/4 + AUTH-1/3 + S11-1 + S12-2）；其余 6 个（S4-1/2/3 + S7-x + S9-1 + S10-x + S5-x + S8-x）归 T2 / T3 范围。

---

## 引用章节

| 上游文档 | 章节 | 本文件落地 |
|---|---|---|
| 08 `api_spec-v1.0.md` | §1.1 JWT + 4 类 Persona 矩阵 | §1 路由表 persona 守卫 |
| 08 `api_spec-v1.0.md` | §1.2 多租户隔离（X-Tenant-Id） | §2.4 tenant-guard |
| 08 `api_spec-v1.0.md` | §3 S1-1 / S1-2 / S1-3 / S1-4 | §3.2 P-02 + §3.5 P-11 |
| 08 `api_spec-v1.0.md` | §3 S2-1 / S2-2 | §3.2 R-7 防御 + §3.4 P-04 |
| 08 `api_spec-v1.0.md` | §3 S3-1 / S3-2 / S3-3 / S3-4 | §3.3 P-03 + §3.4 P-04 |
| 08 `api_spec-v1.0.md` | §3 S6-1 / S6-2 / S6-3 | §3.6 P-12 |
| 08 `api_spec-v1.0.md` | §3 S11-1 | §3.2 P-02 Playbook 选择 |
| 08 `api_spec-v1.0.md` | §3 S12-2 + S12-3 + S12-4 | §3.4 P-04 Batch 4 态 |
| 08 `api_spec-v1.0.md` | §3 AUTH-1 / AUTH-3 | §3.1 P-01 头像 + §2.4 auth-guard |
| 08 `api_spec-v1.0.md` | §4 30 错误码 + §5 错误码 ↔ HTTP 映射 | §3 各页"前端必须发起的操作"错误码列 |
| 08 `api_spec-v1.0.md` | §6 SSE 约定（5s 心跳 + Last-Event-ID） | §2.3 `<SseClient>` 抽象 + §3.3 P-03 + §3.6 P-12 |
| 06 `frontend_design_spec-v1.0.md` | §1.2 12 页面清单 | §1 路由表（截取 T1 6 个） |
| 06 `frontend_design_spec-v1.0.md` | §2.0 通用框架 | §2.1 `<AppLayout>` 壳 |
| 06 `frontend_design_spec-v1.0.md` | §2.1 P-01 布局 | §3.1 P-01 |
| 06 `frontend_design_spec-v1.0.md` | §2.2 P-02 布局 | §3.2 P-02 |
| 06 `frontend_design_spec-v1.0.md` | §2.3 P-03 布局 | §3.3 P-03 |
| 06 `frontend_design_spec-v1.0.md` | §2.4 P-04 布局 | §3.4 P-04 |
| 06 `frontend_design_spec-v1.0.md` | §2.11 P-11 布局 | §3.5 P-11 |
| 06 `frontend_design_spec-v1.0.md` | §2.12 P-12 布局 | §3.6 P-12 |
| 06 `frontend_design_spec-v1.0.md` | §3 mermaid 跳转图（重定向规则） | §1 路由表 + §3 各页"自动跳" |
| 06 `frontend_design_spec-v1.0.md` | §4 12 核心交互（I-01~I-12） | §3 各页"前端必须发起的操作" |
| 06 `frontend_design_spec-v1.0.md` | §5 组件目录（通用 + 业务） | §4 组件目录（21 个 T1 拥有） |
| 06 `frontend_design_spec-v1.0.md` | §6 R-1~R-10 全局 UI 约束 | §3 各页"状态机约束" + §2.2 R-6 红线 + §3.5 R-3 不可变 |
| 06 `frontend_design_spec-v1.0.md` | §7 设计系统基线 | §5.1 Tailwind + shadcn/ui |
| 06 `frontend_design_spec-v1.0.md` | §8 验收清单 | （Lead 拍板） |
| 06 `frontend_backend_boundary_spec-v1.0.md` | §1 P-1 后端真相源 + P-2 状态机后端持有 + P-3 防御双重落地 + P-4 AuditTrace 后端 + P-5 异步推送 | §1 路由守卫 + §2.4 + §3 全局 |
| 06 `frontend_backend_boundary_spec-v1.0.md` | §3.2 前端拦截 / 本地校验 | §3 各页"前端必须发起的操作"错误码列 |
| 06 `frontend_backend_boundary_spec-v1.0.md` | §3.4 前端不做（明确禁止） | §5.1 不持密钥 / 不存业务数据到 localStorage |
| 06 `frontend_backend_boundary_spec-v1.0.md` | §5.1 P-01 / §5.2 P-02 / §5.3 P-03/P-04 / §5.10 P-11 / §5.11 P-12 数据流 | §3 各页"前端必须展示的字段" |
| 06 `frontend_backend_boundary_spec-v1.0.md` | §6.1 I-01~I-12 操作流 | §3 各页"前端必须发起的操作" |
| 06 `frontend_backend_boundary_spec-v1.0.md` | §7 错误码分类 UI | §3 错误码 → UI 组件 |
| 06 `frontend_backend_boundary_spec-v1.0.md` | §8 共享枚举（DocumentStatus / ReviewStatus / RiskItemStatus / Severity / DocumentUploadType / ExportFormat / SignatureMethod） | §3 各页"状态机约束" + §3.2 DocumentUploadType 4 入口渲染 |
| 04 `langchain_hitl_arch-v1.0.md` | §3.1 T1 段 4 步解析 | §3.3 P-03 stepper 4 步 |
| 04 `langchain_hitl_arch-v1.0.md` | §6 **C-1** Accept 三步 1 次 API | （P-07 T2 范围，T1 仅在路由表注释） |
| 04 `langchain_hitl_arch-v1.0.md` | §6 **C-5** 终签 2 checkbox + hash 校验 | （P-08 T2 范围） |
| 04 `langchain_hitl_arch-v1.0.md` | §6 **C-8** 跨会话恢复由后端持久化 thread_id + 前端 GET 拉"昨日任务" | **§3.1 P-01 横幅显式实现** |
| 04 `langchain_hitl_arch-v1.0.md` | §6 **C-2 / C-3 / C-4** Accept 不可跳 + 3 秒计时 + signature/disclaimer_ack 从 Step 1 收集 | （P-07 T2 范围，路由守卫注释） |

**上游引用总计**：**45+ 处**（覆盖 4 份源文档的 §1~§8 全部要求章节）。

---

## 6. 收口声明

> 本节是 Teammate 1（前端架构师）上交 Lead 收口的"对接清单"——给 Lead / T2 / T3 做对照用。

### 6.1 端点对账表（Lead 必须核对）

> **对账范围**：T1 范围内 6 个一级页面（P-01/P-02/P-03/P-04/P-11/P-12）调用的所有 08 §3 端点 + §5.2 标 🔴 未开发端点。

#### 6.1.1 T1 实际调用的已实现端点

| # | 端点 | 方法 | 出现页 | 08 spec 状态 | T1 处置 |
|---|---|---|---|---|---|
| 1 | `POST /api/v1/auth/login` | POST | auth-guard 跳转后 | 🟢 已实现（08 §AUTH-1） | T1 仅使用，不重写 |
| 2 | `GET /api/v1/reviewers/me` | GET | P-01 头像 | 🟢 已实现（08 §AUTH-3） | T1 调用 |
| 3 | `POST /api/v1/documents` | POST | P-02 单文件 | 🟢 已实现（08 §S1-1） | T1 调用 |
| 4 | `GET /api/v1/documents/{id}` | GET | P-03 / P-04 详情 | 🟢 已实现（08 §S1-2） | T1 调用 |
| 5 | `GET /api/v1/documents` | GET | P-01 / P-11 列表 | 🟢 已实现（08 §S1-3） | T1 调用；P-04 需补 `?batch_id=` query（见 #6） |
| 6 | `GET /api/v1/documents?batch_id={batchId}` | GET | P-04 行渲染 | 🟡 **08 未明列 batch_id query**（需 08 阶段补 schema） | T1 降级：用 S12-2 + S1-2 兜底 |
| 7 | `POST /api/v1/documents/batch` | POST | P-02 批量 | 🟢 已实现（08 §S1-4） | T1 调用 |
| 8 | `POST /api/v1/security/scan` | POST | P-02 R-7 防御 + P-04 二次 | 🟢 已实现（08 §S2-1） | T1 调用 |
| 9 | `GET /api/v1/security/scan-reports/{document_id}` | GET | P-04 失败行 | 🟢 已实现（08 §S2-2） | T1 调用 |
| 10 | `GET /api/v1/documents/{id}/parse-status` | SSE | P-03 / P-04 实时 | 🟢 已实现（08 §S3-1） | T1 调用，5s 心跳 + 重连 |
| 11 | `POST /api/v1/documents/{id}/parse-retry` | POST | P-03 / P-04 重试 | 🟢 已实现（08 §S3-2） | T1 调用 |
| 12 | `POST /api/v1/documents/{id}/parse-cancel` | POST | P-03 / P-04 取消 | 🟢 已实现（08 §S3-3） | T1 调用 |
| 13 | `GET /api/v1/notifications` | GET | P-01 / P-12 列表 | 🟢 已实现（08 §S6-1） | T1 调用 |
| 14 | `POST /api/v1/notifications/{id}/read` | POST | P-12 标已读 | 🟢 已实现（08 §S6-2） | T1 调用 |
| 15 | `POST /api/v1/notifications/read-all` | POST | P-12 全部已读 | 🟢 已实现（08 §S6-3） | T1 调用 |
| 16 | `GET /api/v1/notifications/stream` | SSE | P-01 铃铛 / P-12 推送 | 🟢 已实现（08 §S6-4） | T1 调用，5s 心跳 + 重连 |
| 17 | `GET /api/v1/playbooks?status=published` | GET | P-02 选择器 | 🟢 已实现（08 §S11-1） | T1 调用 |
| 18 | `GET /api/v1/batches/{id}` | GET | P-04 详情 | 🟢 已实现（08 §S12-2） | T1 调用 |
| 19 | `POST /api/v1/batches/{id}/pause` | POST | P-04 全部暂停 | 🟢 已实现（08 §S12-3） | T1 调用 |
| 20 | `POST /api/v1/batches/{id}/abort` | POST | P-04 取消全部 | 🟢 已实现（08 §S12-4） | T1 调用 |

> 实际条目数：**20**（含 2 个 SSE）；修正前表头说 13 个为"端点类别数"（按服务聚合），此处展开为 20 个方法级条目。

#### 6.1.2 5 个 🔴 / 🟡 端点（前端必须显式标 🔴 或 🟡）

| # | 端点 | 08 实际状态 | 前端展示禁用态（UX 建议） | 错误码占位 |
|---|---|---|---|---|
| **A** | `POST /api/v1/auth/sso-callback` | 🔴 未开发（08 仅列用户名密码） | **登录页**预留 "SSO 登录" 按钮 → `<button disabled>` + `<DisabledReasonTooltip text="SSO 登录开发中">` | — |
| **B** | `POST /api/v1/documents/word-addin` | 🔴 未开发（08 S1.x 仅 4 入口） | **P-02** 不渲染 word_addin tab（5 入口变 4 入口） | — |
| **C** | `POST /api/v1/security/scan-email` | 🔴 未开发（08 S2.x 仅 2 端点） | **P-02** 邮件导入 tab 渲染但 `<button disabled>` + `<DisabledReasonTooltip text="邮件导入功能开发中">` | — |
| **D** | `GET /api/v1/reviewers` | 🔴 未开发（08 §AUTH-4 仅脚注） | T1 范围**不涉及**——T3 (P-09) 自行处理 | — |
| **E** | `POST /api/v1/auth/refresh` | 🟡 已列但响应 schema 缺失（08 §AUTH-2 line 1166 仅标题） | **路由守卫**降级：token 过期 → 跳登录页，fallback 重新登录 | 401 → 登出 |

> **🔴 严格定义**：#A / #B / #C / #D = **4 个**（08 spec 完全没有列出）；#E = 🟡 降级（08 已列但 schema 缺失，不算未开发）。

#### 6.1.3 3 个 R 派生 → 端点（08 阶段需确认）

| # | 端点 / 行为 | 来源 | T1 期望 08 给什么 |
|---|---|---|---|
| **α** | `GET /api/v1/documents?batch_id={batchId}` | P-04 `<BatchProgressMatrix>` 行渲染 | 08 §S1-3 补 query param `batch_id` |
| **β** | `GET /api/v1/reviews?yesterday=true&groupBy=completed` | P-01 `<P01CrossSessionBanner>` (C-8) | 08 §S4-3 补 query param `yesterday` |
| **γ** | opt-in=true 时 P-A reviewer_id (`approver_id`) | P-02 `<OptInCheckbox>` R-5' 派生 | 08 §S1-1 request schema 补 `approver_id: string?` 字段 |

### 6.2 与 4 份参考文档的引用关系

| 参考文档 | 章节 | 本文件落地 | 校验状态 |
|---|---|---|---|
| `docs/08_API规范/api_spec-v1.0.md` | §1.1 JWT + 4 类 Persona 矩阵 | §1 路由表 persona 守卫列 | ✅ 已覆盖 |
| `docs/08_API规范/api_spec-v1.0.md` | §1.2 多租户隔离（X-Tenant-Id） | §2.4 tenant-guard.ts | ✅ 已覆盖 |
| `docs/08_API规范/api_spec-v1.0.md` | §3 S1-1 / S1-2 / S1-3 / S1-4 | §3.2 P-02 + §3.5 P-11 | ✅ 已覆盖 |
| `docs/08_API规范/api_spec-v1.0.md` | §3 S2-1 / S2-2 | §3.2 R-7 防御 + §3.4 P-04 | ✅ 已覆盖 |
| `docs/08_API规范/api_spec-v1.0.md` | §3 S3-1 / S3-2 / S3-3 / S3-4 | §3.3 P-03 + §3.4 P-04 | ✅ 已覆盖 |
| `docs/08_API规范/api_spec-v1.0.md` | §3 S6-1 / S6-2 / S6-3 / S6-4 | §3.6 P-12 | ✅ 已覆盖 |
| `docs/08_API规范/api_spec-v1.0.md` | §3 S11-1 | §3.2 P-02 Playbook 选择器 | ✅ 已覆盖 |
| `docs/08_API规范/api_spec-v1.0.md` | §3 S12-2 / S12-3 / S12-4 | §3.4 P-04 Batch 4 态 | ✅ 已覆盖 |
| `docs/08_API规范/api_spec-v1.0.md` | §3 AUTH-1 / AUTH-3 | §3.1 P-01 头像 + §2.4 auth-guard | ✅ 已覆盖 |
| `docs/08_API规范/api_spec-v1.0.md` | §4 30 错误码 + §5 错误码 ↔ HTTP 映射 | §3 各页"错误码列" | ✅ 已覆盖 |
| `docs/08_API规范/api_spec-v1.0.md` | §6 SSE 约定（5s 心跳 + Last-Event-ID） | §2.3 `<SseClient>` + §3.3 P-03 + §3.6 P-12 | ✅ 已覆盖 |
| `docs/06_系统架构设计/frontend_design_spec-v1.0.md` | §1.2 12 页面清单 | §1 路由表（截取 T1 6 个） | ✅ 已覆盖 |
| `docs/06_系统架构设计/frontend_design_spec-v1.0.md` | §2.0 通用框架 | §2.1 `<AppLayout>` 壳 | ✅ 已覆盖 |
| `docs/06_系统架构设计/frontend_design_spec-v1.0.md` | §2.1 P-01 布局 | §3.1 P-01 | ✅ 已覆盖 |
| `docs/06_系统架构设计/frontend_design_spec-v1.0.md` | §2.2 P-02 布局 | §3.2 P-02 | ✅ 已覆盖 |
| `docs/06_系统架构设计/frontend_design_spec-v1.0.md` | §2.3 P-03 布局 | §3.3 P-03 | ✅ 已覆盖 |
| `docs/06_系统架构设计/frontend_design_spec-v1.0.md` | §2.4 P-04 布局 | §3.4 P-04 | ✅ 已覆盖 |
| `docs/06_系统架构设计/frontend_design_spec-v1.0.md` | §2.11 P-11 布局 | §3.5 P-11 | ✅ 已覆盖 |
| `docs/06_系统架构设计/frontend_design_spec-v1.0.md` | §2.12 P-12 布局 | §3.6 P-12 | ✅ 已覆盖 |
| `docs/06_系统架构设计/frontend_design_spec-v1.0.md` | §3 mermaid 跳转图（重定向规则） | §1 路由表 + §3 各页"自动跳" | ✅ 已覆盖 |
| `docs/06_系统架构设计/frontend_design_spec-v1.0.md` | §4 12 核心交互（I-01~I-12） | §3 各页"前端必须发起的操作" | ✅ 已覆盖 |
| `docs/06_系统架构设计/frontend_design_spec-v1.0.md` | §5 组件目录（通用 + 业务） | §4 组件目录（21 个 T1 拥有） | ✅ 已覆盖 |
| `docs/06_系统架构设计/frontend_design_spec-v1.0.md` | §6 R-1~R-10 全局 UI 约束 | §3 各页"状态机约束" + §2.2 R-6 红线 + §3.5 R-3 不可变 | ✅ 已覆盖 |
| `docs/06_系统架构设计/frontend_design_spec-v1.0.md` | §7 设计系统基线 | §5.1 Tailwind + shadcn/ui 建议 | ✅ 已覆盖 |
| `docs/06_系统架构设计/frontend_design_spec-v1.0.md` | §8 验收清单 | （Lead 拍板） | ⚪ 不在 T1 范围 |
| `docs/06_系统架构设计/frontend_backend_boundary_spec-v1.0.md` | §1 P-1~P-5 原则 | §1 路由守卫 + §2.4 + §3 全局 | ✅ 已覆盖 |
| `docs/06_系统架构设计/frontend_backend_boundary_spec-v1.0.md` | §3.1 UI 渲染层 | §2.1 全局壳 + §4 组件目录 | ✅ 已覆盖 |
| `docs/06_系统架构设计/frontend_backend_boundary_spec-v1.0.md` | §3.2 前端拦截 / 本地校验 | §3 各页"前端必须发起的操作"错误码列 | ✅ 已覆盖 |
| `docs/06_系统架构设计/frontend_backend_boundary_spec-v1.0.md` | §3.3 前端本地状态 | §2.1 全局壳 + §3 各页 | ✅ 已覆盖 |
| `docs/06_系统架构设计/frontend_backend_boundary_spec-v1.0.md` | §3.4 前端不做（明确禁止） | §5.1 不持密钥 / 不存业务数据到 localStorage | ✅ 已覆盖 |
| `docs/06_系统架构设计/frontend_backend_boundary_spec-v1.0.md` | §5.1 P-01 / §5.2 P-02 / §5.3 P-03/P-04 / §5.10 P-11 / §5.11 P-12 数据流 | §3 各页"前端必须展示的字段" | ✅ 已覆盖 |
| `docs/06_系统架构设计/frontend_backend_boundary_spec-v1.0.md` | §6.1 I-01~I-12 操作流 | §3 各页"前端必须发起的操作" | ✅ 已覆盖 |
| `docs/06_系统架构设计/frontend_backend_boundary_spec-v1.0.md` | §7 错误码分类 UI | §3 错误码 → UI 组件 | ✅ 已覆盖 |
| `docs/06_系统架构设计/frontend_backend_boundary_spec-v1.0.md` | §8 共享枚举（DocumentStatus / ReviewStatus / RiskItemStatus / Severity / DocumentUploadType / ExportFormat / SignatureMethod） | §3 各页"状态机约束" + §3.2 DocumentUploadType 4 入口渲染 | ✅ 已覆盖 |
| `docs/04_核心交互链路设计/langchain_hitl_arch-v1.0.md` | §2.1 5 个核心 HITL 决策 | §3.3 P-03 4 步 stepper + §3.1 P-01 横幅 | ✅ 已覆盖 |
| `docs/04_核心交互链路设计/langchain_hitl_arch-v1.0.md` | §2.2 LangChain 4 种决策类型 ↔ 04 T3 5 种动作 | （T3 范围，T1 仅在路由表注释） | ⚪ T1 不涉及 |
| `docs/04_核心交互链路设计/langchain_hitl_arch-v1.0.md` | §3.1 T1 段 4 步解析 | §3.3 P-03 stepper 4 步 | ✅ 已覆盖 |
| `docs/04_核心交互链路设计/langchain_hitl_arch-v1.0.md` | §3.2 T2 段 审核中 | （T2 范围） | ⚪ T1 不涉及 |
| `docs/04_核心交互链路设计/langchain_hitl_arch-v1.0.md` | §3.3 T3 段 人工审批 | （T3 范围） | ⚪ T1 不涉及 |
| `docs/04_核心交互链路设计/langchain_hitl_arch-v1.0.md` | §6 **C-1** Accept 三步 1 次 API | （P-07 T2 范围，T1 仅在路由表注释） | ⚪ T1 不涉及 |
| `docs/04_核心交互链路设计/langchain_hitl_arch-v1.0.md` | §6 **C-5** 终签 2 checkbox + hash 校验 | （P-08 T3 范围） | ⚪ T1 不涉及 |
| `docs/04_核心交互链路设计/langchain_hitl_arch-v1.0.md` | §6 **C-8** 跨会话恢复由后端持久化 thread_id + 前端 GET 拉"昨日任务" | **§3.1 P-01 横幅显式实现** | ✅ 已覆盖 |
| `docs/04_核心交互链路设计/langchain_hitl_arch-v1.0.md` | §6 **C-2 / C-3 / C-4** Accept 不可跳 + 3 秒计时 + signature/disclaimer_ack 从 Step 1 收集 | （P-07 T2 范围，路由守卫注释） | ⚪ T1 不涉及 |

> **覆盖统计**：✅ 已覆盖 **34 处** / ⚪ T1 不涉及 **8 处**（T2 / T3 专属范围）/ 总计 **42 处引用**。

### 6.3 本文件不写代码的明确声明

> **用户硬约束**：本文件是 Teammate 1 范围内的"前端可执行清单"，**不写代码 / 不绑死技术栈**。

- ❌ **不写**：任何 .ts / .tsx / .js / .vue 文件
- ❌ **不写**：完整 props 实现（仅定义 props **shape** / 接口契约）
- ❌ **不写**：状态管理库 / 路由库 / UI 库 / 构建工具的具体代码
- ❌ **不写**：CSS / 样式 / 主题 token 实现（仅引用 06 §7 设计系统基线）
- ✅ **写**：路径 / 组件名 / 端点 / 状态机约束 / props shape / SSE 客户端**抽象签名**
- ✅ **写**：技术栈**建议**（§5.1 表，**不绑死**，Lead 拍板）
- ✅ **写**：错误码 → UI 组件的**映射规则**（boundary §7.1 派生）
- ✅ **写**：🔴 未开发端点的**前端展示禁用态 UX 建议**（§6.1.2 表）

> 本文件**不写** `frontend_arch-spec-v1.0.md`——那是 **Lead** 在收口阶段基于 T1 + T2 + T3 三份文档合成的全局前端架构文档。

### 6.4 已知缺口（3 条，跨 Teammate 协调问题）

| # | 缺口 | 影响范围 | 建议处理方式 |
|---|---|---|---|
| **1** | 08 §S1-3 未明列 `?batch_id={batchId}` query param；08 §S4-3 未明列 `?yesterday=true` query param | P-04 `<BatchProgressMatrix>` 行渲染 + P-01 `<P01CrossSessionBanner>` (C-8) | T1 阶段**向 08 阶段反馈补 schema**（已在 §6.1.3 标 α/β）；若 08 不补，T1 用 S12-2 + S1-2 兜底（P-04），P-01 横幅改用"今日 0:00 至今"近似 |
| **2** | P-12 5 种通知类型的跳转目标（P-05/P-06/P-07/P-08）**全部不在 T1 范围**；T1 仅做 `router.push(ref_url)`，目标页未实现时统一 404 兜底 | T1 → T2 / T3 协作边界 | 需 T1 / T2 / T3 在 Lead 收口前对齐 ref_url 命名规则（已在 §3.6 状态机约束显式声明"5 种通知跳转目标范围"） |
| **3** | P-04 行级 SSE 订阅连接数 vs 08 限流 100 req/s per tenant 的冲突——100 份批量同时开 SSE 必然超限 | P-04 `<BatchProgressMatrix>` 性能 | T1 已在 §3.4 状态机约束给"batch > 20 改轮询 S12-2"的 fallback 方案；建议 Lead 与架构师对齐 SSE 限流策略（10 SSE / batch 阈值是否合理） |

### 6.5 上交清单

- **本文件版本**：v1.0（2026-06-10）
- **覆盖范围**：P-01 / P-02 / P-03 / P-04 / P-11 / P-12 + 全局路由表 + SSE 客户端封装 + T1 拥有 21 组件
- **总引用数**：42 处（上游）+ 4 份参考文档全部对齐
- **🔴 未开发端点**：**4 个**（A sso / B word_addin / C email / D reviewers）— 前端已规划禁用态 UX
- **🟡 降级端点**：**4 个**（E refresh / α batch_id / β yesterday / γ approver_id）— 前端已规划 fallback
- **T1 不涉及**：P-05 / P-06 / P-07 / P-08 / P-09 / P-10（T2 / T3 范围）—— 跨段路由跳转由 T1 触发，目标页由对应 Teammate 实现
- **下一步**：等 Lead 收口 `frontend_arch-spec-v1.0.md` → 进入 10 后端实现计划 / 11 联调
