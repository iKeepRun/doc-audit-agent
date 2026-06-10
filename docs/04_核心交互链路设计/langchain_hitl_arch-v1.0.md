---
title: LangChain HITL 架构专项 v1.0
role: Lead 蒸馏（**只取 HITL 专项**，非全架构汇总）
generated_at: 2026-06-10
version: 1.0
audience: 04 交互链路设计层 / 09 前端实现计划 / 跨层读者
inputs:
  - ../../06_系统架构设计/architecture-overview-v1.0.md（Teammate 1 后端总览）
  - ../../06_系统架构设计/adr-0001-langchain-hitl-workflow-v1.0.md（Teammate 2 HITL ADR）
  - ../../03_业务问题建模/problem-statement-20260610.md §4.2 / §6.1
  - ./interaction_summary.md
  - ./teammate3_human_approval.md
scope: 只蒸馏"HITL 专项架构对 04 交互链路的影响"；不重复 T1 后端总览；不重复 T2 ADR 全集
---

# LangChain HITL 架构专项 v1.0

> **本文件定位**：04 交互链路设计层需要一份"HITL 形态对前端 / 交互设计的影响清单"——这**不**是 T2 ADR 的全文复制，而是从 T1 + T2 中**蒸馏**出 04 真正需要的硬约束。
>
> **目标读者**：
> - 04 后续阶段（如果还有）需要核对交互设计与 HITL 架构是否对齐
> - 09 前端实现计划需要"前端必须遵守的 HITL 约束"
> - 10 后端实现计划需要"HITL 模块的具体边界"
>
> **不写**：完整后端总览（看 T1）/ 完整 ADR（看 T2）/ API schema（08）/ 表结构（07）/ 代码。

---

## 1. 调研范围回顾（HITL 专项）

> 本节强调"为什么 04 需要一份 HITL 专项蒸馏"——不写 T1/T2 已经写过的内容。

| 维度 | T1 后端总览 | T2 HITL ADR | 本文件 |
|---|---|---|---|
| 12 微服务模块划分 | ✅ | ⚪ | ⚪ |
| NFR / 部署 / 跨层访问 | ✅ | ⚪ | ⚪ |
| 20 条未来 ADR 索引 | ✅ | ⚪ | ⚪ |
| HITL 模式（LangGraph interrupt） | ⚪ | ✅ | **蒸馏"对 04 的影响"** |
| 多 Agent 编排 | ✅（12 服务） | ✅（subagent + supervisor） | **蒸馏"子图 + namespace 隔离"** |
| 持久化策略 | ✅（Postgres 选型） | ✅（PostgresSaver） | **蒸馏"thread_id 模板"** |
| 状态机 ↔ thread 映射 | ⚪ | ✅（4.3 节） | **蒸馏为可查表** |
| LangSmith trace | ✅（§3.5 AU-7） | ✅（§4.5） | **蒸馏"前端可见的 trace 字段"** |
| **前端必须遵守的 HITL 约束** | ❌ | ⚪（只描述 ADR） | ✅ |

→ 本文件 = T1 + T2 之上**对 04 的硬约束蒸馏**，**不**是综合汇总。

---

## 2. HITL 架构核心决策摘要（蒸馏自 T2 ADR-0001）

> T2 ADR 的关键决策"对 04 意味着什么"——04 只需知道"前端要如何配合"。

### 2.1 5 个核心 HITL 决策

| # | 决策 | 对 04 的影响 | 04 必须遵守 |
|---|---|---|---|
| **D-1** | 用 LangGraph `interrupt()` + `Command(resume=...)` 实现决策点暂停与恢复 | 前端 Accept 三步必须**通过** `Command(resume=...)` 注入决策；前端的"暂停 / 续跑"按钮也走这个 API | 决策 payload schema 严格对齐 LangChain 4 类型 |
| **D-2** | 多 Agent 编排用 **supervisor + subagent**（4 个：parse / review / redline / cite） | 前端**不直接**调 subagent；前端只通过 Issue / Review 服务的 API 拿到已编排好的结果 | Issue 列表的"已识别 issue"已由 supervisor 排序好，**前端不能自排** |
| **D-3** | Document / Review 用独立 `thread_id`；**RiskItem 不独立 thread** | 同一次 Accept 三步必须用同一个 review_id 的 `Command(resume=...)`；不能"分多次 invoke" | 一个 review 一个 `Command(resume=...)` 调用 |
| **D-4** | checkpointer 选型：dev `InMemorySaver` / staging + prod `AsyncPostgresSaver` | 前端**无感知**；后端选型；前端只需知道"跨会话恢复"是后端责任 | 跨会话恢复由后端持久化 thread_id 状态；前端只需 GET 拉"昨日任务" |
| **D-5** | 可观测性用 LangSmith trace + 自定义 anonymizer | 前端的"查看完整 trace"按钮调用 `GET /api/v1/reviews/{id}/trace` | 前端 trace 树渲染 = LangSmith span tree（04 已借鉴 §4.1） |

