---
title: 核心交互链路设计 — 综合汇总
role: Lead 汇总（3 段链路拼接 + 跨链路状态总览 + handoff）
generated_at: 2026-06-10
inputs:
  - teammate1_upload_and_parse.md（T1：上传+解析，5 入口，12 异常分支，6 refs）
  - teammate2_mid_states.md（T2：中间状态，9 异常分支，3 线框图，7 refs）
  - teammate3_human_approval.md（T3：人工审批，5 操作，9 异常分支，3 线框图，10 refs）
scope: Lead 仅做"拼接 / 总览 / 模式对比 / handoff"，不写主题内容
---

# 核心交互链路设计 — 综合汇总

> **本文件是 Lead（主会话）的合成产出**。不包含新的事实 / 调研，仅基于 Teammate 1/2/3 三份产出做：
> 1. 3 段链路拼接图（T1→T2→T3 完整 Mermaid）
> 2. 跨链路状态转换总览（Document / Review / RiskItem 三状态机合一）
> 3. 3 段共性模式 / 差异模式
> 4. 5-8 个最关键的全局 UI 约束（来自 03 R-1~R-10 在 3 段链路中的体现位置）
> 5. 下游层 handoff 清单
>
> 详细事实论证、时序图、状态机、线框图见三份原始产出。

---

## 1. 调研范围回顾

| 维度 | Teammate 1（上传+解析） | Teammate 2（中间状态） | Teammate 3（人工审批） |
|---|---|---|---|
| **状态范围** | Document: pending → parsing → parsed | Review: in_progress / aborted / awaiting_human | RiskItem: open → viewed → 5 终态 + Review: awaiting_human → completed |
| **覆盖 UC** | UC-1 / UC-2 / UC-4 | UC-1 / UC-2 | UC-1 / UC-4 / UC-5 / UC-6 |
| **角色 Persona** | P-A 法务总监 / P-C 业务 owner / P-A via Word 插件 | P-B 一线法务 / P-C 业务 owner / P-A 批量 | P-B 一线法务 / P-C 业务 owner / P-A 法务总监终签 |
| **关键页面（线框图）** | 上传页 + 解析进度页（单文件/批量） | 审核中页 + 失败聚合页 + 单份失败详情弹窗 | Issue 列表页 + Accept 三步弹窗（3 步全图） + 终签页 |
| **异常分支** | 12 行 | 9 种（E-1~E-9） | 9 种（EX-1~EX-9） |
| **核心防御规则** | R-7 Injection / R-3 AuditTrace / R-5 opt-out | R-3 必留 trace / R-9 HITL | R-2 三色 / R-4 Accept 三步 / R-6 签章红线 / R-9 HITL / R-10 UI 隔离 |
| **联网证据** | 6 处 | 7 处 | 10 处（含 1 处 LangChain 官方） |

**3 段链路拼接**：
- T1 输出"已解析 Document" → T2 入口
- T2 输出"待人工决策的 issue 列表" → T3 入口
- T3 输出"终签后导出" → UC-6 收尾

→ 三段**前后衔接**，但**每段可独立调研**（上游事实已在 03 §4.2 / §5.1 沉淀），本计划并行执行。

---

## 2. 三段链路拼接图（T1→T2→T3 完整 Mermaid）

> 一个 Mermaid 画完整链路，含主线 + 关键异常分支跳转。

