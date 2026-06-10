---
title: 前后端功能边界规范 v1.0
role: 收口（不写代码 / 不绑技术栈）
version: 1.0
generated_at: 2026-06-10
inputs:
  - ../../03_业务问题建模/problem-statement-20260610.md
  - ../../04_核心交互链路设计/interaction_summary.md
  - ./frontend_design_spec-v1.0.md（同层姊妹文档）
downstream_consumers:
  - 09_前端实现计划（拿"前端负责"列）
  - 10_后端实现计划（拿"后端负责"列）
scope: 不自主发散；所有职责划分 / 数据流 / 操作流必须可追溯到 03 / 04
---

# 前后端功能边界规范 v1.0

> **本文档定位**：明确"前端做什么 / 后端做什么"——这是 09_前端实现计划 与 10_后端实现计划 的**合同线**。
> **不写**：API schema（见 08）/ 数据模型（见 07）/ 组件代码 / 业务逻辑代码。
> **不绑**：HTTP vs gRPC / REST vs GraphQL / 数据库选型 / 部署方案（06 阶段由架构师决定）。

---

## 0. 文档元信息

- **版本**：v1.0
- **基线 UC**：UC-1 ~ UC-6（见 03 §3.2）
- **基线 Persona**：P-A / P-B / P-C / P-D（见 03 §2.3）
- **基线防御**：R-1~R-10 + 派生（见 03 §6.1 / §6.2）
- **姊妹文档**：[frontend_design_spec-v1.0.md](./frontend_design_spec-v1.0.md) 描述前端"做什么 UI / 哪些页面"；本文档描述"哪些功能归前端 / 哪些归后端 / 数据如何流动"。
- **目标读者**：09 前端 / 10 后端 阶段并行实施时对齐边界

---

## 1. 边界划分的总原则

> 5 条原则是从 03 / 04 反复出现的"硬约束"中提炼的。

| 原则 | 内容 | 来源 |
|---|---|---|
| **P-1 后端是真相源** | 所有业务对象（Document / Review / RiskItem / Playbook / AuditTrace / SignatureRecord）的真值在后端；前端只持有"视图态" | 03 §4.2 状态机 + 04 §5 30 个落地点 |
| **P-2 状态机由后端持有** | Document / Review / RiskItem / Playbook 状态机的"合法迁移"由后端校验；前端只能"请求迁移"，不能"擅自迁移" | 04 §3 跨链路状态转换总览（**禁止迁移清单**） |
| **P-3 防御规则双重落地** | R-1~R-10 中**关键规则**（R-1 引用 / R-4 Accept 三步 / R-6 签章红线 / R-7 Injection / R-9 HITL 不可绕过）必须**前后端都校验**——后端是真防御，前端是 UX | 03 §6.3 跨域约束表 + 04 §5 |
| **P-4 AuditTrace 唯一写在后端** | 任何 AgentStep / ReviewAction / 签字 / 责任声明 ACK 都由后端持久化；前端只"展示"和"发起请求" | 03 R-3 + 04 §4.1 共性 |
| **P-5 异步 + 推送模型** | 上传 / 解析 / 审核 / 导出都是异步任务；前端用 SSE / WebSocket 订阅进度，**不轮询** | 04 T1 §2.1 + T2 §2.1+2.2 |

---

## 2. 职责总表（按 04 总结的微服务边界）

> 04 §6.1 给出了 12 个微服务 / 服务；本节把它们按"前端 / 后端"二分。
> **判断标准**：用户感知 + 状态机持有 + 数据真相 = 后端；展示 + 交互 + 本地状态 = 前端。

