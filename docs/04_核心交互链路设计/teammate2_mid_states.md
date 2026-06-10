---
title: 核心交互链路 — 中间状态
role: Teammate 2 / 状态观察者
generated_at: 2026-06-10
scope: Review 状态 parsed → in_progress → awaiting_human（含 aborted / 重试）
online_evidence: ≥ 3 处 URL
upstream: 03_业务问题建模 §5.1 E→F→G 段
---

# 核心交互链路 — 中间状态

> 本文件聚焦"审核中"与"审核失败"两类中间状态的用户体验设计，**不**覆盖上传（Teammate 1）与最终签字审批（Teammate 3）。
> 一切设计必须可追溯到 `03_业务问题建模/problem-statement-20260610.md` 中的 Review 状态机（§4.2）、端到端主流程 E→F→G 段（§5.1）、UC-2 批量场景（§3.2）、不变量 R-3 必留 AuditTrace（§6.1）。

---

## 1. 用户旅程图

### 1.1 旅程 A："我等结果"——正常 in_progress → awaiting_human

> 角色：**P-B 一线法务**（按 [problem-statement §2.3](../../03_业务问题建模/problem-statement-20260610.md)）
> 场景：UC-1 单份 30 页 NDA 标准合同初审，触发主流程 E→F→G

```mermaid
journey
    title P-B 一线法务 · "我等结果"旅程
    section 上传确认
      点击上传: 4: P-B
      收到"已解析"通知: 4: P-B
    section 审核等待
      打开审核中页: 3: P-B
      看到实时进度条 0%→100%: 3: P-B
      看到当前 Agent 步骤: 4: P-B
      看到已识别 issue 计数跳动: 4: P-B
      收到"需人工复核"邮件/IM 提醒: 5: P-B
    section 介入
      切换到 issue 详情: 5: P-B
      阅读 rule logic + 引用: 4: P-B
      Accept / Reject / Comment: 5: P-B
    section 收尾
      收到"审核完成"通知: 5: P-B
      导出 AuditTrace: 4: P-B
```

**关键情绪点**：
- **T+0**：从上传页跳到审核中页的瞬间，用户最焦虑——"它真的开始审了吗？"
- **T+30s**：第一行 trace 节点出现时（解析 Agent 启动），用户情绪回落
- **T+2~5 min**：长时间等待，用户反复刷新；需要"还活着"信号（心跳）
- **T+N**：HITL 触发邮件/IM 时，**必须**包含：合同名 + 触发原因（High 风险）+ 直达链接

---

### 1.2 旅程 B："结果出错了"——任意失败 → aborted → 恢复

> 角色：**P-C 业务侧合同 owner**（非法律背景）
> 场景：批量上传 50 份合同时，多份触发不同失败类型

```mermaid
journey
    title P-C 业务 owner · "结果出错了"旅程
    section 上传与等待
      批量上传 50 份: 3: P-C
      看到队列进度 X/N: 4: P-C
    section 失败涌现
      收到"部分失败"邮件: 2: P-C
      打开失败聚合页: 2: P-C
      看不懂错误码 E_PARSE_TIMEOUT: 1: P-C
      找到"重试"按钮: 3: P-C
    section 恢复路径分歧
      自动重试(指数退避): 4: P-C
      或 改人工接管: 4: P-C
      或 联系支持: 3: P-C
    section 二次失败处理
      仍失败 → 标记"待人工": 2: P-C
      解析已完成 → 可指定 Playbook 重审: 3: P-C
    section 跨会话恢复
      第二天打开 → 看到"昨日任务 5/10 已完成": 4: P-C
```

**关键情绪点**：
- **失败通知必须可达**：邮箱 + 站内信 + 钉钉/企微三选一（用户配置）；单纯站内信 P-C 看不到
- **错误码必须可读**：`E_PARSE_TIMEOUT` + 一行白话"PDF 解析超时，可能是扫描件"——**不要让用户猜**
- **"重试 / 改人工 / 联系支持"三件套必须同屏**，让用户在 5 秒内决定下一步

---

## 2. 时序图（Mermaid sequenceDiagram）

> 重点：多 Agent 协作的中间态消息流、失败消息的传播路径、重试 / 人工接管的回环。
> 关键约束（[problem-statement §6.1](../../03_业务问题建模/problem-statement-20260610.md)）：
> - R-3 必留 AuditTrace：每个 AgentStep 不可丢失（含失败步骤）
> - R-4 Accept 三步：不适用于本文件（属 Teammate 3 范围）
> - R-9 HITL 不可绕过：High 风险必须 LangGraph interrupt