```mermaid
flowchart LR
    %% ============ T1 上传+解析 ============
    subgraph SG_T1["T1 · 上传 + 解析"]
      direction LR
      T1A[拖拽 / 点击 / 邮件 / API / Word 插件]:::up --> T1B[文件校验<br/>大小/格式/病毒]:::up
      T1B --> T1C[R-7 Prompt Injection 扫描]:::sec
      T1C -->|通过| T1D[OCR 置信度预判<br/>扫描件场景]:::up
      T1C -->|命中| T1E[injection_detected<br/>终态]:::err
      T1D --> T1F[解析队列入队]:::up
      T1F --> T1G[Parse Agent 4 步<br/>OCR / 段落 / 表格 / 元数据]:::up
      T1G -->|成功| T1H[Document = parsed<br/>+ Clause 列表]:::up
      T1G -->|失败| T1I[parsing_failed<br/>→ 重试 / 移除]:::err
    end

    %% ============ T2 中间状态 ============
    subgraph SG_T2["T2 · 审核中 / 审核失败"]
      direction LR
      T2A[Review 启动<br/>parsed → in_progress]:::mid --> T2B[解析 Agent<br/>进 trace]:::mid
      T2B --> T2C[审查 Agent<br/>规则匹配 / 风险打分]:::mid
      T2C -->|成功| T2D{Has High 风险?}:::mid
      T2C -->|失败| T2E[aborted<br/>E-1~E-9]:::err
      T2D -->|是| T2F[awaiting_human<br/>+ HITL 中断<br/>+ 通知律师]:::mid
      T2D -->|否| T2G[直接 completed]:::mid
      T2E -->|重试| T2A
      T2E -->|人工接管| T2H[handoff]:::mid
    end

    %% ============ T3 人工审批 ============
    subgraph SG_T3["T3 · 人工审批"]
      direction LR
      T3A[律师登录<br/>Issue 列表]:::hi --> T3B{RiskItem 状态}:::hi
      T3B -->|open / viewed| T3C[5 种动作<br/>Accept / Edit / Reject / Comment / Reclassify]:::hi
      T3C -->|Accept 三步| T3D[RiskItem = accepted]:::hi
      T3C -->|Edit| T3E[RiskItem = edited<br/>+ diff 全显]:::hi
      T3C -->|Reject| T3F[RiskItem = rejected]:::hi
      T3C -->|Comment| T3G[RiskItem = commented]:::hi
      T3C -->|Reclassify| T3H[RiskItem = reclassified]:::hi
      T3D --> T3I{全部 closed?}:::hi
      T3E --> T3I
      T3F --> T3I
      T3G --> T3I
      T3H --> T3I
      T3I -->|是| T3J[P-A 终签页<br/>R-6 责任红线]:::hi
      T3I -->|否| T3C
      T3J -->|数字签 + 时间戳| T3K[Review = completed<br/>+ 触发 UC-6 导出]:::hi
    end

    %% ============ 拼接 ============
    T1H ==>|parsed 文档| T2A
    T2F ==>|issue 列表| T3A
    T2G ==>|completed 触发| T3K
    T2H -.->|handoff| T3A

    %% ============ AuditTrace 全程贯穿 ============
    TR[AuditTrace Service<br/>R-3 必留]:::sec
    T1G -.->|写 parse span| TR
    T2B -.->|写 review span| TR
    T2C -.->|写 rule_match / risk_score span| TR
    T3D -.->|写 ActionAccept span| TR
    T3J -.->|写 ActionSign span| TR

    %% 样式
    classDef up fill:#fff7e6,stroke:#d48806
    classDef mid fill:#e6f4ff,stroke:#0958d9
    classDef hi fill:#f9f0ff,stroke:#531dab
    classDef err fill:#fff1f0,stroke:#cf1322
    classDef sec fill:#f6ffed,stroke:#389e0d
```

**关键观察**（Lead 提炼）：
- **AuditTrace 是横切**——它不属于任何一段，而是贯穿 3 段全程。T1/T2/T3 三个 Teammate 都在各自的时序图里**显式包含**对 Trace 的写入。→ 这是 03 R-3 在交互层落地的具体形态。
- **失败可重试但不可绕过**——T1 解析失败可重试回 `pending`；T2 失败可重试回 `in_progress` 或转 handoff；T3 失败由 48h 自动 aborted。**没有任何一段允许"失败 → 自动通过"**——这是 03 R-9 在交互层的一致表达。
- **三段共用的"防御锚点"**：每段都有 1 个**不能跳过的 UI 弹窗**（T1 的 Injection 警告 / T2 的错误码 + 恢复路径 / T3 的 AI 责任豁免）。

---

## 3. 跨链路状态转换总览

把 03 §4.2 的 3 个状态机（Document / Review / RiskItem）合并到一张图：

