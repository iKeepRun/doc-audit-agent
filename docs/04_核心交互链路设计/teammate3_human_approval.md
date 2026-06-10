---
title: 核心交互链路 — 人工审批
role: Teammate 3 / 决策界面师
generated_at: 2026-06-10
scope: RiskItem 状态 + Review 状态 awaiting_human → completed / rejected
online_evidence: ≥ 3 处 URL
upstream: 03_业务问题建模 §5.1 G→I→K 段 + R-2/R-4/R-6/R-9/R-10
---

# 核心交互链路 — 人工审批

> 本文档只覆盖"律师 / 业务方看到 issue 列表后，如何完成最终决策"这一段。
> **不**覆盖上传、解析、Agent 审核——那是 Teammate 1 / Teammate 2 的范围。
> 入口承接 `03 §5.1` 流程图 G 节点（HITL 强制中断 → 律师 ReviewAction）→ K 节点（终签）。
> 必对齐的硬约束：`R-2 三色分离` / `R-4 Accept 三步` / `R-6 签章责任红线` / `R-9 HITL 不可绕过` / `R-10 批量与单份 UI 隔离`。
>
> 借鉴自反方 + 正向竞品（详见末尾参考资料）：Icertis Real-Time Clause Context 的 rule logic 显式化、Ironclad Approve+Insert 的"先看理由再点接受"两步范式、Spellbook Word 侧栏 issue card 的密度与色彩、LegalOn 的"10,000+ legal issues pre-built"issue 形态、幂律 MeCheck 的左右分栏 + 风险高亮、LangGraph `interrupt()` 决定的 approve / edit / reject / respond 四种决策类型。

---

## 1. 用户旅程图

本节覆盖 3 条平行的"决策旅程"——P-B 一线法务审 issue、P-C 业务 owner 审 issue、P-A 法务总监终签。3 条旅程**共享同一份 Issue 列表**和**同一份状态机**，但**触发条件、可见字段、必须执行的步骤不同**。

### 1.1 P-B 一线法务审 issue（最常见路径）

```mermaid
journey
    title P-B 一线法务 — Issue 审阅旅程
    section 进入
      系统邮件 / IM 通知: 4: P-B
      Dashboard 看到 High 红点: 3: P-B
      按 SLA / 优先级进入 Issue 列表: 5: P-B
    section 单条操作
      读 issue 卡片 + 原文高亮: 4: P-B
      点开 rule logic 看"为什么是风险": 5: P-B
      选 Accept 三步弹窗: 5: P-B
    section 对话 / 编辑
      圈选段落触发 UC-5 对话: 3: P-B
      改写建议人工二改后 Accept: 4: P-B
    section 完成
      整份文档 issue 全部 closed: 5: P-B
      进入终签页: 4: P-B
```

**文字描述**：
- **进入**：① 系统根据 `R-4'`（HITL 触发）发邮件 / IM 通知；② P-B 在 Dashboard 看到红点徽标 + SLA 倒计时（如"HIGH 风险·剩 22h 触发 aborted"）；③ 按优先级列表进入 Issue 列表页。
- **单条操作**：① 左侧导航 + 中部 issue 列表 + 右侧原文（Icertis 三栏布局 + 幂律 MeCheck 风险高亮）；② 点开 rule logic 看到"为什么这条是 High——引证法条 + Playbook 条目 + 推理路径"（Icertis Real-Time Clause Context 范式）；③ Accept 三步弹窗（详见 §4.2）——查看 rule logic → 二次确认 → Accept。
- **对话 / 编辑**：UC-5 多轮对话澄清（圈选 + 多轮问答，禁止"应 / 建议"决策性措辞）；如需修改条款则走 Edit modal + diff 视图（02 §4.2 避坑 7：删除不隐藏）。
- **完成**：整份文档的 RiskItem 全部 closed 后 → 进入终签页（§4.3）。

### 1.2 P-C 业务 owner 审 issue（自助型路径）

```mermaid
journey
    title P-C 业务 Owner — Issue 自助旅程
    section 进入
      收到"你负责的合同有 3 条建议"邮件: 4: P-C
      点链接进入简版 Issue 列表: 5: P-C
    section 阅读 + 决策
      看绿色 check / 黄色警示: 4: P-C
      对 High 风险点"问问 AI": 5: P-C
    section 提交
      Accept / Comment 后"提请律师复核": 4: P-C
      等律师回执: 3: P-C
```

**文字描述**：
- P-C 是"半法务"，**不能终签**——所以 Accept / Edit / Reject 按钮部分被禁。P-C 看到的是**简版卡片**：仅显示"通过 / 警告 / 高风险"三类，**没有**"建议改写"决策性措辞。
- P-C 的"Accept"实际语义是"我已读，提交律师复核"（**双层 Accept**：业务 Acknowledge + 律师 Accept）。R-9 HITL 不可绕过在此体现。
- P-C 触发的"问问 AI"走 UC-5 圈选多轮对话，**回答中禁止给"应如何签"措辞**（R-6 + UC-5 P0 防御）。

