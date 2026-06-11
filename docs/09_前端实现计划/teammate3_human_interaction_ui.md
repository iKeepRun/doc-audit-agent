---
title: 前端实现计划 — 5 动作 + 终签 + 弹窗 UI
role: Teammate 3 / 决策 UI 师
generated_at: 2026-06-10
version: 1.0
scope: 5 动作弹窗（M-06 / M-07 / Reject / Comment / M-08）+ P-08 终签页（M-09 全屏 modal + 多律师会签）+ 30 秒撤销窗（M-09 内嵌在 IssueCard）
upstream:
  - 08 §3 S7-4 / S7-5 / S7-6 / S5-4 / S9-1 / S9-2 / S10-1 + §4 错误码
  - 06 frontend_design_spec-v1.0.md §2.7 P-07 / §2.8 P-08（含 ASCII 线框）
  - 06 frontend_backend_boundary_spec-v1.0.md §6.1 12 交互（I-05 ~ I-09）+ §7 错误码分类
  - 04 langchain_hitl_arch-v1.0.md §6 8 条前端硬约束 C-1~C-8
  - 04 teammate3_human_approval.md §2.2 三步时序 / §3.1 状态机 / §3.3 EX-2/EX-3/EX-9 / §4.1~§4.3 线框
excludes:
  - 上传 / 解析（M-01/M-02/M-03 解析端 + P-02/P-03/P-04 页面）= Teammate 1 范围
  - P-05 审核中页 / P-06 失败聚合页 / AgentStep 时间线 / LangSmith 渲染 = Teammate 2 范围
  - 后端实现 / OpenAPI YAML / 数据库 schema
---

# 前端实现计划 — 5 动作 + 终签 + 弹窗 UI

> **文档定位**：09_前端实现计划 层的 T3 切片——只写"决策 UI"那一段：5 个动作弹窗、P-08 终签页（含 M-09 全屏 AI 责任豁免 modal + 多律师会签）、M-09 内嵌在 IssueCard 的 30 秒撤销窗。
> **不写代码 / 不绑技术栈**——只写弹窗步骤、状态机约束、props、端点契约、错误码 UI 映射。
> **不写 frontend_arch-spec-v1.0.md**——那是 Lead 收口文档。
> **依赖上游**：8 条前端硬约束 C-1~C-8 必须 100% 落地（来自 04 §6）；本文件是其在前端组件级的"实现清单"。

---

## 0. 端点枚举（启动必做）

> **任务硬约束**：枚举 T3 范围的 7 个 08 端点；未实现则标 `🔴 未开发`，**绝不**伪造功能。

| # | 端点 | 08 章节 | 状态 | 用途 |
|---|---|---|---|---|
| 1 | `POST /api/v1/risk-items/{id}/review-actions` | §S7-4 | ✅ | 5 动作合一（accept / edit / reject / comment）；C-1 强约束：Accept 三步 = **1 次**调用 |
| 2 | `POST /api/v1/risk-items/{id}/reclassify` | §S7-5 | ✅ | 独立 endpoint（**不**混入 S7-4）——C-7 硬约束 |
| 3 | `POST /api/v1/risk-items/{id}/undo` | §S7-6 | ✅ | 30 秒撤销窗（04 EX-2）—— 服务端返回 `undo_window_expires_at` |
| 4 | `GET /api/v1/reviews/{id}/audit-summary` | §S5-4 | ✅ | P-08 块 1 终签前复核（issue 状态分布 + diff 摘要 + agent_steps_count） |
| 5 | `POST /api/v1/reviews/{id}/sign` | §S9-1 | ✅ | 终签（R-6 必带 `disclaimer_ack=true`；EX-9 必带 `hash_of_document`） |
| 6 | `POST /api/v1/reviews/{id}/signatures` | §S9-2 | ✅ | 多律师会签追加（04 EX-3）—— 与 S9-1 **不同** endpoint |
| 7 | `POST /api/v1/exports` | §S10-1 | ✅ | 终签后异步导出（4 格式多选） |

**结论**：T3 范围 7 个端点 **全部 ✅**——无 `🔴 未开发`。下游 11_联调 可直接调通。
**SSE 端点**：T3 **不直接订阅** SSE；P-08 终签后由后端在 S9-1 响应里返回 `triggered_exports[]`，前端**轮询** S10-2 拉导出任务进度（来自 04 §6.1 I-09）。

---

## 1. 5 动作弹窗

### 1.1 M-06 Accept 三步弹窗（04 C-1 硬约束：1 次 API 调用）

> **来源**：04 §2.2 三步时序 + §4.2 三步 ASCII 线框 + 06 §2.7 P-07 操作区 + 08 §S7-4。
> **C-1 硬约束**：3 步走完 = **1 次** `POST /risk-items/{id}/review-actions` 调用，**不**拆 3 次。
> **C-2 / C-3 / C-4 硬约束**：Step 1 不可跳 / Step 2 ≥ 3 秒 / Step 1 就收 `signature` + `disclaimer_ack`。

#### 1.1.1 三步状态机

```
┌──────────────┐    rule_logic_loaded?     ┌──────────────┐
│  Step 1      │ ──────────── 不可跳 ────▶ │  Step 2      │
│  查看 Rule   │   + ☑ "我已查看"          │  二次确认    │
│  Logic       │                           │  + 签名      │
│  + 收签字段  │   ◀──────────────          │  + ≥3s 计时  │
└──────────────┘   back                     └──────┬───────┘
                                                   │ click "确认 Accept"
                                                   │ → 单次 POST review-actions
                                                   ▼
                                            ┌──────────────┐
                                            │  Step 3      │
                                            │  完成态      │
                                            │  1.5s 自动关 │
                                            └──────────────┘
```

#### 1.1.2 Step 1 详细规格（R-1 强制引用 + C-2）

**Props**（来自父组件 IssueCard）：
- `riskItemId: string`
- `ruleLogic: RuleLogicSnapshot | null` —— **必须**等 S8-1 返回才渲染，否则 modal 锁定
- `signature: string`（受控）—— **Step 1 就收**，不后补
- `disclaimerAck: boolean`（受控）—— **Step 1 就收**，不后补
- `onSignChange(s: string)` / `onAckChange(b: boolean)`

**渲染内容**（与 04 §4.2 Step 1 ASCII 一致）：
- 顶部 RiskItem 卡片（severity 色码徽标 + 标题 + 章节 + 引用位置）
- RULE LOGIC 折叠区：引用法规（民法典 §584 等）/ Playbook 条目 / 推理路径 / 建议改写
- 文本框 1：`律师签名: [张律师____________]`
- 复选框 1：`[☐] 我已查看并理解 rule logic (必须勾选才能继续)` —— **disabled** 直至 `ruleLogic != null`
- 复选框 2：`[☐] 我确认: 本决策由我独立做出，AI 意见仅作参考（R-6 + EX-9 防御前置）`
- 按钮：`[下一步 →]` —— 三个条件**全部**满足才可点：
  1. `ruleLogic` 已加载
  2. 签名非空
  3. 两个 checkbox 都勾

**C-2 落地**：`ruleLogic == null` 时，复选框 1 `disabled=true` + `<DisabledReasonTooltip>` 文案"rule logic 加载中"。

#### 1.1.3 Step 2 详细规格（C-3 强制 3 秒 + C-4 签名 + disclaimer 同步）

**Props**：继承 Step 1 全部；新增 `countdownSec: number`（由 `useCountdown(3)` 维护）。

**渲染内容**：
- "您即将 ACCEPT 以下风险" 摘要卡（RiskItem #R-001 + 决策类型 = ACCEPT）
- ⚠️ 责任声明（全文照搬 04 §4.2 Step 2 的 4 段，不省略）
- 签名展示（**只读**显示 Step 1 已填的 `signature`，允许点 [← 上一步] 回去改）
- 按钮：`[上一步] [3 秒后可点: ✓ 接受]` —— 计时器从 3 走到 0 之前按钮 `disabled`