### 2.2 LangChain 4 种决策类型 ↔ 04 T3 5 种动作的严格映射

> T2 §4.2.1 给了完整映射表；这里是**对 04 的精简版**（前端必须懂）。

| 04 T3 动作 | LangChain 决策类型 | 04 UI 上的实现 |
|---|---|---|
| **Accept** | `approve` | 三步弹窗（Step 1/2/3 强制）→ 后端 `Command(resume={type: "approve", signature, disclaimer_ack})` |
| **Edit** | `edit` | Edit modal + diff 视图（02 §4.2 避坑 7：全量显示）→ `decisions[0].type = "edit"` + `edited_action.args = {editedText, annotation}` |
| **Reject** | `reject` | Reject modal（理由必填）→ `decisions[0].type = "reject"` + `message` |
| **Comment** | `respond` | Comment 模态 → `decisions[0].type = "respond"` + `message`；**注意** Comment 在 LangChain 语义是"tool result 返回"，**不**构成最终决策 |
| **Reclassify** | **不经过 interrupt** | 走独立 endpoint `POST /risk-items/{id}/reclassify`；是 RiskItem 元数据修改，不属于"对 tool call 决策" |

**对 04 的硬约束**：
- Accept 三步弹窗**不可拆分**为 3 个独立 API 调用；必须**一个 `Command(resume=...)`** 包含 `signature` + `disclaimer_ack`
- Comment 按钮在 UI 上**禁止**显示"已生效 / 决策完成"措辞——LangChain 语义上 comment 不构成决策
- Reclassify 在 UI 上是**独立按钮** + **独立 modal**，不能混入 Accept 三步流程

---

## 3. HITL 在 3 段链路的具体落点（蒸馏自 T1 12 微服务 + T2 HITL 决策）

> 把 T1 的 12 微服务 + T2 的 HITL 机制**对齐到 04 已有的 3 段交互链路**。

### 3.1 T1 段（HITL 触发点之一：解析阶段的暂停 / 续跑）

| 04 T1 链路节点 | T1 12 微服务中的对应 | HITL 行为 | 04 UI 表现 |
|---|---|---|---|
| 用户拖拽上传 | ① Upload Service | 无 HITL | — |
| 安全检查 | ② Security Gate | R-7 命中 → 强制 `injection_detected` 终态 | 红色模态框（不可关） |
| 解析 4 步 | ③ Parse Agent | 4 步是 supervisor 编排的 subagent 串；**用户行为"取消"= `Command(resume=False)`** | 解析进度页的 [取消] 按钮 |
| 解析完成 → parsed | ③ Parse Agent | 写 AuditTrace + LangSmith span | 跳 P-07 Issue 列表 |

**对 04 的硬约束**：
- 解析阶段的"取消"按钮 → 后端 `Command(resume=False)` 走 `cancelled` 终态；**不是** abort retry
- 解析阶段的"暂停"按钮（MVP 不实现，但 UI 留位）→ checkpointer 持久化 thread_id 状态，**续跑**用同 thread_id

### 3.2 T2 段（审核中：HITL 的主要触发点）

| 04 T2 链路节点 | T1 12 微服务中的对应 | HITL 行为 | 04 UI 表现 |
|---|---|---|---|
| 审核中页面 | ④ Review Agent | 4 subagent（parse / review / redline / cite）串 | 步骤时间线 + LLM call 可下钻 |
| **触发 HITL**（检测到 High 风险） | ④ Review Agent → `interrupt()` | 写 AuditTrace + 状态机进入 `awaiting_human` | 通知中心红点 + P-05 / P-07 入口 |
| 失败重试 | ④ Review Agent | 指数退避；max_attempts=3 → `aborted` | 失败聚合页（行=Review） |
| 跨会话恢复 | ④ / ⑫ Batch Service | 同 thread_id + `Command(resume=...)` | 横幅"昨日 X/N 完成" |

**对 04 的硬约束**：
- 审核中页面**不**应该有"参与 Agent 内部"的按钮（违反 04 §4.3 观察 1"人在审核阶段的价值是看 / 决策"）
- 失败重试按钮调 `POST /api/v1/reviews/{id}/retry`；**不**重新调 `Command(resume=...)`（那是用户决策用的）
- 跨会话恢复 = 后端持久化 thread_id 状态；前端不持任何状态