| # | 服务 / 模块 | 主要归属 | 前端负责 | 后端负责 | 来源 |
|---|---|---|---|---|---|
| **1** | **Upload Service** | 后端 | 拖拽区 / 格式校验前端拦截 / 5 入口适配 | 文件接收 / sha256 / presigned URL / chunked upload | 04 T1 §A.1 |
| **2** | **Security Gate** | 后端 | — | R-7 Prompt Injection 扫描 / 病毒扫描 / 报告生成 | 04 T1 §3.2 + R-7 |
| **3** | **Parse Queue + Parse Agent** | 后端 | 4 步 stepper UI / 实时进度展示 | 队列调度 / OCR / 段落切分 / 表格抽取 / 元数据 | 04 T1 §2.1 + §3.1 |
| **4** | **Review Queue + Review Agent** | 后端 | 步骤时间线 UI / 心跳 / LLM call 可下钻 | 队列调度 / 规则匹配 / 风险打分 / Rule Logic 生成 | 04 T2 §2.1 + §3.1 |
| **5** | **Trace Logger / AuditTrace Service** | 后端 | TimelineSpan UI（只读展示） | AgentStep 写入 / 不可变日志 / Trace 树构建 | 04 §4.1 + 03 R-3 |
| **6** | **Notification Service** | 后端 | 通知中心 UI / 通知项渲染 / 跳转 | 邮件 / 站内信 / 钉钉 / 企微 推送 / 通知持久化 | 04 §4.1 共性 |
| **7** | **Issue Service** | 后端 | Issue 列表 / 详情 / 原文渲染 / 排序 / 过滤 | RiskItem CRUD / 状态机校验 / 5 动作事务 | 04 T3 §2.1 + §3.1 |
| **8** | **Rule Logic Service** | 后端 | 懒加载面板 UI | 规则引用 / 法规引证 / 推理路径存储 | 04 T3 §2.1 + R-1 |
| **9** | **Sign Service** | 后端 | 数字签 UI / 文档 hash 校验前端拦截 | 数字签生成 / 时间戳 / 责任声明 ACK 落库 | 04 T3 §2.4 + R-6 |
| **10** | **Export Service** | 后端 | 导出任务队列 UI / 下载链接 | 4 格式生成（PDF / Word / Excel / JSON） / 异步任务 | 04 T3 + UC-6 |
| **11** | **Playbook Service** | 后端 | Playbook 管理 UI / 规则可视化编辑 | Playbook CRUD / Rule CRUD / 版本管理 | 03 UC-3 + R-8 |
| **12** | **Batch / Portfolio Service** | 后端 | 批量进度矩阵 / Portfolio 表格 UI | 队列聚合 / 跨会话恢复 / 状态统计 | 04 T2 §2.3 + R-10 |

**核心结论**：**12 个服务全部归后端**。前端**不持有**任何业务数据的所有权。

---

## 3. 前端职责清单（明确"前端做什么"）

### 3.1 UI 渲染层

| 前端职责 | 具体内容 | 来源 |
|---|---|---|
| 12 个一级页面 + 9 个弹窗的渲染 | 见 `frontend_design_spec-v1.0.md` §1 / §2 | 04 + 前端设计规范 |
| 通用组件库 | AppHeader / FooterTrace / AIDisclaimerBar / SeverityBadge / StepperBreadcrumb 等 | 前端设计规范 §5.1 |
| 业务组件库 | DragDropZone / ParseStepper / IssueCard / RuleLogicPanel / AcceptThreeStepModal / AIDisclaimerFullModal 等 | 前端设计规范 §5.2 |
| 设计系统基线 | 5 状态色 / 8px 栅格 / 4 种字体 / 5 状态交互 | 前端设计规范 §7 |

### 3.2 前端拦截 / 本地校验

> 以下规则在前端"先校验"是为了**节省 RTT + UX**，但**不是真防御**——后端**必须**重新校验（来自 03 §6.3 跨域约束）。

| 规则 | 前端拦截内容 | 真正的真防御 |
|---|---|---|
| R-5 opt-out | 复选框默认关闭 + 显式提示需法务总监审批 | 后端校验 opt-in 必须有 approver 字段 |
| R-6 签章红线 | 顶部 R-6 红线常显 + 终签前全屏 modal + 2 checkbox 必勾 | 后端校验 sign 请求必带 disclaimerAck=true |
| R-7 Injection | 拖拽时**本地预检**（格式 / 大小） | 后端 Security Gate 同步扫描（**只存 hash**） |
| R-9 HITL | 批量逐份二次确认 | 后端 Review 状态机禁止 in_progress → completed |
| R-10 批量 UI 隔离 | 单文件 / 批量切换布局完全不同 | 后端 API 路径不混用 |
| 文档 hash | 终签前前端计算并比对 | 后端 sign 校验 hashOfDocument == upload hash |
| 文件大小 / 数量 | 拖拽区限制前置可见 | 后端 422 reject |