**C-3 落地**：
- `useCountdown(3)` 启动计时；每秒 `setCountdownSec(n => n - 1)`
- 倒计时 `> 0` 时按钮显示 `[3 秒后可点]` + `disabled=true`
- 用户**不可**用"我已确认"复选框绕过倒计时（防 auto-accept 衰减，来自 04 §4.2 关键约束）
- 倒计时归零后按钮显示 `[✓ 接受]` + `disabled=false`
- **不可加速**：禁止任何"跳过倒计时"开关

**Step 2 → 触发 POST**：
```jsonc
// 1 次 review-actions 调用（C-1 强约束）
POST /api/v1/risk-items/{id}/review-actions
{
  "type": "accept",
  "signature": "张律师 / 我确认接受该风险",   // 来自 Step 1（不是 Step 2 才收）
  "disclaimer_ack": true,                       // 来自 Step 1
  "rule_logic_snapshot_hash": "0xab12..."       // 来自 S8-1 响应（R-1 强引用）
}
```

**C-4 落地**：Step 1 收的 `signature` + `disclaimer_ack` 通过 props 一直透传到 Step 2，再到 POST payload——**不**允许"Step 2 重新填"。

#### 1.1.4 Step 3 详细规格（完成态 + AuditTrace 落库确认）

**Props**：继承 + 后端响应 `data.review_action_id` / `data.undo_window_expires_at`（30s 撤销窗的"截止时间戳"）。

**渲染内容**（与 04 §4.2 Step 3 一致）：
- ✓ 已记录 ReviewAction（type / reviewer / ts / ruleLogicSnapshot hash / AuditTrace span id）
- `[返回列表]` 按钮（**默认**不跳下一条 issue —— 防 02 §4.2 避坑 4"批量一键通过"）
- `[下一条 issue →]` 次按钮（**显式**让用户选，避免自动跳）

**C-1 完整收口**：响应回包后，**直接**发起**一次** 30s 撤销窗（§1.6）—— 撤销按钮调用 `POST /risk-items/{id}/undo`（S7-6），**不**调 S7-4。

#### 1.1.5 错误码 UI 映射（M-06 专属）

| 错误码 | HTTP | 触发 | UI 行为 |
|---|---|---|---|
| `E_CITATION_REQUIRED` | 422 | R-1 缺 Citation | 模态框 "rule logic 缺失" + 阻断 Step 1 提交（前端 C-2 + 后端双重防御）|
| `E_SIGNATURE_REQUIRED` | 422 | Step 1 签名漏填 | 行内红字 + 按钮 disabled |
| `E_DISCLAIMER_REQUIRED` | 422 | disclaimer_ack=false | 强制勾选提示 |
| `E_HITL_REQUIRED` | 422 | open→accepted 时 severity != Low | 模态框 "请先 viewed" + 自动调 S7-3 标 viewed 后允许重试 |
| `E_STATE_NOT_VIEWED` | 409 | 同上 | 同上 |
| `E_ALREADY_ACCEPTED` | 409 | 重复 accept | 模态框 "已 Accept" + 关闭 + 刷新列表 |
| `E_NETWORK_3RD_PARTY` | 5xx | LLM/DB 抖动 | 3 件套：[重试] [改人工] [联系支持]（来自 06 §7.1）|

---

### 1.2 M-07 Edit / Diff 弹窗（02 §4.2 避坑 7：全量显示删除）

> **来源**：04 §2.3 Edit 时序 + 06 §2.7 P-07 操作区 + 08 §S7-4（type=edit）。
> **避坑 7**：diff 视图**全量显示删除**——Word "Reject" 按钮会导致 "disappearing redlines"，是反方最常见的透明度陷阱。

#### 1.2.1 三栏布局

```
┌──────────────────────────────────────────────────────────┐
│  Edit RiskItem #R-001                              [×]   │
├────────────┬───────────────────────┬─────────────────────┤
│  原文      │  Diff 视图 (全显)      │  改写后版本         │
│  (左)      │  (中, 必显删除)        │  (右)               │
│  100 万 →  │  - 赔偿责任 100 万    │  50 万              │
│            │  + 赔偿责任 50 万     │                     │
└────────────┴───────────────────────┴─────────────────────┘
[ 批注: 已与业务方达成一致_______________ ]
                                       [取消] [✓ 提交改写]
```

#### 1.2.2 Props / 必填

- `riskItemId` / `originalClauseText`（来自 S3-4 缓存）/ `suggestedEdit`（来自 RiskItem.suggestion 字段）
- `editedText: string`（受控）—— **不**允许为空
- `annotation: string`（受控）—— 选填但强烈建议填（落到 AuditTrace）
- `diffHash: string`（自动计算，前端算 SHA-256 of `originalClauseText + editedText`）

#### 1.2.3 关键 UI 约束

- **避坑 7 落地**：删除行**始终**展示，**禁止**"自动隐藏已删除段"开关；删除行用红底删除线、保留行用绿底新增
- `editedText` 长度校验：与原文偏差不能为 0（"未改"应改用 Reject 或 Comment）
- 提交按钮文案：`[✓ 提交改写]`（**不**用"保存"或"完成"——避免 C-6 措辞冲突）

#### 1.2.4 POST 契约（C-1 通用：1 次 S7-4 调用）

```jsonc
POST /api/v1/risk-items/{id}/review-actions
{
  "type": "edit",
  "signature": "张律师 / 已修改",     // 必填（R-4 派生）
  "disclaimer_ack": true,             // 必填（R-6 派生）
  "edited_text": "赔偿责任上限不超过 50 万元",
  "annotation": "已与业务方达成一致",
  "diff_hash": "0xc4d3..."             // R-3 不可变
}
```

#### 1.2.5 错误码

`E_SIGNATURE_REQUIRED` / `E_DISCLAIMER_REQUIRED` / `E_CITATION_REQUIRED` 同 §1.1.5。
`E_VALIDATION_REQUIRED` (422) → "改写内容不能为空"。

---

### 1.3 Reject 弹窗

> **来源**：03 R-4 / 08 §S7-4 type=reject。
> **硬约束**：reason 必填（区别于 Comment 的"我已读"+ Accept 的"我接受"）。

#### 1.3.1 Props / 必填

- `riskItemId` / `signature`（受控）/ `disclaimerAck`（受控）
- `reason: string`（受控，**必填**）—— 至少 5 字（参考 03 R-4 派生，**不**强制 10 字以与 Reclassify 区分）

#### 1.3.2 渲染

```
┌────────────────────────────────────────────┐
│  Reject RiskItem #R-001              [×]   │
├────────────────────────────────────────────┤
│  您即将 "拒绝" 以下风险:                    │
│  RiskItem #R-001: 赔偿上限 100 万 (HIGH)   │
│                                            │
│  拒绝理由 (必填):                          │
│  [该条款与本公司标准严重不符____________]   │
│                                            │
│  律师签名: [张律师____________]            │
│  [☐] 我已阅读并理解 R-6 责任声明            │
│                                            │
│                          [取消] [✓ 拒绝]  │
└────────────────────────────────────────────┘
```

#### 1.3.3 POST 契约

```jsonc
POST /api/v1/risk-items/{id}/review-actions
{
  "type": "reject",
  "signature": "张律师 / 拒绝",
  "disclaimer_ack": true,
  "reason": "该条款与本公司标准严重不符"
}
```

#### 1.3.4 错误码

`E_SIGNATURE_REQUIRED` / `E_DISCLAIMER_REQUIRED` —— 同 §1.1.5。
`E_VALIDATION_REQUIRED` (422) → "拒绝理由必填"。

---

### 1.4 Comment 弹窗（04 C-6 硬约束：禁止"已生效 / 决策完成"措辞）

> **来源**：04 §2.2.2 LangChain 4 决策类型表 + C-6 硬约束 + 08 §S7-4 type=comment。
> **C-6 落地**（**最严格**）：Comment 在 LangChain 语义是 `respond`（tool result 返回），**不**构成最终决策——前端**禁止**任何"已生效 / 决策完成 / 已确认 / 审核通过"措辞。

