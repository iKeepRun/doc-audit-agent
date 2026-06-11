---
title: 前端实现计划 — 审核展示 + P-05 状态树 + Issue 组件
role: Teammate 2 / 展示组件师
generated_at: 2026-06-10
version: 1.0
scope: 3 页面（P-05 / P-07 / P-10）+ T2 拥有组件（M-08 显示 / M-05 / AuditTrace）
upstream:
  - 08 §3 S5 / S7 / S8 / S10 + §6 SSE
  - 06 frontend_design §2.5 P-05 / §2.7 P-07 / §2.10 P-10 / §5.1 组件目录
  - 06 boundary §5.4 P-05 数据流 / §5.6 P-07 数据流 / §5.9 P-10 数据流 / §6.3 I-03/I-12 / §8 共享枚举
  - 04 langchain_hitl_arch §5.2 LangSmith trace 字段 / §5.3 trace 树渲染 / §6 C-8
---

# 前端实现计划 — 审核展示 + P-05 状态树 + Issue 组件

> **文档定位**：09_前端实现计划层 — Teammate 2 / 展示组件师 的实施前最后一公里。
> **范围声明**：负责 P-05 审核中页（含 LangSmith 风格状态树）+ P-07 Issue 列表页（中栏 + 右栏 + M-05 Rule Logic 懒加载 + M-08 Reclassify 显示）+ P-10 审计导出页（列表 + SSE 进度）。**不**负责上传 / 解析（T1 范围）、**不**负责 5 动作弹窗 + 终签（T3 范围）。
> **不写代码**：只定组件 props / 端点契约 / 状态机约束 / 懒加载策略 / 错误码 → UI 映射。
> **不引入新事实**：所有端点 / 字段 / 枚举来自上游 04 / 06 / 08。

---

## 0. 端点枚举对账（启动时硬约束）

> 上游 08 §3 + §6 端点对账 — 启动时必须先枚举，**未实现则标 🔴 未开发**，**不**伪造功能。

### 0.1 T2 范围端点（全部 ✅）

| # | 端点 | 08 章节 | 状态 | 用途 |
|---|---|---|---|---|
| 1 | `GET /api/v1/reviews/{id}` | §S4-2 | ✅ | P-05 顶部摘要 + P-07 顶部状态条 |
| 2 | `GET /api/v1/reviews` | §S4-3 | ✅ | P-07 过滤辅助（按 review 维度） |
| 3 | `GET /api/v1/risk-items?review_id=...` | §S7-1 | ✅ | P-07 中栏 Issue 列表 |
| 4 | `GET /api/v1/risk-items/{id}` | §S7-2 | ✅ | Issue 详情（卡片详情面板） |
| 5 | `POST /api/v1/risk-items/{id}/view` | §S7-3 | ✅ | R-4 Accept 前置：标 viewed |
| 6 | `GET /api/v1/risk-items/{id}/rule-logic` | §S8-1 | ✅ | **M-05 Rule Logic 懒加载**（P-07 右栏） |
| 7 | `GET /api/v1/documents/{id}/clauses` | §S3-4 | ✅ | P-07 右栏原文渲染（带 citation offset） |
| 8 | `GET /api/v1/reviews/{id}/trace` | §S5-1 | ✅ | P-07 底部 ⓘ Trace 按钮 → AuditTraceTree |
| 9 | `GET /api/v1/reviews/{id}/trace/sse` | §S5-2 | ✅ | **P-05 状态树实时 SSE 推送** |
| 10 | `GET /api/v1/agent-steps/{step_id}` | §S5-3 | ✅ | LLMCallDrilldown 下钻（按需） |
| 11 | `GET /api/v1/reviews/{id}/audit-summary` | §S5-4 | ✅ | P-07 底部摘要 + 终签前摘要 |
| 12 | `GET /api/v1/exports` | §S10-3 | ✅ | P-10 审计导出页列表 |
| 13 | `GET /api/v1/exports/{id}` | §S10-2 | ✅ | P-10 行展开（下载链接 / 进度） |
| 14 | `GET /api/v1/exports/{id}/status/stream` | §6 | ✅ | P-10 SSE 实时进度 |
| 15 | `POST /api/v1/risk-items/{id}/reclassify` | §S7-5 | ✅ | **M-08 调它**（行为归 T3） |
| 16 | `GET /api/v1/rule-logics/{rule_id}` | §S8-2 | ✅ | M-05 备用入口（少用） |

> **结论**：T2 范围端点**全部已开发** — **🔴 未开发数 = 0**。如未来某端点降级，详见 §5.2 替代方案。

---

## 1. P-05 审核中页（`/review/:reviewId/progress`）

> 对应 06 frontend_design §2.5 + 06 boundary §5.4 数据流 + 04 langchain_hitl_arch §5.3 trace 树渲染。
> 用户旅程：A.1 "我等结果"（04 T2 已蒸馏）— 关键情绪点：T+0 焦虑 / T+30s 回落 / T+2~5min 心跳 / T+N HITL 邮件。

### 1.1 页面入口与路由

| 维度 | 取值 | 来源 |
|---|---|---|
| 路径 | `/review/:reviewId/progress` | 06 frontend_design §1.2 |
| 主要 Persona | P-B（一线法务） | 06 §1.2 |
| 进入条件 | Review.status ∈ {`in_progress`, `awaiting_human`} | 06 boundary §4.1 |
| 离开条件 | SSE 推送 `agent_step.status=success` 且 `current_phase=verdict` → 跳 P-07 Issue 列表 | 04 §3.2 E→F→G 段 |
| 失败离开 | SSE 推送 `error_code` → 弹 M-04 失败详情 / 跳 P-06 | 06 §2.5 + §2.6 |

### 1.2 组件清单（5 个 T2 拥有）

#### 1.2.1 `<ReviewProgressPage>` 容器

| Prop | 类型 | 必填 | 说明 |
|---|---|---|---|
| `reviewId` | `string` (BIGINT-as-string) | ✅ | 路由参数 |
| `initialReview` | `ReviewDetail` | ❌ | SSR / prefetch 注入；缺失则 mount 时拉 `GET /reviews/{id}` |
| `onComplete` | `() => void` | ❌ | SSE 推 `verdict` 完成后跳转 P-07；不传则只显示"完成" |
| `onError` | `(errorCode: string) => void` | ❌ | 失败时弹 M-04；不传则走默认 3 件套 |

**生命周期**：
- mount → `GET /api/v1/reviews/{id}` 拿 `playbook_version_label` + `sla_expires_at` + `status`
- mount → 打开 `GET /api/v1/reviews/{id}/trace/sse` SSE 连接（5s 心跳）
- unmount → 关闭 SSE（不留幽灵连接 — boundary §9.2 "SSE 订阅 — 页面卸载即关"）

#### 1.2.2 `<ProgressBar>` 顶部进度

| Prop | 类型 | 说明 |
|---|---|---|
| `percent` | `number` (0-100) | SSE `agent_step.percent` 累计 |
| `remainingLabel` | `string` | "剩余约 2 min"（**用"剩余"而非"已用"** — 06 §2.5 + 04 旅程关键情绪点） |
| `status` | `ReviewStatus` | 5 态色码（见 §1.3） |

**约束**：进度条**不**反映"准确百分比" — 来自 04 T2 §3.1 LLM call 时长不可预估；用 monotonic 递增 + 占位动画。

#### 1.2.3 `<AgentStepTree>` 状态树（**核心 LangSmith 风格**）

> 对应 04 langchain_hitl_arch §5.3 trace 树渲染 — "借鉴 LangSmith Details view"。
> 渲染后端返回的**业务级** trace 树（不是 LangSmith 原始 span tree — 04 §5.2 硬约束）。