### 2.1 正常主链路：in_progress → awaiting_human

```mermaid
sequenceDiagram
    autonumber
    actor U as 用户 (P-B)
    participant W as Web (审核中页)
    participant API as Review API
    participant Q as Task Queue
    participant PA as 解析 Agent
    participant RA as 审查 Agent
    participant TR as Trace Logger
    participant NS as 通知服务
    participant IM as IM/邮件

    U->>W: 打开审核中页 (/review/:id/in_progress)
    W->>API: GET /reviews/:id (订阅 SSE)
    API-->>W: stream 进度 (10% 解析中)
    API->>Q: 入队 (review_id, priority)
    Q->>PA: 启动解析
    PA->>TR: trace.start(AgentStepType=parse)
    PA->>TR: trace.event(progress=10%, issueCount=0)
    TR-->>API: SSE 推送
    API-->>W: progress=10%, step="parse", issueCount=0
    PA-->>Q: 解析完成
    Q->>RA: 启动审查
    RA->>TR: trace.start(AgentStepType=review)
    RA->>TR: trace.event(progress=45%, step="rule_match")
    TR-->>API: SSE 推送
    API-->>W: progress=45%, step="rule_match", issueCount=3
    RA->>TR: trace.event(progress=80%, step="risk_score")
    RA-->>TR: trace.event(progress=100%, issueCount=7, hasHigh=true)
    RA->>API: POST /reviews/:id/awaiting_human
    API->>TR: trace.commit(AuditTrace 不可变写入)
    API->>NS: send("需人工复核", reason=High)
    NS->>IM: 邮件 / 站内信 / 钉钉
    IM-->>U: 推送"合同 X 需人工复核"
    API-->>W: 状态切换 awaiting_human
    W-->>U: 跳转 issue 详情页（Teammate 3 域）
```

### 2.2 失败路径：aborted + 重试回环

```mermaid
sequenceDiagram
    autonumber
    actor U as 用户 (P-C)
    participant W as Web (失败聚合页)
    participant API as Review API
    participant Q as Task Queue
    participant RA as 审查 Agent
    participant TR as Trace Logger
    participant NS as 通知服务
    participant SUP as 人工接管服务

    RA->>TR: trace.start(AgentStepType=review)
    RA->>RA: LLM call (timeout 60s)
    RA--xRA: 失败 E_LLM_TIMEOUT
    RA->>TR: trace.event(error=E_LLM_TIMEOUT, attempt=1)
    RA->>API: 报告失败 + 错误码
    API->>API: 重试 1 (指数退避 2s)
    API->>Q: 重入队
    Q->>RA: 再次启动
    RA->>RA: LLM call (timeout 60s)
    RA--xRA: 失败 E_LLM_TIMEOUT (attempt=2)
    API->>API: 重试 2 (退避 4s)
    RA--xRA: 失败 E_LLM_TIMEOUT (attempt=3)
    API->>API: 达到 max_attempts=3 → 转 aborted
    API->>TR: trace.commit(status=aborted, 包含 3 次失败 span)
    API->>NS: send("审核失败", errorCode=E_LLM_TIMEOUT)
    NS->>U: 邮件 + 站内信
    U->>W: 打开失败聚合页
    W->>API: GET /reviews/:id (status=aborted)
    API-->>W: 返回错误码 + 错误详情 + 上次成功 AgentStep
    W-->>U: 展示"重试 / 改人工 / 联系支持"三件套
    alt 用户选"自动重试(全新)"
        U->>API: POST /reviews/:id/retry
        API->>Q: 重新入队 (attempt=4)
    else 用户选"从断点重试(断点续跑)"
        U->>API: POST /reviews/:id/resume
        API->>Q: 跳过已完成的解析步骤, 仅重跑审查
    else 用户选"改人工接管"
        U->>API: POST /reviews/:id/handoff
        API->>SUP: 分配给在线律师
        SUP-->>U: "律师 L 将在 1h 内接手"
    end
```

### 2.3 批量场景：队列 + 聚合