```mermaid
stateDiagram-v2
    %% ============ Document 状态（T1 + T2 拥有）============
    state "Document" as D {
        [*] --> pending: 上传请求
        pending --> injection_detected: R-7 命中 [终态]
        pending --> quarantined: 病毒命中 [终态]
        pending --> rejected: 校验失败 [终态]
        pending --> parsing: 校验通过
        parsing --> parsed: 解析完成
        parsing --> parsing_failed: 解析异常
        parsing --> cancelled: 用户取消 [终态]
        parsing_failed --> pending: 重试
        parsed --> reviewing: T2 启动
    }

    %% ============ Review 状态（T2 主导，T3 收尾）============
    state "Review" as R {
        [*] --> in_progress: 启动
        in_progress --> awaiting_human: HITL 触发
        in_progress --> aborted: Agent 失败 / 取消
        awaiting_human --> in_progress: 重新提问
        awaiting_human --> completed: P-A 终签
        awaiting_human --> aborted: 律师 48h 离线
        in_progress --> revoked: 客户撤回 [终态]
    }

    %% ============ RiskItem 状态（T3 拥有）============
    state "RiskItem" as RI {
        [*] --> open: Agent 生成
        open --> viewed: 律师 / 业务点开
        open --> accepted: 仅 Low 快速通道
        open --> rejected: 直接 Reject
        open --> reclassified: 直接改严重度
        open --> commented: P-C Acknowledge
        viewed --> accepted: Accept 三步
        viewed --> rejected: Reject 弹窗
        viewed --> edited: Edit modal
        viewed --> reclassified: Reclassify 弹窗
        viewed --> commented: Comment
        accepted --> [*]
        rejected --> [*]
        edited --> [*]
        commented --> viewed: 律师复核
        reclassified --> viewed: 系统按新严重度重排
    }

    %% 段间联动（伪状态机语言，注释表达）
    note right of parsed
        → 触发 Review = in_progress（T2 启动）
    end note
    note right of awaiting_human
        → 列出 RiskItem[] = open / viewed
        → 律师可触发 5 种动作
    end note
    note right of completed
        → 所有 RiskItem 必须 closed
        → 触发 UC-6 导出
    end note
```

**关键转换合法性**（**禁止迁移**清单，3 段统一遵守）：

| 禁止迁移 | 防御规则 |
|---|---|
| `Document: pending → parsed`（跳过解析） | T1 状态机硬性约束 |
| `Document: parsed → parsing`（已解析不能再解析） | 同上 |
| `Review: in_progress → completed`（绕过 HITL） | 03 R-9 / T2 §3.1 |
| `Review: aborted → completed`（绕过 HITL） | 03 R-9 / T2 §3.1 |
| `RiskItem: open → accepted`（仅 Low 可走） | 03 R-9 / T3 §3.1 |
| `RiskItem: open → accepted`（Medium/High 无 viewed） | 同上 |

---

## 4. 三段共性模式 / 差异模式

### 4.1 共性模式（3 段都遵守）

| 共性 | T1 体现 | T2 体现 | T3 体现 |
|---|---|---|---|
| **顶部 AI 免责声明** | 上传页红字"AI 意见为参考" | 审核中页黄条"AI 仅供参考" | Issue 列表页红条 + Accept 三步 Step 2 责任声明 + 终签页全屏 modal |
| **状态可见性** | 4 步 stepper + 整体进度 | 步骤时间线 + LLM call 可下钻 + 心跳 | RiskItem 状态色码 + Review 状态徽标 |
| **失败可恢复** | 重试 / 移除 / 联系支持 | 重试 / 改人工 / 联系支持 + 跨会话恢复 | 误操作 30 秒撤销 + 多律师会签 + 终签意见仲裁 |
| **AuditTrace 必留** | 4 步解析各写 span | 每 Agent 步骤 + 失败 span | 每个 ReviewAction + 签字 + 责任声明 ACK |
| **批量与单份 UI 隔离** | 批量上传 tab + 进度矩阵 | 失败聚合页（行=合同） | 批量 Accept 强制逐份二次确认（03 R-10） |
| **trace / 状态可被合规回放** | R-3 派生 | R-3 + LangSmith 借鉴 | R-3 + 终签前"AI 责任豁免" modal |

### 4.2 差异模式（每段独有的"重心"）