### 3.3 T3 段（人工审批：HITL 决策点的密集触发）

| 04 T3 链路节点 | T1 12 微服务中的对应 | HITL 行为 | 04 UI 表现 |
|---|---|---|---|
| 律师登录 → Issue 列表 | ⑦ Issue Service | 拉 RiskItem 列表（已由 supervisor 排序） | P-07 三栏布局 |
| 5 种动作触发 | ⑦ + ⑧ Rule Logic | 走 `Command(resume=...)` 注入决策 | M-06 / M-07 / M-08 |
| **Accept 三步** | ⑦ Issue Service | `Command(resume={type: "approve", signature, disclaimer_ack})` | M-06 弹窗（Step 1/2/3） |
| 终签 | ⑨ Sign Service | 校验 `disclaimerAck=true` + `hashOfDocument` 匹配 | M-09 全屏 modal（不可关） |
| 终签后导出 | ⑩ Export Service | 异步生成 4 格式 | P-10 / 下载链接 |

**对 04 的硬约束**（**最关键**）：
- Accept 三步弹窗（M-06）必须**一个 API 调用**完成三步（不能拆 3 次）
- 终签页（M-09）**不可关闭**；R-6 必勾 2 checkbox + 文档 hash 校验
- Reclassify 走独立 endpoint，不能进 Accept 流程

---

## 4. 状态机 ↔ checkpointer thread_id 映射表

> 蒸馏自 T2 §4.3 + T1 §2.1 + 03 §4.2。
> 04 真正需要的可查表（不是 T2 的决策推导过程）。

### 4.1 顶层映射

| 03 状态机 | LangGraph `thread_id` 模板 | 持久化范围 | 04 何时关心 |
|---|---|---|---|
| **Document** | `"doc-{document_id}"` | 整个上传→解析生命周期 | 上传时新建；终签后保留 |
| **Review** | `"review-{review_id}"` | 整个审核会话；HITL 中断时持久化 | Accept 三步 / 终签时**必须用同一个** |
| **RiskItem** | **不独立 thread_id** | 写入 Review 主图的 state 字段 | Accept 时**通过** review_id 提交 |

### 4.2 关键含义（对 04 的硬约束）

| # | 含义 | 04 必须遵守 |
|---|---|---|
| **H-1** | **同一次 Accept 三步 = 同一个 `Command(resume=...)` 调用** | 前端不能在 Step 1 / Step 2 / Step 3 各调一次 API；必须合成一个 resume payload |
| **H-2** | **跨页面的 HITL 决策**（如 Accept 后切到别的页面再回来）**继续用同一 review_id** | 前端路由切走再回来时，**不能**重新 invoke；用 `get_state` 拿现有状态 |
| **H-3** | **批量审 100 份** = 100 个独立 `thread_id` | 每份独立 review；批量 Accept 强制**逐份** `Command(resume=...)` |
| **H-4** | **终签 `Command(resume=...)`** 必带 `disclaimer_ack=true` + `hash_of_document` | 前端在构造 resume payload 时**必须**从第一步就收集这 2 个字段 |
| **H-5** | **`abort` 由超时 cron 触发** = `Command(resume={type: "system_timeout"})` | 前端**不**触发 abort；abort 是后端定时任务 |

---

## 5. 持久化与可观测性（蒸馏自 T1 §3.5 + T2 §4.4-§4.5）

> 04 不需要知道"PostgresSaver 怎么连"，但需要知道"前端如何读持久化后的状态"。

### 5.1 持久化对前端的影响

| 维度 | MVP 选型 | 对 04 的影响 |
|---|---|---|
| **checkpointer** | dev `InMemorySaver` / prod `PostgresSaver` | 前端**无感**；后端责任 |
| **跨会话恢复** | 状态机持久化在 Postgres | 前端**不持**任何状态；用户次日登录 GET 拉"昨日任务" |
| **time-travel debug** | `graph.get_state_history(config)` 返回 checkpoint 列表 | 仅给开发 / 运维用；不在 04 UI 暴露给最终用户 |
| **重试语义** | 同 `thread_id` + 新 `AgentStep` 序列 | 前端**不感知**重试是同 thread 还是新 thread |

### 5.2 LangSmith trace 对前端的影响

> T2 §4.5 给的 trace 元数据。04 真正用到的是"前端能看到哪些字段"。