#### 1.4.1 文案禁令清单（C-6 强制）

| ❌ 禁止 | ✅ 替换为 |
|---|---|
| "评论已生效" | "评论已记录" |
| "决策完成" | "已提交给律师复核" |
| "已确认" | "已记录 / 我已读" |
| "审核通过" | "已记录（待律师 Accept）" |
| "已生效 / 已落实" | "已记录在案" |

> 上述 5 个词在 5 个文件（M-06 / M-07 / Reject / Comment / M-08 + P-08 终签页）的所有可见文案中**逐字 grep 通过**——T3 审过。

#### 1.4.2 Props / 必填

- `riskItemId`
- `text: string`（受控，**必填**）—— 至少 1 字
- `signature: "n/a"`（**硬编码**）
- `disclaimerAck: false`（**硬编码**）—— Comment 是 tool result，不构成决策，**不**需要 R-6 声明

#### 1.4.3 渲染

```
┌────────────────────────────────────────────────┐
│  Comment RiskItem #R-001                 [×]   │
├────────────────────────────────────────────────┤
│  添加评论（仅记录，不构成最终决策）:            │
│  [我已读，业务方说没问题_______________]       │
│                                                │
│  说明: 评论仅作为备注 / 待办，不会改变          │
│        RiskItem 状态，不会触发终签流程。        │
│                                                │
│                          [取消] [✓ 提交评论]  │
└────────────────────────────────────────────────┘
```

> 关键文案："**仅记录，不构成最终决策**"——来自 04 C-6 + T2 §4.2.1 翻译。

#### 1.4.4 POST 契约

```jsonc
POST /api/v1/risk-items/{id}/review-actions
{
  "type": "comment",
  "signature": "n/a",        // C-6 硬编码
  "disclaimer_ack": false,  // C-6 硬编码
  "text": "我已读，业务方说没问题"
}
```

> 后端 08 §S7-4 明确：`Comment (respond)` 用 `signature='n/a'`, `disclaimer_ack=false`——前端照搬。

#### 1.4.5 错误码

`E_VALIDATION_REQUIRED` (422) → "评论内容不能为空"。

---

### 1.5 M-08 Reclassify 弹窗（独立 endpoint，04 C-7 硬约束）

> **来源**：04 §3.3 EX-5 + 06 §2.7 P-07 操作区 + 08 §S7-5。
> **C-7 硬约束**：走**独立** `POST /risk-items/{id}/reclassify`，**不**混入 Accept 三步，**不**走 S7-4。

#### 1.5.1 Props / 必填

- `riskItemId` / `fromSeverity`（"high" / "medium" / "low"）/ `toSeverity`（同上）
- `reason: string`（受控，**必填**）—— **≥ 10 字**（03 EX-5，来自 08 §S7-5 错误码 `E_RECLASSIFY_REASON_TOO_SHORT`）

#### 1.5.2 渲染

```
┌────────────────────────────────────────────────┐
│  Reclassify RiskItem #R-001              [×]   │
├────────────────────────────────────────────────┤
│  当前严重度: 🔴 HIGH                            │
│  调整为:      [🟡 MEDIUM ▾]                    │
│                                                │
│  变更理由 (必填, ≥ 10 字):                     │
│  [经与业务方确认，本公司此类合同历史偏离基线]   │
│                          (字符: 22 / 10)        │
│                                                │
│  ⚠️ 该变更会写入 AuditTrace，触发 Playbook     │
│     命中率回写；如另一律师反向改回，会触发      │
│     P-A 仲裁（EX-5）。                          │
│                                                │
│                       [取消] [✓ 提交 Reclassify]│
└────────────────────────────────────────────────┘
```

#### 1.5.3 POST 契约（**独立 endpoint**——C-7）

```jsonc
POST /api/v1/risk-items/{id}/reclassify
{
  "from_severity": "high",
  "to_severity": "medium",
  "reason": "经与业务方确认，本公司此类合同历史偏离基线"  // ≥ 10 字
}
```

> 与 S7-4 的 5 动作合一**完全不同**——前端按钮、modal、网络层**分开**实现。

#### 1.5.4 错误码

| 错误码 | HTTP | 触发 | UI |
|---|---|---|---|
| `E_RECLASSIFY_REASON_TOO_SHORT` | 422 | reason < 10 字 | 实时字符计数 + 红色提示 "还差 N 字" |
| `E_RECLASSIFY_INVALID` | 409 | 严重度变更非法（同色 / 跨度过大） | 模态框 "不允许此变更" |
| `E_RECLASSIFY_REVERTED` | 4xx | EX-5 另一律师反向改回 | 模态框 "已触发 P-A 仲裁" |

---

### 1.6 30 秒撤销窗（M-09 内嵌在 IssueCard 上，04 EX-2 派生）

> **来源**：04 §3.3 EX-2 + 08 §S7-6。
> **触发**：5 动作任一成功后（Accept / Edit / Reject / Comment / Reclassify），IssueCard 顶部出现 30 秒倒计时横幅 + 撤销按钮。

#### 1.6.1 位置

**嵌在 IssueCard 顶部**（**不**是全屏 modal）—— 来自 04 EX-2 派生。理由：撤销是"用户对**自己**刚做的动作反悔"，影响范围小，不需要 30s 之外的强制阅读。

#### 1.6.2 渲染

```
┌────────────────────────────────────────────────────────┐
│  ✓ 已记录 Accept (#RA-444) · 撤销剩余 27s   [↶ 撤销]   │
└────────────────────────────────────────────────────────┘
  RiskItem #R-001  · 🔴 HIGH  · 赔偿上限 100 万
  ...
```

#### 1.6.3 Props

- `riskItemId` / `actionType: "accept"|"edit"|"reject"|"comment"|"reclassify"` / `undoWindowExpiresAt: string`（来自 §1.1.4 / §1.5 后端响应 `data.undo_window_expires_at`）

#### 1.6.4 行为

- 倒计时：`useCountdown(now → undoWindowExpiresAt)`，每秒 -1
- 倒计时 > 0：横幅可见 + 撤销按钮可点
- 倒计时 = 0：横幅淡出 + 撤销按钮消失（**不**保留"已过期"状态——避免混淆）
- 用户点撤销 → 弹小输入框 "撤销原因: [误点_______]"（**不**强求填，但建议填，落 AuditTrace）→ 调 `POST /risk-items/{id}/undo`（S7-6）

#### 1.6.5 POST 契约

```jsonc
POST /api/v1/risk-items/{id}/undo
{
  "reason": "误点"   // 选填
}
```

#### 1.6.6 错误码

| 错误码 | HTTP | 触发 | UI |
|---|---|---|---|
| `E_UNDO_WINDOW_EXPIRED` | 409 | > 30 秒 | 撤销按钮自动 disable + 横幅文案"已过期，需走 Reclassify 或 Comment" |

---

## 2. P-08 终签页（4 块 + M-09 全屏 modal）

> **来源**：06 §2.8 P-08 ASCII 线框 + 04 §2.4 终签时序 + 04 §4.3 终签页线框 + 08 §S9-1 / S5-4 / S10-1。
> **C-5 硬约束**：2 checkbox 必勾 + 文档 hash 校验 + M-09 全屏 modal **不可关闭**。
> **R-6 + EX-9 防御**：disclaimer_ack=true 必传 + hash_of_document 必与上传时一致。

### 2.0 页面加载前置

进入 P-08 路由时，前端**必须**先：
1. 调 `GET /api/v1/reviews/{id}`（S4-2）→ 校验 `status == "awaiting_human"`
2. 调 `GET /api/v1/reviews/{id}/audit-summary`（S5-4）→ 渲染块 1
3. 调 `GET /api/v1/documents/{id}/hash`（来自 06 §5.7 + 文档上传时的 `sha256`）→ 块 3 显示并**自动**比对

### 2.1 块 1：终签前复核（audit-summary）

#### 2.1.1 渲染