### 1.3 P-A 法务总监终签路径

```mermaid
journey
    title P-A 法务总监 — 终签旅程
    section 进入
      所有 RiskItem 状态为 viewed/closed: 5: P-A
      收到"待终签"通知: 4: P-A
    section 复核
      全量 diff 视图（不隐藏删除）: 3: P-A
      查看 AuditTrace 摘要: 4: P-A
    section 签章
      强制阅读 AI 责任豁免声明: 2: P-A
      数字签名 + 时间戳: 5: P-A
    section 导出
      选导出格式: 4: P-A
      审计报告存档: 5: P-A
```

**文字描述**：
- P-A 的入口是"所有 RiskItem 都已 closed"——系统自动触发"待终签"通知。
- 终签前**强制**弹出 AI 责任豁免声明（R-6 签章责任红线）——不可勾掉"我已读"。
- 数字签 + 时间戳 + 可选会签 / 多律师复核。
- 终签后只能走 UC-6 导出（PDF / Word / Excel / JSON）——含完整 AuditTrace。

---

## 2. 时序图（Mermaid sequenceDiagram）

本节展示 5 个核心子系统（前端 UI、Issue 服务、rule logic 服务、编辑 / 签字服务、导出服务）的交互。聚焦 4 个高风险动作的时序。

### 2.1 总体时序：进入 Issue 列表 → 三色加载

```mermaid
sequenceDiagram
    autonumber
    actor Lawyer as 律师(P-B)
    participant UI as Issue 列表 UI
    participant IssueSvc as Issue 服务
    participant RuleLogicSvc as rule logic 服务
    participant DocSvc as 文档 / 原文 服务
    participant TraceSvc as AuditTrace 服务

    Lawyer->>UI: 进入 Issue 列表页
    UI->>IssueSvc: GET /reviews/{rid}/risk-items
    IssueSvc-->>UI: RiskItem[] (按严重度 + 章节排序)
    UI->>RuleLogicSvc: 预取 rule logic (懒加载, 展开时才取)
    UI->>DocSvc: GET /documents/{did}/clauses (原文高亮坐标)
    DocSvc-->>UI: Clauses + citation 坐标
    UI-->>Lawyer: 三色编码渲染 (R-2)

    Note over Lawyer,UI: 律师点开第 1 条 High
    Lawyer->>UI: 点开 RiskItem R1
    UI->>RuleLogicSvc: GET /risk-items/{riid}/rule-logic
    RuleLogicSvc-->>UI: RuleLogic {citations, playbookRef, reasoning}
    UI->>DocSvc: GET /clauses/{cid} (右栏原文)
    DocSvc-->>UI: Clause 原文 (含 citation 高亮)
    UI-->>Lawyer: 显示 issue 卡片 + rule logic + 原文
```

**关键点**：
- rule logic 是**懒加载**——首屏不取，只在律师点开 RiskItem 时按需拉（避免 100+ issue 时的瀑布请求）。
- 三色渲染是**首屏必须**——前端不做"色盲友好"补全视为违反 R-2。
- 排序默认按"严重度降序 + 同级按业务优先级"——可在工具栏切换"按章节"。

### 2.2 Accept 三步弹窗的时序（R-4 强制）

```mermaid
sequenceDiagram
    autonumber
    actor Lawyer as 律师(P-B)
    participant Modal as Accept 三步弹窗
    participant RuleLogicSvc as rule logic 服务
    participant IssueSvc as Issue 服务
    participant TraceSvc as AuditTrace 服务
    participant NotifSvc as 通知服务

    Lawyer->>Modal: 点"Accept" 按钮
    Modal-->>Lawyer: Step 1: 展示 rule logic<br/>(引用 + 法规 + 推理路径)
    Lawyer->>Modal: 勾选"我已查看 rule logic"
    Modal->>RuleLogicSvc: 校验 rule logic 完整性
    RuleLogicSvc-->>Modal: ok / missing
    alt rule logic 缺失
        Modal-->>Lawyer: Step 1 阻塞, 必须先补 rule logic<br/>(防 auto-accept 衰减)
    end
    Lawyer->>Modal: 进入 Step 2
    Modal-->>Lawyer: Step 2: 二次确认<br/>"我确认接受该风险, 责任由我承担"
    Note over Lawyer,Modal: 强制 ≥3 秒后按钮才可点 (R-4')
    Lawyer->>Modal: 点击 "确认 Accept"
    Lawyer->>Modal: 输入 lawyer signature (姓 + 短句)
    Modal->>IssueSvc: POST /risk-items/{riid}/review-actions {type: "accept"}
    IssueSvc->>IssueSvc: 校验: RiskItem.status == viewed<br/>校验: Reviewer 角色 = 律师
    IssueSvc->>TraceSvc: 写 AuditTrace (ActionAccept, ts, reviewer, ruleLogicSnapshot)
    IssueSvc-->>Modal: 200 OK
    Modal->>NotifSvc: 异步: 通知下一条 issue / 通知 P-A
    Modal-->>Lawyer: Step 3 完成 + 返回列表 (该 issue 标绿)
```

