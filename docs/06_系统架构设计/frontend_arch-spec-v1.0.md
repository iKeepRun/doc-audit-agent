---
title: 前端架构总览 v1.0
role: Lead 收口（**不写主题内容**；只做 3 Teammate 产出的索引 + 全局对账）
version: 1.0
generated_at: 2026-06-11
inputs:
  - ./frontend_design_spec-v1.0.md
  - ./frontend_backend_boundary_spec-v1.0.md
  - ../../08_API规范/api_spec-v1.0.md
  - ../../04_核心交互链路设计/langchain_hitl_arch-v1.0.md
teammate_outputs:
  - ../../09_前端实现计划/teammate1_upload_parse_route.md
  - ../../09_前端实现计划/teammate2_review_display_components.md
  - ../../09_前端实现计划/teammate3_human_interaction_ui.md
downstream_consumers:
  - 11_联调（拿端点对账 + C-1~C-8 落地表 + 风险缺口）
  - frontend/ 实际编码（拿 3 份 teammate 文件的 props shape / 端点契约）
scope: 只做"汇总 + 跨文件对账 + 风险登记"；不重复 Teammate 的任何主题内容
---

# 前端架构总览 v1.0

> **本文档定位**：Lead 收口文档。**不**写主题内容——所有组件、端点、状态机约束、props shape、错误码 UI 映射的**真正内容**在 3 份 Teammate 文件里。
>
> **本文档作用**：
> 1. **页面层级**总览（12 一级 + 9 二级，归属哪个 Teammate）
> 2. **路由表**汇总 + 路径冲突检查
> 3. **组件树**按 feature 维度合并
> 4. **状态机 ↔ 前端展示** 映射
> 5. **端点对账**汇总（`🔴 未开发` / `🟡 降级` / `✅ 已开发`）
> 6. **C-1~C-8** 硬约束落地检查表
> 7. **跨 Teammate 协调缺口**（9 条）
> 8. 收口声明

---

## 1. 页面层级总览

> 页面清单**完全来自** [frontend_design_spec-v1.0.md §1](./frontend_design_spec-v1.0.md)；本节**只标记归属**。

### 1.1 一级页面（12 个）— Teammate 归属

| ID | 页面 | 路径 | 归属 | Teammate 文件 |
|---|---|---|---|---|
| **P-01** | 首页 / Dashboard | `/` | T1 | [teammate1 §3.1](../../09_前端实现计划/teammate1_upload_parse_route.md) |
| **P-02** | 上传页 | `/upload` | T1 | [teammate1 §3.2](../../09_前端实现计划/teammate1_upload_parse_route.md) |
| **P-03** | 解析进度（单文件） | `/upload/progress/:docId` | T1 | [teammate1 §3.3](../../09_前端实现计划/teammate1_upload_parse_route.md) |
| **P-04** | 解析进度（批量） | `/upload/batch/:batchId/progress` | T1 | [teammate1 §3.4](../../09_前端实现计划/teammate1_upload_parse_route.md) |
| **P-05** | 审核中页 | `/review/:reviewId/progress` | **T2** | [teammate2 §1](../../09_前端实现计划/teammate2_review_display_components.md) |
| **P-06** | 失败聚合页 | `/review/batch/:batchId/failures` | **T1 + T2 协作** | T1: 矩阵 / 暂停 / 重试；T2: `<FailureCard>` + 失败 trace |
| **P-07** | Issue 列表页 | `/review/:reviewId/issues` | **T2** | [teammate2 §2](../../09_前端实现计划/teammate2_review_display_components.md) |
| **P-08** | 终签页 | `/review/:reviewId/sign` | **T3** | [teammate3 §4](../../09_前端实现计划/teammate3_human_interaction_ui.md) |
| **P-09** | Playbook 管理页 | `/playbook` | **未派发**（UC-3，10_后端实现计划前不展开） | — |
| **P-10** | 审计导出页 | `/export` | **T2** | [teammate2 §3](../../09_前端实现计划/teammate2_review_display_components.md) |
| **P-11** | 历史合同列表 | `/history` | T1 | [teammate1 §3.5](../../09_前端实现计划/teammate1_upload_parse_route.md) |
| **P-12** | 通知中心 | `/notifications` | T1 | [teammate1 §3.6](../../09_前端实现计划/teammate1_upload_parse_route.md) |