### 3.3 前端本地状态（**不持久化**）

> 前端**只**持有"当前会话的视图态"，不持有业务数据所有权。**所有**业务对象（Document / Review / RiskItem 等）的真值在后端。

| 本地状态 | 用途 | 何时清空 |
|---|---|---|
| 当前路由 | 页面跳转 | 页面切换 |
| 当前 Persona / 登录态 | UI 权限 | 登出 |
| SSE 订阅状态 | P-03 / P-04 / P-05 实时进度 | 页面卸载 / 任务终止 |
| 表单暂存 | 上传页 / 终签页 / Playbook 编辑 | 提交成功 / 取消 |
| 模态框开合 | 弹窗渲染 | 关闭 |
| 折叠 / 展开 | 列表项 / Trace 树 | 切换 |
| 过滤 / 排序 / 搜索 | 列表 UI | 路由变更 |

### 3.4 前端**不做**的事（**明确禁止**）

- ❌ 不持久化业务数据（不写 localStorage / IndexedDB / cookie 存 RiskItem 等）
- ❌ 不做状态机合法迁移的**真**校验（前端只 UX 拦截，最终真防御在后端）
- ❌ 不调用 LLM / 不写 AgentStep / 不调用任何 Agent 工具
- ❌ 不读 .env / 不持任何密钥
- ❌ 不实现签章算法（数字签由后端 Sign Service 生成）
- ❌ 不实现导出文件生成（PDF / Word / Excel / JSON 都由后端生成）

---

## 4. 后端职责清单（明确"后端做什么"）

### 4.1 业务逻辑层

| 后端职责 | 具体内容 | 来源 |
|---|---|---|
| 状态机持有 + 迁移校验 | Document / Review / RiskItem / Playbook 4 个状态机 + 禁止迁移清单 | 04 §3 + 03 §4.2 |
| 异步任务编排 | 上传 / 解析 / 审核 / 批量 / 导出 | 04 §6.1 微服务边界 |
| 跨会话恢复 | 状态机持久化在服务端 + 用户次日登录横幅 | 04 T2 §3.3 |
| 重试语义 | 解析失败重试 = 同一 fileRef + 新 ParseAttempt；审核失败重试 = 同一 Review + 新 AgentStep 序列 | 04 T1 §A.5 + T2 §3.2 |
| Agent Step 执行 | OCR / 段落 / 表格 / 元数据 / 规则匹配 / 风险打分 / 引用核对 | 04 T1+T2 时序图 |
| LLM 调用 + Tool Use | LangGraph 编排 + 4 步解析 Agent + 审查 Agent | 03 §5.1 + 02 §4.1 借鉴 |

### 4.2 数据持久化层

> 13 个核心实体（来自 03 §7.3）+ 6 个新增（来自 04 §6.2）= **19 个实体**全部归后端。
> 前端**只**读"展示所需的字段"——具体 schema 见 07_数据模型阶段。

| 后端职责 | 实体 | 前端访问方式 |
|---|---|---|
| 持久化所有业务对象真值 | 19 个核心实体（见 §5 实体-前端字段映射） | API GET / POST |
| 唯一持久化 AuditTrace | AuditTrace / AgentStep / SignatureRecord | API GET（只读） |
| 唯一持久化扫描报告 | SecurityScanReport | API GET（含 hash，不含原文） |
| 持久化 Playbook 版本历史 | PlaybookVersion | API GET |
| 持久化通知 | Notification | SSE 推送 + API GET |

### 4.3 防御层（**真防御**——后端是真权威）

> 03 §6.1 + 04 §5 的 10 条规则在**后端**必须有"真校验"（不依赖前端）。