**关键点**：
- Step 1 **不能跳过**——R-1 强制引用 + R-4 强制三步。
- Step 2 **强制 3 秒**（R-4' 派生规则）——防误点 / 防 auto-accept 衰减。
- Step 3 要求**律师签名**（姓 + 一句短句）——形成"显式背书"，落到 AuditTrace。
- Accept 后**不**立刻跳到下一条 issue（避免 02 §4.2 避坑 4 的"批量一键通过"温床）——而是返回列表，律师主动选下一条。

### 2.3 Edit（编辑条款）的时序 + diff 视图

```mermaid
sequenceDiagram
    autonumber
    actor Lawyer as 律师(P-B)
    participant Modal as Edit Modal
    participant DocSvc as 文档 / 原文 服务
    participant IssueSvc as Issue 服务
    participant TraceSvc as AuditTrace 服务

    Lawyer->>Modal: 点"Edit" 按钮
    Modal->>DocSvc: GET /clauses/{cid}/diff (对方原版 + 我方建议版)
    DocSvc-->>Modal: 双栏 diff (全量变更可见, 不隐藏删除)
    Lawyer->>Modal: 修改条款 / 增加批注
    Lawyer->>Modal: 选"提交改写"
    Modal->>IssueSvc: POST /risk-items/{riid}/review-actions<br/>{type: "edit", editedText, annotation}
    IssueSvc->>IssueSvc: 校验: editedText 不为空<br/>校验: 字数 / 必填项
    IssueSvc->>TraceSvc: 写 AuditTrace<br/>(ActionEdit, diffHash, reviewer, ts)
    IssueSvc-->>Modal: 200 OK
    Modal-->>Lawyer: 该 issue 标黄"已改写", 等对方确认<br/>(如为协同场景)
```

**关键点**：
- diff 视图**全量显示**——02 §4.2 避坑 7：删除不隐藏（Word "Reject" 按钮会导致"disappearing redlines"，是反方最常见的透明度陷阱）。
- 改写后 issue 状态变 `commented` 或 `edited`——不发回 Agent 重审（避免 infinite loop）；如需触发对方律师往返，走 §3.3 异常分支。
- diffHash 入 AuditTrace——监管可校验"这段文字从谁改到谁"。

### 2.4 终签时序（R-6 强制 + 数字签）

```mermaid
sequenceDiagram
    autonumber
    actor Boss as 法务总监(P-A)
    participant Sign as 终签页
    participant IssueSvc as Issue 服务
    participant TraceSvc as AuditTrace 服务
    participant SignSvc as 签字服务
    participant ExportSvc as 导出服务

    Note over Boss,Sign: 前置: 所有 RiskItem 状态 = closed
    Boss->>Sign: 进入终签页
    Sign->>IssueSvc: GET /reviews/{rid}/summary<br/>(所有 issue + 状态 + 责任人)
    IssueSvc-->>Sign: Summary
    Sign->>TraceSvc: GET /reviews/{rid}/trace-summary<br/>(AgentStep 树 + 决策点)
    TraceSvc-->>Sign: Trace
    Sign-->>Boss: 强制弹窗: AI 责任豁免声明
    Boss->>Sign: 勾选"我已阅读并理解 (R-6)"
    Note over Boss,Sign: 不可勾掉"我已读"——是 checkbox 不可选空
    Boss->>Sign: 选择签字方式: 数字签 / 平台签 / 第三方 CA
    Sign->>SignSvc: POST /reviews/{rid}/sign<br/>{method, signatureBlob, hashOfDocument}
    SignSvc->>SignSvc: 校验: Review.status == awaiting_human<br/>校验: 文档 hash 与上传时一致
    SignSvc->>TraceSvc: 写 AuditTrace<br/>(ActionSign, signature, reviewer, ts, AI disclaimer ACK)
    SignSvc->>IssueSvc: 触发 Review.status: awaiting_human → completed
    SignSvc-->>Sign: 200 OK
    Sign->>ExportSvc: 异步触发导出 (PDF + JSON)
    ExportSvc-->>Sign: 导出任务 ID (可轮询 / 下载)
    Sign-->>Boss: 终签完成 + 下载链接
```

**关键点**：
- AI 责任豁免声明是**不可勾掉**的——参考 LegalOn Terms 2.2（"LegalOn is not a law firm"）+ Ironclad Footer 的同款措辞。
- 签字的 hashOfDocument 必须与上传时一致——防"签 A 文档封 B 文档"。
- 终签后**自动**触发 UC-6 导出（PDF 给人 + JSON 给审计系统）。
- 多律师会签走 §3.3 异常分支（独立子流程）。