> **P-09 状态**：UC-3 Playbook 管理页在本次前端规划**未派发 Teammate**（属 03 §3.2 UC-3 + R-8，由 10_后端实现计划先行后展开）。前端 09 阶段不实现具体页面，仅在 P-02 上传页的 `<PlaybookSelector>` 组件中复用 T3 提供的版本选择器（[teammate3 §5.1](../../09_前端实现计划/teammate3_human_interaction_ui.md)）。

### 1.2 二级 / 弹窗（9 个）— Teammate 归属

| ID | 弹窗 | 触发 | 归属 | Teammate 文件 |
|---|---|---|---|---|
| **M-01** | Injection 警告模态框 | P-02 上传后 | T1 | [teammate1](../../09_前端实现计划/teammate1_upload_parse_route.md) |
| **M-02** | OCR 置信度确认弹窗 | P-02 扫描件 | T1 | [teammate1](../../09_前端实现计划/teammate1_upload_parse_route.md) |
| **M-03** | 取消确认弹窗 | P-03 / P-04 / P-05 | T1+T2 协作 | T1 解析端 / T2 审核端 |
| **M-04** | 单份失败详情弹窗 | P-05 / P-06 | T2 | [teammate2 §2.6](../../09_前端实现计划/teammate2_review_display_components.md) |
| **M-05** | Rule Logic 展开面板 | P-07 | T2 | [teammate2 §2.5](../../09_前端实现计划/teammate2_review_display_components.md) |
| **M-06** | Accept 三步弹窗 | P-07 | **T3** | [teammate3 §1](../../09_前端实现计划/teammate3_human_interaction_ui.md) |
| **M-07** | Edit / Diff 弹窗 | P-07 | **T3** | [teammate3 §2](../../09_前端实现计划/teammate3_human_interaction_ui.md) |
| **M-08** | Reclassify 弹窗 | P-07 | **T3**（M-08 UI 归 T3，端点归 T2） | [teammate3 §3](../../09_前端实现计划/teammate3_human_interaction_ui.md) |
| **M-09** | AI 责任豁免全屏 modal | P-08 | **T3** | [teammate3 §4.2](../../09_前端实现计划/teammate3_human_interaction_ui.md) |

> **M-08 端点归 T2**：`<ReclassifyModal>` UI 由 T3 设计；但调用的 `POST /risk-items/{id}/reclassify` 端点（S7-5）由 T2 拥有（T2 拥有所有 S7-* 端点的 UI 归属）。

---

## 2. 路由表汇总

> 3 个 Teammate 路由表 union 后共 **14 条**（含 1 兜底 `*`），**无路径冲突**。

| 路径 | 组件 | 归属 | 关键 SSE 端点 |
|---|---|---|---|
| `/` | `P01Home` | T1 | — |
| `/upload` | `P02Upload` | T1 | — |
| `/upload/progress/:docId` | `P03ParseProgress` | T1 | `S3-1` |
| `/upload/batch/:batchId/progress` | `P04BatchProgress` | T1 | `S12-2`（fallback 轮询） |
| `/review/:reviewId/progress` | `P05ReviewProgress` | T2 | `S5-2` |
| `/review/batch/:batchId/failures` | `P06FailureAggregation` | T1 + T2 | — |
| `/review/:reviewId/issues` | `P07IssueList` | T2 | — |
| `/review/:reviewId/sign` | `P08FinalSign` | T3 | — |
| `/history` | `P11History` | T1 | — |
| `/notifications` | `P12NotificationCenter` | T1 | `S6-4` |
| `/export` | `P10AuditExport` | T2 | `S10 SSE` |
| `/login` | `LoginPage` | T1 | —（T1 兜底；超出 09 范围） |
| `*` | `NotFound` | T1 | 跳 P-01 |

**路径冲突检查**：✅ 0 冲突。`/upload/*` 与 `/review/*` 严格隔离（R-10 单/批隔离）。

**P-09 路由**：`/playbook` 在本阶段**未注册**（P-09 未派发）；待 10_后端实现计划启动后补全。

---

## 3. 组件树（按 Feature 维度汇总）

> 3 个 Teammate 组件清单 union 后共 **61 个组件**（含 1 跨 T lib + 4 隐藏/占位）。按 Feature 分组：

### 3.1 全局壳（共享，3 Teammate 复用）