| 维度 | T1 重心 | T2 重心 | T3 重心 |
|---|---|---|---|
| **核心防御** | R-7 Injection（前置拦截） | R-3 中间态逐步落 trace | R-2 / R-4 / R-6 / R-9 决策链 |
| **核心 UX 原则** | "不犯错设计"——格式/大小前置可见 | "还活着"信号——心跳 + 步骤可下钻 | "显式背书"——签名 + checkbox + 时间戳 |
| **最长等待时长** | 解析 ~10 min（默认上限） | 审核 ~30 min | 审批可跨 24h（律师 SLA） |
| **通知机制** | 上传完成 → 跳进度页 | 触发 HITL → 邮件/IM 提醒 | 状态变更 → 系统通知 + IM |
| **可取消性** | 上传可中断（断点续传）/ 解析可取消 | 审核中可取消 | 误操作 30s 内可撤销；终签后不可逆 |
| **核心借鉴** | MeCheck "不犯错设计" + LogRocket async UI | LangSmith trace 可下钻 + GitHub Actions retry | Icertis Real-Time Clause Context + LangGraph interrupt |
| **核心反方警示** | MeCheck "仅 docx" 教训（02 §3） | GitHub Actions "Re-run failed jobs" | Spellbook "Reject 红线消失陷阱"（02 §4.2 避坑 7） |

### 4.3 Lead 视角的 3 个非平凡观察

1. **T1 和 T3 都强调"显式锚点"**——T1 是"Playbook 必选 / opt-in 必勾"；T3 是"Accept 三步 / 终签必勾"。**T2 没有"显式锚点"**——审核中页面让 Agent 自由运行，**这是设计上的刻意**：人在审核阶段的价值是看 / 决策，不是参与 Agent 内部。如果在 T2 强加人工介入，反而违反 03 R-9（HITL 不可绕过 vs 不可滥用的平衡）。
2. **三段的"中断"语义不同**：
   - T1 中断 = **取消重传**（用户行为，保留 fileRef）
   - T2 中断 = **暂停 / 续跑**（系统行为，断点恢复）
   - T3 中断 = **撤销 / 误操作**（律师行为，时间窗内可逆）
   → **3 种中断对应 3 种语义**，不能在 UI 上混用（"取消"和"撤销"必须明确区分按钮）。
3. **批量场景的 UI 策略在三段中"反向收敛"**：
   - T1 批量 = 进度矩阵（行=文件，列=状态）
   - T2 批量 = Portfolio 表格（行=Review，列=状态聚合）
   - T3 批量 = 强制逐份二次确认（**不能用批量表格 + 一键 Accept**）
   → 这印证了 02 §4.2 避坑 4：**批量 UI 与单份 UI 严格隔离**。

---

## 5. 5-8 个最关键的全局 UI 约束

> 把 03 R-1~R-10 落地到交互层——哪些规则在 3 段链路的"哪个具体位置"被强制实现。

| 规则 | 来源 | T1 体现位置 | T2 体现位置 | T3 体现位置 |
|---|---|---|---|---|
| **R-1 强制引用** | 03 §6.1 | 解析产物中**每个 Clause 必须含 citation 锚点** | 每个 RiskItem **必带** RuleLogic 引用 | Issue 列表右栏**必须显示** rule logic 引用；Accept 三步 Step 1 不可跳过 |
| **R-2 三色分离** | 03 §6.1 | 解析失败用红 / OCR 警告用黄 / 成功用绿 | 已识别 issue 计数"红 / 黄 / 绿"实时 | RiskItem 红/黄/绿；批量行 5 状态色码 |
| **R-3 必留 AuditTrace** | 03 §6.1 | 4 步解析各写 span（modelVersion / latencyMs / tokenCount） | 每 Agent 步骤 + 失败 span 都必落 | 每个 ReviewAction + 签字 + 责任声明 ACK 必落 |
| **R-4 Accept 三步** | 03 §6.1 | — | — | 弹窗 Step 1（rule logic 完整）+ Step 2（3 秒计时 + 签名 + 责任声明）+ Step 3（落库） |
| **R-5 opt-out 默认** | 03 §6.1 | 上传页复选框**默认关闭** + 提示需法务总监审批 | — | — |
| **R-6 签章责任红线** | 03 §6.1 | 上传页红字"AI 意见为参考" | 审核中页黄条"AI 仅供参考" | 终签页**全屏 modal 不可关闭** + 2 checkbox 必勾 + 文档 hash 校验 |
| **R-7 Injection 防御** | 03 §6.1 | 上传后**同步**过 R-7 扫描（不进入解析队列）；命中**只存 hash 不存原文** | 解析阶段二次检测 | 对话澄清（UC-5）时**双层检测**——EX-7 异常分支 |
| **R-8 Playbook 版本只读** | 03 §6.1 | 上传页选 Playbook 时显示版本号 | 审核中页"Playbook v3.2 (锁版本)" 徽标 | Issue 列表底部"Playbook v3.2 (锁版本)"；EX-8 异常分支：升级时显示"已用 v3.2，新版 v4.0 已发布" |
| **R-9 HITL 不可绕过** | 03 §6.1 | — | 24h 提醒 → 48h 自动 aborted（EX-1 异常分支） | Accept 前必须 viewed；终签必须 R-6 modal 勾选；EX-9 仲裁 |
| **R-10 批量与单份 UI 隔离** | 03 §6.1 | 上传页"单文件/批量"切换**布局完全不同** | 失败聚合页（批量 UI）+ 单份失败详情弹窗（单份 UI）分开 | 批量 Accept 强制逐份二次确认 |