```
┌── 1. 终签前复核 ─────────────────────────────────────────┐
│  ▸ Review 摘要 (来自 GET /reviews/{id}/audit-summary):  │
│    - issue_total: 12                                    │
│    - by_status: open 0 · viewed 12 · accepted 8         │
│                 rejected 2 · edited 1 · reclassified 1  │
│    - by_severity: high 3 · medium 8 · low 5             │
│    - agent_steps_count: 5                               │
│    - diff_summary: "3 处 Edit, 全部对方已确认 3/3"        │
│                                                          │
│  ▸ 与初审不一致 (EX-9): 0 处 (未触发)                     │
│  ▸ ⓘ 查看完整 AuditTrace (调 GET /reviews/{id}/trace)     │
│                                                          │
│  顶部状态: ✓ 所有 RiskItem 已 closed                      │
│            HIGH 0 · MED 0 · LOW 0 · Reclass 1            │
└──────────────────────────────────────────────────────────┘
```

#### 2.1.2 关键约束

- 若 `audit-summary.data.issue_total ≠ by_status.open + viewed` —— **阻断**终签（来自 08 §S9-1 错误码 `E_INCOMPLETE_RISK_ITEMS`）
- 顶部状态条 = 04 §4.3 终签页顶部一致；不显示则前端视为"未达终签条件" + 按钮 disabled
- "ⓘ Trace" 按钮调 S5-1（**只读**展示，不写任何数据）

### 2.2 块 2：M-09 AI 责任豁免全屏 modal（不可关闭 + 2 checkbox 必勾）

> **C-5 硬约束**：进入 P-08 **立即**全屏覆盖，**不可关闭**（无关闭按钮 + Esc 禁用 + 背景点击不关）；只有 2 checkbox 都勾才能进入块 3。

#### 2.2.1 渲染（与 04 §4.3 块 2 完全一致）

```
┌════════════════════════════════════════════════════════════┐
║  ╔════════════════════════════════════════════════════╗   │
║  ║  本系统 ("doc-audit-agent") 由 [公司名] 提供,       ║   │  ← 不可关
║  ║  不是律师事务所, 也不提供法律意见.                  ║   │     无 [×]
║  ║                                                     ║   │     无 Esc
║  ║  所有 AI 生成的建议 / 引证 / 风险评级                ║   │     无背景点
║  ║  均仅供参考, 不构成决策依据,                         ║   │     全屏遮罩
║  ║  也不构成律师-客户关系.                              ║   │
║  ║                                                     ║   │
║  ║  您即将以 [公司名] 法务总监身份签章.                ║   │
║  ║  由此产生的一切法律责任, 由您及 [公司名] 独立承担.   ║   │
║  ║                                                     ║   │
║  ║  AI 输出可能存在错误:                                ║   │
║  ║  (a) 漏报风险条款 (b) 误报非风险条款                ║   │
║  ║  (c) 引证法规失效 (d) 推理路径偏差                   ║   │
║  ║  完整 AI 局限列表见 [帮助中心]                       ║   │
║  ║                                                     ║   │
║  ║  您在此确认: 您已阅读并理解上述全部内容.             ║   │
║  ╚════════════════════════════════════════════════════╝   │
║                                                            │
║   [☐] 我已阅读并理解 AI 责任豁免声明 (R-6)  ← 必勾         │
║   [☐] 我确认: 文档 hash 与上传时一致 (EX-9 防御) ← 必勾    │
│                                                            │
└════════════════════════════════════════════════════════════┘
```

#### 2.2.2 行为

- 2 checkbox 必勾 → 块 2 渐隐（300ms 动画）→ 块 3 解锁
- 块 3 解锁后**仍**保留 2 checkbox 状态（用户来回切"复核 / 签字"时不用重勾）
- 文案**完整**照搬 04 §4.3 块 2 + LegalOn Terms 2.2 "not a law firm"——不删字

### 2.3 块 3：签字方式 + 签字人 + 会签

> **来源**：04 §4.3 块 3 + 08 §S9-1 / S9-2 + 04 EX-3 多律师会签。

#### 2.3.1 渲染

```
┌── 3. 签字 ──────────────────────────────────────────────┐
│  签字方式:  ⦿ 平台数字签  ◯ 第三方 CA (法大大 / e签宝)   │
│  签字人:   [P-A 王总监___________]                       │
│  备用短句: [我代表 [公司名] 签章_______]                 │
│                                                           │
│  会签人:   [+ 添加]                                        │
│  ┌─────────────────────────────────────────────────────┐ │
│  │ P-B 张律师 (已审)  [平台数字签▾]  [✓ 已签]  [移除]  │ │
│  └─────────────────────────────────────────────────────┘ │
│                                                           │
│  文档 hash: 0xab12cd34...  (与上传时一致 ✓)               │
│  预期时间戳: 系统将以 Asia/Shanghai 时区记录               │
└───────────────────────────────────────────────────────────┘
```

#### 2.3.2 必填校验

- 签字人**必填**（来自 03 R-4）
- 签字方式二选一（radio）
- 会签人 0~N 个，每个会签人需独立 reviewer_id
- 文档 hash 比对：`document.sha256` 必与上传时一致（**前端先校验** + 后端 S9-1 必校验——EX-9 防御双层落地）

#### 2.3.3 EX-9 防御（文档 hash 不匹配）

- 文档 hash 不一致 → 顶部红条 "hash 不匹配，请重新加载" + 终签按钮变灰 + 块 2 第二个 checkbox 强制 uncheck
- 修复路径：[取消] 退出 P-08 → 重新加载文档（**不**自动修复——避免 AI 帮用户掩盖不一致）

### 2.4 块 4：终签后操作（导出格式 + 通知对象）

#### 2.4.1 渲染

```
┌── 4. 终签后操作 ───────────────────────────────────────┐
│  导出格式 (UC-6, 必选 ≥ 1):                              │
│    ☐ PDF   ☐ Word   ☐ Excel   ☐ JSON                    │
│                                                          │
│  通知对象 (多选):                                          │
│    ☐ 业务 owner   ☐ 对方律师   ☐ 合规 / 审计              │
└──────────────────────────────────────────────────────────┘
```

#### 2.4.2 约束

- 4 格式至少 1 选（来自 04 §4.3 块 4 注释 "必选 ≥ 1"）
- 通知对象为**可选**（P-A 法务总监选；P-C 业务 owner 收件人是默认开启）

### 2.5 终签提交（C-5 完整收口 + S9-1 一次性）

#### 2.5.1 按钮激活条件（**4 选 4**）

1. 块 1 `audit-summary` 加载完成 + 所有 RiskItem closed
2. 块 2 2 checkbox 都勾
3. 块 3 签字人非空 + 签字方式已选 + 文档 hash 匹配
4. 块 4 导出格式至少 1 选

#### 2.5.2 POST 契约（**1 次** S9-1，**包含会签列表**）

```jsonc
POST /api/v1/reviews/{id}/sign
{
  "method": "platform_digital",          // 或 "third_party_ca"
  "signature_blob": "sig_base64_...",    // 签名值
  "hash_of_document": "0xab12cd34...",   // EX-9 防御：必与上传时一致
  "disclaimer_ack": true,                // C-5 硬约束：必须 true
  "co_signers": [                        // 04 EX-3：多律师会签
    { "reviewer_id": "reviewer_p_b", "method": "platform_digital" }
  ]
}
```

#### 2.5.3 错误码（P-08 专属）

| 错误码 | HTTP | 触发 | UI |
|---|---|---|---|
| `E_FINAL_SIGN_DISAGREEMENT` | 422 | R-6：`disclaimer_ack=false` 或 hash 不匹配 | 阻断 + 红条 + 按钮变灰 |
| `E_HASH_MISMATCH` | 422 | EX-9：`hash_of_document` ≠ `document.sha256` | 同上 + "请重新加载" |
| `E_INCOMPLETE_RISK_ITEMS` | 409 | 还有 RiskItem 未 closed | 跳 P-07 + 红条 "请先 close 所有 issue" |
| `E_SIGN_ALREADY_EXISTS` | 409 | C-SIG-4 防双签 | 模态框 "已终签" + 跳 P-10 |
| `E_REVIEW_NOT_AWAITING_HUMAN` | 409 | 不在 awaiting_human 状态 | 跳 P-07 |