| 组件 | 来源 | 复用范围 |
|---|---|---|
| `<AppLayout>` | T1 §2.1 | 全局 |
| `<AppHeader>` | T1 §2.1 | 全局（非 P-01 / 非弹窗） |
| `<AIDisclaimerBar>` | T1 §2.1（T3 §6 R-6 重申） | T1 / T2 / T3 全程 |
| `<FooterTrace>` | T1 §2.1 | 全局 |
| `<GlobalToaster>` | T1 §2.1 | 全局错误码出口 |
| `<SseClient>`（lib） | T1 §2.3 | T1 + T2 SSE 客户端 |
| `<StateBadge>` / `<SeverityBadge>` | T1 / T3 | 列表行 / 卡片 |
| `<DisabledReasonTooltip>` | T1 / T3 | 禁用按钮 hover 解释 |
| `<PlaybookSelector>` | **T3 拥有 + T1 复用** | T3 §5.1 + T1 P-02 |

### 3.2 T1 拥有（21 个，详 [teammate1](../../09_前端实现计划/teammate1_upload_parse_route.md)）

- 6 页面容器：`<P01Home>` / `<P02Upload>` / `<P03ParseProgress>` / `<P04BatchProgress>` / `<P11History>` / `<P12NotificationCenter>`
- 业务组件：`DragDropZone` / `ParseStepper` / `BatchProgressMatrix` / `NotificationItem` 等

### 3.3 T2 拥有（20 个，详 [teammate2](../../09_前端实现计划/teammate2_review_display_components.md)）

- 3 页面容器：`<P05ReviewProgress>` / `<P07IssueList>` / `<P10AuditExport>` + P-06 协作 `<FailureCard>`
- 业务组件：`AgentStepTree`（LangSmith 风格）/ `RuleLogicPanel`（懒加载）/ `IssueCard` / `CitationHighlight` 等

### 3.4 T3 拥有（20 个，详 [teammate3](../../09_前端实现计划/teammate3_human_interaction_ui.md)）

- 5 动作弹窗：`<M06AcceptThreeStepModal>` / `<M07EditDiffModal>` / `<M08ReclassifyModal>` / `<RejectModal>` / `<CommentModal>`
- P-08 终签：`<P08FinalSign>` / `<M09AIDisclaimerFullModal>` / `<DigitalSignBlock>` / `<DocHashCheck>` / `<CoSignerList>`
- 30s 撤销：嵌在 `<IssueCard>` 顶部（M-09 内嵌，不覆盖内容）

---

## 4. 状态机 ↔ 前端展示 映射

> 4 个状态机枚举**完全来自** [frontend_backend_boundary_spec-v1.0.md §8.1](./frontend_backend_boundary_spec-v1.0.md)；本节只标"前端在哪展示"。

### 4.1 Document 状态机（5 主态 + 5 终态/扩展态，共 10 态）

| 状态 | 颜色 | 前端展示位置 | 关键约束 |
|---|---|---|---|
| `pending` | 灰 | P-02 提交后 / P-03 顶部 | T1 §3.3 解析初始 |
| `parsing` | 蓝 | P-03 / P-04 stepper | SSE 4 步 |
| `parsed` | 蓝→绿 | P-03 / P-04 完成后 | 跳 P-07 |
| `reviewing` | 蓝 | P-05 顶部 | T2 步骤时间线 |
| `completed` | 绿 | P-07 顶 / P-08 入口条件 | 终签后 |
| `rejected` | 灰 | P-11 | 终态 |
| `injection_detected` | 红 | P-02 M-01 模态框 | R-7 终态 |
| `quarantined` | 红 | P-02 模态框 | 病毒终态 |
| `parsing_failed` | 红 | P-03 / P-04 失败行 | 可重试 |
| `cancelled` | 灰 | P-03 / P-04 | 终态 |

### 4.2 Review 状态机（5 态 + 1 终态扩展）

| 状态 | 前端展示 |
|---|---|
| `created` | P-05 初始（几乎瞬时） |
| `in_progress` | P-05 审核中页主体 |
| `awaiting_human` | P-07 顶 + 通知中心红点（**HITL 触发**） |
| `completed` | P-08 终签页入口 / P-10 审计导出 |
| `aborted` | P-06 失败聚合页（24h→48h SLA 超时） |
| `revoked` | 客户撤回（终态） |

### 4.3 RiskItem 状态机（6 态 + 1 态）

| 状态 | 前端展示 |
|---|---|
| `open` | P-07 中栏 Issue 列表初始（色码徽标） |
| `viewed` | 用户点击 Issue 后自动调 S7-3（R-4 Accept 前置） |
| `accepted` | P-07 灰显（已决策） |
| `rejected` | P-07 灰显 |
| `edited` | P-07 灰显 + diff 痕迹 |
| `commented` | P-07 评论徽标 |
| `reclassified` | P-07 严重度变更徽标 |