| 规则 | 后端校验位置 | 失败行为 |
|---|---|---|
| R-1 强制引用 | `POST /risk-items` 校验每个 RiskItem 必带 Citation | 422 + 错误码 E_CITATION_REQUIRED |
| R-2 三色分离 | `severity` 字段 enum 校验（LOW / MEDIUM / HIGH） | 422 |
| R-3 必留 AuditTrace | AgentStep 写入**不可变** + 任何 ReviewAction 必写 trace span | 500 + 错误码 E_TRACE_WRITE_FAILED |
| R-4 Accept 三步 | Accept API 校验：RiskItem.status == viewed + 必带 signature + disclaimerAck | 422 |
| R-5 opt-out 默认 | opt-in 字段默认 false + opt-in=true 必须 approver 字段 | 422 |
| R-6 签章红线 | `POST /reviews/{id}/sign` 校验 disclaimerAck=true + hashOfDocument 匹配 | 422 |
| R-7 Injection 防御 | 上传后**同步**过 Security Gate；只存 hash | 文件被拒 + 报告 |
| R-8 Playbook 版本锁 | Review 创建时锁定 PlaybookVersion；published 版本只读 | 422 + 错误码 E_PLAYBOOK_LOCKED |
| R-9 HITL 不可绕过 | Review 状态机禁止 in_progress → completed（必须经 awaiting_human） | 422 + 错误码 E_HITL_REQUIRED |
| R-10 批量 UI 隔离 | 批量 / 单份 API 路径不混用；批量 Accept 强制逐份二次确认 | 422 |

### 4.4 通知 / 推送层

| 后端职责 | 内容 |
|---|---|
| 通知触发 | HITL 触发 / 解析完成 / 审核失败 / 终签完成 / SLA 警告 / 系统通知 |
| 通知渠道 | 邮件 / 站内信 / 钉钉 / 企微（用户配置选 N 个） |
| SSE / WebSocket 推送 | P-03 / P-04 / P-05 实时进度 + LLM call 可下钻 |
| 心跳 | 5s 一次 SSE heartbeat（来自 04 T2 §4.1） |

---

## 5. 数据流（**哪些数据由后端提供展示**）

> 前端展示 = 后端 GET 的字段子集。下表列出"每个页面的展示数据来自哪些 API"——具体 schema 见 08 阶段。

### 5.1 P-01 首页 / Dashboard

| 展示数据 | 来源 API（建议） | 后端实体 |
|---|---|---|
| 待办数（HIGH / MED / LOW） | `GET /api/v1/reviews?status=awaiting_human&groupBy=severity` | Review / RiskItem |
| 通知数 | `GET /api/v1/notifications?unread=true` | Notification |
| 最近活动 | `GET /api/v1/reviews?recent=true&limit=10` | Review |

### 5.2 P-02 上传页

| 展示数据 | 来源 API | 后端实体 |
|---|---|---|
| Playbook 列表 | `GET /api/v1/playbooks?status=published` | Playbook |
| 历史合同（去重） | `GET /api/v1/documents?recent=true&limit=20` | Document |
| 文件元信息（前端预检） | 客户端计算（sha256 / 大小 / MIME） | — |

### 5.3 P-03 / P-04 解析进度页

| 展示数据 | 来源 | 后端实体 |
|---|---|---|
| 4 步 stepper 状态 | SSE: `GET /api/v1/documents/{id}/parse-status` | ParseAttempt |
| 整体进度 | 同上 | ParseAttempt |
| OCR 置信度 | 同上 | Clause.confidence |
| 实时日志 | 同上 | AgentStep（type=parse_ocr 等） |
| 详细 trace（开发者视图） | `GET /api/v1/documents/{id}/trace` | AgentStep |

### 5.4 P-05 审核中页

| 展示数据 | 来源 | 后端实体 |
|---|---|---|
| 步骤时间线 | SSE: `GET /api/v1/reviews/{id}` | AgentStep |
| 心跳 | 同上（SSE 5s 一次） | — |
| 已识别计数（红/黄/绿） | `GET /api/v1/reviews/{id}/risk-items?groupBy=severity` | RiskItem |
| LLM call 可下钻 | `GET /api/v1/reviews/{id}/trace` | AgentStep |

### 5.5 P-06 失败聚合页

| 展示数据 | 来源 | 后端实体 |
|---|---|---|
| Portfolio 表格 | `GET /api/v1/batches/{id}/reviews` | Review |
| 失败明细（错误码 + 上次成功步骤） | `GET /api/v1/reviews/{id}/failure-detail` | Review + AgentStep |
| Trace 链接 | `GET /api/v1/reviews/{id}/trace` | AgentStep |