---

## 3. 状态机 + 异常分支表

### 3.1 RiskItem 状态机（open → viewed → accepted / rejected / edited / commented / reclassified）

```mermaid
stateDiagram-v2
    [*] --> open: Agent 生成
    open --> viewed: 律师 / 业务点开<br/>(写 AuditTrace.view)
    open --> accepted: 律师直接 Accept<br/>(R-9 仅 Low 可走快速通道)
    open --> rejected: 律师直接 Reject
    open --> reclassified: 律师改严重度
    open --> commented: P-C 业务 Acknowledge<br/>(不构成最终决策)

    viewed --> accepted: Accept 三步 (R-4)
    viewed --> rejected: Reject 弹窗
    viewed --> edited: Edit modal
    viewed --> reclassified: Reclassify 弹窗
    viewed --> commented: Comment

    accepted --> [*]: 终态
    rejected --> [*]: 终态
    edited --> [*]: 终态 (触发对方律师往返)
    commented --> viewed: 律师复核后回到 viewed
    reclassified --> viewed: 系统按新严重度重排

    note right of open
        R-9: High 风险不可直接 accepted
        必须先 viewed
    end note

    note right of edited
        02 §4.2 避坑 7:
        diff 视图不隐藏删除
    end note
```

**关键转移规则**：
- `open → accepted`：仅当 `RiskItem.severity == Low` 才允许（防御 R-9 HITL 不可绕过——Low 也可走快速通道，但要求 1 次二次确认；Medium/High 必须先 viewed）。
- `viewed → *`：所有 5 种动作（Accept / Edit / Reject / Comment / Reclassify）都从 viewed 出发——保证律师"看到"才"动"。
- `reclassified`：High → Medium 需在 Reclassify 弹窗填**理由**（字数 ≥ 10），理由入 AuditTrace。Medium → High 系统自动写"反向再分类"trace。
- `commented`：业务 owner 专用——只表示"我已读"，不构成"接受 / 拒绝"。

### 3.2 Review 状态机（awaiting_human → completed / aborted）

```mermaid
stateDiagram-v2
    [*] --> in_progress: 来自上游 (Teammate 1/2)
    in_progress --> awaiting_human: Agent 触发 HITL<br/>(R-9 / LangGraph interrupt)
    awaiting_human --> in_progress: 律师 Accept 最后一条 issue 后<br/>(Review.issueClosed == totalCount)
    in_progress --> completed: 终签成功 (P-A 数字签 + 责任声明)
    in_progress --> aborted: 律师 > 48h 离线<br/>或显式撤回
    in_progress --> revoked: 客户中途撤回
    awaiting_human --> aborted: 律师 > 48h 离线<br/>(24h 提醒 + 48h 自动转 aborted)
    completed --> [*]
    aborted --> [*]
    revoked --> [*]
```

**关键转移规则**：
- `awaiting_human → in_progress`：等所有 RiskItem 都从 open / viewed 转到终态（accepted / rejected / edited / reclassified）后，系统**自动**把 Review 从 `awaiting_human` 拉回 `in_progress`，进入"等终签"队列。
- `awaiting_human → aborted`：24h 提醒 → 48h 自动转 aborted（防御 R-9' HITL 律师超时不允许"代签"）。
- `completed`：终签后不可修改——只能走"补正"流程（append-only correction，R-3' 派生规则）。
- 异常分支"撤回"：见 §3.3 异常分支详细表。

### 3.3 异常分支详细表