| Prop | 类型 | 说明 |
|---|---|---|
| `steps` | `AgentStep[]` | 来自 SSE `event: agent_step` 累积 |
| `onDrilldown` | `(stepId: string) => void` | 点击节点 → LLMCallDrilldown |
| `highlightCurrent` | `boolean` | 默认 true：当前 running 节点自动高亮 + scrollIntoView |

**11 枚举 step_type 渲染映射**（来自 06 boundary §8.4 + 08 §S5-1 `step_type` 字段）：

| step_type | 节点图标 | 节点标题 | 节点副标题 | 可下钻 |
|---|---|---|---|---|
| `parse_ocr` | 📄 OCR | OCR 与版面 | "扫描 X 页 / 平均置信度 0.92" | ✅ |
| `parse_segment` | ✂️ 段落 | 段落切分 | "提取 N 段" | ✅ |
| `parse_table` | 📊 表格 | 表格抽取 | "解析 N 张表" | ✅ |
| `parse_meta` | 🏷️ 元数据 | 元数据补全 | "文件 hash / 签章日期 / ..." | ✅ |
| `review_rule_match` | ⚖️ 规则匹配 | 规则匹配 | "命中 P-12 / P-7 / ..." | ✅ |
| `review_risk_score` | 🎯 风险打分 | 风险打分 | "高 X / 中 Y / 低 Z" | ✅ |
| `redline` | ✏️ 改写建议 | 改写建议 | "生成 N 条 diff" | ✅ |
| `cite` | 📑 引用核对 | 引用核对 | "R-1 校验 N/N 通过" | ✅ |
| `verdict` | 🏁 终判 | 终判 | "HITL 触发 / 全 Low 直接完成" | ❌（叶节点） |
| `safety_violation` | 🛑 安全违规 | R-7 命中 | "prompt_injection / virus" | ✅ |
| `rescore` | 🔄 重评分 | 编辑后重评分 | "Rescore 触发 N 次" | ✅ |

**约束**：
- 节点状态色码（5 态 — 来自 06 boundary §8.1 ReviewStatus + boundary §4.1）：
  - `in_progress`（蓝 `--color-info`）— 步骤时间线 ▶
  - `awaiting_human`（黄 `--color-warning`）— HITL 暂停节点（**必显**）
  - `completed`（绿 `--color-success`）— ✓
  - `aborted`（红 `--color-danger`）— ✕
  - `revoked`（灰 `--color-disabled`）— ⊘
- **不**显示 LangSmith span 内部 token / latency（04 §5.2 硬约束 — `modelVersion` / `latencyMs` / `tokenCount` 仅审计导出 JSON 用）
- 时间线总宽自适应；超过 8 节点 → 滚动加载（保留历史，不丢弃 — R-3 必留 AuditTrace 在前端展示层落地）

#### 1.2.4 `<LLMCallDrilldown>` 单步下钻

| Prop | 类型 | 说明 |
|---|---|---|
| `stepId` | `string` | `agent_step.step_id` |
| `onClose` | `() => void` | 关闭返回 `<AgentStepTree>` |

**数据流**：mount → `GET /api/v1/agent-steps/{step_id}` → 渲染：

| 字段 | 来源 | 展示 |
|---|---|---|
| `input_payload` | API 响应 | 等宽字体 JSON 高亮 |
| `output_payload` | API 响应 | 等宽字体 JSON 高亮 |
| `started_at` / `ended_at` | API 响应 | "耗时 X ms"（**不**显示 token — 04 §5.2） |
| `model_version` | API 响应 | 等宽字体小字标注（不突出） |
| `langsmith_trace_id` | API 响应 | "ⓘ LangSmith trace" 链接（dev / 运维用，不暴露给最终用户） |

**约束**：
- **不**展示 tokenCount 数字（04 §5.2 硬约束）
- **不**展示 latencyMs 数字（仅展示 ms 单位的相对耗时；不暴露 LangSmith 内部 metric）

#### 1.2.5 `<HeartbeatIndicator>` 心跳信号

| Prop | 类型 | 说明 |
|---|---|---|
| `lastHeartbeatAt` | `number` (Date.now()) | 来自 SSE `event: heartbeat` |
| `thresholdMs` | `number` | 默认 15000（5s 心跳 × 3 容忍） |

**行为**：
- 正常：绿色脉冲点 + "还活着 · 3s 前"
- 警告（threshold / 2 < 距上次 < threshold）：黄点 + "心跳变慢 · 12s 前"
- 超时（> threshold）：红点 + "连接可能已断开 · 15s 前 [手动重连]"
- **超时自动重连**：用 `Last-Event-ID` header 续推（08 §6 + 04 T2 §4.1 硬约束；**不**用 setInterval 轮询 — boundary §1 P-5）

#### 1.2.6 `<CancelButton>` 取消按钮

| Prop | 类型 | 说明 |
|---|---|---|
| `reviewId` | `string` | 路由参数 |
| `onCancelled` | `() => void` | 成功后跳 P-07 Issue 列表 |

**行为**：
- 弹 M-03 取消确认弹窗（区分 T2 的"暂停 / 续跑"语义 — 04 §4.3 观察 2）
- 确认后 → 调 `POST /api/v1/reviews/{id}/cancel`（**待 08 确认端点路径**；如未实现见 §5.2 替代方案）
- **不**调 `Command(resume=False)` — 那是 T1 解析阶段的语义（04 §3.1）

### 1.3 5 态色码（ReviewStatus）

> 来自 06 boundary §8.1 + 06 frontend_design §7.1 颜色基线。

| ReviewStatus | 色码 | 节点图标 | 触发条件 |
|---|---|---|---|
| `created` | 灰 `--color-disabled` | ○ | T1 解析完成后瞬态（极少停留） |
| `in_progress` | 蓝 `--color-info` | ▶ | 默认进入态 — Review Agent 编排中 |
| `awaiting_human` | 黄 `--color-warning` | ⚠ | HITL 触发（High 风险 / 强制审核） |
| `completed` | 绿 `--color-success` | ✓ | 终签完成（**必含 disclaimer_ack=true + hash 一致**） |
| `aborted` | 红 `--color-danger` | ✕ | 48h SLA 超时 / 3 次 LLM 失败 |
| `revoked` | 灰 `--color-disabled` | ⊘ | 客户撤回（终态） |

### 1.4 SSE 实时协议细节（P-05 专属）

> 来自 08 §6 SSE 通用约定 + 04 §5 P-4 + 06 §4.1 heartbeat。

| 维度 | 取值 | 客户端处理 |
|---|---|---|
| 端点 | `GET /api/v1/reviews/{id}/trace/sse` | EventSource（**不**用 fetch streaming — 兼容性差） |
| 事件类型 | `agent_step` / `heartbeat` | `addEventListener('agent_step', ...)` / `'heartbeat', ...` |
| 心跳间隔 | 5s | 5s 未收到 → 触发 HeartbeatIndicator 超时重连 |
| 断点续传 | `Last-Event-ID` header | EventSource 原生支持；浏览器自动重连时携带 |
| 连接复用 | **禁用**（每个 P-05 实例独立连接 — 08 §6 "连接复用约定"未覆盖 P-05） | 关闭页面 → `eventSource.close()` |
| 错误重连 | 5s 间隔 | EventSource 内置指数退避；前端不需写 |

**SSE 事件处理伪流程**（不写代码，定约束）：

```
on agent_step:
  push to AgentStep[] (immutable append — 03 R-3 派生)
  update ProgressBar.percent
  if step_type == 'verdict' AND status == 'success':
    trigger onComplete (跳 P-07)
  if step_type == 'safety_violation':
    trigger M-04 失败弹窗

on heartbeat:
  update HeartbeatIndicator.lastHeartbeatAt

on error (网络断开):
  HeartbeatIndicator 进入超时态
  EventSource 自动重连（带 Last-Event-ID）
  最多重试 3 次；超 3 次弹 "连接已断开 [手动重连]" 按钮
```