```mermaid
sequenceDiagram
    autonumber
    actor U as 用户 (P-A 法务总监)
    participant W as Web (Portfolio 页)
    participant API as Review API
    participant Q as 批量队列
    participant R1 as Review#1
    participant R2 as Review#2
    participant R3 as Review#3 (失败)
    participant TR as Trace Logger
    participant NS as 通知服务

    U->>API: POST /batches (50 份)
    API->>Q: 入队 50 个独立 Review
    par 并行执行
        Q->>R1: 启动
        Q->>R2: 启动
        Q->>R3: 启动
    end
    R1->>TR: trace (success)
    R1-->>API: completed (issueCount=5)
    R2->>TR: trace (success)
    R2-->>API: awaiting_human (High)
    R3->>TR: trace (error=E_PARSE_TIMEOUT)
    R3-->>API: aborted
    API->>TR: trace.commit for 3 Reviews
    API->>NS: send("批量完成", summary=49 ok / 1 failed)
    NS->>U: 邮件
    U->>W: 打开 Portfolio 页
    W->>API: GET /batches/:id
    API-->>W: Portfolio 表格 (行=合同, 列=状态)
    W-->>U: 展示 49 行完成 + 1 行红色失败标记
    U->>W: 点击失败行
    W->>API: GET /reviews/r3
    API-->>W: 单份失败详情 + 重试入口
```

---

## 3. 状态机 + 异常分支表

### 3.1 Review 状态机（聚焦中间态）

> 完整状态机见 [problem-statement §4.2](../../03_业务问题建模/problem-statement-20260610.md)。本节只覆盖 `parsed → in_progress → awaiting_human` 主线 + `aborted` 支线 + `resumed` 恢复态。

```mermaid
stateDiagram-v2
    [*] --> parsed: 解析 Agent 完成
    parsed --> in_progress: 用户确认 / 自动启动
    in_progress --> awaiting_human: 检出 High 风险 / 完成全部 issue
    in_progress --> aborted: Agent 失败 / 取消 / 超时
    awaiting_human --> in_progress: 律师批量追问 (re-query)
    awaiting_human --> completed: 全部 ReviewAction 落库
    awaiting_human --> aborted: 律师 48h 离线 / 主动取消
    aborted --> in_progress: 自动重试 (指数退避)
    aborted --> in_progress: 人工指定 Playbook 重审
    aborted --> handoff: "你来接着审"
    handoff --> awaiting_human: 律师接管完成
    aborted --> [*]: 用户放弃 (revoked)
    completed --> [*]
```

**关键转换合法性**（防 auto-accept 衰减，[§6.1 R-9](../../03_业务问题建模/problem-statement-20260610.md)）：
- `in_progress → completed` **禁止**（必须经 `awaiting_human`）
- `aborted → completed` **禁止**（必须重新跑或转 handoff）
- `awaiting_human → awaiting_human` 自环需有 ReviewAction 记录

---

### 3.2 异常分支详细表

> 共 9 种失败分支。覆盖 [§5.1 异常分支](../../03_业务问题建模/problem-statement-20260610.md) 的 4 类 + 业务建模后补充的 5 类。

| # | 失败类型 | 触发条件 | 用户感知 | 系统处理 | 恢复路径 |
|---|---|---|---|---|---|
| **E-1** | **LLM 超时** | 审查 Agent LLM call > 60s | 进度条卡在 45% 不动 | 重试 1/2/3（退避 2s/4s/8s）→ 转 aborted | ① 自动重试 ② 换模型 ③ 人工接管 |
| **E-2** | **Tool 调用失败** | OCR / 条款解析工具异常 | 进度条跳变 + 红色警告 | 跳过该 clause，继续后续 → 标记 partial | ① 重跑 ② 人工补全 |
| **E-3** | **Parse Agent 二次失败** | OCR 失败 + 启发式回退均失败 | "无法解析该文档"对话框 | 转 aborted + 上传原始文件快照 | ① 重新上传（非扫描件）② 联系支持 |
| **E-4** | **网络中断 / 第三方 API 不可用** | LLM provider 5xx 持续 > 5min | "服务暂时不可用" + 倒计时 | 自动重试 + 切换备用 provider（如已配置） | ① 等待恢复 ② 切换 provider |
| **E-5** | **数据不一致** | 上传文件 hash 与已解析 Document hash 不一致 | "文件已变更，请重新上传" | 暂停 review + 通知 + 保留原 trace | ① 重新上传 ② 接受原结果 |
| **E-6** | **配额耗尽 / 限流** | org 配额用尽 / provider 429 | "今日配额已用完" | 排队等待或转 aborted | ① 升级套餐 ② 明日再试 |
| **E-7** | **Prompt Injection 检出** | 解析阶段检测到 untrusted 指令（[R-7](../../03_业务问题建模/problem-statement-20260610.md)） | "该文档包含可疑指令，已拒绝" | 立即转 aborted + 报告 + 留底 | ① 联系安全团队 ② 重新上传（清洗后） |
| **E-8** | **用户主动取消** | 点击"取消审核"按钮 | 进度条消失，状态变 revoked | 优雅停机 + 终止所有 AgentStep | 不可恢复（需新建 review） |
| **E-9** | **律师 HITL 超时** | 触发 High 风险后 24h 无 ReviewAction | 邮件/IM 升级提醒 → 48h 后转 aborted | 自动转 aborted + 通知法务总监 | ① 重新派单 ② 改人工接管 |