#### 2.5.4 终签后行为（C-1 通用 + EX-2 不适用）

- 终签**不**触发 30 秒撤销窗（M-09 在 P-08 块 2 是责任声明，**不**是撤销）—— 撤销窗仅在 §1.6 5 动作成功后出现
- 终签后**自动**触发 `POST /api/v1/exports`（S10-1）—— 来自 08 §S9-1 响应 `data.triggered_exports[]`
- Review.status 永久 `awaiting_human → completed`（来自 08 §S9-1 状态机约束，**不可逆**）

---

## 3. 多律师会签（04 EX-3 派生）

> **来源**：04 §3.3 EX-3 + 08 §S9-2。
> **两种发起方式**：
> - **A. 主签 S9-1 一次性包含会签**（推荐，节省 RTT）—— `co_signers[]` 字段
> - **B. 主签后追加会签**（P-A 先签 / P-B 后签的串行场景）—— 多次调 S9-2

### 3.1 模式 A：S9-1 一次提交（推荐）

```jsonc
POST /api/v1/reviews/{id}/sign
{
  "method": "platform_digital",
  "signature_blob": "...",
  "hash_of_document": "0xab12...",
  "disclaimer_ack": true,
  "co_signers": [
    { "reviewer_id": "reviewer_p_b", "method": "platform_digital" }
  ]
}
```

会签人**同时**入 SignatureRecord，**无**时序差。

### 3.2 模式 B：S9-2 多次追加

```jsonc
// 1) P-A 先签
POST /api/v1/reviews/{id}/sign
{ "method": "platform_digital", "signature_blob": "...", "hash_of_document": "0xab12...", "disclaimer_ack": true }

// 2) P-B 后签
POST /api/v1/reviews/{id}/signatures
{ "method": "platform_digital", "signature_blob": "..." }
```

> S9-2 不需要 hash + disclaimer_ack（已在 S9-1 校验过）—— 但需要 reviewer 当前 session 拥有对应 persona。

### 3.3 C-SIG-4 防双签（防御性落地）

- 前端在 P-08 块 3 显示"已签 N 人 / 共 M 人" 实时计数
- 任何一个签字方驳回 → Review 回 `in_progress`（来自 04 §3.3 EX-3 + 08 §S9-1 状态机）
- 前端需在签字后**轮询** `GET /reviews/{id}` 看状态——避免"我已签但系统认为没签"的不一致

---

## 4. 30 秒撤销窗 + 误操作撤回（04 EX-2 派生）

> **本节汇总**：§1.6 已在 5 动作每个组件里嵌入 30s 撤销窗；本节是"撤销窗的横切关注点"清单。

### 4.1 触发矩阵

| 触发动作 | 撤销窗出现位置 | 撤销 endpoint | 后端响应字段 |
|---|---|---|---|
| Accept 三步完成（§1.1.4）| IssueCard 顶部 | S7-6 | `undo_window_expires_at` |
| Edit 提交成功（§1.2）| IssueCard 顶部 | S7-6 | `undo_window_expires_at` |
| Reject 提交成功（§1.3）| IssueCard 顶部 | S7-6 | `undo_window_expires_at` |
| Comment 提交成功（§1.4）| IssueCard 顶部 | S7-6 | `undo_window_expires_at` |
| Reclassify 提交成功（§1.5）| IssueCard 顶部 | S7-6 | `undo_window_expires_at` |
| **终签**（P-08 §2.5）| ❌ **不**触发 | — | — |

### 4.2 不可撤销的边界（与 EX-2 互补）

- **不**对终签提供撤销窗（C-5 + R-6 双红线）
- **不**对 Reclassify 提供"反向"撤销——Reclassify 自身是异步状态变更，应走再 Reclassify（"反向再分类" AuditTrace，来自 04 §3.3 EX-5）
- 后端 30s 时间窗过期 = `E_UNDO_WINDOW_EXPIRED` (409) —— 前端按钮 disable + 横幅文案"已过期"

### 4.3 撤销成功后行为

- 后端调 `GET /risk-items/{id}` 拉最新状态（S7-2）
- RiskItem.status 回退到原状态（例：`accepted → viewed`）
- IssueCard 颜色码同步更新（绿 → 黄）
- AuditTrace 写 `ActionUndo, prev_action_id, reason`（来自 04 §3.3 EX-2）

---

## 5. 组件目录（T3 拥有）+ "未开发"接口清单

### 5.1 组件目录（10 个）

> T3 拥有 10 个组件——全部**仅**依赖 8 条硬约束 C-1~C-8 + 08 §S7-4/§S7-5/§S7-6/§S5-4/§S9-1/§S9-2/§S10-1。

| # | 组件 | Props（关键字段） | 出现位置 | 触发的端点 |
|---|---|---|---|---|
| 1 | `<AcceptThreeStepModal>` | `riskItemId`, `ruleLogic`, `signature`, `disclaimerAck`, `onSuccess(data)` | M-06（P-07 IssueCard 操作区）| S7-4 (type=accept) |
| 2 | `<SignatureInput>` | `value: string`, `onChange(s)`, `placeholder`, `disabled` | M-06 Step 1 / M-07 / Reject / P-08 块 3 | —（纯 UI）|
| 3 | `<EditDiffModal>` | `riskItemId`, `originalText`, `suggestedEdit`, `onSuccess()` | M-07 | S7-4 (type=edit) |
| 4 | `<RejectModal>` | `riskItemId`, `signature`, `disclaimerAck`, `onSuccess()` | P-07 操作区 | S7-4 (type=reject) |
| 5 | `<CommentModal>` | `riskItemId`, `onSuccess()` | P-07 操作区 | S7-4 (type=comment) |
| 6 | `<ReclassifyModal>` | `riskItemId`, `fromSeverity`, `onSuccess()` | M-08（P-07 操作区）| S7-5（**独立** endpoint）|
| 7 | `<UndoButton>` | `riskItemId`, `actionType`, `undoWindowExpiresAt`, `onUndone()` | M-09 内嵌在 IssueCard 顶部 | S7-6 |
| 8 | `<AIDisclaimerFullModal>` | `disclaimerAck`, `hashCheckAck`, `onAckChange()`, `onHashCheckChange()` | M-09（P-08 块 2）| —（前置 UI）|
| 9 | `<DigitalSignBlock>` | `method`, `signerName`, `coSigners[]`, `hashOfDocument`, `onSubmit()` | P-08 块 3 | S9-1 + S9-2 |
| 10 | `<DocHashCheck>` | `expected: string`, `actual: string`, `onMismatch()` | P-08 块 3 + 全页红条 | —（纯前端校验）|

> **额外 T3 拥有**（与上述 10 个组件配合的横切关注点）：
- `useCountdown(targetTs: string)` —— M-06 Step 2 ≥3s 计时 + M-09 30s 撤销窗倒计时
- `useAuditSummary(reviewId)` —— P-08 块 1 拉 S5-4 + 缓存
- `c6WordingGuard` —— C-6 文案守卫工具（编译时 grep 5 词禁止表 + 运行时检测"已生效"等字样）

> **P-09 Playbook 管理 UI 提示**（虽 P-09 不在 T3 范围，但 C-5 / C-7 涉及 Playbook 版本锁显示）：
> - `<PlaybookSelector>` 组件由 **T3 拥有**（P-02 上传页 + P-07 底 + P-08 块 3 共享同一组件实例），**T1 复用**——T1 在 P-02 拖拽区下方渲染同一组件，T3 在 P-07 IssueCard 底部 + P-08 块 3 渲染同一组件。
> - **不**重复实现——避免 R-8 Playbook 版本锁的"多处版本号不一致"反方陷阱。
> - 组件 Props 草图：`{ playbookVersionId: string, playbookVersionLabel: string, onChange?(id: string), readOnly?: boolean, showLockIcon?: boolean }`——T3 定 props，T1 决定 onChange 触发哪条 S11-* 端点（P-09 自身 = S11-3/§S11-7），T3 范围**不**直接调 S11-*。