| 异常 ID | 触发 | 检测 | UI 行为 | 后端处理 | 恢复路径 | 对应规则 |
|---|---|---|---|---|---|---|
| **EX-1 律师离线** | 律师 P-B 收到 HITL 通知后未在 24h 内登录 | 心跳 + 最后活动时间戳 | 24h 时: 邮件 + IM 二次提醒, 列表页顶部黄条 "剩 24h 触发 aborted" | 定时任务扫 `awaiting_human` 状态 | 48h 时: Review → aborted, 通知 P-A + 客户 | R-9' (HITL 律师超时) |
| **EX-2 律师误操作** | 律师点错 Accept / Reject | "撤销" 按钮在时间窗内可见 | Accept / Reject 后 30 秒内显示"撤销"按钮 + 撤销原因输入框 | 写 AuditTrace (ActionUndo, prevActionId, reason) | 时间窗外: 必须走 Reclassify 或 显式 Comment | 02 §4.2 避坑 4 派生 |
| **EX-3 多律师会签** | 一份合同需 P-B 一审 + P-A 终签 + 外部律师确认 | Review 配 `requiredSigners[]` | 列表顶部"会签进度"条: "P-B ✓ → P-A 进行中 → 外部律师 待办" | Review 增加 `signerStates[]`, 串行 + 并行混合 | 任何一个签字方驳回 → Review 回 in_progress | 01 §1.3 业务现实 |
| **EX-4 协同往返 (与对方律师)** | Edit 后需对方律师确认 | Edit 提交时选"发送对方律师" | diff 视图全量显示 (02 §4.2 避坑 7), 显示"我方改写 / 对方原版 / 双方" | AuditTrace 写 `crossPartyEdit` 事件, 关联对方 Review | 对方 Accept → 关闭; 对方 Reject → 触发再轮 | 02 §4.2 避坑 7 |
| **EX-5 Reclassify 后再反转** | 律师从 High → Medium, 但另一律师反向改回 High | 严重度变更写 AuditTrace | Reclassify 弹窗显示"近 7 天的分类历史" | 写"反向再分类" trace, 触发 Playbook 命中率回写 | 若对方也走 Reclassify, 触发 P-A 仲裁 | R-1' (AuditTrace 重建) |
| **EX-6 Agent 二次评分** | 律师 Edit 改写后, Agent 评分变化 | Edit 提交后异步跑一次"重评分" | 列表页 issue 状态变 `re_scoring` 灰条, 跑完后再变终态 | 写 AgentStep.rescore | 评分变化 > 阈值时弹"是否重审" | R-3 派生 |
| **EX-7 Prompt Injection 触发** | 律师 / 业务在对话中注入可疑指令 | 解析时 + 对话时双层检测 | 对话窗顶部红条: "检测到可疑输入, 已暂停", 给出原文 | 写 AgentStep.safety_violation, 通知 P-A | 律师编辑输入后重发 | R-7 + 01 §4.5.3 |
| **EX-8 规则过期 / Playbook 新版** | Playbook 升级后, Review 仍在进行 | Playbook 发布时扫进行中 Review | 列表页"规则版本"徽标变橙, 提示"新版已发布, 本 Review 仍用 v3.2" | Review 锁版本 (R-8') | 终签后下次 Review 自动用新版 | R-8' |
| **EX-9 与 P-A 终签意见冲突** | P-A 复核时改了 P-B 的 Accept | 终签页"与初审意见不一致"警告 | 终签页高亮"以下 3 条与初审不一致", 要求二次确认 | AuditTrace 写 P-A 覆盖事件 | P-A 改完, 整 Review 状态仍走终签 | R-1' + 02 §4.1 借鉴 1 |

---

## 4. 关键页面 ASCII 线框图

### 4.1 Issue 列表页（左右栏：导航 + 详情 + 原文）

参考 Icertis Real-Time Clause Context + 幂律 MeCheck "合同导航 / 合同审查详情 / 文本内容"三栏布局。

```
+--------------------------------------------------------------------------------+
|  [logo] doc-audit-agent        Search: [____________]    P-B 张律师 ▾  通知(3) |  ← 顶部 (R-6 红线)
+--------------------------------------------------------------------------------+
| AI 意见为参考, 不构成决策依据; 最终签章由律师负责.                              |
+--------------------------------------------------------------------------------+
| NAV  | ISSUE LIST (中栏)                       | DETAIL (右栏) + 原文          |
|------+-----------------------------------------+-------------------------------|
|      | [全部|HIGH(12)|MED(8)|LOW(3)|关闭(45)] | RiskItem #R-001              |
| 我的 | [排序: 严重度▾] [按章节] [按业务优先级] |  ┌─────────────────────────┐ |
| ▸NDA | [过滤: 类别▾] [搜索]                   |  │ 🔴 HIGH  ·  赔偿上限     │ |
| ▸MSA |                                        |  │ 章节: §7.3  引用: 原文 L42│ |
| 共享 | ▸🔴 #R-001 赔偿上限     [视图] [操作]   |  └─────────────────────────┘ |
| ▸MSA |   章节 §7.3 · 建议: 修改               |  RULE LOGIC (R-1 强制)         |
| 团队 |   "赔偿责任上限为 100 万..."            |  ▸ 引用 [1]: 民法典 §584      |
|      |   [viewed]                              |  ▸ 引用 [2]: Playbook P-12    |
| Play | ▸🟡 #R-002 数据出境     [视图] [操作]   |  ▸ 推理: "实际损失 30% 上限"  │
| book |   章节 §11.2 · 建议: 补充                |  ┌─────────────────────────┐ |
| 管理 |   [viewed]                              |  │ 原文 (§7.3 全文)         │ |
|      | ▸🟢 #R-003 通知方式     [视图] [操作]   |  │ ...                     │ |
| 设置 |   章节 §14.1 · 建议: 保留                |  │ 赔偿责任上限为 100 万元. │ |
|      |   [open]                                |  │ ^^^^^^^^^^^^^^^^^^^  L42│ |
|      |                                        |  │ ...                     │ |
|      | ▶ 折叠 (剩余 59 条)                     |  └─────────────────────────┘ |
|      |                                        |                                |
|      |                                        | [Accept 三步]  [Edit]          |
|      |                                        | [Reject]      [Comment]         |
|      |                                        | [Reclassify]  [问问 AI →]       |
|      |                                        |                                |
+--------------------------------------------------------------------------------+
|  SLA: HIGH 剩 22h 触发 aborted  |  Playbook v3.2 (锁版本)  |  ⓘ Export  ⓘ Trace  |
+--------------------------------------------------------------------------------+
```

**UI 元素说明**：
- 顶部红条：R-6 签章责任红线 —— 不可关闭。
- 左 NAV：3 个分区（我的 / 共享 / Playbook 管理）—— P-B 主用"我的"；P-A 兼用"共享"。
- 中栏：默认按"严重度 + 章节"排序；可切换"按业务优先级"。红色 = High / 黄色 = 缺失或待审 / 绿色 = 合规 —— 严格 R-2 三色分离。
- 右栏：上半 issue 卡片 + rule logic；下半原文带 citation 高亮（02 §4.1 借鉴 3：字符级跳转）。
- 操作区：5 种动作按钮 + 1 个"问问 AI"入口（UC-5）。
- 底部：SLA 倒计时 + Playbook 版本 + 导出 / trace 入口（`R-2` / `R-3`）。

### 4.2 Accept 三步弹窗（rule logic 查看 → 二次确认 → 接受）

参考 Icertis "Real-Time Clause Context" 弹窗范式 + LangGraph HITL `approve` 决策 payload。

```
+──────────────────────────────────────────────────────────────────────+
|  Accept RiskItem #R-001                                        [×]   |
+──────────────────────────────────────────────────────────────────────+
|                                                                      |
|  ┌── Step 1 / 3 ──── 查看 RULE LOGIC (R-1 强制, 不可跳过) ──┐       |
|  │  ✓ 规则已就绪                                            │       |
|  │                                                           │       |
|  │  ▸ 引用法规: 民法典 §584 (实际损失 30% 上限)              │       |
|  │  ▸ Playbook 条目: P-12 赔偿上限规则 v3.2                  │       |
|  │  ▸ 推理路径: 当前条款 100 万 > 我方标准 50 万, 偏离 2x    │       |
|  │  ▸ 建议改写: "赔偿责任上限不超过 50 万元"                │       |
|  │                                                           │       |
|  │  [☐] 我已查看并理解 rule logic (必须勾选才能继续)         │       |
|  └───────────────────────────────────────────────────────────┘       |
|                                                                      |
|  [上一步]                                       [下一步 →]            |
|                                                                      |
+──────────────────────────────────────────────────────────────────────+
```

**Step 2**（二次确认）：

```
+──────────────────────────────────────────────────────────────────────+
|  Accept RiskItem #R-001   Step 2 / 3   二次确认                [×]   |
+──────────────────────────────────────────────────────────────────────+
|                                                                      |
|  ┌── 您即将 "接受" 以下风险 ──────────────────────────────┐         |
|  │  RiskItem #R-001: 赔偿上限 100 万 (建议 ≤ 50 万)      │         |
|  │  决策: ACCEPT  (接受 AI 风险提示, 不修改)              │         |
|  └─────────────────────────────────────────────────────────┘         |
|                                                                      |
|  ⚠️ 责任声明:                                                        |
|     "本决策为律师独立判断, 与 AI 建议不一致的风险由我承担."           |
|     (R-4 + R-6 派生)                                                  |
|                                                                      |
|  律师签名:                                                           |
|  [输入您的姓名: 张律师___________]                                   |
|  [确认短句: "我确认接受该风险"_____________________]                 |
|                                                                      |
|                                              [上一步] [3 秒后] [✓ 接受]│
|                                                            ↑         |
|                                              按钮 3 秒后激活 (R-4')   |
+──────────────────────────────────────────────────────────────────────+
```

**Step 3**（完成态，自动关闭）：

```
+──────────────────────────────────────────────────────────────────────+
|  Accept RiskItem #R-001   Step 3 / 3   完成                     [×]   |
+──────────────────────────────────────────────────────────────────────+
|                                                                      |
|  ✓ 已记录 ReviewAction                                              |
|    - type: accept                                                    |
|    - reviewer: 张律师 (P-B)                                          |
|    - ts: 2026-06-10T14:32:11+08:00                                   |
|    - ruleLogicSnapshot: hash 0xab12...                              |
|    - AuditTrace: written to span a-93f2...                          |
|                                                                      |
|  [返回列表]   [下一条 issue →]                                       |
|                                                                      |
+──────────────────────────────────────────────────────────────────────+
```

**关键 UI 约束**：
- Step 1 的 checkbox 不可在 rule logic 未加载完成时勾选。
- Step 2 按钮**强制 ≥ 3 秒**才能点（防误点 / 防 auto-accept 衰减——02 §4.2 避坑 1 + R-4' 派生）。
- Step 2 律师签名是**显式背书**——落到 AuditTrace（`R-3` 不可变 + 责任人字段）。
- Step 3 完成后**默认返回列表**（不自动跳下一条）——避免 02 §4.2 避坑 4 的"批量一键通过"温床。

### 4.3 终签页（AI 责任豁免声明 + 数字签）

参考 Icertis "AI-native Contract Intelligence" + LegalOn Terms 2.2 "not a law firm" + Ironclad 底部责任声明。

```
+--------------------------------------------------------------------------------+
|  [logo] doc-audit-agent       终签 · Review #R-2026-0610-NDA-003              |
+--------------------------------------------------------------------------------+
|                                                                                |
|  ✓ 所有 RiskItem 已 closed (HIGH 0 · MED 0 · LOW 0 · Reclass 1)              |
|                                                                                |
|  ┌── 1. 终签前复核 ─────────────────────────────────────────────────────┐   |
|  │  ▸ Review 摘要: 12 个 RiskItem, 1 个 Reclassify, 0 个未处理           │   |
|  │  ▸ 改写 diff 摘要: 3 处 Edit, 全部对方已确认 (AuditTrace)              │   |
|  │  ▸ 与初审不一致: 0 处 (EX-9 未触发)                                    │   |
|  │  ▸ Agent 步骤: parse(2) → review(5) → redline(3) → cite(8)             │   |
|  │  ⓘ 查看完整 AuditTrace                                                  │   |
|  └────────────────────────────────────────────────────────────────────────┘   |
|                                                                                |
|  ┌── 2. AI 责任豁免声明 (R-6 强制, 不可跳过) ─────────────────────────┐     |
|  │                                                                       │     |
|  │  ╔════════════════════════════════════════════════════════════════╗ │     |
|  │  ║  本系统 ("doc-audit-agent") 由 [公司名] 提供, 不是律师事务所,    ║ │     |
|  │  ║  也不提供法律意见. 系统中所有 AI 生成的建议、引证、风险评级       ║ │     |
|  │  ║  均仅供参考, 不构成决策依据, 也不构成律师-客户关系.              ║ │     |
|  │  ║                                                                 ║ │     |
|  │  ║  您即将以 "[公司名]" 法务总监身份对本合同进行最终签章. 签章后,    ║ │     |
|  │  ║  由此产生的一切法律责任, 由您及 [公司名] 独立承担.               ║ │     |
|  │  ║                                                                 ║ │     |
|  │  ║  AI 的输出可能存在错误, 包括但不限于:                            ║ │     |
|  │  ║  (a) 漏报风险条款; (b) 误报非风险条款; (c) 引证法规失效;         ║ │     |
|  │  ║  (d) 推理路径偏差. 完整 AI 局限列表见 [帮助中心]                  ║ │     |
|  │  ║                                                                 ║ │     |
|  │  ║  您在此确认: 您已阅读并理解上述全部内容.                          ║ │     |
|  │  ╚════════════════════════════════════════════════════════════════╝ │     |
|  │                                                                       │     |
|  │  [☐] 我已阅读并理解 AI 责任豁免声明 (R-6)  ← 必勾                  │     |
|  │  [☐] 我确认: 文档 hash 与上传时一致 (EX-9 防御)  ← 必勾             │     |
|  │                                                                       │     |
|  └───────────────────────────────────────────────────────────────────────┘     |
|                                                                                |
|  ┌── 3. 签字 ─────────────────────────────────────────────────────────┐      |
|  │  签字方式:  ⦿ 平台数字签  ◯ 第三方 CA (法大大 / e签宝)              │      |
|  │  签字人:   [P-A 王总监___________]                                    │      |
|  │  备用短句: [我代表 [公司名] 签章_______]                              │      |
|  │  会签人:   [+ 添加] (P-B 张律师 - 已审)                              │      |
|  │                                                                       │      |
|  │  文档 hash: 0xab12cd34... (与上传时一致 ✓)                            │      |
|  │  预期时间戳: 系统将以 [Asia/Shanghai] 时区记录                        │      |
|  └───────────────────────────────────────────────────────────────────────┘      |
|                                                                                |
|  ┌── 4. 终签后操作 ─────────────────────────────────────────────────┐       |
|  │  导出格式: ☐ PDF  ☐ Word  ☐ Excel  ☐ JSON  (UC-6, 必选 ≥ 1)         │       |
|  │  通知对象: ☐ 业务 owner  ☐ 对方律师  ☐ 合规 / 审计                    │       |
|  └───────────────────────────────────────────────────────────────────────┘       |
|                                                                                |
|                                          [取消]  [✓ 终签]                       |
+--------------------------------------------------------------------------------+
```

**关键 UI 约束**：
- 第 2 块 AI 责任豁免声明是**全屏 modal 不可关闭**——参考 LegalOn Terms 2.2 的"attorney-client relationship does not exist"同款措辞。
- 两个 checkbox 必勾才能激活"终签"按钮（R-6 红线 + EX-9 防御）。
- 文档 hash 必须与上传时一致——不一致时按钮变灰 + 顶部红条"hash 不匹配, 请重新加载"。
- 签字方式 3 选 1：平台数字签 / 第三方 CA / (可选) 手写扫描——MVP 只做前两者。
- 终签按钮触发后**不可中断**——已点击即写 AuditTrace（防双签）。

---

## 参考资料

> 共 7 处外部 URL；含 1 处 LangChain 官方（LangGraph interrupt / Human-in-the-loop）。

1. Icertis NegotiateAI 官方页面 — 核心借鉴 `Real-Time Clause Context`（rule logic 显式化 + 原版 vs. 改写版对比）: <https://www.icertis.com/products/ai-applications/negotiateai>
2. Icertis NegotiateAI 数据手册 (PDF) — 核心借鉴 `Displays rule logic, reasons for redline, and original vs. modified clause text for faster decision-making`: <https://www.icertis.com/contentassets/fff84050c0f24009aadf012dfc2e51b2/icertis-negotiateai-datasheet_v2.pdf>
3. Spellbook "AI Contract Redline Software: Complete 2026 Guide" — 核心借鉴 issue 卡片 + Accept / Reject / Refine 三选一范式: <https://spellbook.com/learn/redline-contracts>
4. LegalOn "AI Contract Review Software: Complete 2026 Buyer's Guide" — 核心借鉴 10,000+ legal issues pre-built 的 issue 形态 + "attorney-built" 信任模型: <https://www.legalontech.com/ai-contract-review-software>
5. LegalOn Terms 2.2 "LegalOn is not a law firm" — 核心借鉴 AI 责任豁免声明文案范式: <https://www.legalontech.com/terms-and-conditions>
6. Ironclad "Legal Approval Bottlenecks and How to Fix Them" — 核心借鉴 5 角色 (Requester / Legal reviewer / Legal ops / Subject matter / Final approver) 的责任边界 + Workflow Designer 形态: <https://ironcladapp.com/resources/articles/legal-approval-bottlenecks>
7. LangChain 官方: "Human-in-the-Loop" + LangGraph `interrupt()` — 核心借鉴 `approve / edit / reject / respond` 四种决策类型 + 弹窗渲染模式 (Review card with approve/reject/edit options): <https://docs.langchain.com/oss/python/langchain/human-in-the-loop>
   - 辅助: LangGraph Interrupts 文档 — `interrupt()` / `Command(resume=...)` 的状态机范式: <https://docs.langchain.com/oss/python/langgraph/interrupts>
8. 幂律 MeFlow / MeCheck 官方功能介绍 — 核心借鉴 "合同导航 / 合同审查详情 / 文本内容" 三栏布局 + 高亮 + 风险统计: <https://meflow.com.cn/function-intro>
9. 幂律 MeCheck 用户体验五要素分析 (人人都是产品经理) — 核心借鉴 "语义理解 / 精准识别 / 参考答案 / 快速修改" 的 issue 处理范式: <https://www.woshipm.com/pmd/4009852.html>
10. Spellbook vs. Wordsmith (Track Changes 启发) — 核心借鉴 "Reject 红线消失陷阱" → 02 §4.2 避坑 7 的"diff 视图不隐藏删除"防御: <https://contractnerds.com/how-to-reject-redlines-the-right-way-and-avoid-disappearing-redlines-read-between-the-redlines>

---

## 附: 本文档对 Lead 的回执

- **产出文件**：`docs/04_核心交互链路设计/teammate3_human_approval.md`
- **关键操作数量**：5 种（Accept / Edit / Reject / Comment 对话 / Reclassify）—— 全部进入 RiskItem 状态机
- **线框图数量**：3 个（Issue 列表页 / Accept 三步弹窗 3 步全图 / 终签页）
- **异常分支数**：9 条（EX-1 至 EX-9，含律师离线 / 误操作 / 多律师会签 / 跨方往返 / Reclassify 反转 / Agent 重评分 / Prompt Injection / 规则过期 / 终签意见冲突）
- **参考资料数量**：10 处 URL（含 1 处 LangChain 官方 + 4 处海外竞品 + 2 处中国竞品 + 1 处行业博客 + 1 处合同修订反方分析 + 1 处 Icertis 数据手册）
- **状态机数量**：2 个（RiskItem 状态机 6 态 + Review 状态机 5 态）
- **时序图数量**：4 个（总览 + Accept 三步 + Edit + 终签）
- **未做**：上传 / 解析 / Agent 审核（Teammate 1/2 范围）；UI 视觉设计（09 阶段）；技术选型（06 阶段）