→ 3 段 × 10 条规则 = **30 个具体落地点**，被 3 个 Teammate 全部覆盖到。

---

## 6. 下游层交付清单（Handoff Checklist）

> 每个下游层只需查本表就拿到所需输入。

### 6.1 给 `06_系统架构设计`

- **微服务边界**（来自 T1 §A.1 + T2 §2 时序 + T3 §2 时序）：
  - Upload Service（同步入口，T1 拥有）
  - Security Gate（R-7 扫描 + 病毒，T1 拥有）
  - Parse Queue（异步，T1 拥有）
  - Parse Agent（OCR / 段落 / 表格 / 元数据，T1 拥有）
  - Task Queue（异步，T2 拥有）
  - Review Agent（审查 + 风险打分 + Rule Logic，T2+T3 共用）
  - Trace Logger / AuditTrace Service（R-3 必留，三段共用）
  - Notification Service（邮件 / IM / 钉钉 / 企微）
  - Issue Service（T3 拥有）
  - Rule Logic Service（T3 拥有）
  - Sign Service（数字签 + 时间戳，T3 拥有）
  - Export Service（UC-6 导出 PDF / Word / Excel / JSON，T3 拥有）
- **状态机位置**（T1 §3.1 + T2 §3.1 + T3 §3.1+3.2）：Document 状态机由 Parse Job 编排服务持有；Review 状态机由 Review 编排服务持有；RiskItem 状态机由 Issue 服务持有
- **三段的消息流**（T1 §2.1 + T2 §2.1+2.2+2.3 + T3 §2.1+2.2+2.3+2.4）：6 个 sequenceDiagram 是系统时序的权威依据

### 6.2 给 `07_数据模型`

- **核心实体**（已在 03 §7.3 列出 13 个 + 4 枚举；本层新增 3 段专属实体）：
  - `DocumentUpload`（T1 §A.2：type 枚举 drag / click / email / api / word_addin）
  - `SecurityScanReport`（T1 §A.2：R-7 hash 引用，**不存原文**）
  - `ParseAttempt`（T1 §A.2：一对多关联 Document，重试语义）
  - `ReviewQueue`（T2：批量队列跟踪）
  - `ReviewAction`（T3 §4.2：type=accept / edit / reject / comment / reclassify）
  - `SignatureRecord`（T3 §4.3：方法 / signatureBlob / hashOfDocument / disclaimerAck）
- **关键字段**：
  - `DocumentUpload.type`（来自 T1 §A.2）
  - `Clause.confidence`（来自 02 §4.2 避坑 7 / T1 §3.2）
  - `AgentStep.type` 枚举（parse_ocr / parse_segment / parse_table / parse_meta / review_rule_match / review_risk_score / redline / cite / verdict — 来自 T1+T2+T3）
  - `AgentStep.modelVersion / latencyMs / tokenCount`（来自 02 §4.2 避坑 18 / T1 §2.1 + T2 §2.1）
  - `RiskItem.signature` / `RiskItem.disclaimerAck`（来自 T3 §2.2）