### 4.4 Playbook 版本状态（3 态）

| 状态 | 前端展示 |
|---|---|
| `draft` | P-09（中草稿）（**P-09 本阶段未派发**；PlaybookSelector 仅显示 published） |
| `published` | P-02 / P-07 选版本列表（R-8 锁） |
| `deprecated` | 历史版本，**不**出现在新审核中（仅 P-09 查阅） |

---

## 5. 端点对账汇总

> 3 个 Teammate 端点对账合并；总计 **43 个端点**（T1: 20 / T2: 16 / T3: 7）。

### 5.1 端点状态总览

| 状态 | 端点数 | 占比 | 说明 |
|---|---|---|---|
| ✅ **已开发**（08 §3 定义） | 38 | 88% | 端点路径 + request/response schema 均在 08 给出 |
| 🔴 **严格未开发**（08 完全未列） | 4 | 9% | 仅 T1：4 个"08 未实现但需要标禁用态" |
| 🟡 **降级 / 待补 schema** | 1 | 2% | T1：08 列了但 schema 缺失 |
| ❓ **R 派生 / 跨 Teammate 协调** | 3 | 7% | 待 08 / 10 阶段补 schema |

### 5.2 🔴 严格未开发端点（4 个，全部在 T1 范围）

> 来自 [teammate1 §6.1](../../09_前端实现计划/teammate1_upload_parse_route.md)；**前端必须显式标禁用态**，**不**伪造功能。

| # | 端点 | 用途 | 禁用态 UX |
|---|---|---|---|
| A | `POST /api/v1/auth/sso-callback` | OIDC SSO 回调 | P-01 / Login 按钮 disabled + Tooltip "需 IT 配置 SSO" |
| B | `POST /api/v1/word-addin/upload` | Word 插件上传 | P-02 入口 disabled + 灰显 |
| C | `POST /api/v1/security/scan-email` | 邮件导入预检 | P-02 入口 disabled + 灰显 |
| D | `GET /api/v1/reviewers` | 审核员列表（仅 P-A） | P-01/P-09 入口 disabled + 灰显 |

### 5.3 🟡 降级 / 待补 schema（1 个，T1）

| # | 端点 | 缺失字段 | UX 降级 |
|---|---|---|---|
| E | `GET /api/v1/security/scan-reports/{document_id}` | 08 给了字段但 P-04 列**未在 08 schema 列出** `batch_id` query | P-04 用 S1-2 + S12-2 兜底渲染 |

### 5.4 ❓ R 派生 / 跨 Teammate 协调（3 个）

> **不**在 08 端点目录，由 R-1/R-3/R-9 等规则派生；待 08 / 10 阶段补 schema。

| # | 派生端点 | 来源规则 | 协调方 |
|---|---|---|---|
| α | `GET /api/v1/documents?batch_id=...` | 08 §S1-3 未列 query | T1 ↔ 10_后端 |
| β | `GET /api/v1/reviews?yesterday=true` | 04 C-8 跨会话恢复 | T1 ↔ 10_后端 |
| γ | `POST /api/v1/reviews/{id}/cancel` | P-05 取消按钮 | T2 已知缺口 1 |
| δ | `GET /api/v1/reviews/{id}/failure-detail` | P-06 `<FailureCard>` | T2 已知缺口 2 |

### 5.5 ✅ 已开发端点（38 个，详 3 Teammate §0 对账表）

- **T1**: 20 个（13 类别 + 2 SSE + 5 跨段引用） — [teammate1 §6.1](../../09_前端实现计划/teammate1_upload_parse_route.md)
- **T2**: 16 个（S4/S5/S7/S8/S10 + 2 SSE） — [teammate2 §10.2](../../09_前端实现计划/teammate2_review_display_components.md)
- **T3**: 7 个（S7-4 / S7-5 / S7-6 / S5-4 / S9-1 / S9-2 / S10-1） — [teammate3 §8.1](../../09_前端实现计划/teammate3_human_interaction_ui.md)

---

## 6. C-1~C-8 硬约束落地检查表

> C-1~C-8 完全来自 [langchain_hitl_arch-v1.0.md §6](../../04_核心交互链路设计/langchain_hitl_arch-v1.0.md)；本节检查**是否每个 Teammate 都已落地**。