### 5.6 P-07 Issue 列表页

| 展示数据 | 来源 | 后端实体 |
|---|---|---|
| Issue 列表 | `GET /api/v1/reviews/{rid}/risk-items?sort=severity` | RiskItem |
| Rule Logic（懒加载） | `GET /api/v1/risk-items/{riid}/rule-logic` | RuleLogic |
| 原文（带 citation） | `GET /api/v1/documents/{did}/clauses?cite={ciid}` | Clause + Citation |
| Playbook 版本 | `GET /api/v1/reviews/{rid}/playbook-version` | PlaybookVersion |
| SLA 倒计时 | `GET /api/v1/reviews/{rid}/sla` | Review（计算字段） |

### 5.7 P-08 终签页

| 展示数据 | 来源 | 后端实体 |
|---|---|---|
| Review 摘要 | `GET /api/v1/reviews/{rid}/summary` | Review + RiskItem |
| Agent 步骤 | `GET /api/v1/reviews/{rid}/trace` | AgentStep |
| 文档 hash（与上传时一致） | `GET /api/v1/documents/{did}/hash` | Document |
| AI 责任豁免声明（前端模板） | 客户端静态文本 | — |

### 5.8 P-09 Playbook 管理页

| 展示数据 | 来源 | 后端实体 |
|---|---|---|
| Playbook 列表 | `GET /api/v1/playbooks?status=published,draft` | Playbook |
| 版本历史 | `GET /api/v1/playbooks/{id}/versions` | PlaybookVersion |
| 规则列表 | `GET /api/v1/playbooks/{id}/rules` | Rule |
| 命中率 | `GET /api/v1/playbooks/{id}/stats` | 统计视图 |

### 5.9 P-10 审计导出页

| 展示数据 | 来源 | 后端实体 |
|---|---|---|
| Review 列表 | `GET /api/v1/reviews?status=completed&dateRange=...` | Review |
| 导出任务进度 | SSE 或轮询 `GET /api/v1/exports/{id}` | ExportTask |

### 5.10 P-11 历史合同列表

| 展示数据 | 来源 | 后端实体 |
|---|---|---|
| 文档列表 | `GET /api/v1/documents?status=parsed,completed&...` | Document |

### 5.11 P-12 通知中心

| 展示数据 | 来源 | 后端实体 |
|---|---|---|
| 通知列表 | `GET /api/v1/notifications` | Notification |
| 通知推送 | SSE: `GET /api/v1/notifications/stream` | Notification |

---

## 6. 操作流（**哪些操作流程必须由前端发起**）

> "前端发起" = 用户点击 / 拖拽 / 选 checkbox / 输入文字 → 前端组装请求 → 调 API → 后端处理 → 响应。
> **不发起** = 内部定时任务 / 后台服务自动处理 / SSE 推送 / 异步任务自动恢复。

### 6.1 全部 12 个交互（按 04 §5 顺序）