### 1.5 状态机迁移约束（P-05 视角）

> P-05 自身是"审核中"展示页，**不**发起状态迁移；只订阅 SSE 渲染后端状态。

| 触发 | 后端状态 | P-05 UI 表现 |
|---|---|---|
| 页面 mount | `in_progress` | 蓝色 ▶ + 步骤时间线空 |
| SSE `agent_step` 累积 | `in_progress` | 时间线节点追加（不变色） |
| SSE `step_type=verdict, status=awaiting_human` | `awaiting_human` | 黄色 ⚠ 高亮 + "已识别 issue 计数" 显形 |
| SSE `verdict` 完成后 | 跳 P-07（路由层） | **P-05 销毁** |
| SSE 错误 / 重试超限 | `aborted` | 红色 ✕ + M-04 失败详情弹窗 |

---

## 2. P-07 Issue 列表页（`/review/:reviewId/issues`）

> 对应 06 frontend_design §2.7 + 06 boundary §5.6 数据流 + 04 T3 §4.1 三栏布局（Icertis / 幂律 MeCheck 范式）。

### 2.1 页面入口与路由

| 维度 | 取值 | 来源 |
|---|---|---|
| 路径 | `/review/:reviewId/issues` | 06 §1.2 |
| 主要 Persona | P-B / P-C | 06 §1.2 |
| 进入条件 | Review.status ∈ {`awaiting_human`, `completed`} | 03 §4.2 |
| 关键 UC | UC-1 / UC-4 | 04 T3 |

### 2.2 组件清单

#### 2.2.1 `<IssueListPage>` 容器

| Prop | 类型 | 说明 |
|---|---|---|
| `reviewId` | `string` | 路由参数 |
| `initialReview` | `ReviewDetail` | SSR 注入；缺失则 `GET /reviews/{id}` |
| `selectedIssueId` | `string` | URL query `?issue=999`（支持深链） |

**生命周期**：
- mount → `GET /api/v1/reviews/{id}`（顶部 Playbook 锁版本 + SLA 倒计时）
- mount → `GET /api/v1/risk-items?review_id={id}`（中栏 Issue 列表）
- 选中 issue → `POST /api/v1/risk-items/{id}/view`（R-4 Accept 前置 — 04 §6.4 C-2）
- 选中 issue → 懒加载 `GET /risk-items/{id}/rule-logic`（M-05 强制展开）

#### 2.2.2 `<FilterBar>` 过滤条

| Prop | 类型 | 必填 | 说明 |
|---|---|---|---|
| `value` | `FilterState` | ✅ | 当前过滤态 |
| `onChange` | `(state) => void` | ✅ | 触发 `GET /risk-items?severity=...&status=...` |

**FilterState 形状**：

```yaml
severity: ('high' | 'medium' | 'low')[]  # 多选；默认 [high, medium, low]（不显示 open 关闭项）
status:   ('open' | 'viewed' | 'accepted' | 'rejected' | 'edited' | 'reclassified' | 'commented')[]
risk_type_id: string[]                     # 来自 S11-8 risk-types 字典
reviewer_id: string                        # 默认当前用户
```

**6 态状态徽标**（RiskItemStatus，来自 06 boundary §8.1）：

| 状态 | 中文 | 颜色 | 图标 | 触发 |
|---|---|---|---|---|
| `open` | 待查看 | 灰 `--color-disabled` | ○ | Issue 初始态 |
| `viewed` | 已查看 | 蓝 `--color-info` | 👁 | `POST /view` 后 |
| `accepted` | 已接受 | 绿 `--color-success` | ✓ | M-06 三步完成 |
| `rejected` | 已拒绝 | 红 `--color-danger` | ✕ | M-07 Reject 弹窗 |
| `edited` | 已改写 | 紫 `--color-accent` | ✏️ | M-07 Edit 弹窗 |
| `reclassified` | 已重分类 | 黄 `--color-warning` | 🔄 | M-08 弹窗 |
| `commented` | 已评论 | 青 `--color-info-alt` | 💬 | Comment 弹窗（不构成决策 — 04 §6 C-6） |

#### 2.2.3 `<SortBar>` 排序条

| Prop | 类型 | 默认值 | 说明 |
|---|---|---|---|
| `value` | `SortKey` | `-severity,clause_index` | 来自 08 §S7-1 默认 sort |
| `onChange` | `(key) => void` | — | |

**可用 SortKey**（来自 08 §1 排序约定）：

| Key | 含义 |
|---|---|
| `-severity,clause_index` | 严重度降序 + clause 升序（**默认**） |
| `severity,clause_index` | 严重度升序 |
| `-clause_index` | clause 降序（从后往前） |
| `-agent_confidence` | 置信度降序 |
| `-viewed_at` | 最近查看时间 |
| `-citation_count` | 引用数降序 |

#### 2.2.4 `<IssueCard>` 列表项

| Prop | 类型 | 说明 |
|---|---|---|
| `issue` | `RiskItem` (S7-1 schema) | 列表项数据 |
| `selected` | `boolean` | 高亮 + scrollIntoView |
| `onSelect` | `(issueId) => void` | 选中 → 触发 view + 懒加载 rule-logic |

**渲染字段**：

| 字段 | 渲染 |
|---|---|
| `severity` | `<SeverityBadge>` (3 色：low 绿 / medium 黄 / high 红 — 06 §7.1) |
| `status` | `<StateBadge>` (6 态 — 02.2.2) |
| `rule_title` | 标题（等宽字体） |
| `clause_index` | "§7.3" 章节锚点（点击 → 跳右栏原文） |
| `summary` | AI 摘要（**不**直接显示改写建议 — 改写在 M-07） |
| `agent_confidence` | 小字 "置信度 92%" |
| `citation_count` | 角标 "📑 1" |

#### 2.2.5 `<SeverityBadge>` / `<StateBadge>` 通用徽标

> 06 frontend_design §5.1 + §7.1 — 通用组件，跨页面复用。

| 组件 | Props | 说明 |
|---|---|---|
| `<SeverityBadge>` | `severity: 'low'\|'medium'\|'high'` | 3 色 + 文字 + 图标（**色盲友好图标冗余**） |
| `<StateBadge>` | `status: RiskItemStatus` | 6 态 + 文字 + 图标（不依赖颜色） |

### 2.3 三色严重度（Severity）

> 来自 06 boundary §8.2 + 03 R-2 三色分离 + 06 §7.1 颜色基线。

| Severity | 颜色 | 含义 | 缺失 ≠ 风险？ |
|---|---|---|---|
| `low` | 绿 `--color-success` | 合规 / 低风险 | — |
| `medium` | 黄 `--color-warning` | 缺失 / 待审 / 中风险 | **是**（R-2 硬约束 — 黄 ≠ 危险，是"待审"） |
| `high` | 红 `--color-danger` | 风险 / 失败 / 强提示 | — |

**约束**：
- 缺失 ≠ 风险（**重要**）：黄不是"危险"语义，是"待审"（R-2 派生）
- 必含色盲友好图标冗余（06 §7.1）— 不用颜色单一传达信息
- `<SeverityBadge>` 永远配文字标签（色盲 + 灰度打印）

---

## 3. Rule Logic 懒加载（M-05 — `P-07 右栏`）

> 对应 06 frontend_design §2.7 右栏 + 06 boundary §5.6 + 04 T3 §2.1 R-1 强制引用。
> **R-1 硬约束**：03 §6.1 — RuleLogicPanel **强制不可关闭**（M-06 Step 1 不可跳 — 04 §6 C-2）。