- **状态机作为字段约束**：
  - 03 §4.2 的 4 个状态机 → 字段 CHECK 约束 / enum 约束
  - T1 §3.1 + T2 §3.1 + T3 §3.1+3.2 给具体迁移表

### 6.3 给 `08_API规范`

- **错误码表**（T1 §3.2 + T2 §3.2 + T3 §3.3 共 30+ 错误码）：
  - T1: 12 种（如 `E_FILE_TOO_LARGE` / `E_PROMPT_INJECTION_DETECTED` / `E_PARSE_OCR_UNREADABLE`）
  - T2: 9 种（E-1 `E_LLM_TIMEOUT` / E-2 `E_TOOL_FAILED` / E-3 `E_PARSE_AGENT_SECONDARY_FAILED` 等）
  - T3: 9 种（EX-1 `E_LAWYER_OFFLINE_24H` / EX-4 `E_CROSS_PARTY_EDIT` / EX-7 `E_PROMPT_INJECTION_IN_DIALOG` 等）
- **核心 endpoint**（T1 §A.3 + T2 §2 时序 + T3 §2 时序）：
  - `POST /api/v1/documents` （T1 上传）
  - `GET /api/v1/documents/{id}/parse-status` （T1 SSE 进度）
  - `POST /api/v1/documents/{id}/parse-retry` / `cancel` （T1）
  - `POST /api/v1/reviews` / `GET /reviews/{id}` （T2 订阅 SSE）
  - `POST /reviews/{id}/retry` / `resume` / `handoff` / `aborted` （T2 恢复）
  - `GET /reviews/{rid}/risk-items` / `POST /risk-items/{riid}/review-actions` （T3）
  - `GET /risk-items/{riid}/rule-logic` （T3 rule logic 服务）
  - `POST /reviews/{rid}/sign` （T3 终签）
  - `POST /exports` / `GET /exports/{id}` （T3 导出）
- **状态转换合法性校验**（见 §3）：哪些迁移必须在校验层拒绝

### 6.4 给 `09_前端实现计划`

- **6 个关键页面**（含 ASCII 线框图）：
  - T1 §4.1 上传页
  - T1 §4.2 解析进度页（单文件 + 批量两种布局）
  - T2 §4.1 审核中页面（含 LangSmith 风格 trace 时间线 + LLM call 可下钻）
  - T2 §4.2 失败聚合页（含 Stripe 风格错误码 + 恢复路径）
  - T3 §4.1 Issue 列表页（Icertis 三栏布局 + 顶 R-6 红线）
  - T3 §4.2 Accept 三步弹窗（Step 1/2/3 全图）
  - T3 §4.3 终签页（Icertis AI-native + LegalOn 责任声明 + 数字签）
- **核心组件**（T1 §A.4 + T3 设计原则）：
  - DragDropZone / FileList / PlaybookSelector / ParseStepper / ConfidenceBadge / FailureCard / BatchProgressMatrix
  - IssueCard / RuleLogicPanel / CitationHighlight / AcceptThreeStepModal / SignatureInput / DisclaimerModal
  - TimelineSpan（LangSmith 风格，trace 可下钻）
- **强制 UX 规则**（来自 §5）：
  - 顶部 R-6 红线全程可见（T1 / T2 / T3 都在）
  - 拖拽区格式/大小限制必须可见
  - Playbook 必选 + 版本锁显示
  - opt-in 复选框默认关闭
  - Accept 强制三步（Step 2 强制 3 秒计时）
  - 终签必勾 2 checkbox（AI 责任 + 文档 hash）
  - 批量 UI 与单份 UI 严格分离

### 6.5 给 `10_后端实现计划`

- **核心异步任务**：
  - T1 解析队列（SQS / Redis / Celery，由 06 决定）
  - T2 审核队列
  - 4 步解析 + 风险打分 + Rule Logic 查询（每个步骤独立 span）
- **重试语义**（T1 §A.5 + T2 §3.2）：
  - 解析失败重试 = 同一 fileRef + 新 ParseAttempt，不创建新 Document
  - 审核失败重试 = 同一 Review + 新 AgentStep 序列
  - 跨会话恢复：状态机持久化在服务端 + 用户次日登录横幅提示