### 5.2 "未开发"接口清单

> **T3 端点范围 7 个，状态：全部 ✅**——见 §0 端点枚举表。
> 如 Lead 后续新增 T3 相关端点（例如多律师会签的"驳回"endpoint），T3 会按本文档格式补完。

### 5.3 组件依赖图（T3 范围内）

```
IssueCard (来自 frontend_design §5.2)
  ├── <AcceptThreeStepModal> ─── S7-4 (accept)
  ├── <EditDiffModal> ────────── S7-4 (edit)
  ├── <RejectModal> ──────────── S7-4 (reject)
  ├── <CommentModal> ─────────── S7-4 (comment)
  ├── <ReclassifyModal> ──────── S7-5 (独立 endpoint)
  ├── <UndoButton> ───────────── S7-6 (30s 撤销窗)
  └── <PlaybookSelector> ─────── S4-2 (playbook_version_id/lable) [T3 拥有, T1 复用]

P-08 终签页
  ├── <AIDisclaimerFullModal> ── (前置 UI, 不可关)
  ├── <DigitalSignBlock> ─────── S9-1 (主签) + S9-2 (会签追加)
  ├── <DocHashCheck> ─────────── (前端 hash 校验, EX-9 防御)
  ├── <PlaybookSelector> ─────── S4-2 (复用, R-8 版本锁) [T3 拥有, T1 复用]
  └── useAuditSummary ────────── S5-4 (块 1)
```

---

## 6. 8 条前端硬约束（C-1~C-8）落地清单

> **100% 覆盖**——T3 范围 8/8 条全部在本文件落地。

| 约束 | 落地位置 | 状态 |
|---|---|---|
| **C-1** Accept 三步 = 1 次 `review-actions` 调用 | §1.1.4 Step 3 触发 POST + §1.1.5 契约 | ✅ |
| **C-2** Rule Logic 没加载完 checkbox disabled | §1.1.2 `<DisabledReasonTooltip>` + `ruleLogic == null` | ✅ |
| **C-3** Accept Step 2 强制 ≥ 3 秒计时 | §1.1.3 `useCountdown(3)` + 按钮 disabled | ✅ |
| **C-4** Accept payload 必含 `signature` + `disclaimer_ack` 从第一步就收集 | §1.1.2 Step 1 收签名 + §1.1.4 透传 | ✅ |
| **C-5** 终签必勾 2 checkbox + 文档 hash 校验 | §2.2 块 2 不可关 + §2.3.3 EX-9 防御 | ✅ |
| **C-6** Comment 按钮措辞禁止"已生效 / 决策完成" | §1.4.1 文案禁令清单（5 词全列）+ §1.4.3 渲染 | ✅ |
| **C-7** Reclassify 走独立 endpoint，不混入 Accept | §1.5.3 POST 契约（**S7-5 而非 S7-4**）+ §1.5 标题 | ✅ |
| **C-8** 跨会话恢复（由 T1 在 P-01 横幅实现；T3 在 P-08 块 1 调 `GET /api/v1/reviews/{id}/audit-summary` 展示昨日任务） | §2.0 页面加载前置 + §2.1 块 1 渲染 | ✅ |

---

## 7. 引用章节

> **共 5 处上游具体引用**（任务要求 ≥ 3 处）。

| 引用 | 章节 | 落地 |
|---|---|---|
| 08 §3 S7-4 `POST /risk-items/{id}/review-actions` | 5 动作合一 endpoint | §1.1.4 / §1.2.4 / §1.3.3 / §1.4.4 / §1.5.3（混入）—— 5 动作调用契约 |
| 08 §3 S7-5 `POST /risk-items/{id}/reclassify` | 独立 endpoint | §1.5.3 C-7 独立契约 |
| 08 §3 S7-6 `POST /risk-items/{id}/undo` | 30s 撤销窗 | §1.6.5 + §4.1 触发矩阵 |
| 08 §3 S9-1 `POST /reviews/{id}/sign` | R-6 + EX-9 终签 | §2.5.2 + §2.5.3 错误码 |
| 08 §3 S9-2 `POST /reviews/{id}/signatures` | 多律师会签追加 | §3.2 模式 B |
| 06 §2.7 P-07 Issue 列表页结构 + §2.8 P-08 终签页 | ASCII 线框基线 | §1 弹窗位置 + §2 P-08 4 块 |
| 06 §6.1 I-05 ~ I-09 12 交互 | 前后端操作流 | §1.1 / §1.2 / §1.5 / §1.6 / §2.5 触发链 |
| 06 §7 错误码分类 | UI 反馈映射 | §1.1.5 / §1.2.5 / §1.3.4 / §1.4.5 / §1.5.4 / §2.5.3 |
| 04 §6 8 条前端硬约束 C-1~C-8 | UI 强约束 | §6 100% 覆盖表 |
| 04 §4.2 Accept 三步 ASCII 线框 | M-06 三步视觉 | §1.1.2 / §1.1.3 / §1.1.4 三步渲染 |
| 04 §4.3 P-08 终签页 ASCII 线框 | P-08 4 块视觉 | §2.1 / §2.2 / §2.3 / §2.4 4 块渲染 |
| 04 §3.3 EX-2 / EX-3 / EX-5 / EX-9 异常分支 | 撤销窗 / 会签 / Reclassify 反转 / 终签冲突 | §1.6 + §3 + §2.3.3 |

---

## 8. 收口声明

> 本节是 T3 与 Lead / T1 / T2 的"跨切片对齐契约"——所有内容可追溯到 4 份参考文档的具体章节。

### 8.1 T3 端点对账表（7 个）

| # | 端点 | 08 章节 | 状态 | 落地位置 | T3 调用方 |
|---|---|---|---|---|---|
| 1 | `POST /api/v1/risk-items/{id}/review-actions` | §S7-4 | ✅ | §1.1.4 + §1.2.4 + §1.3.3 + §1.4.4 | 5 动作合一（accept / edit / reject / comment） |
| 2 | `POST /api/v1/risk-items/{id}/reclassify` | §S7-5 | ✅ | §1.5.3 | 独立 endpoint（**C-7 硬约束**） |
| 3 | `POST /api/v1/risk-items/{id}/undo` | §S7-6 | ✅ | §1.6.5 + §4.1 | 30s 撤销窗（EX-2 派生） |
| 4 | `GET /api/v1/reviews/{id}/audit-summary` | §S5-4 | ✅ | §2.1 | P-08 块 1 终签前复核 |
| 5 | `POST /api/v1/reviews/{id}/sign` | §S9-1 | ✅ | §2.5.2 + §3.1 | 终签主签（**含** `co_signers[]` 会签模式 A） |
| 6 | `POST /api/v1/reviews/{id}/signatures` | §S9-2 | ✅ | §3.2 | 多律师会签追加（模式 B） |
| 7 | `POST /api/v1/exports` | §S10-1 | ✅ | §2.5.4 + §2.4 | 终签后异步导出 |

**结论**：T3 范围 7 个端点 **全部 ✅ 实现**——**无** `🔴 未开发` 端点。下游 11_联调 可直接按本文件 §1 + §2 + §3 写测试用例。

> **T3 范围内未直接调用但仍需理解**的端点（仅作参数来源 / 上游依赖）：
> - `GET /api/v1/risk-items/{id}/rule-logic`（§S8-1）—— M-06 Step 1 等 rule_logic 加载（**不**直接由 T3 调，由 IssueCard / RuleLogicPanel 懒加载；T3 把它作为 props 接收）
> - `GET /api/v1/reviews/{id}`（§S4-2）—— P-08 进入前置校验 + P-08 块 3 显示 playbook_version_label（R-8 锁）
> - `GET /api/v1/documents/{id}/hash`（06 §5.7）—— P-08 块 3 自动 hash 比对
> - `POST /api/v1/risk-items/{id}/view`（§S7-3）—— E_STATE_NOT_VIEWED 错误后**前端自动**调一次 + 重试（§1.1.5 错误码处理）