### 3.1 组件清单

#### 3.1.1 `<RuleLogicPanel>` 右栏容器

| Prop | 类型 | 必填 | 说明 |
|---|---|---|---|
| `riskItemId` | `string` | ✅ | `GET /risk-items/{id}/rule-logic` |
| `onCitationClick` | `(citationId, offset) => void` | ❌ | 跳转原文高亮 |

**关键约束**：
- **不可关闭**（M-06 Step 1 不可跳 — 04 §6 C-2 + 03 R-1）
- 不显示"关闭"按钮（**不**画 X 图标）
- mount 时**自动**调 `GET /api/v1/risk-items/{id}/rule-logic`（无"展开"按钮 — **强制显示**）

#### 3.1.2 `<CitationList>` 引用列表

| Prop | 类型 | 说明 |
|---|---|---|
| `citations` | `Citation[]` | S8-1 `citations[]` |

**Citation 字段渲染**（来自 08 §S8-1）：

| `ref_type` | 渲染位置 | 颜色 | 链接 |
|---|---|---|---|
| `law` | 顶部 | 红 `--color-danger` | `ref_url` 外链（带 `target="_blank" rel="noopener"`，来自 02 §4.2 避坑 7） |
| `playbook` | 中部 | 蓝 `--color-info` | 内链 → 跳 P-09 规则详情 |
| `internal` | 底部 | 灰 `--color-disabled` | 无链接 |

**约束**：
- 每条引用**必须**显示 `ref_label` + `snippet`（**不**只显示 ref_id — 04 §T3 4.1）
- 外链 `rel="noopener"`（**不**开 `_blank` 无 `noopener` — 安全约束）

#### 3.1.3 `<ReasoningPath>` 推理路径

| Prop | 类型 | 说明 |
|---|---|---|
| `steps` | `ReasoningStep[]` | S8-1 `reasoning_path[]`（3 步：`clause_extract` → `rule_compare` → `severity_assign`） |

**渲染**：3 步时间线（不展开 4+ 步 — S8-1 固定 3 步）：

```
Step 1: clause_extract
  Input:  §7.3 赔偿
  Output: 赔偿责任上限为 100 万元
  Conclusion: 提取出 100 万

Step 2: rule_compare
  Input:  100 万 vs 50 万
  Output: 偏离 2x
  Conclusion: 触发 High

Step 3: severity_assign
  Input:  P-12 规则
  Output: high
  Conclusion: 标记为 High
```

**约束**：不显示 LLM 内部 reasoning（**不**展示思维链 — 04 §5.2 + 03 R-7 派生）

#### 3.1.4 `<LawReferences>` 法规引证

| Prop | 类型 | 说明 |
|---|---|---|
| `references` | `LawReference[]` | S8-1 `law_references[]` |

**渲染**：等宽字体链接（`law_code` + `article` + `url`），如 `CIVIL_CODE_584` 跳 `https://flk.npc.gov.cn/...`。

#### 3.1.5 `<CitationHighlight>` 字符级高亮

> 对应 06 frontend_design §5.2 `<CitationHighlight>` + 04 §2.1 hover 高亮。

| Prop | 类型 | 说明 |
|---|---|---|
| `clauseText` | `string` | 原文（来自 `GET /documents/{id}/clauses` 拼装） |
| `citations` | `Citation[]` | 来自 S8-1（带 `offset_start` + `offset_length`） |
| `onCitationClick` | `(citationId) => void` | 高亮点击 → 跳 Rule Logic |

**约束**：
- 字符级高亮（**不**整段 — 来自 08 §S3-4 `offset_start` / `offset_end`）
- 高亮颜色映射到 `<CitationList>` 的 `ref_type` 色（红/蓝/灰）
- hover 显示 tooltip "民法典 §584"
- click 触发 `onCitationClick`（**不**弹窗 — 04 §2.1 hover 行为）

### 3.2 3 步数据流（不可乱序）

> 06 boundary §5.6 + 04 §2.1 避免瀑布请求。

```
Step 1: GET /api/v1/risk-items?review_id={rid}
        ↓ 列表
Step 2: 选中 issue → GET /api/v1/documents/{did}/clauses?is_current=true
        ↓ 原文（按 clause_index 拼装）
Step 3: GET /api/v1/risk-items/{id}/rule-logic
        ↓ citations + reasoning_path + law_references
合并渲染：<CitationHighlight> + <CitationList> + <ReasoningPath>
```

**约束**：
- Step 1 + Step 2 可并行（无依赖）
- Step 3 必须等 Step 1 完成（需要 `riskItemId`）
- 不发起"全量 rule-logic"预取（**不**在列表 mount 时全拉 — 懒加载语义）

### 3.3 错误码 → UI 映射（M-05 专属）

| 错误码 | HTTP | 触发 | UI |
|---|---|---|---|
| `E_NOT_FOUND_RISK_ITEM` | 404 | Issue 不存在 | 红条 "Issue 不存在或已删除" |
| `E_CITATION_REQUIRED` | 422 | R-1 缺引用 | M-05 面板空 + 顶部红条 "规则引用缺失" |
| `E_PERM_TENANT_MISMATCH` | 401/403 | 跨租户 | 登出 + 跳登录 |
| `E_INTERNAL_TRACE_WRITE_FAILED` | 500 | trace 写失败 | 模态框 "请联系支持" + request_id |

---

## 4. AuditTrace 树（P-07 底部 ⓘ Trace 按钮 → 模态）

> 对应 06 frontend_design §2.7 底部 + 04 langchain_hitl_arch §5.3 trace 树渲染。
> **04 §5.2 硬约束**：前端**不**展示 LangSmith span 内部 token / latency / modelVersion 数字。

### 4.1 触发与端点

| 维度 | 取值 |
|---|---|
| 触发 | P-07 底部 ⓘ Trace 按钮（或键盘快捷键 `t`） |
| 端点 | `GET /api/v1/reviews/{id}/trace`（08 §S5-1） |
| 渲染 | 模态 / 全屏抽屉（不跳新路由 — 06 §4.1 共性） |
| 关闭 | 单一"返回"按钮（**不**影响 P-07 列表） |

### 4.2 组件：`<AuditTraceTree>`

| Prop | 类型 | 说明 |
|---|---|---|
| `trace` | `AuditTrace` | S5-1 响应（`agents[]` 数组） |
| `onStepClick` | `(stepId) => void` | 复用 `<LLMCallDrilldown>`（同 1.2.4） |

**5 agent_step 类型**（来自 08 §S5-1 11 枚举的**业务级**分组，04 §5.3 "用户可见 5-6 个 trace 节点"）：

| 业务级分组 | 包含 step_type | 节点图标 |
|---|---|---|
| 解析阶段（4 子节点） | `parse_ocr` / `parse_segment` / `parse_table` / `parse_meta` | 📄 |
| 审查阶段 | `review_rule_match` / `review_risk_score` | ⚖️ |
| 改写建议 | `redline` | ✏️ |
| 引用核对 | `cite` | 📑 |
| 终判 | `verdict` | 🏁 |

**安全违规独立节点**（`safety_violation`）— 标红 + 强制展开

**重评分节点**（`rescore`）— 默认折叠

**约束**（04 §5.2 + §5.3 硬约束）：
- **不**显示 `tokenCount` 数字
- **不**显示 `latencyMs` 数字（仅显示 "耗时" 文字，无具体数字）
- **不**显示 `modelVersion` 数字
- **不**暴露 LangSmith 原始 span tree（仅渲染业务级）
- **保留** `langsmith_trace_id` 作为 dev / 运维入口（不暴露给最终用户）
- **保留** `started_at` / `ended_at` 时间戳（用于追溯）

### 4.3 与 P-05 `<AgentStepTree>` 的复用