| 字段 | 前端能看到 | 04 显示位置 |
|---|---|---|
| `review_id` / `document_id` / `reviewer_id` | ✅ | P-05 / P-07 顶部 + 页脚 |
| `playbook_version` | ✅ | P-07 底 + FooterTrace |
| `tenant_id` / `environment` | ❌ | 仅后端审计用 |
| `modelVersion` / `latencyMs` / `tokenCount` | ❌ | 仅后端 / 运维 |
| `trace_id` (AgentStep ↔ LangSmith span 映射) | ❌ | 监管导出时由后端写入 JSON |

**对 04 的硬约束**：
- 前端**不**展示 LangSmith span 内部 token / latency
- 前端"查看完整 trace"按钮调 `GET /api/v1/reviews/{id}/trace`，后端返回**业务级** trace（业务事件 + LangSmith span_id 引用），不是 LangSmith 原始 span tree

### 5.3 trace 树渲染借鉴

> 04 T2 §4.1 借鉴 LangSmith Details view 已落地；T2 §4.5.3 给映射关系。
> **对 04 的硬约束**：
- 每个 `AgentStep` 实体 = 1-2 个 LangSmith span；前端不感知 LangSmith，只渲染业务级 trace 树
- 解析阶段 4 步 + 审查 + redline + cite + 终签 → 用户可见 5-6 个 trace 节点（不是每个 LLM call 一个）

---

## 6. 对 04 交互链路设计的 8 条硬约束

> 把 T1 + T2 中**对前端 / 交互设计有强制影响**的部分蒸馏为 8 条硬约束。
> 这 8 条**直接进入 09 前端实现计划**作为组件级 UI 约束。

| # | 约束 | 来源 | 04 / 09 必须遵守 |
|---|---|---|---|
| **C-1** | Accept 三步 = 一次 `Command(resume=...)` 调用 | T2 §4.1 + 04 T3 §2.2 | 前端**不能**拆为 3 次 API 调用；M-06 弹窗提交按钮触发 1 次 resume |
| **C-2** | Accept 三步的 Step 1 不可跳 | 03 R-4 + 04 T3 §4.2 | rule logic 没加载完，checkbox disabled；Step 1 不能"我已知晓直接下一步" |
| **C-3** | Accept Step 2 强制 3 秒计时 | 03 R-4' 派生 | 前端 setTimeout / 计时器，**不能**用 "我已确认" 跳过 |
| **C-4** | Accept payload 必含 `signature` + `disclaimer_ack` | T2 §4.1.2 + 03 R-6 | 前端构造 resume payload 时**从第一步**就收集这 2 个字段；不能后补 |
| **C-5** | 终签必勾 2 checkbox + 文档 hash 校验 | 03 R-6 + 04 T3 §4.3 | M-09 全屏 modal 不可关；hash 不一致时按钮变灰 + 顶部红条 |
| **C-6** | Comment 在 LangChain 语义不构成决策 | T2 §4.2.1 | 前端 Comment 按钮**禁止**显示"已生效 / 决策完成"措辞 |
| **C-7** | Reclassify 走独立 endpoint，不经 interrupt | T2 §4.2.1 | M-08 独立 modal + 独立按钮；不能混入 M-06 Accept 三步 |
| **C-8** | 前端**不持**任何业务状态；跨会话恢复由后端持久化 thread_id | T2 §4.4 + 边界规范 P-1 | 用户次日登录 P-01 横幅由 GET 拉"昨日任务"；前端不缓存 RiskItem 到 localStorage |

---

## 7. HITL 在 04 已有产出的"对照清单"

> 04 已有的 3 段链路（teammate1/2/3 + summary）需要按 HITL 蒸馏**重新核对**的清单。

| 04 已有产出 | 蒸馏后需要校验的点 | 状态 |
|---|---|---|
| `teammate1_upload_and_parse.md` §3.1 状态机 | 解析阶段的"取消"必须走 `cancelled` 终态（不是 abort retry） | 需在实现时对齐 T2 §4.1.5 "三种中断语义对应" |
| `teammate2_mid_states.md` §3.1 Review 状态机 | `awaiting_human` = LangGraph `interrupt()` 暂停态；`aborted` = 超时 cron `Command(resume=system_timeout)` | 已对齐 |
| `teammate2_mid_states.md` §3.2 E-1~E-9 异常 | E-1 LLM_TIMEOUT 重试时，**不能重复触发通知**（副作用必须放在 `interrupt()` 之前或之后）—— 来自 T2 §5.2 R-4 风险 | 需在实现时校验 |
| `teammate3_human_approval.md` §2.2 Accept 三步时序 | **消息流**必须合成 1 次 `Command(resume=...)` | 已对齐 |
| `teammate3_human_approval.md` §3.1 RiskItem 状态机 | `open → accepted` 仅 Low 可走；Medium/High 必须先 viewed | 已对齐 T2 §4.1.2 + R-9 |
| `teammate3_human_approval.md` §3.3 EX-7 Prompt Injection in dialog | 对话时双层检测（T1 上传时 + T3 对话时）—— T2 §5.2 R-5 anonymizer 不替代 | 已对齐 |
| `interaction_summary.md` §5 "30 个具体落地点" | R-1~R-10 在 3 段链路的具体位置 | 全部已对齐；本蒸馏补"HITL 决策类型映射" |
| `interaction_summary.md` §3 "禁止迁移清单" | R-9 `in_progress → completed` 禁止 | 已对齐 |