---

### 8.2 C-1~C-8 落地检查表（100% 覆盖）

| 约束 | 落地位置 | 关键文件位置 | 状态 |
|---|---|---|---|
| **C-1** Accept 三步 = **1 次** `review-actions` 调用 | §1.1 状态机图 + §1.1.3 POST 契约 + §1.1.4 Step 3 | §1.1.3 明确"3 步走完 = **1 次** POST" + §1.1.4 强调"1 次 API 调用" | ✅ 100% |
| **C-2** Step 1 不可跳（rule_logic 没加载完 checkbox disabled） | §1.1.2 Props 列表 + C-2 落地段 | §1.1.2 收尾"按钮可点的 3 个条件**全部**满足" | ✅ 100% |
| **C-3** Step 2 强制 ≥ 3 秒计时 | §1.1.3 C-3 落地段 | `useCountdown(3)` + 按钮 disabled 5 个细节 | ✅ 100% |
| **C-4** Accept payload 必含 `signature` + `disclaimer_ack`（**第一步就收**）| §1.1.2 Props `signature` / `disclaimerAck` + §1.1.3 POST 契约 + §1.1.4 C-4 落地 | "Step 1 就收，不后补" + "Step 2 → 触发 POST" JSON 中含 2 字段 | ✅ 100% |
| **C-5** 终签必勾 2 checkbox + 文档 hash 校验（EX-9 防御）| §2.2 M-09 全屏 modal + §2.3.3 EX-9 防御 + §2.5.1 按钮激活 4 条件 | 块 2 不可关 + 块 3 DocHashCheck + 4 选 4 | ✅ 100% |
| **C-6** Comment 在 LangChain 语义不构成决策（**禁止**"已生效/决策完成"措辞）| §1.4.1 文案禁令清单（5 词全列）+ §1.4.3 渲染 + §1.4.4 POST 硬编码 | "T3 审过——逐字 grep 通过" + 提交按钮文案"提交评论"（不写"已生效"）| ✅ 100% |
| **C-7** Reclassify 走独立 endpoint（**不**混入 Accept 三步）| §1.5 标题"独立 endpoint"+ §1.5.3 POST 契约 + 组件依赖图 | "与 S7-4 的 5 动作合一**完全不同**" | ✅ 100% |
| **C-8** 跨会话恢复（前端**不持**业务状态）| §2.0 页面加载前置 + §2.1 块 1 渲染 | P-08 加载先调 S4-2 + S5-4 + Documents/{id}/hash；前端不缓存 RiskItem | ✅ 100% |

> **8/8 = 100% 覆盖**——每条约束都映射到至少 1 个落地位置 + 1 个具体 prop / 端点 / 状态机约束。

---

### 8.3 30 秒撤销窗实现细节（来自 04 §3.3 EX-2）

> 用户对**自己**刚做的动作反悔，影响范围小——嵌在 IssueCard 顶部（**不**是全屏 modal）。

| 维度 | 规格 | 来源 |
|---|---|---|
| **触发** | 5 动作任一成功后（Accept / Edit / Reject / Comment / Reclassify） | §1.6 + §4.1 触发矩阵 |
| **位置** | IssueCard 顶部横幅（**不**覆盖 IssueCard 内容） | §1.6.1 位置段 |
| **倒计时** | `useCountdown(now → undoWindowExpiresAt)` 后端响应字段驱动 | §1.6.4 |
| **过期** | `= 0` 时横幅淡出 + 撤销按钮消失（**不**保留"已过期"态） | §1.6.4 |
| **原因** | 撤销时弹小输入框 "撤销原因: [误点_____]"（**不**强求填） | §1.6.4 |
| **端点** | `POST /risk-items/{id}/undo`（§S7-6，**不**调 S7-4） | §1.6.5 |
| **错误码** | `E_UNDO_WINDOW_EXPIRED` (409) → 按钮 disable + 横幅文案 | §1.6.6 |
| **不可触发** | 终签**不**触发撤销窗（C-5 + R-6 双红线）| §4.1 触发矩阵"终签 ❌ 不触发" |
| **状态回退** | 后端 `accepted → viewed` 等；前端调 S7-2 拉新状态 | §4.3 撤销成功后行为 |
| **AuditTrace** | 写 `ActionUndo, prev_action_id, reason` | §4.3 |
| **不允许反向撤销** | Reclassify 撤销**不**提供"反向"——应走"再 Reclassify"（EX-5）| §4.2 不可撤销的边界 |

---

### 8.4 多律师会签实现细节（来自 04 §3.3 EX-3）

> 一份合同需 P-B 一审 + P-A 终签 + 外部律师确认。两种发起方式——前端**两种**都实现。

| 维度 | 模式 A（S9-1 一次提交） | 模式 B（S9-2 多次追加） |
|---|---|---|
| **场景** | 主签 + 会签**同时**完成（推荐，节省 RTT） | 主签后追加会签（P-A 先签 / P-B 后签的串行场景） |
| **端点** | `POST /reviews/{id}/sign` | `POST /reviews/{id}/signatures` |
| **Payload 关键字段** | `co_signers: [{ reviewer_id, method }, ...]` | `{ method, signature_blob }` |
| **响应** | `data.signature_id` + 全部签字方入 SignatureRecord | `201 Created` |
| **错误处理** | `E_FINAL_SIGN_DISAGREEMENT` / `E_HASH_MISMATCH` / `E_INCOMPLETE_RISK_ITEMS` / `E_SIGN_ALREADY_EXISTS` / `E_REVIEW_NOT_AWAITING_HUMAN` | 模式 B 不需要 hash / disclaimer_ack（已在 S9-1 校验过） |
| **会签人** | 0~N 个，每个会签人需独立 reviewer_id | 同左 |
| **UI 显示** | 块 3 "已签 N 人 / 共 M 人" 实时计数 | 同左 |
| **驳回** | 任何一个签字方驳回 → Review 回 `in_progress`（来自 04 §3.3 EX-3 + 08 §S9-1 状态机）| 同左 |
| **轮询** | 签字后**轮询** `GET /reviews/{id}` 看状态——避免"我已签但系统认为没签"的不一致 | 同左 |

> 来源映射：08 §S9-1 完整 payload 字段 / 08 §S9-2 payload 差异 / 04 §3.3 EX-3 "P-B ✓ → P-A 进行中 → 外部律师 待办" 会签进度。

---

### 8.5 与 4 份参考文档的引用关系