---

### 3.3 批量场景聚合（UC-2）

> [problem-statement §3.2 UC-2](../../03_业务问题建模/problem-statement-20260610.md) + [§5.2 批量流程](../../03_业务问题建模/problem-statement-20260610.md)

#### 3.3.1 三种批量完成模式

| 模式 | 条件 | 终态 | 聚合报告 |
|---|---|---|---|
| **全成功** | 全部 Review 走完 awaiting_human 或 completed | `batch_completed` | 绿色汇总：N/M 成功；可下钻单份 |
| **部分失败** | K/N 失败（K ≥ 1, K < N） | `batch_partial` | 黄+红混合表：K 行失败带错误码；提供"重试失败 K 项"按钮 |
| **全失败** | 全部 N 失败 | `batch_failed` | 红色汇总：N 行全部失败 + 错误码聚合饼图 |

#### 3.3.2 关键约束（来自 [§6.1 R-10](../../03_业务问题建模/problem-statement-20260610.md) + [02 §4.2 避坑 4](../../02_竞品分析/analysis_summary.md)）

- 批量 UI 与单份 UI **严格隔离**（不在同一页混用）
- 失败行**不影响**成功行（每份独立 Review，独立 trace）
- 批量 Accept **必须**逐份二次确认（防 auto-accept 衰减）

#### 3.3.3 跨会话恢复

- 状态机在 `in_progress` / `awaiting_human` 时**可跨会话**恢复（持久化在服务端）
- 用户次日登录 → 看到 "昨日任务 X/N 已完成" 横幅
- 点击恢复 → 直接跳到对应 review 的当前态（不再重新走完）
- Trace 必含 `lastSessionAt` / `resumeFromStep` 字段

---

## 4. 关键页面 ASCII 线框图

> 三个关键页面。设计原则：
> - 进度信息 + 取消动作**始终可见**（不藏在二级菜单）
> - 失败信息**分层**（一行总结 + 可展开详情）
> - **三色分离**（红=风险/失败 / 黄=待审/警告 / 绿=成功/合规）严格遵守 [R-2](../../03_业务问题建模/problem-statement-20260610.md)
> - **批量 UI 严格隔离** [R-10](../../03_业务问题建模/problem-statement-20260610.md)
> - 借鉴 [LangSmith trace 可下钻 UI 范式](../../02_竞品分析/analysis_summary.md)（§4.1 借鉴 6）

### 4.1 审核中页面（实时进度 + 当前步骤 + 取消）

```
+---------------------------------------------------------------+
|  [LOGO] doc-audit-agent        P-B 张律师  v  [历史] [退出]    |
+---------------------------------------------------------------+
| 审核任务 #R-20260610-007                                       |
| 文件: Acme_NDA_v3.docx (30 页)    Playbook: 公司标准 NDA v2.1  |
+---------------------------------------------------------------+
|                                                               |
|  [============>          ] 45%  剩余约 1 分 30 秒              |
|                                                               |
|  当前步骤: 审查 Agent · 规则匹配（第 12/30 页）                |
|  +------------------------------------------------------+     |
|  | ✓ 解析 Agent           00:00 → 00:32 (32s)           |     |
|  | ▶ 审查 Agent 规则匹配  00:32 → ...       (进行中)     |     |
|  |   ├ LLM call #1        00:35 → 00:41 (6s)  [可下钻]  |     |
|  |   ├ LLM call #2        00:42 → 00:45 (3s)  [可下钻]  |     |
|  |   └ LLM call #3        进行中... (心跳 5s 前)         |     |
|  | ○ 引用核对            待启动                          |     |
|  | ○ 风险打分            待启动                          |     |
|  +------------------------------------------------------+     |
|                                                               |
|  已识别: 0 红 / 3 黄 / 0 绿    [实时刷新]    [v 取消审核]      |
|                                                               |
|  心跳正常 · Trace ID: trace_abc123 · 持续 1 分 12 秒         |
+---------------------------------------------------------------+
|  [实时 trace 时间线 - LangSmith 风格]                         |
|  00:32 ─┐ parse.start                                        |
|  00:45 ─┤ parse.ocr_done   pages=30, confidence=0.94         |
|  00:46 ─┤ review.start     playbook=nbda-v2.1                |
|  00:51 ─┤ review.llm_call  model=gpt-5, tokens=2.3k         |
|  00:55 ─┤ review.rule_hit  rule="赔偿上限", clauseId=c-12   |
|  ...                                                          |
+---------------------------------------------------------------+
```