| # | 交互 | 触发 | 前端发起什么 | 后端响应什么 |
|---|---|---|---|---|
| **I-01** | 上传 + 解析 happy path | P-02 拖拽 + Playbook 选 + 提交 | `POST /api/v1/documents` | 202 + parseJobId + SSE 推送 |
| **I-02** | 解析失败重试 | P-03 / P-04 失败行 → [重试] | `POST /api/v1/documents/{id}/parse-retry` | 202 + 新 ParseAttempt |
| **I-03** | 审核中实时进度 | P-05 加载 | SSE 订阅 `GET /api/v1/reviews/{id}` | 持续 push 进度 |
| **I-04** | HITL 触发 | P-07 加载时检测到 High | — （后端自动通知） | 邮件 / IM 推送 |
| **I-05** | Issue Accept 三步 | P-07 → [Accept] | `POST /api/v1/risk-items/{riid}/review-actions {type: accept, signature, disclaimerAck}` | 200 + ReviewAction 落库 + AuditTrace |
| **I-06** | Issue Edit + diff | P-07 → [Edit] | `POST /api/v1/risk-items/{riid}/review-actions {type: edit, editedText, annotation, diffHash}` | 200 + edited RiskItem |
| **I-07** | Issue Reclassify | P-07 → [Reclassify] | `POST /api/v1/risk-items/{riid}/review-actions {type: reclassify, from, to, reason}` | 200 + reclassified RiskItem |
| **I-08** | 批量 Accept | P-07 批量视图 | 逐份 `POST /api/v1/risk-items/{riid}/review-actions` | 逐份 200 + AuditTrace |
| **I-09** | 终签 + 责任声明 | P-08 全部 closed | `POST /api/v1/reviews/{rid}/sign {method, signatureBlob, hashOfDocument, disclaimerAck}` | 200 + SignatureRecord + 触发导出 |
| **I-10** | 跨会话恢复 | 用户次日登录 | `GET /api/v1/reviews?yesterday=true` | 横幅"昨日 X/N 完成" |
| **I-11** | Prompt Injection 防御 | P-02 / P-07 触发 | `POST /api/v1/security/scan` | 拒绝 + 报告 |
| **I-12** | AuditTrace 回放 | 任意页脚 ⓘ Trace | `GET /api/v1/reviews/{id}/trace` | 完整 trace span 树 |

### 6.2 前端**必须**发起的"非交互"操作

| 触发 | 操作 | 备注 |
|---|---|---|
| 页面加载 | `GET /api/v1/...` 拉取数据 | 所有页面 |
| 路由切换 | 同上 | 切换时拉新数据 |
| SSE 心跳超时 | 重连 | 5s 心跳超时 → 重连（**不轮询**） |
| 表单提交 | `POST /api/v1/...` | 所有弹窗 |
| 上传完成 | `POST /api/v1/documents` 后跳解析页 | 跳 P-03 / P-04 |
| 解析完成 | SSE push 状态变更 → 跳 Issue 列表 | 自动跳转 |
| 终签完成 | 触发 `POST /api/v1/exports` | 异步导出 |

### 6.3 前端**不**发起的（后端内部处理）

| 操作 | 触发方 |
|---|---|
| AuditTrace 自动写入 | 每个 Agent 步骤 |
| Notification 推送 | 后端 Notification Service |
| 跨会话恢复的状态重计算 | 后端定时任务 |
| 解析 / 审核的失败重试 | 后端 Retry 机制（指数退避） |
| 律师超时升级（24h→48h aborted） | 后端定时任务 |
| Playbook 命中率统计 | 后端定时聚合 |

---

## 7. 错误码映射（UI ↔ Backend）

> 30+ 错误码的统一分类（来自 04 §6.3）。前端显示"白话说明 + 恢复路径"，后端返回"业务码 + 内部码"。

### 7.1 错误码分类（前端按类显示不同 UI）

| 类别 | HTTP | 错误码前缀 | 前端 UI | 例子 |
|---|---|---|---|---|
| **客户端输入错误** | 4xx | `E_VALIDATION_*` / `E_FILE_*` | 红色 toast + 行内提示 | E_FILE_TOO_LARGE / E_FORMAT_UNSUPPORTED |
| **权限错误** | 4xx | `E_PERM_*` | 模态框 "请联系管理员" | E_PERM_PLAYBOOK_LOCKED |
| **状态机非法迁移** | 4xx | `E_STATE_*` | 模态框 "操作不允许" + 跳正确页 | E_STATE_HITL_REQUIRED |
| **资源不存在** | 4xx | `E_NOT_FOUND_*` | 404 页面 | E_NOT_FOUND_DOCUMENT |
| **业务错误（重试可恢复）** | 5xx | `E_AGENT_*` / `E_LLM_*` / `E_PARSE_*` | 失败聚合 + 恢复路径三件套 | E_LLM_TIMEOUT / E_PARSE_OCR_UNREADABLE |
| **业务错误（不可恢复）** | 5xx | `E_INJECTION_DETECTED` / `E_QUARANTINED` | 模态框 "已被拒绝并留底" | E_PROMPT_INJECTION_DETECTED |
| **服务端内部错误** | 5xx | `E_INTERNAL_*` | 模态框 "请联系支持" + 请求 ID | E_INTERNAL_TRACE_WRITE_FAILED |