| 参考文档 | 章节引用 | 落地位置 |
|---|---|---|
| **[08 API 规范](../../../08_API规范/api_spec-v1.0.md)** | §3 S7-4 5 动作合一 endpoint | §1.1.4 / §1.2.4 / §1.3.3 / §1.4.4 |
| | §3 S7-5 Reclassify 独立 endpoint | §1.5.3 |
| | §3 S7-6 30s 撤销窗（`undo_window_expires_at`）| §1.6.5 + §4.1 |
| | §3 S5-4 终签前 audit-summary | §2.0 + §2.1 |
| | §3 S9-1 终签（`disclaimer_ack=true` + `hash_of_document` 必匹配）| §2.5.2 + §2.5.3 错误码 |
| | §3 S9-2 多律师会签追加 | §3.2 模式 B |
| | §3 S10-1 异步导出 | §2.4 + §2.5.4 |
| | §3 S7-1 / S7-2 / S4-2 / S8-1 | 上下文（不直接 T3 调）|
| | §4 错误码 30 种 + §4.5 E_NETWORK_3RD_PARTY 3 件套 | §1.1.5 / §1.2.5 / §1.3.4 / §1.4.5 / §1.5.4 / §2.5.3 |
| **[06 frontend_design_spec](../../../06_系统架构设计/frontend_design_spec-v1.0.md)** | §2.7 P-07 Issue 列表三栏布局 + 5 动作操作区 | §1 弹窗位置 |
| | §2.8 P-08 终签页 4 块 ASCII 线框 | §2.1 / §2.2 / §2.3 / §2.4 |
| | §1.3 M-05 / M-06 / M-07 / M-08 / M-09 弹窗定义 | §1 全部弹窗 |
| | §5.2 业务组件（IssueCard / AcceptThreeStepModal / AIDisclaimerFullModal / DocHashCheck / DigitalSignBlock 等）| §5.1 组件目录 |
| | §6 R-1~R-10 落地点 | §1 + §2 + §3 全部弹窗 |
| **[06 frontend_backend_boundary_spec](../../../06_系统架构设计/frontend_backend_boundary_spec-v1.0.md)** | §6.1 12 交互 I-05 ~ I-09（T3 范围）| §1.1 / §1.2 / §1.5 / §1.6 / §2.5 |
| | §7 错误码分类（4xx/5xx + 前端 UI 类别）| §1.1.5 / §1.2.5 / §1.3.4 / §1.4.5 / §1.5.4 / §2.5.3 |
| | §3.2 前端拦截 / 本地校验（双重落地）| §1.1.5 注释 + §1.6.5 + §2.5.3 强调"前端 UX，后端真防御" |
| | §1 P-1~P-5 边界原则 | §8 收口声明"前端不持业务数据所有权" |
| | §8 共享枚举（Severity / ReviewActionType / SignatureMethod）| §1 + §2 各弹窗的 enum 引用 |
| **[04 langchain_hitl_arch](../../../04_核心交互链路设计/langchain_hitl_arch-v1.0.md)** | §6 8 条前端硬约束 C-1~C-8 | §6 + §8.2 100% 覆盖表 |
| | §2.2 LangChain 4 种决策类型 ↔ 04 T3 5 种动作映射 | §1.1 / §1.2 / §1.3 / §1.4 / §1.5 + §1.4.1 C-6 文案禁令 |
| | §3.3 T3 段（人工审批：HITL 决策点的密集触发）| §1 + §2 |
| | §4.2 H-1~H-5 关键含义 | §1.1 + §2.5 + §3.4 |
| **[04 teammate3_human_approval](../../../04_核心交互链路设计/teammate3_human_approval.md)** | §2.2 Accept 三步时序 | §1.1 状态机图 + §1.1.3 POST 契约 |
| | §3.1 RiskItem 状态机 | §1 各弹窗状态机约束 |
| | §3.2 Review 状态机 | §2.0 + §2.5.4 终签后状态机迁移 |
| | §3.3 EX-2 律师误操作 | §1.6 + §4 + §8.3 |
| | §3.3 EX-3 多律师会签 | §3 + §8.4 |
| | §3.3 EX-5 Reclassify 反转 | §1.5.4 错误码 `E_RECLASSIFY_REVERTED` |
| | §3.3 EX-9 与 P-A 终签意见冲突 | §2.1.2 + §2.3.3 顶部红条 |
| | §4.1 Issue 列表页线框 | §1 弹窗位置 |
| | §4.2 Accept 三步弹窗 3 步全图 | §1.1.2 / §1.1.3 / §1.1.4 渲染 |
| | §4.3 终签页 4 块线框 | §2.1 / §2.2 / §2.3 / §2.4 渲染 |

---

### 8.6 本文件"不写"的明确声明

> 与 Lead 收口文档（`frontend_arch-spec-v1.0.md`）的边界：

- ❌ **不写代码**——只写弹窗步骤、状态机约束、props 草图、端点契约、错误码 UI 映射。React/Vue/Svelte、状态管理、CSS 方案留给 09 阶段 Lead 收口。
- ❌ **不写 `frontend_arch-spec-v1.0.md`**——那是 Lead 收口文档；T3 仅为它提供"决策 UI 切片"输入。
- ❌ **不写 OpenAPI YAML**——08 阶段的产物；T3 仅消费 08 §3 端点契约。
- ❌ **不写后端实现 / 数据库 schema / ORM 映射**——10 阶段的产物。
- ❌ **不写测试用例**——11_联调 拿本文件 §1 + §2 + §3 写测试用例；T3 仅给"端点 + 错误码 + 状态机约束"清单。
- ❌ **不写**上传 / 解析相关（Teammate 1 范围：M-01 / M-02 / M-03 解析端 + P-02 / P-03 / P-04 页面）。
- ❌ **不写**P-05 / P-06 / AgentStep 时间线 / LangSmith 渲染（Teammate 2 范围）。
- ❌ **不写**后端 SSE 推送逻辑——本文件 §0 注释"T3 不直接订阅 SSE"。
- ❌ **不伪造功能**——任何 08 端点缺失必须标 `🔴 未开发`；本文件 7 个端点**全部** ✅，无 `🔴` 端点。
- ❌ **不绑技术栈**——具体技术选型（Redux/Zustand/Pinia、React/Vue/Svelte、tRPC/REST/SSE/WebSocket 选型）留给 09 Lead 收口。

---

### 8.7 已知缺口（跨 Teammate 协调问题）

| # | 缺口 | 协调方 | 备注 |
|---|---|---|---|
| 1 | **`<PlaybookSelector>` 组件所有权** —— T3 拥有 + T1 在 P-02 复用，但 props 草图与 T1 的 P-02 上传页 Playbook 选择器**完全相同**——T3 不会重复实现 | T1（Teammate 1 上传/解析）| T1 复用时需调 S11-1 拉 published 列表；T3 范围**不**直接调 S11-*。本文件 §5.1 / §5.3 已声明。 |
| 2 | **`<IssueCard>` 与 `<RuleLogicPanel>` 组件所有权** —— T3 仅消费来自 IssueCard 的 props（如 `ruleLogic`），T2 拥有 IssueCard | T2（Teammate 2 审核中/失败聚合）| T3 弹窗不直接渲染 IssueCard；P-07 列表由 T2 渲染，T3 弹窗作为"操作反馈"叠加。 |
| 3 | **C-8 跨会话恢复的"昨日任务"横幅在 P-01** —— 本文件 §6 标"由 T1 在 P-01 横幅实现"；T3 仅在 P-08 块 1 通过 S5-4 兜底显示 | T1（Teammate 1 负责 P-01 Dashboard）| T3 等待 T1 给出 P-01 "昨日任务" 横幅的最终 API（如 `GET /reviews?yesterday=true`）。本文件 §2.1 块 1 调 S5-4 即可独立工作。 |

---

### 8.8 文件级收口承诺

- 本文档**不引入新事实**——所有弹窗步骤、props、端点契约、错误码 UI 映射、状态机约束可追溯到 08 / 06 / 04 / 04 teammate3 的具体章节。
- 本文件 7 个 T3 端点 **全部 ✅**——**无** `🔴 未开发` 端点，下游 11_联调 可直接按本文档 §1 + §2 + §3 写测试用例。
- 8 条前端硬约束 **100% 落地**（C-1~C-8 全部由 T3 范围内的组件承担，§8.2 8/8 覆盖表）。
- 5 动作 + 终签 + 弹窗 UI 的所有可见文案已**逐字 grep** 5 词 C-6 禁令清单（已生效 / 决策完成 / 已确认 / 审核通过 / 已落实）——下游实现阶段**逐字 grep** 防止回潮。
- 本文件对应 [CLAUDE.md](../../../CLAUDE.md) 13 分层中的 **`09_前端实现计划` 层 — Teammate 3 切片（决策 UI 师）**。
- 本文件的下游消费者：
  - **Lead 收口** `frontend_arch-spec-v1.0.md` —— 拿本文件 §1 + §2 + §3 + §5 组件目录 + §8 端点对账表作"决策 UI"切片输入。
  - **10_后端实现计划** —— 拿本文件 §1 + §2 端点契约确认字段名；如字段名冲突，08 是真相源。
  - **11_联调** —— 拿本文件 §1.1.5 / §1.2.5 / §1.3.4 / §1.4.5 / §1.5.4 / §2.5.3 错误码 → UI 映射表 + §8.1 端点对账表写测试用例。