**关键元素说明**：
- **进度条 + 剩余时间估算**：必须用"剩余"而非"已用"（用户更关心"还要等多久"）
- **步骤时间线 + LLM call 可下钻**：直接借鉴 [LangSmith trace UI](https://docs.langchain.com/langsmith/observability-concepts)
- **心跳信号**：5s 一次 SSE 心跳，让用户知道"还活着"，避免"是不是卡了"
- **取消按钮始终可见**（右上）+ Trace ID 始终可查（合规留痕 [R-3](../../03_业务问题建模/problem-statement-20260610.md)）

---

### 4.2 失败聚合页（错误码 + 重试入口 + 错误详情）

#### 4.2.1 批量场景下的失败聚合页（Portfolio 视图）

```
+---------------------------------------------------------------+
| 批量任务 #B-20260610-003 · 50 份合同              [导出报告]  |
+---------------------------------------------------------------+
|                                                               |
| 整体进度: [==================>   ] 49/50                      |
|          ✓ 44 成功  ⚠ 5 待人工  ✗ 1 失败  〇 0 进行中          |
|                                                               |
| +-------+----------------+----------+--------+----------+     |
| | #     | 合同名          | 风险等级 | 状态    | 错误码    |     |
| +-------+----------------+----------+--------+----------+     |
| | 001   | Acme_NDA.docx  | 高       | 待人工  | -        |     |
| | 002   | Beta_MSA.docx  | 中       | 成功    | -        |     |
| | ...   | ...            | ...      | ...     | ...      |     |
| | 048   | Gamma_SOW.docx | 高       | 成功    | -        |     |
| | 049   | Delta_NDA.docx | -        | ✗失败   | E_LLM_   |     |
| |       |                |          |        | TIMEOUT  |     |
| +-------+----------------+----------+--------+----------+     |
|                                                               |
| 失败明细（点击展开）:                                         |
| ▼ #049 Delta_NDA.docx                                         |
|   错误码: E_LLM_TIMEOUT                                        |
|   说明:   LLM 服务响应超时（连续 3 次，每次 60s）              |
|   上次成功步骤: 解析 Agent 完成（page 30, confidence 0.91）    |
|   Trace: trace_xyz789 [查看完整 trace]                         |
|                                                               |
|   建议恢复路径（按推荐顺序）:                                  |
|   [▶ 从断点重试]   [⟳ 重新审核]   [👤 改人工接管]              |
|   [📞 联系支持]                                  [跳过此项]    |
|                                                               |
| ▼ 其他失败（已折叠）: 0 项                                    |
+---------------------------------------------------------------+
```

#### 4.2.2 单份失败时的"弹窗 + 跳转"模式

```
       +-------------------------------------------+
       | ✗ 审核失败 ·  #R-20260610-007              |
       |                                           |
       | 错误: E_LLM_TIMEOUT                       |
       | "LLM 服务响应超时，已重试 3 次仍未恢复"   |
       |                                           |
       | 原因分析（自动）:                          |
       |  · OpenAI provider 在 14:30-14:35 出现     |
       |    5xx 高发时段（见 status.openai.com）     |
       |  · 您的合同已成功解析 30/30 页              |
       |                                           |
       | 建议:                                      |
       |  [▶ 从审查阶段重跑]  ← 推荐（解析已完成）   |
       |  [⟳ 全部重跑]                              |
       |  [👤 改人工接管]                            |
       |                                           |
       |  [查看 Trace]    [关闭]                    |
       +-------------------------------------------+
```

**关键设计原则**（来自 [Stripe 错误处理模式](https://docs.stripe.com/error-handling)）：
- **错误码 + 白话说明**（一行）
- **可执行的下一步**（按钮）
- **上次成功步骤**（让用户知道"不会从零开始"——降低重试阻力）
- **可读的 Trace**（合规留痕）

---

### 4.3 单份失败详情弹窗（可选 / 整合进 4.2.2）

> 若失败聚合页需要"下钻到单份 trace"的更深视图，使用此弹窗。

```
+-----------------------------------------------------------+
| 单份失败详情 · #049 Delta_NDA.docx                    [X] |
+-----------------------------------------------------------+
| 元信息                                                     |
| 上传时间: 2026-06-10 14:25:03                              |
| 失败时间: 2026-06-10 14:31:12  (耗时 6 分 9 秒)            |
| 关联 Playbook: 公司标准 NDA v2.1                          |
| 上传者: P-C 王经理  (业务侧)                               |
+-----------------------------------------------------------+
| Agent 步骤时间线 (含失败 span)                              |
| 14:25:03 ✓ upload.start                                   |
| 14:25:10 ✓ parse.safety_check   InjectionScore=0.02 安全  |
| 14:25:32 ✓ parse.ocr_done       pages=30, conf=0.91       |
| 14:25:33 ✓ review.start                                     |
| 14:26:05 ✗ review.llm_call     E_LLM_TIMEOUT (60s)        |
| 14:26:05 ⤴ retry #1 (退避 2s)                              |
| 14:26:10 ✗ review.llm_call     E_LLM_TIMEOUT (60s)        |
| 14:26:10 ⤴ retry #2 (退避 4s)                              |
| 14:26:18 ✗ review.llm_call     E_LLM_TIMEOUT (60s)        |
| 14:26:18 ⤴ retry #3 (退避 8s)                              |
| 14:26:30 ✗ review.llm_call     E_LLM_TIMEOUT (60s)        |
| 14:26:30 ⛔ max_attempts_reached → status=aborted           |
+-----------------------------------------------------------+
| 错误详情                                                    |
| 错误码:   E_LLM_TIMEOUT (业务错误码)                        |
| 内部码:   openai_504_gateway_timeout                       |
| 请求 ID:  req_8x9k2m (用于联系支持时附上)                  |
| 文档:     [下载原文件] [下载 trace JSON]                   |
+-----------------------------------------------------------+
| 恢复操作                                                    |
| [▶ 从审查阶段重跑]  [⟳ 全部重跑]  [👤 改人工接管]          |
| [📞 联系支持（含请求 ID）]                                  |
+-----------------------------------------------------------+
```

**关键设计**：
- **失败 span 也必须落 trace**（[R-3 派生规则 §6.2](../../03_业务问题建模/problem-statement-20260610.md)）
- **重试历史**完整可见（让用户决定"再试一次"还是"换路径"）
- **请求 ID** 给支持团队（避免来回"什么错误？截图给我"）

---

## 参考资料

> 在线证据（≥ 3 处 URL，全部为联网检索得到的公开资料）：

1. **LangSmith Observability Concepts** — Trace / Run / Span 的可下钻 UI 范式；本文件 §4.1 步骤时间线 + LLM call 可下钻的设计直接借鉴
   https://docs.langchain.com/langsmith/observability-concepts

2. **LangSmith Advanced Tracing Techniques 2025** — Nested Span Hierarchies + span attributes（name / type / icon）的设计，支撑 §4.3 步骤时间线中的 span 分类
   https://sparkco.ai/blog/advanced-langsmith-tracing-techniques-in-2025

3. **GitHub Actions: Re-run failed jobs from a workflow run** — "Re-run failed jobs" 按钮 + 保留 artifacts 的失败恢复模式；支撑 §4.2 重试入口设计
   https://www.getorchestra.io/guides/github-actions-api-re-run-failed-jobs-from-a-workflow-run

4. **OneUptime: How to Create Batch Monitoring** — 批量任务监控仪表盘（含 Job Failure Breakdown 饼图 + Heartbeat 心跳设计）；支撑 §3.3 批量聚合 + §4.1 心跳信号
   https://oneuptime.com/blog/post/2026-01-30-batch-processing-monitoring/view

5. **Stripe Error Handling** — 错误码 + 可执行恢复按钮 + idempotency key 重试模式；支撑 §4.2.2 弹窗设计
   https://docs.stripe.com/error-handling

6. **Stripe Smart Retries** — 自动重试 + 人工配置 + 恢复分析仪表盘的产品哲学；支撑 §3.2 恢复路径设计
   https://stripe.com/blog/how-we-built-it-smart-retries

7. **LangGraph Interrupts** — `interrupt()` + `Command(resume=...)` 模式 + 持久化等待；支撑 §2.1 / §2.2 时序图中的 awaiting_human 状态机
   https://docs.langchain.com/oss/python/langgraph/interrupts