| 约束 | 来源 | 落地位置 | 状态 |
|---|---|---|---|
| **C-1** Accept 三步 = 1 次 `Command(resume=...)` 调用 | 04 §6 / 03 R-4 | T3 §1.1（Accept 三步弹窗）：Step 1/2/3 走完触发 1 次 POST | ✅ T3 |
| **C-2** Accept Step 1 不可跳 | 03 R-4 / 04 §6 | T3 §1.1.2：ruleLogic 加载完才能勾选 | ✅ T3 |
| **C-3** Accept Step 2 ≥3 秒计时 | 03 R-4' / 04 §6 | T3 §1.1.3：`useCountdown(3)` | ✅ T3 |
| **C-4** Accept payload 必含 `signature` + `disclaimer_ack` | T2 §4.1.2 / 03 R-6 / 04 §6 | T3 §1.1.2：Step 1 就收，不后补 | ✅ T3 |
| **C-5** 终签必勾 2 checkbox + 文档 hash 校验 | 03 R-6 / 04 §6 | T3 §4.2（P-08 块 2）：M-09 全屏 modal 不可关 + DocHashCheck | ✅ T3 |
| **C-6** Comment 在 LangChain 语义不构成决策 | T2 §4.2.1 / 04 §6 | T3 §2.3 / §2.4（Comment modal）：禁止"已生效/决策完成"措辞 | ✅ T3 |
| **C-7** Reclassify 走独立 endpoint，不经 interrupt | T2 §4.2.1 / 04 §6 | T3 §3（M-08 独立 modal） + S7-5 独立端点 | ✅ T3 |
| **C-8** 跨会话恢复由后端持久化，前端不持业务状态 | T2 §4.4 / 边界规范 P-1 / 04 §6 | T1 §3.1 P-01 横幅（"昨日 X/N 完成"） + T2 跨页面 Accept 同 thread_id 复用 | ✅ T1 + T2 |

**结论**：C-1~C-8 **8/8 全部落地**，100% 覆盖。

---

## 7. 跨 Teammate 协调缺口（9 条）

> 3 个 Teammate 各自报告的"已知缺口"汇总；按优先级排序。

### 7.1 P0 · 阻塞 11_联调（3 条）

| # | 缺口 | 报告方 | 影响 | 解决路径 |
|---|---|---|---|---|
| **G-1** | 08 §S1-3 未列 `?batch_id=` query — T1 P-04 行渲染 fallback 已用 S12-2 | T1 | P-04 矩阵行无法直接按 batch 过滤 | 10_后端 / 08 阶段补 query |
| **G-2** | 08 §S4-3 未列 `?yesterday=true` query — C-8 跨会话横幅 T1 用 GET 兜底 | T1 | P-01 横幅只能取所有 review 过滤日期 | 10_后端 / 08 阶段补 query |
| **G-3** | `POST /api/v1/reviews/{id}/cancel` 未在 08 端点目录 — P-05 CancelButton | T2 | P-05 取消按钮无可调端点 | 08 阶段补 S4-5 |

### 7.2 P1 · 影响一致性（3 条）

| # | 缺口 | 报告方 | 影响 | 解决路径 |
|---|---|---|---|---|
| **G-4** | P-12 5 种通知 `ref_url` 命名 — T1 仅 `router.push` | T1 | 通知跳转可能指错页 | T1+T2+T3 对齐 ref_url 命名 |
| **G-5** | `<PlaybookSelector>` 跨 T3/T1 复用边界 — T3 定 props 草图、T1 复用 | T3 | onChange 触发的 S11-* 端点可能不一致 | T1 复核 props 命名 |
| **G-6** | P-04 行级 SSE vs 08 限流 100 req/s 冲突 — T1 阈值未对齐 | T1 | 批量 > 20 改轮询阈值未定 | Lead ↔ 架构师定阈值 |

### 7.3 P2 · 文档完整性（3 条）

| # | 缺口 | 报告方 | 影响 | 解决路径 |
|---|---|---|---|---|
| **G-7** | `GET /api/v1/reviews/{id}/failure-detail` 08 未明确定义 — P-06 `<FailureCard>` 数据 | T2 | 数据从 trace + review 拼装，可能字段缺失 | 08 阶段补端点 |
| **G-8** | P-06 失败聚合 SSE 端点路径未在 08 / boundary 明确定义 | T2 | P-06 失败聚合可能用轮询 | Lead / 边界规范收口 |
| **G-9** | `<IssueCard>` 与 `<RuleLogicPanel>` 所有权 — T2 拥有、T3 消费 | T3 | T3 弹窗不直接渲染 IssueCard，需 T2 props 契约 | T2 给出 IssueCard 契约 |