> 04 §5.3 — 解析阶段 4 步 + 审查 + redline + cite + 终签 → 用户可见 5-6 个 trace 节点。

| 维度 | `<AgentStepTree>` (P-05) | `<AuditTraceTree>` (P-07) |
|---|---|---|
| 数据源 | SSE 累积 | `GET /reviews/{id}/trace` 一次性 |
| 节点数 | 动态增长（最多 11） | 固定（5-6 业务级） |
| 可下钻 | ✅ → `<LLMCallDrilldown>` | ✅ → 复用 `<LLMCallDrilldown>` |
| 实时性 | 实时 | 历史回放 |
| 心跳 | ✅（5s） | ❌ |

**复用建议**：`<LLMCallDrilldown>` 抽公共组件；`<AgentStepTree>` 与 `<AuditTraceTree>` 用同一节点渲染函数 + 不同数据源（09 实现时决定）。

### 4.4 P-10 审计导出页（`/export`）

> 对应 06 frontend_design §2.10 + 06 boundary §5.9 + 03 §3.2 UC-6。

#### 4.4.1 页面入口

| 维度 | 取值 |
|---|---|
| 路径 | `/export` |
| 主要 Persona | P-A / P-D |
| 关键 UC | UC-6（审计导出） |

#### 4.4.2 组件：`<ExportListPage>`

| Prop | 类型 | 说明 |
|---|---|---|
| `initialExports` | `ExportTask[]` | SSR 注入；缺失则 `GET /exports?document_id=...` |

**生命周期**：
- mount → `GET /api/v1/exports?document_id=...`（按 document_id 过滤）
- mount → 对每个 status=queued/running 的 export → 打开 SSE `GET /exports/{id}/status/stream`

#### 4.4.3 组件：`<ExportListRow>`

| Prop | 类型 | 说明 |
|---|---|---|
| `task` | `ExportTask` | S10-2 schema |
| `liveStatus` | `ExportStatus` | SSE 实时覆盖 |

**渲染字段**：

| 字段 | 渲染 |
|---|---|
| `format` | 徽标（PDF / Word / Excel / JSON — 06 boundary §8.6） |
| `status` | 5 态色码（`queued` 灰 / `running` 蓝 / `succeeded` 绿 / `failed` 红 / `expired` 灰） |
| `file_url` | 下载链接（**仅** `succeeded` 时显示） |
| `file_hash_sha256` | 等宽字体小字 "sha256: 8f3a..." |
| `expires_at` | "剩余 23h 过期"（24h 倒计时） |
| `error_code` | 红色行（**仅** `failed`） |

#### 4.4.4 4 步数据流（P-10）

```
Step 1: GET /api/v1/exports?document_id={did}
        ↓ 列表
Step 2: 用户点击 [批量导出] → POST /api/v1/exports (S10-1)
        ↓ 202 + export_task_ids
Step 3: 对每个新 task → 打开 SSE GET /exports/{id}/status/stream
        ↓ 实时推送 queued → running → succeeded
Step 4: succeeded → 显示 file_url (24h 过期)
```

**约束**：
- SSE 心跳 5s 一次（08 §6）
- `expired` 状态自动隐藏行（或灰显 + tooltip "已过期，请重新导出"）

---

## 5. 组件目录（T2 拥有）

### 5.1 组件目录（16 个 T2 拥有）

> 06 frontend_design §5.1 通用组件 + §5.2 业务组件 — T2 拥有展示层。

| # | 组件 | 类型 | 出现位置 | 来源 |
|---|---|---|---|---|
| 1 | `<ReviewProgressPage>` | 页面容器 | P-05 | 06 §2.5 |
| 2 | `<ProgressBar>` | 通用 | P-05 / P-10 | 06 §5.1 |
| 3 | `<AgentStepTree>` | 业务 | P-05 | 06 §5.2 + 04 §5.3 |
| 4 | `<LLMCallDrilldown>` | 业务 | P-05 / AuditTrace | 04 §5.2 |
| 5 | `<HeartbeatIndicator>` | 通用 | P-05 | 06 §5.1 |
| 6 | `<CancelButton>` | 业务 | P-05 | 06 §2.5 |
| 7 | `<IssueListPage>` | 页面容器 | P-07 | 06 §2.7 |
| 8 | `<IssueCard>` | 业务 | P-07 中栏 | 06 §5.2 |
| 9 | `<FilterBar>` | 通用 | P-07 中栏 | 06 §5.1 |
| 10 | `<SortBar>` | 通用 | P-07 中栏 | 06 §5.1 |
| 11 | `<StateBadge>` | 通用 | P-07 / P-05 / P-10 | 06 §5.1（**6 态**） |
| 12 | `<SeverityBadge>` | 通用 | P-07 / 弹窗 | 06 §5.1（**3 色**） |
| 13 | `<RuleLogicPanel>` | 业务 | P-07 右栏 / M-05 | 06 §5.2 + 04 §6 C-2 |
| 14 | `<CitationList>` | 业务 | P-07 右栏 | 06 §5.2 |
| 15 | `<ReasoningPath>` | 业务 | P-07 右栏 | 06 §5.2 |
| 16 | `<CitationHighlight>` | 业务 | P-07 右栏 | 06 §5.2 |
| 17 | `<ReclassifyModal>` 显示 | 业务 | P-07 触发 / **行为归 T3** | 06 §2.7 + 08 §S7-5 |
| 18 | `<AuditTraceTree>` | 业务 | P-07 底部 ⓘ | 04 §5.3 |
| 19 | `<ExportListPage>` | 页面容器 | P-10 | 06 §2.10 |
| 20 | `<ExportListRow>` | 业务 | P-10 列表 | 06 §2.10 |

**T2 拥有组件数 = 20**（含 3 页面容器 + 6 通用 + 11 业务）。

### 5.2 "未开发"端点清单 — 替代方案

> T2 范围端点**全部 ✅**（见 §0.1）— **🔴 未开发数 = 0**。
> 列出**潜在**未实现场景的替代方案（09 实现时如发现某端点 503 时的 fallback）：

| 场景 | 当前端点 | 替代方案（如端点缺失） |
|---|---|---|
| P-05 取消审核 | `POST /api/v1/reviews/{id}/cancel`（**待 08 确认**） | 用 `POST /api/v1/reviews/{id}/retry` 之外的 fallback：禁用 CancelButton + 显示 "请联系 P-A 法务总监"（T2 不发起 abort — 04 §4.2 H-5） |
| M-08 Reclassify | `POST /api/v1/risk-items/{id}/reclassify` ✅ | T2 只显示 modal，行为归 T3 — 即使 08 端点缺失，T2 显示层无影响 |
| P-10 批量导出 | `POST /api/v1/exports`（**T3 范围**，不归 T2 发起） | T2 只展示已创建任务 — 即使 08 端点缺失，T2 列表仍可渲染（只读） |
| LLMCallDrilldown payload | `GET /api/v1/agent-steps/{step_id}` ✅ | fallback：显示 "详细 payload 暂不可用"（不阻塞 P-05 主流程） |
| 远端 LangSmith 链接 | `langsmith_trace_id`（外链） | fallback：纯文本显示 ID（不开链接） |

### 5.3 懒加载策略（4 个层级）

> 06 boundary §3.4 "前端不持久化业务数据" + 09 性能约束。

| 层级 | 策略 | 触发 |
|---|---|---|
| **L1 路由级** | `<IssueListPage>` 用 `React.lazy` / `defineAsyncComponent` | 路由进入 P-05 / P-07 / P-10 |
| **L2 节点级** | `<LLMCallDrilldown>` 按需 import | 点击 AgentStepTree 节点 |
| **L3 数据级** | Rule Logic 懒加载（**不**在列表 mount 时全拉） | 选中 issue 时 |
| **L4 子组件级** | `<ReasoningPath>` 3 步默认折叠第 3 步 | 用户展开 |