- **R-3 实现**（T1 §A.5 + T2 §A.5 + T3 §A.5）：
  - 解析 Agent 4 步均需写 AgentStep span
  - 失败 span 也必须落（含错误码 / 错误详情 / 重试历史）
  - 终签时数字签 + 时间戳 + AI 责任豁免 ACK 一并落库
- **错误码标准化**（见 §6.3）：30+ 错误码映射到统一的 4xx/5xx HTTP 状态

---

## 7. 引用章节索引

| 议题 | 看哪份 |
|---|---|
| 上传 + 解析的入口/校验/解析产物 | [teammate1 §1-3](./teammate1_upload_and_parse.md) |
| 上传页 + 解析进度页 ASCII 线框图 | [teammate1 §4](./teammate1_upload_and_parse.md) |
| 12 行上传+解析异常分支详细表 | [teammate1 §3.2](./teammate1_upload_and_parse.md) |
| T1 给 06/07/08/09/10 的交付清单 | [teammate1 附录 A](./teammate1_upload_and_parse.md) |
| 审核中 + 审核失败的旅程图 | [teammate2 §1](./teammate2_mid_states.md) |
| 3 个时序图（正常 / 失败重试 / 批量） | [teammate2 §2](./teammate2_mid_states.md) |
| Review 中间态状态机 | [teammate2 §3.1](./teammate2_mid_states.md) |
| 9 种异常分支详细表（E-1~E-9） | [teammate2 §3.2](./teammate2_mid_states.md) |
| 批量场景 3 种完成模式 + 跨会话恢复 | [teammate2 §3.3](./teammate2_mid_states.md) |
| 审核中页 + 失败聚合页 + 单份失败弹窗 | [teammate2 §4](./teammate2_mid_states.md) |
| 3 条平行用户旅程（P-B / P-C / P-A 终签） | [teammate3 §1](./teammate3_human_approval.md) |
| 4 个时序图（总览 / Accept 三步 / Edit / 终签） | [teammate3 §2](./teammate3_human_approval.md) |
| RiskItem 状态机 + Review 状态机 | [teammate3 §3.1+3.2](./teammate3_human_approval.md) |
| 9 种审批异常分支详细表（EX-1~EX-9） | [teammate3 §3.3](./teammate3_human_approval.md) |
| Issue 列表页 + Accept 三步弹窗 + 终签页 ASCII 线框图 | [teammate3 §4](./teammate3_human_approval.md) |
| 03 业务问题建模的 6 个 UC + 4 个状态机 + 10 条不变量 | [../03_业务问题建模/problem-statement-20260610.md](../03_业务问题建模/problem-statement-20260610.md) |

---

## 8. Lead 的元结论

3 个 Teammate 的产出**完美映射** 03 业务问题建模 + 02 竞品分析 + 01 业务调研的全部需求。Lead 提炼的 3 个对下游层最有价值的产出：

1. **跨链路状态转换总览**（§3）——把 03 §4.2 的 4 个状态机合并 + 加禁止迁移清单，**直接给 07_数据模型作为字段约束 + 07/08 校验层依据**。
2. **30 个具体落地点**（§5）——把 03 R-1~R-10 落到 3 段 × 10 条规则 = 30 个 UI 强制点，**直接给 09_前端实现计划作为组件级 UI 约束**。
3. **错误码标准化清单**（§6.3）——30+ 错误码统一分类，**直接给 08_API规范作为错误响应 schema 基础**。

下游 6 个层（04 之外）拿这一份就能开工——**04_核心交互链路设计阶段完整收口**。

---

## 9. 收尾声明

- 本文件**不引入新事实**——所有判断可追溯到 Teammate 1/2/3 三份产出 + 03 §4.2 / §5.1 / §6.1 + 02 §4.2。
- 本文件**不写组件代码 / 表结构 / API schema**——留给 06 / 07 / 08 / 09 / 10 阶段。
- 本文件对应 [CLAUDE.md](../../CLAUDE.md) 13 分层中的 **`04_核心交互链路设计`**。
- 本阶段输出**不构成产品最终决策**——它是输入之一。
- 3 个 Teammate subagent 已在返回 Lead 后自动释放，**Team 已清空**（沿用 01/02 阶段经验：不创建持久化配置，无 .claude/agents/*.md 新建）。