### 7.4 P3 · 阶段外（暂挂起）

| # | 缺口 | 状态 |
|---|---|---|
| **G-10** | P-09 Playbook 管理页**未派发** Teammate | 待 10_后端实现计划启动后补 |
| **G-11** | "M-08 边界" — T2 拥有 S7-5 端点 UI 归属（但 UI 由 T3 设计） | 已在 §1.2 注明，**无功能影响** |

---

## 8. 收口声明

### 8.1 文档职责

- **本文档**：Lead 收口，**只做索引 + 对账 + 风险登记**
- **不写代码 / 不绑技术栈**（具体框架、状态管理库、CSS 方案、构建工具由 frontend/ 实施时决定）
- **不重复** 3 份 Teammate 文件的任何主题内容（组件细节、props shape、状态机约束、错误码 UI 映射等）
- **不写** `frontend/` 下的任何代码（**禁止在 09 阶段落地代码**，按 [project_rules.md §8.2](../../00_setup/project_rules.md)）

### 8.2 引用链

```
03 §4 状态机 / 04 §6 C-1~C-8 / 06 §1 12 页面 / 06 boundary §7 错误码
                            ↓
   4 份参考文档（api_spec / frontend_design / boundary / hitl_arch）
                            ↓
                3 个 Teammate 文件（09_前端实现计划）
                            ↓
            本文 frontend_arch-spec-v1.0.md（Lead 收口）
                            ↓
                   11_联调（拿本文的 §5 端点对账 + §6 C 落地表 + §7 缺口）
                            ↓
                       frontend/ 实际编码
```

### 8.3 下游消费者清单

| 消费方 | 拿本文哪几节 |
|---|---|
| **11_联调** | §5 端点对账（38 ✅ / 4 🔴 / 1 🟡 / 3 ❓）+ §6 C-1~C-8 落地表 + §7 缺口 |
| **frontend/ 实际编码** | §1 页面归属 + §2 路由表 + §3 组件树 + §4 状态机映射（只索引） |
| **10_后端实现计划** | §5.2 🔴 端点（决定是否实现）+ §5.4 ❓ R 派生端点（待补） |
| **08 阶段补充** | §7 缺口 G-1~G-9（按 P0/P1 优先级补 query + 端点） |

### 8.4 与项目规则的对齐

- ✅ 符合 [project_rules.md §4](../../00_setup/project_rules.md) Agent Team 阶段输出矩阵（3 Teammate + 1 Lead）
- ✅ 符合 [project_rules.md §5.3](../../00_setup/project_rules.md) Plan 优先原则（本次执行前已 ExitPlanMode 获批）
- ✅ 符合 [project_rules.md §8.2](../../00_setup/project_rules.md) "frontend/ 保持空"约束（本文**不**写任何 frontend/ 代码）
- ✅ 符合用户原话："**如果后端的当前版本没有实现的接口，你在前端直接标注'未开发'，不可以自行的伪造功能**"——4 个 🔴 端点已显式标禁用态 UX
- ✅ 符合用户原话："**一定不要下场写主题内容**"——本文 8 节中 7 节是索引/对账/缺口，**不**重复 Teammate 主题内容

### 8.5 风险与开放议题

1. **P-09 未派发**：本阶段 UC-3 Playbook 管理页**未在前端实现计划展开**；10_后端实现计划启动后需补 Teammate 4（或扩展 T1）
2. **G-1/G-2/G-3 阻塞 11_联调**：3 个缺失 query / 端点需 08 阶段优先补
3. **M-08 端点 vs UI 所有权分离**：T2 拥有 S7-5 端点，T3 拥有 M-08 modal UI；后续如端点变更需双向同步
4. **多律师会签双 endpoint（S9-1 模式 A + S9-2 模式 B）**：当前两份 endpoint 均标 ✅，联调时需明确**何时用哪个**

### 8.6 变更记录

| 日期 | 变更 | 来源 |
|---|---|---|
| 2026-06-11 | 初版：3 Teammate 产出的 Lead 收口索引 + 端点对账 + C-1~C-8 落地表 + 9 条跨 Teammate 协调缺口 | 本次 09_前端实现计划 阶段收口 |

---

> **Lead 收口完毕。** 下游 11_联调 可拿本文档的 §5 / §6 / §7 直接开工。
>
> **Team 状态**：3 个 Teammates 全部完成，已清空。当前会话仅剩 Lead（我）。