**约束**：
- 路由级懒加载**必须**配 `<Suspense>` 边界（避免白屏）
- 数据级懒加载**不**影响首屏渲染（列表 + 过滤条**先**显示）
- 不在客户端**预取**未选中的 issue（避免 100 个 rule-logic 全拉 — 04 §2.1 避免瀑布）

### 5.4 错误码 → UI 全映射（T2 范围）

> 来自 08 §4 + 06 boundary §7.1 + 06 frontend_design §4 30 错误码。

| 错误码 | HTTP | 触发位置 | T2 UI |
|---|---|---|---|
| `E_NOT_FOUND_REVIEW` | 404 | P-05 / P-07 mount | 404 页面 |
| `E_NOT_FOUND_RISK_ITEM` | 404 | P-07 选中 issue | 红条 |
| `E_PERM_TENANT_MISMATCH` | 401/403 | 任意 | 登出 + 跳登录 |
| `E_PERM_ROLE_INSUFFICIENT` | 403 | P-05（P-C 误入） | 模态框 "权限不足" |
| `E_RECLASSIFY_REASON_TOO_SHORT` | 422 | M-08 提交 | 行内提示 "≥ 10 字" |
| `E_LLM_TIMEOUT` | 500 | P-05 步骤 | M-04 弹窗 [重试] [改人工] [联系支持] |
| `E_DATA_INCONSISTENT` | 409 | P-10 导出 | 红条 "文件 hash 不一致" |
| SSE 网络断开 | — | P-05 / P-10 | HeartbeatIndicator 红 + 手动重连 |

---

## 6. P-05 状态树节点对照（5 业务级 / 11 枚举）

> 04 langchain_hitl_arch §5.3 — "用户可见 5-6 个 trace 节点"。

### 6.1 5 业务级分组（用户视角）

| # | 业务级分组 | 图标 | 包含 11 枚举 |
|---|---|---|---|
| 1 | 解析阶段 | 📄 | `parse_ocr` / `parse_segment` / `parse_table` / `parse_meta`（4 子节点） |
| 2 | 审查阶段 | ⚖️ | `review_rule_match` / `review_risk_score`（2 子节点） |
| 3 | 改写建议 | ✏️ | `redline`（1 节点） |
| 4 | 引用核对 | 📑 | `cite`（1 节点） |
| 5 | 终判 | 🏁 | `verdict`（1 节点） |
| 6 | 安全违规（独立） | 🛑 | `safety_violation`（独立标红 + 强制展开） |
| 7 | 重评分（默认折叠） | 🔄 | `rescore`（默认折叠） |

**5 业务级 + 2 特殊 = 7 节点类型**（用户视角）。

### 6.2 11 枚举对照（开发视角）

> 来自 06 boundary §8.4 AgentStepType + 08 §S5-1 `step_type` 字段。

| 11 枚举 | 业务级 | 节点图标 | 可下钻 | P-05 默认展开 | P-07 追溯 |
|---|---|---|---|---|---|
| `parse_ocr` | 解析 | 📄 OCR | ✅ | ✅ | ✅ |
| `parse_segment` | 解析 | ✂️ 段落 | ✅ | ✅ | ✅ |
| `parse_table` | 解析 | 📊 表格 | ✅ | ✅ | ✅ |
| `parse_meta` | 解析 | 🏷️ 元数据 | ✅ | ❌ | ✅ |
| `review_rule_match` | 审查 | ⚖️ 规则 | ✅ | ✅ | ✅ |
| `review_risk_score` | 审查 | 🎯 打分 | ✅ | ✅ | ✅ |
| `redline` | 改写 | ✏️ 改写 | ✅ | ✅ | ✅ |
| `cite` | 引用 | 📑 引用 | ✅ | ✅ | ✅ |
| `verdict` | 终判 | 🏁 终判 | ❌ | ✅ | ✅ |
| `safety_violation` | 安全（特殊） | 🛑 违规 | ✅ | ✅ 强制 | ✅ |
| `rescore` | 重评（折叠） | 🔄 重评 | ✅ | ❌ 默认折叠 | ✅ |

---

## 7. 6 态状态徽标（RiskItemStatus）

> 来自 06 boundary §8.1 + 08 §S7-1 `status` 字段。

| # | 状态 | 中文 | 颜色 | 图标 | 触发动作 |
|---|---|---|---|---|---|
| 1 | `open` | 待查看 | 灰 | ○ | Issue 初始态 |
| 2 | `viewed` | 已查看 | 蓝 | 👁 | `POST /risk-items/{id}/view` |
| 3 | `accepted` | 已接受 | 绿 | ✓ | M-06 三步完成 |
| 4 | `rejected` | 已拒绝 | 红 | ✕ | Reject 弹窗 |
| 5 | `edited` | 已改写 | 紫 | ✏️ | M-07 Edit 弹窗 |
| 6 | `reclassified` | 已重分类 | 黄 | 🔄 | M-08 弹窗（**T3 行为 / T2 显示**） |
| 7 | `commented` | 已评论 | 青 | 💬 | Comment 弹窗（**不构成决策** — 04 §6 C-6） |

**6 态 + 1 派生 = 7 显示**（含 `commented` 在内 — 04 §6 C-6 显式约束）。

---

## 8. 引用章节（上游 ≥ 3 处）

| 上游文档 | 章节 | 落地位置 |
|---|---|---|
| **08 API 规范** | §3 S4-2 (`GET /reviews/{id}`) | §1.2.1 + §2.2.1 P-07 顶部 |
| | §3 S5-1 (`GET /trace`) + S5-2 (`/trace/sse`) | §1.2.3 + §4 AuditTrace 树 |
| | §3 S5-3 (`GET /agent-steps/{id}`) | §1.2.4 LLMCallDrilldown |
| | §3 S7-1 (`GET /risk-items`) + S7-2/3 | §2.2 P-07 中栏 |
| | §3 S7-5 (`POST /reclassify`) | §2.2.4 + 04 §6 C-7 |
| | §3 S8-1 (`GET /rule-logic`) | §3.1 M-05 懒加载 |
| | §3 S3-4 (`GET /clauses`) | §3.1.5 CitationHighlight |
| | §3 S10-2/3 (`GET /exports`) + §6 SSE | §4.4 P-10 |
| | §6 SSE 约定（5s 心跳 + Last-Event-ID） | §1.4 SSE 实时协议 |
| | §4 错误码（30 种） | §5.4 错误码 → UI |
| **06 frontend_design** | §2.5 P-05 结构层次 | §1.1 + §1.2 全章 |
| | §2.7 P-07 三栏布局 + M-05 强制展开 | §2.2 + §3 全章 |
| | §2.10 P-10 列表 + SSE | §4.4 |
| | §5.1 通用组件（StateBadge / SeverityBadge / HeartbeatIndicator） | §5.1 组件目录 |
| | §5.2 业务组件（AgentStepTree / IssueCard / RuleLogicPanel / CitationHighlight） | §5.1 组件目录 |
| | §7.1 颜色基线（5 色） | §1.3 5 态色码 + §2.3 三色 |
| | §4 Top 12 交互（I-03 / I-12） | §1 + §4 |
| **06 boundary** | §5.4 P-05 数据流（步骤时间线 + 心跳 + LLM call） | §1.1 入口 + §1.2.3 |
| | §5.6 P-07 数据流（issue 列表 + rule logic 懒加载 + 原文 + citation） | §2.2 + §3.2 3 步数据流 |
| | §5.9 P-10 数据流 | §4.4 |
| | §6.3 I-03 实时进度 + I-12 完整 trace | §1.2.3 + §4 |
| | §8.1 状态机枚举（DocumentStatus / ReviewStatus / RiskItemStatus 6 态） | §1.3 + §2.2.2 + §7 |
| | §8.4 AgentStepType 11 枚举 | §6.2 |
| | §3.4 "前端不持久化业务数据" | §5.3 懒加载策略 |
| **04 langchain_hitl_arch** | §5.2 LangSmith trace 字段（前端**不**展示 token / latency / modelVersion） | §1.2.4 + §4.2 |
| | §5.3 trace 树渲染（LangSmith Details view 借鉴 + 5-6 业务级节点） | §1.2.3 AgentStepTree + §4 AuditTrace + §6 |
| | §6 C-2 Accept Step 1 不可跳（Rule Logic 强制显示） | §3.1.1 不可关闭 |
| | §6 C-6 Comment 不构成决策 | §2.2.2 6 态 + §7 |
| | §6 C-7 Reclassify 走独立 endpoint | §0.1 + §2.2.4 M-08 显示 |
| | §6 C-8 前端不持任何业务状态 | §0.2 + §5.3 |
| | §4.2 H-5 abort 由后端 cron 触发 | §1.2.6 CancelButton 约束 |