---

## 8. 引用 T1 + T2 关键章节

| 议题 | 看哪份 |
|---|---|
| 12 微服务模块划分 | [../06_系统架构设计/architecture-overview-v1.0.md §2](../06_系统架构设计/architecture-overview-v1.0.md) |
| C4 L1/L2 架构总览 | [architecture-overview-v1.0.md §1](../06_系统架构设计/architecture-overview-v1.0.md) |
| NFR（性能 / 可用 / 安全 / 扩展 / 审计） | [architecture-overview-v1.0.md §3](../06_系统架构设计/architecture-overview-v1.0.md) |
| 部署拓扑 + 跨层访问规则 | [architecture-overview-v1.0.md §4.1-§4.2](../06_系统架构设计/architecture-overview-v1.0.md) |
| 未来 ADR 索引（20 条） | [architecture-overview-v1.0.md §4.3](../06_系统架构设计/architecture-overview-v1.0.md) |
| HITL 模式（interrupt + Command resume） | [adr-0001-langchain-hitl-workflow-v1.0.md §4.1](../06_系统架构设计/adr-0001-langchain-hitl-workflow-v1.0.md) |
| 多 Agent 编排（supervisor + subagent） | [adr-0001-langchain-hitl-workflow-v1.0.md §4.2](../06_系统架构设计/adr-0001-langchain-hitl-workflow-v1.0.md) |
| 状态机 ↔ thread_id 映射 | [adr-0001-langchain-hitl-workflow-v1.0.md §4.3](../06_系统架构设计/adr-0001-langchain-hitl-workflow-v1.0.md) |
| 持久化策略（InMemorySaver vs PostgresSaver） | [adr-0001-langchain-hitl-workflow-v1.0.md §4.4](../06_系统架构设计/adr-0001-langchain-hitl-workflow-v1.0.md) |
| LangSmith trace 集成 | [adr-0001-langchain-hitl-workflow-v1.0.md §4.5](../06_系统架构设计/adr-0001-langchain-hitl-workflow-v1.0.md) |
| 正向 / 负向后果 | [adr-0001-langchain-hitl-workflow-v1.0.md §5](../06_系统架构设计/adr-0001-langchain-hitl-workflow-v1.0.md) |
| 03 状态机 + R 规则 | [../03_业务问题建模/problem-statement-20260610.md §4.2 / §6.1](../03_业务问题建模/problem-statement-20260610.md) |
| 04 已有 3 段交互链路 | [./interaction_summary.md](./interaction_summary.md) |

---

## 9. 收口声明

- 本文档**不引入新事实**——所有 HITL 决策来自 T2 ADR；所有架构落地来自 T1 总览；蒸馏只做"对 04 的影响提取"。
- 本文档**不写代码 / 不绑技术栈**——具体 LangGraph 版本 / Postgres 部署 / LangSmith 配额留给 10 阶段。
- 本文档**不是** T2 ADR 的副本——是 ADR 在 04 视角下的"对前端 / 交互设计的硬约束提炼"。
- 本文档对应 [CLAUDE.md](../../CLAUDE.md) 13 分层中的 **`04_核心交互链路设计` 子模块 — HITL 架构专项**。
- 本文档的"下游消费者"是 09_前端实现计划（拿 §6 的 8 条硬约束）和 10_后端实现计划（拿 §3-§5 的边界）。

---

## 附录：本蒸馏与 T1 / T2 的关系

```
T1 architecture-overview-v1.0.md     T2 adr-0001-langchain-hitl-workflow-v1.0.md
        ↓ 12 微服务                          ↓ HITL 模式
        └──────────────┐               ┌──────────┘
                       ↓               ↓
                  Lead 蒸馏（本文档）
                  ↓
              8 条硬约束（§6）
              ↓
        09 前端实现计划 / 10 后端实现计划
```