### 7.2 错误码清单（来自 04 §6.3 + 03 R-3）

**T1（12 种）**：
- E_FILE_TOO_LARGE / E_FORMAT_UNSUPPORTED
- E_VIRUS_DETECTED / E_PROMPT_INJECTION_DETECTED（**只存 hash**）
- E_OCR_CONFIDENCE_TOO_LOW（**前端确认**）
- E_PARSE_OCR_UNREADABLE / E_PARSE_TABLE_CORRUPTED / E_PARSE_TIMEOUT
- E_UPLOAD_INTERRUPTED（**断点续传**） / E_BATCH_PARTIAL_FAILURE
- E_USER_CANCELLED / E_DUPLICATE_SHA256

**T2（9 种）**：
- E_LLM_TIMEOUT / E_TOOL_FAILED / E_PARSE_AGENT_SECONDARY_FAILED
- E_NETWORK_3RD_PARTY / E_DATA_INCONSISTENT
- E_QUOTA_EXHAUSTED / E_PROMPT_INJECTION_DETECTED（**二次检测**）
- E_USER_CANCELLED / E_LAWYER_HITL_TIMEOUT

**T3（9 种）**：
- E_LAWYER_OFFLINE_24H / E_UNDO_WINDOW_EXPIRED
- E_MULTI_LAWYER_REJECTED / E_CROSS_PARTY_EDIT
- E_RECLASSIFY_REVERTED / E_AGENT_RESCORE_TRIGGERED
- E_PROMPT_INJECTION_IN_DIALOG / E_PLAYBOOK_VERSION_OUTDATED
- E_FINAL_SIGN_DISAGREEMENT

**合计 30 种错误码**——前端按 7.1 类别显示 UI；后端按 03 / 04 既有定义返回（具体 schema 见 08 阶段）。

---

## 8. 共享类型（前后端一致）

> 前后端需要"说得一样话"的枚举 / 字段命名。**09 + 10 阶段必须严格遵守**。

### 8.1 状态机枚举

```yaml
# Document 状态（5 态 + 2 终态扩展）
DocumentStatus:
  pending
  parsing
  parsed
  reviewing
  completed
  rejected
  injection_detected      # 终态
  quarantined              # 终态
  parsing_failed           # 可重试 → pending
  cancelled                # 终态

# Review 状态（5 态）
ReviewStatus:
  created
  in_progress
  awaiting_human
  completed
  aborted
  revoked                  # 客户撤回 [终态]

# RiskItem 状态（6 态）
RiskItemStatus:
  open
  viewed
  accepted
  rejected
  edited
  commented
  reclassified

# Playbook 版本状态（3 态）
PlaybookStatus:
  draft
  published
  deprecated
```

### 8.2 Severity 枚举

```yaml
Severity:
  low      # 绿
  medium   # 黄（缺失 / 待审）
  high     # 红（风险）
```

### 8.3 ReviewAction 枚举

```yaml
ReviewActionType:
  accept
  reject
  edit
  comment
  reclassify
  undo                     # 30s 撤销
```

### 8.4 AgentStepType 枚举

```yaml
AgentStepType:
  parse_ocr
  parse_segment
  parse_table
  parse_meta
  review_rule_match
  review_risk_score
  redline
  cite
  verdict
  safety_violation          # R-7 命中
  rescore                   # 编辑后重评分
```

### 8.5 DocumentUpload 枚举

```yaml
DocumentUploadType:
  drag
  click
  email
  api
  word_addin
```

### 8.6 ExportFormat 枚举

```yaml
ExportFormat:
  pdf
  word
  excel
  json
```

### 8.7 SignatureMethod 枚举

```yaml
SignatureMethod:
  platform_digital
  third_party_ca            # 法大大 / e签宝
  # handwritten_scan        # MVP 不做
```

---

## 9. 状态管理边界（前端 vs 后端状态）

### 9.1 后端状态（**真相源**）