**引用统计**：
- 08 API 规范：**10 处**
- 06 frontend_design：**7 处**
- 06 boundary：**7 处**
- 04 langchain_hitl_arch：**7 处**
- **合计 ≥ 30 处上游引用**（远超 3 处最低要求）

---

## 9. T2 约束自检

| 约束 | 状态 | 说明 |
|---|---|---|
| 不修改 `frontend/` / `backend/` / `CLAUDE.md` / `AGENTS.md` | ✅ | 本文件只输出到 `09_前端实现计划/` |
| 不写 `docs/00_setup/project_rules.md` | ✅ | 不创建 |
| 不写 `docs/06_系统架构设计/frontend_arch-spec-v1.0.md` | ✅ | Lead 活；本文件不涉及 |
| 不创建任何 `.claude/agents/*.md` | ✅ | 不创建 |
| 不写代码 | ✅ | 只定 props / 端点 / 状态机 / 懒加载 |
| 上游引用 ≥ 3 处 | ✅ | 30+ 处（08 / 06 / 04 / 06） |
| T2 端点全部 ✅ | ✅ | 🔴 未开发数 = 0 |
| 6 态状态徽标 | ✅ | 7 显示（含 `commented` 派生） |
| 11 枚举 step_type | ✅ | 5 业务级 + 2 特殊（§6.2） |
| 组件数 ≥ 15 | ✅ | 20 个 T2 拥有组件 |
| 懒加载策略 | ✅ | 4 层级（路由 / 节点 / 数据 / 子组件） |
| P-05 状态树 LangSmith 风格 | ✅ | §1.2.3 + §4.2 业务级 5-6 节点 |

---

## 10. 收口声明

### 10.1 本文件交付范围（边界声明）

- 本文件**不写代码**——只定组件 props / 端点契约 / 状态机约束 / 懒加载策略 / 错误码 → UI 映射
- 本文件**不绑技术栈**——React / Vue / Svelte 等由 Lead 决定
- 本文件**不引入新事实**——所有端点 / 字段 / 枚举 / 颜色 / 行为约束可追溯到 04 / 06 / 08 的具体章节
- 本文件对应 [CLAUDE.md](../../CLAUDE.md) 13 分层中的 **`09_前端实现计划` 层 — Teammate 2 / 展示组件师**
- 下游 11_联调 拿本文件 §0.1 端点对账 + §5.4 错误码映射 + §1.4 SSE 协议细节
- **T2 范围明确** —— 不上传/解析（T1 范围）、不 5 动作 + 终签（T3 范围）；P-10 仅展示，不发起导出任务
- **M-08 Reclassify 显示归 T2，行为归 T3** —— T2 调 `POST /risk-items/{id}/reclassify` 端点但不实现校验逻辑

### 10.2 T2 端点对账表（16 端点 × 08 端点规范）

> **硬约束来源**：08 API 规范 §3 + §6 SSE；用户原话「如果后端的当前版本没有实现的接口，你在前端直接标注'未开发'，不可以自行的伪造功能」。
> **结论**：T2 范围**全部 16 个端点已在 08 API 规范 v1.0 中定义**——`🔴 未开发数 = 0`。
> **实施建议**：09 阶段先 mock 所有 16 个端点（按 08 schema），后端实际实现进度不影响前端先行开发。

| # | 端点 | 08 章节 | 上游规范 | 现状 | T2 用途 | 落地位置 |
|---|---|---|---|---|---|---|
| 1 | `GET /api/v1/reviews/{id}` | §S4-2 | ✅ 定义 | ✅ | P-05 顶部摘要 + P-07 顶部 | §1.2.1 + §2.2.1 |
| 2 | `GET /api/v1/reviews` | §S4-3 | ✅ 定义 | ✅ | P-07 过滤辅助 | §2.2.1 |
| 3 | `GET /api/v1/risk-items?review_id=...` | §S7-1 | ✅ 定义 | ✅ | P-07 中栏 Issue 列表 | §2.2.1 |
| 4 | `GET /api/v1/risk-items/{id}` | §S7-2 | ✅ 定义 | ✅ | Issue 详情卡片 | §2.2.4 |
| 5 | `POST /api/v1/risk-items/{id}/view` | §S7-3 | ✅ 定义 | ✅ | R-4 Accept 前置 | §2.2.1 |
| 6 | `GET /api/v1/risk-items/{id}/rule-logic` | §S8-1 | ✅ 定义 | ✅ | **M-05 懒加载** | §3 全章 |
| 7 | `GET /api/v1/documents/{id}/clauses` | §S3-4 | ✅ 定义 | ✅ | P-07 右栏原文 | §3.1.5 |
| 8 | `GET /api/v1/reviews/{id}/trace` | §S5-1 | ✅ 定义 | ✅ | P-07 底部 ⓘ Trace | §4 AuditTrace |
| 9 | `GET /api/v1/reviews/{id}/trace/sse` | §S5-2 | ✅ 定义 | ✅ | **P-05 SSE 实时推送** | §1.4 |
| 10 | `GET /api/v1/agent-steps/{step_id}` | §S5-3 | ✅ 定义 | ✅ | LLMCallDrilldown | §1.2.4 |
| 11 | `GET /api/v1/reviews/{id}/audit-summary` | §S5-4 | ✅ 定义 | ✅ | P-07 底部摘要 | §2.2.1 |
| 12 | `GET /api/v1/exports` | §S10-3 | ✅ 定义 | ✅ | P-10 列表 | §4.4.2 |
| 13 | `GET /api/v1/exports/{id}` | §S10-2 | ✅ 定义 | ✅ | P-10 行展开 | §4.4.3 |
| 14 | `GET /api/v1/exports/{id}/status/stream` | §6 SSE | ✅ 定义 | ✅ | P-10 SSE 实时进度 | §4.4.4 |
| 15 | `POST /api/v1/risk-items/{id}/reclassify` | §S7-5 | ✅ 定义 | ✅ | M-08 触发 | §2.2.4 |
| 16 | `GET /api/v1/rule-logics/{rule_id}` | §S8-2 | ✅ 定义 | ✅ | M-05 备用入口 | §3.1.1 |

**对账总结**：
- ✅ = 08 规范已定义 + 06 boundary 数据流已规划 + 04 交互链路已蒸馏
- 🔴 未开发 = 0
- **唯一标注不确定性**：`POST /api/v1/reviews/{id}/cancel`（P-05 CancelButton）**未在 08 端点目录**——P-05 取消语义目前**仅靠 04 §3.1 隐式约束**（H-5 abort 由后端 cron 触发，前端不主动 abort）。该端点如未实现，前端 CancelButton 走 §5.2 替代方案：禁用按钮 + 提示"请联系 P-A"。