| 状态类型 | 实体 | 持久化 |
|---|---|---|
| 业务对象状态 | Document / Review / RiskItem / Playbook | DB |
| 业务对象真值 | 所有 19 个核心实体 | DB |
| 异步任务状态 | ParseAttempt / ReviewQueue / ExportTask | DB + Queue |
| 通知 | Notification | DB |
| AuditTrace | AuditTrace / AgentStep / SignatureRecord | **不可变** |
| Playbook 版本 | PlaybookVersion | DB（只读） |
| 跨会话状态 | Review.status / Document.status | DB |

### 9.2 前端状态（**视图态**——刷新即丢）

| 状态类型 | 内容 | 备注 |
|---|---|---|
| 路由 | 当前 URL | 路由管理 |
| 登录态 | Token / Persona | Cookie + localStorage（**仅 token**） |
| 表单 | 上传 / 终签 / Playbook 编辑 | 提交即清 |
| 模态框 | 9 个弹窗的开合 | 关闭即丢 |
| 折叠 | 列表项 / Trace 树 | 切换即变 |
| 过滤 / 排序 / 搜索 | 列表 UI | 路由变即重置 |
| SSE 订阅 | P-03 / P-04 / P-05 实时进度 | 页面卸载即关 |

### 9.3 **不**在前端持久化的（明确禁止）

- ❌ 业务对象（Document / Review / RiskItem / Playbook / AuditTrace）
- ❌ 终签签字 / 责任声明 ACK
- ❌ R-7 扫描报告原文（**只存 hash 在后端**）
- ❌ 任何 R-3 必留的 trace 数据
- ❌ Playbook 版本快照（Review 锁版本在后端）

---

## 10. 验收清单

### 10.1 前端对齐（与本规范 + frontend_design_spec 一致）

- [ ] 12 个一级页面 + 9 个弹窗全部实现
- [ ] R-1~R-10 全部在前端落地（10/10）—— 至少 5 条必须前端拦截（R-5 / R-6 / R-7 / R-9 / R-10）
- [ ] 4 种状态机在前端可视化（Document / Review / RiskItem / Playbook）
- [ ] 4 个角色（P-A / P-B / P-C / P-D）权限区分
- [ ] 6 个 UC 全部可走通
- [ ] 批量 / 单份 UI 严格隔离
- [ ] **不**写业务数据到 localStorage / IndexedDB / cookie（除 token）

### 10.2 后端对齐（与本规范 + 03 / 04 一致）

- [ ] 12 个微服务 / 模块全部实现
- [ ] 4 个状态机由后端持有 + 禁止迁移清单全部在校验层拒绝
- [ ] 19 个核心实体全部持久化
- [ ] AuditTrace 不可变日志 + 任何 ReviewAction 必写 trace
- [ ] R-1~R-10 全部在后端真校验（**不依赖前端**）
- [ ] 30+ 错误码全部按 7.1 类别返回
- [ ] SSE 推送心跳 5s 一次
- [ ] 跨会话恢复（状态机持久化在服务端）

### 10.3 前后端对齐（本规范独有）

- [ ] 共享枚举（§8）严格一致——前后端命名 / 取值完全相同
- [ ] 错误码表（§7）一一对应
- [ ] 数据流（§5）每个展示字段都对应一个具体 GET
- [ ] 操作流（§6）每个交互都对应一个具体 POST
- [ ] 前端**不**持任何业务数据所有权
- [ ] 后端**真**防御 + 前端**UX 拦截**（双重落地）

---

## 11. 收口声明

- 本文档**不引入新事实**——所有职责划分 / 数据流 / 操作流可追溯到 03 / 04 的具体结论。
- 本文档**不写代码 / 不绑技术栈**——具体 HTTP 框架、数据库、消息队列由 06 架构阶段决定。
- 本文档**不写 API schema**（见 08）/ **不写数据模型**（见 07）——本规范只规定"哪些数据归谁、哪些操作归谁"。
- 本文档对应 [CLAUDE.md](../../CLAUDE.md) 13 分层中的 **`06_系统架构设计` 子模块 — 前后端边界**。
- 本文档与 [frontend_design_spec-v1.0.md](./frontend_design_spec-v1.0.md) **配套使用**——前者讲"页面 / 组件 / 跳转"，后者讲"职责 / 数据流 / 操作流"。