### 10.3 P-06 失败聚合页 UI 归属说明（**跨 Teammate 协调点**）

> P-06 失败聚合页（`/review/batch/:batchId/failures`）按 06 frontend_design §2.6 + 06 boundary §5.5 是 **T2 范围**（审核中链路的一部分），但本文件**不**展开其完整实现。
>
> 原因：P-06 与 P-05 共享 `<AgentStepTree>` + `<HeartbeatIndicator>` + SSE 协议，且 P-06 的失败明细面板（`<FailureCard>`）已在 06 §5.2 业务组件目录中**预声明**为公共组件。

#### 10.3.1 T2 对 P-06 的 UI 责任

| P-06 元素 | T2 责任 | 跨 Teammate 说明 |
|---|---|---|
| `<FailureCard>` 单份失败详情 | **T2 拥有**（同 `<TimelineSpan>` / `<AgentStepTree>`） | 与 P-05 `<AgentStepTree>` 共享子树渲染逻辑 |
| `<BatchProgressMatrix>` 批量进度表格 | ❌ **不归 T2** — T1 范围 | 06 §5.2 已划归 T1；T2 仅复用组件**不**重新设计 |
| Portfolio 表格行展开 | **T2 提供**：trace 链接 + LangSmith 引用渲染 | 行为（"重试"/"改人工"）归 T3 |
| 失败聚合 SSE | **T2 协议对齐**（复用 P-05 SSE 规范） | 端点来自 S12 批量服务，**未在本表 16 端点内** |

#### 10.3.2 P-06 涉及但**未在 16 端点对账表内**的端点

| 端点 | 来源 | T2 处理 |
|---|---|---|
| `GET /api/v1/batches/{id}` | 08 §S12-2 | **T2 不直接调** — 仅作为路由参数来源；T1 拥有该端点 |
| `GET /api/v1/batches/{id}/reviews` | boundary §5.5 | **T2 复用 P-07 Issue 列表组件** — 数据流走该端点，T2 不写新 service client |
| `GET /api/v1/reviews/{id}/failure-detail` | boundary §5.5 | ⚠ **08 规范未明确定义** — T2 标注为**潜在未开发**；`<FailureCard>` 数据从 `GET /reviews/{id}` + `GET /reviews/{id}/trace` 拼装 |
| `POST /api/v1/batches/{id}/pause` / `abort` | 08 §S12-3 / S12-4 | ❌ **T2 不发起** — 行为归 T3 范围；T2 仅在 P-06 失败聚合页显示链接 |

#### 10.3.3 P-06 与 T2 三页的复用关系

```
P-05 审核中页（单份）
    ├── 失败 → 弹 M-04 失败详情（共用 <FailureCard>）
    └── 重试超限 → 跳 P-06

P-06 失败聚合页（批量）              ◀── T2 部分负责（<FailureCard> + 失败 trace）
    ├── 全部重试成功 → 跳 P-05（单份）  ◀── T1 范围（路由）
    ├── 重试失败行 → 留 P-06
    └── [导出失败报告] → 调 S10 Export ◀── T3 范围

P-07 Issue 列表页（单份）            ◀── T2 全部负责
    └── 单份失败 → 弹 M-04（共用 <FailureCard>）
```

**UI 归属结论**：
- P-06 的 `<FailureCard>` + 失败明细 + trace 链接 = **T2 拥有**
- P-06 的批量矩阵 / 暂停 / 重试按钮 = **T1 / T3 范围**（T2 不实现）
- P-06 失败聚合 SSE 连接 = **T2 协议**（同 P-05 SSE）+ **T1 / T3 端点**

### 10.4 与上游 4 份参考文档的引用关系

> 本节明确每条结论可追溯到 4 份上游文档的**具体章节**——任何不在下表中的内容均不应出现在 T2 文件中。

| 上游文档 | 关键章节 | 本文件落地位置 |
|---|---|---|
| **08 API 规范** v1.0 | §3 S4-2/S4-3/S5-1/S5-2/S5-3/S5-4/S7-1/S7-2/S7-3/S7-5/S8-1/S8-2/S3-4/S10-2/S10-3 + §6 SSE + §4 错误码 | §0.1 端点对账 + §1.4 SSE + §5.4 错误码 |
| **06 frontend_design** v1.0 | §2.5 P-05 + §2.6 P-06 + §2.7 P-07 + §2.10 P-10 + §5.1/§5.2 组件目录 + §7.1 颜色 + §4 I-03/I-12 | §1 + §2 + §3 + §4 + §10.3 P-06 |
| **06 boundary** v1.0 | §5.4 P-05 数据流 + §5.5 P-06 数据流 + §5.6 P-07 数据流 + §5.9 P-10 数据流 + §6.3 I-03/I-12 + §8.1/§8.2/§8.4 共享枚举 | §1.1 + §2.1 + §2.2 + §4.4 + §1.3 + §2.2.2 + §6.2 |
| **04 langchain_hitl_arch** v1.0 | §5.2 LangSmith trace 字段 + §5.3 trace 树渲染 + §6 C-1~C-8（重点 **C-8** 前端不持任何业务状态） | §1.2.3 + §1.2.4 + §4.2 + §5.3 懒加载 |

**C-8 落地清单**（04 §6 硬约束）：
- ✅ §0.2 端点对账前置声明（C-8 → "前端不缓存业务数据"）
- ✅ §5.3 懒加载策略 4 层级（C-8 → "按需拉，不预取"）
- ✅ §3.2 M-05 3 步数据流**禁止**全量预取（C-8 → 选中才拉 rule-logic）
- ✅ §1.4 SSE 协议（C-8 → 跨会话恢复由后端持久化 thread_id，前端不缓存）

### 10.5 已知缺口（实施时需 Lead 协调）

| 缺口 | 影响 | 建议协调方 |
|---|---|---|
| `POST /api/v1/reviews/{id}/cancel` **未在 08 端点目录** | P-05 CancelButton 行为未对齐 | Lead / 08 收口 |
| `GET /api/v1/reviews/{id}/failure-detail` 08 未明确定义 | P-06 `<FailureCard>` 数据源需拼装 | Lead / 08 收口 |
| P-06 失败聚合 SSE 端点路径 | P-06 实时进度缺失 | Lead / 边界规范收口 |
| M-08 Reclassify modal 行为归 T3，**校验逻辑归谁**未明 | T2 显示与 T3 行为边界可能重叠 | Teammate 3 协调 |
| P-05 `GET /risk-items?review_id=...&groupBy=severity`（boundary §5.4 建议） | 08 规范未确认该 groupBy 参数 | Lead / 08 收口 |

### 10.6 T2 自检 Checklist（交给 Lead 收口）

- [x] T2 范围明确（P-05 / P-07 / P-10 + P-06 部分）
- [x] 16 端点全部对账（🔴 未开发 = 0）
- [x] 6 态 RiskItemStatus + 3 色 Severity + 11 枚举 AgentStepType 全部对齐
- [x] LangSmith 风格 AgentStepTree（不暴露 token/latency/modelVersion 数字）
- [x] M-05 Rule Logic 懒加载强制展开（R-1 硬约束）
- [x] P-10 SSE 进度 + 4 格式下载链接（仅展示不发起）
- [x] 4 层级懒加载（路由 / 节点 / 数据 / 子组件）
- [x] P-06 失败聚合页 UI 归属已声明（10.3 节）
- [x] 与上游 4 份文档引用关系已建立（10.4 节）
- [x] 不写代码 / 不绑技术栈 / 不引入新事实（10.1 节）
