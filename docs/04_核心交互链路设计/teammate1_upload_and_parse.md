---
title: 核心交互链路 — 上传 + 解析
role: Teammate 1 / 入口设计师
generated_at: 2026-06-10
scope: Document 状态 pending → parsing → parsed
online_evidence: 4 处 URL
upstream: 03_业务问题建模 §5.1 A→B→C→D 段
downstream_handoff: 06 系统架构 / 07 数据模型 / 08 API 规范 / 09 前端实现 / 10 后端实现
non_goals: Agent 审核（Teammate 2）/ 人工审批（Teammate 3）
---

# 核心交互链路 — 上传 + 解析

> **本文件范围**：仅设计"用户把合同送进系统"到"Document 进入 `parsed` 状态、可被审核 Agent 消费"这一段链路。审核阶段的 issue 卡片 / Accept 三步 / 审计导出等不在本文件范围。
>
> **输入**：`03_业务问题建模/problem-statement-20260610.md` §3.2 UC-1、§4.2 Document 状态机、§6.1 R-3 / R-7；`02_竞品分析/analysis_summary.md` §4.2 避坑 7。
>
> **不写**：技术选型（框架 / 队列中间件）、组件拆分、表结构。

---

## 1. 用户旅程图

### 1.1 场景一：P-A 法务总监（U-1）单份 MSA 紧急评审

| 步骤 | 触点 | 用户动作 | 系统响应 | 情绪曲线 |
|---|---|---|---|---|
| 1 | 收件箱 / OA | 收到业务部转发 80 页 MSA，对方要求 24h 内回 | — | 😰 焦虑（怕漏条款） |
| 2 | doc-audit-agent 首页 | 点击「新建审核」 | 跳转上传页 | 😐 中性 |
| 3 | 上传页 | **拖拽 docx** 到拖拽区 + 选择「标准 MSA Playbook v3」 | 上传进度条 0→100% | 🙂 顺畅 |
| 4 | 上传页（自动跳转） | 看到「安全检查中…」 | 触发 R-7 Injection 扫描 | 😐 等待 |
| 5 | 解析进度页 | 看到 4 步进度：OCR / 段落切分 / 表格抽取 / 元数据 | 实时 stepper + 当前句子 | 🙂 可控 |
| 6 | 解析进度页（约 2-3 min） | 看到「解析完成 · 80 页 · 142 条款 · 元数据已抽取」 | 跳转审核页 | 😌 安心 |
| 7 | 审核页 | 走 Teammate 2 设计的 issue 卡片流 | — | （超出本文件） |

**关键情绪转折点**：第 4 步（安全检查）必须 **< 3 秒** 完成反馈，不能让用户感到"上传了但系统卡住"；第 5 步必须有 stepper + 文字描述，避免"黑盒等待"。

### 1.2 场景二：P-C 业务 owner（U-2）批量导入 Q3 续约合同

| 步骤 | 触点 | 用户动作 | 系统响应 | 情绪曲线 |
|---|---|---|---|---|
| 1 | 自有文件夹 | 收集 30 份待审合同（docx / pdf / 4 份扫描件） | — | 😣 焦虑（量大） |
| 2 | 上传页 | 点击「批量上传」tab | 切换到批量区 | 😐 |
| 3 | 上传页 | **多选 30 文件** + 选「业务侧自检 - 简单」Playbook | 显示 30 行文件列表 | 🙂 |
| 4 | 上传页 | 看到「4 份扫描件置信度预判：3 份高 / 1 份中」 | 弹出"中置信度扫描件建议先人工核 OCR"提示 | 🤔 谨慎 |
| 5 | 上传页 | 点击「开始批量解析」 | 进入批量进度总览 | 🙂 |
| 6 | 解析进度页（批量 tab） | 看到 30 行的进度矩阵：8 完成 / 18 解析中 / 3 排队 / 1 失败 | 失败行红色 + 失败原因 + 「重试 / 移除」 | 😌 安心 |
| 7 | 解析完成 | 跳转 Portfolio 概览（Teammate 2 范围） | — | （超出本文件） |

**关键情绪转折点**：第 4 步的"扫描件置信度预判"必须 **早于解析开始** 就告诉用户（来自 02 §4.2 避坑 7 OCR 置信度），让用户主动选择"是否继续"，而不是解析到一半失败。

### 1.3 场景三：P-A 通过 Word 插件调用（UC-4 子场景）

| 步骤 | 触点 | 用户动作 | 系统响应 |
|---|---|---|---|
| 1 | Microsoft Word | 在 Word 中打开合同 docx | — |
| 2 | Word 侧边栏 | 点击 doc-audit-agent 插件图标 | 插件侧边栏打开 |
| 3 | Word 侧边栏 | 选 Playbook + 点「开始审核」 | 插件把当前 docx 上传到 SaaS，**复用本文件的上传 + 解析流程** |
| 4-6 | 解析进度页（嵌入式） | 在 Word 侧边栏看到 mini 进度 | 复用本文件组件 |
| 7 | Word 内联高亮 | 解析完成，issue 直接显示在 Word 内 | （Teammate 2 范围） |

> **设计要点**：Word 插件入口**不重新发明**上传流程，而是 **调用本文件定义的"上传 + 解析" API**（同一后端、同一状态机），仅 UI 表现层做 Word 内嵌适配。这是 02 §4.4 "α Word 插件作为轻量入口"原则的落地。

---

## 2. 时序图（Mermaid sequenceDiagram）

### 2.1 完整 happy path + 异常分支

```mermaid
sequenceDiagram
    autonumber
    actor U as User<br/>(P-A / P-C)
    participant FE as Frontend<br/>(上传页 / 进度页)
    participant UP as Upload Service<br/>(上传服务)
    participant SEC as Security Gate<br/>(R-7 扫描 + 病毒)
    participant Q as Parse Queue<br/>(异步队列)
    participant PA as Parse Agent<br/>(解析 Agent)
    participant DB as Database
    participant TR as AuditTrace<br/>(R-3)

    U->>FE: 选择/拖拽文件 (docx/pdf/scan)
    FE->>UP: multipart upload (presigned URL)
    UP->>UP: 文件元信息校验<br/>(大小/扩展名/MIME)
    alt 文件超限 / 格式错
        UP-->>FE: 422 reject
        FE->>TR: 写 upload_rejected event
        FE-->>U: 红条提示 + 留底
    end
    UP->>SEC: 病毒扫描 + R-7 Injection 扫描
    alt Injection 命中
        SEC-->>UP: rejected + threat report
        UP->>DB: Document.status = injection_detected
        UP->>TR: 写 injection_detected event<br/>(含命中片段 hash，不存原文)
        UP-->>FE: 拒绝
        FE-->>U: 红条 + "该文件含可疑指令,<br/>已被系统拒绝并留底"
    else 病毒命中
        SEC-->>UP: quarantine
        UP->>DB: Document.status = quarantined
        UP->>TR: 写 quarantined event
        UP-->>FE: 拒绝
    else 通过
        SEC-->>UP: ok
        UP->>DB: Document.status = pending
        UP->>Q: enqueue parse job<br/>(含 OCR 置信度预判)
        UP-->>FE: 202 accepted<br/>+ parseJobId
    end
    FE->>FE: 跳转解析进度页
    Q->>PA: pull job
    PA->>DB: Document.status = parsing
    PA->>TR: 写 parse_started span
    loop 4 步进度回调
        PA->>FE: SSE/WebSocket 进度<br/>(step / percent / currentClause)
        FE->>U: 更新 stepper
    end
    alt 解析失败 (OCR 不可读 / 表格损坏)
        PA->>DB: Document.status = parsing_failed
        PA->>TR: 写 parse_failed span + reason
        PA-->>FE: 失败事件
        FE-->>U: "解析失败, 可重试或联系支持"<br/>+ [重试] [移除] [下载原文件]
    else 解析成功
        PA->>DB: 写入 Clause / 元数据 / Citation 锚点
        PA->>DB: Document.status = parsed
        PA->>TR: 写 parse_completed span<br/>(含 tokenCount / modelVersion)
        PA-->>FE: 完成事件
        FE-->>U: "解析完成 · X 页 · Y 条款"<br/>+ [进入审核] 按钮
    end
    Note over U,TR: 上传中断 / 断点续传<br/>由 Upload Service 用 presigned URL<br/>+ chunked upload 实现 (不在本时序)
```

### 2.2 关键消息注释

| # | 消息 | 防御规则 | 备注 |
|---|---|---|---|
| 5-8 | 文件元信息校验 | — | 同步 < 200ms；前端先做一次拦截，节省一次 RTT |
| 9-14 | R-7 Injection 扫描 | §6.1 R-7 | **必须** 在解析前完成；命中后只存 hash 不存原文（防二次攻击） |
| 17 | 状态 pending | §4.2 状态机 | 此时 Document 已落 DB，可被审核 Agent 订阅 |
| 22 | OCR 置信度预判 | §4.2 避坑 7 | 扫描件场景下，前置预判 < 5s，决定是否进入主解析 |
| 27-29 | 解析失败 | §5.1 异常分支 | 必须保留可重试语义（同一 fileRef 新建 parse job，Document 状态回退到 pending） |
| 33-35 | 解析完成 + AuditTrace | §6.1 R-3 | AgentStep 不可丢失，包含 modelVersion / latencyMs / tokenCount（来自 02 §4.2 避坑 18） |

---

## 3. 状态机 + 异常分支表

### 3.1 Document 状态机（pending → parsing → parsed）

| 当前状态 | 进入条件 | 触发动作 | 下一状态 | 备注 |
|---|---|---|---|---|
| （初始） | 用户提交上传请求 | 创建 Document 记录 (status=`pending`) | `pending` | fileRef 已分配，sha256 已存 |
| `pending` | R-7 + 病毒扫描通过 | enqueue parse job | `pending` → 异步触发 | 扫描结果与 Document 关联 |
| `pending` | R-7 Injection 命中 | 写 injection 报告 + 通知用户 | `injection_detected` | **终态**；保留 90 天后归档 |
| `pending` | 病毒扫描命中 | 隔离 + 通知 | `quarantined` | **终态**；保留 180 天供安全审计 |
| `pending` | 文件元信息校验失败 | 拒绝 + 留底 | `rejected` | **终态** |
| `parsing` | Parse Agent pull job | 写 parse_started span | `parsing` | 进入后 4 步进度回调 |
| `parsing` | 解析完成 | 写 Clause + Citation + 元数据 | `parsed` | 进入 Teammate 2 范围 |
| `parsing` | 解析失败 (OCR 不可读 / 表格损坏 / 超时) | 写 parse_failed span | `parsing_failed` | 可重试 → 回退 `pending` |
| `parsing` | 解析超时 (默认 10 min) | 强制 abort + 留底 | `parsing_failed` | 同上 |
| `parsing` | 用户主动取消 | 写 cancelled event | `cancelled` | 终态 |
| `parsed` | Teammate 2 审核 Agent 开始消费 | — | `reviewing` | 已超出本文件范围 |

**状态机设计原则**：
1. **单一前进路径**：`pending → parsing → parsed` 是唯一 happy path
2. **失败可重试**：`parsing_failed` 可重试回到 `pending`（同一 fileRef，新建 parse job）
3. **拒绝可审计**：`injection_detected` / `quarantined` / `rejected` 是终态，但 **必须** 在 AuditTrace 中留底（满足 R-3）
4. **状态转换合法性**：禁止 `pending → parsed`（跳过解析）、禁止 `parsed → parsing`（已解析不能再解析）

### 3.2 异常分支详细表

| 失败原因 | 触发点 | 用户感知 | 系统处理 | 恢复路径 | 防御规则 |
|---|---|---|---|---|---|
| **文件超限**（>50 MB / 单批 >100 个） | 上传 Service | 红色 toast："文件过大 / 批量超限" | 拒绝 + 写 upload_rejected event | 用户拆分后重传 | — |
| **格式不支持**（非 docx/pdf/扫描件） | 上传 Service | 红条："仅支持 docx / pdf / 扫描件" | 拒绝 + 留底 | 用户转格式 | 02 §3 MeCheck 仅 docx 教训（不犯错设计） |
| **病毒扫描命中** | Security Gate | 模态框："文件被隔离,详情联系安全团队" | quarantine 状态 + 通知安全团队 | 人工审计后恢复 | — |
| **R-7 Prompt Injection 命中** | Security Gate | 模态框："该文件含可疑指令,已被系统拒绝并留底" | `injection_detected` 状态 + 写报告（**只存 hash 不存原文**） | 不可恢复（终态），用户下载安全副本 | §6.1 R-7 |
| **OCR 置信度过低**（扫描件） | 解析 Agent 预判 | 弹窗："3 份扫描件 OCR 置信度中,是否继续？" | **等待用户确认** 后再进入主解析 | 用户可选择：(a) 继续 (b) 上传清晰版 (c) 转人工 | 02 §4.2 避坑 7 |
| **解析失败 (OCR 不可读)** | 解析 Agent | 红色卡片："第 X 页 OCR 失败" | `parsing_failed` 状态 + 写失败 span | [重试] / [下载原文件] / [联系支持] | — |
| **解析失败 (表格损坏)** | 解析 Agent | 红色卡片："检测到 N 个表格无法解析" | `parsing_failed` 状态 | 同上 | — |
| **解析超时 (>10 min)** | 解析 Agent / 队列 | "解析超时,已自动中止" | `parsing_failed` 状态 + 强制 abort | [重试] | — |
| **上传中断** (网络断开) | 上传 Service | 进度条停在 X% + 黄色警告 | chunked upload 保留已传分片 | **断点续传**（presigned URL + 分片） | — |
| **批量中部分失败** | 解析队列 | 进度矩阵中标红失败行 | 该行 `parsing_failed`，其他继续 | 失败行单独 [重试] | — |
| **用户主动取消** | 前端 | "已取消,未生成 Document" | 队列中任务标记 `cancelled` | 重新上传 | — |
| **重复上传 (sha256 已存在)** | 上传 Service | 提示"该文件已上传,复用上次解析结果?" | 复用 Document, status 直接显示历史状态 | 用户选 [复用] / [新建] | — |

**异常分支的 UX 原则**（来自 02 §3.3 + 02 §4.2 避坑）：
- **不让用户犯第二次错**（格式 / 大小 前置拦截）
- **失败有路可走**（重试 / 联系支持 / 下载原文件三件套）
- **拒绝也有解释**（红条 + 具体原因 + 留底可查）

---

## 4. 关键页面 ASCII 线框图

### 4.1 上传页（Upload Page）

```
+----------------------------------------------------------------------------+
|  doc-audit-agent                                            [P-A 头像▾]   |
+----------------------------------------------------------------------------+
|  [首页] [审核中 3] [历史合同] [Playbook 管理] [审计导出]      [+ 新建审核] |
+----------------------------------------------------------------------------+
|                                                                            |
|   新建审核  >  上传  >  解析  >  审核  >  完成                            |
|   ────────                                                              |
|                                                                            |
|   +--------------------------------------------------------------------+  |
|   |                                                                    |  |
|   |                      ⬆  拖拽文件到此处                              |  |
|   |                                                                    |  |
|   |              或  [ 点击选择文件 ]  [ 从邮件导入 ]                  |  |
|   |                                                                    |  |
|   |   支持格式: .docx  .pdf  扫描件(jpg/png/tiff)   邮件附件         |  |
|   |   单文件 ≤ 50 MB   批量 ≤ 100 份                                  |  |
|   |                                                                    |  |
|   +--------------------------------------------------------------------+  |
|                                                                            |
|   ⚠  注意: AI 审核意见为参考,不构成决策依据;最终签章由律师负责         |
|                                                                            |
|   Playbook 选择:                                                            |
|   ┌──────────────────────────────────────────────────────────────────┐    |
|   │ (●) 标准 MSA v3 (法务总监发布 · 命中 8 规则)                    │    |
|   │ ( ) 跨境 NDA v1 (法务总监发布 · 命中 12 规则)                   │    |
|   │ ( ) 业务侧自检 - 简单 (法务总监发布 · 命中 5 规则)              │    |
|   │ ( ) 从零开始 (无 Playbook, 仅做解析)                            │    |
|   └──────────────────────────────────────────────────────────────────┘    |
|                                                                            |
|   ☐ 同意将该合同用于产品改进 (默认关闭,需法务总监审批)                    |
|                                                                            |
|   批量上传 (切换):  [单文件 ●] [批量 ○]                                  |
|                                                                            |
|   [历史合同 - 快速复用]                                                    |
|   +----------------+----------+----------+-----------+-------------+      |
|   | 文件名         | 大小     | 解析时间 | Playbook  | 操作        |      |
|   +----------------+----------+----------+-----------+-------------+      |
|   | MSA_XX_2025..  | 2.3 MB   | 2026-06- | 标准 MSA  | [复用]      |      |
|   | NDA_YY_v2.docx | 0.4 MB   | 2026-06- | 跨境 NDA  | [复用]      |      |
|   | 服务合同.pdf   | 5.1 MB   | 2026-05- | 标准 MSA  | [复用][删除]|      |
|   +----------------+----------+----------+-----------+-------------+      |
|                                                                            |
|                                          [取消]   [开始解析 →]            |
+----------------------------------------------------------------------------+
```

**元素说明**：

| 元素 | 来源 / 防御规则 | 备注 |
|---|---|---|
| 顶部步骤条 | 通用 SaaS 上传页模式 | 强调当前位置 = 第 1 步 |
| 拖拽区 | 02 §3 MeCheck「不犯错设计」 | 拖拽 + 点击 + 邮件导入三入口并列 |
| 格式 / 大小限制 **写在外拖拽区** | 02 §3 MeCheck | 减少前置失败 |
| 「AI 意见为参考」红字提示 | §6.1 R-6 签章责任红线 | 全程可见，**位置：上传页 + 审核页 + 导出页** |
| Playbook 选择（radio） | 02 §4.1 借鉴 2 + §3 UC-3 | 不选 = 仅解析；选 = 解析后自动进入审核 |
| 训练 opt-in 复选框（**默认关闭**） | §6.1 R-5 + 02 §4.2 避坑 3 | 显式勾选 + 提示需法务总监审批 |
| 单文件 / 批量 切换 | §3.2 UC-1 / UC-2 | **切换后页面布局完全不同**（02 §4.2 避坑 4 批量单文档 UI 隔离） |
| 历史合同表 | 复用场景 | sha256 去重 + Playbook 记忆 + [复用] 一键 |

---

### 4.2 解析进度页（Parse Progress Page）

#### 4.2.1 单文件版

```
+----------------------------------------------------------------------------+
|  doc-audit-agent                                            [P-A 头像▾]   |
+----------------------------------------------------------------------------+
|  [首页] [审核中 3] [历史合同] [Playbook 管理] [审计导出]                  |
+----------------------------------------------------------------------------+
|                                                                            |
|   新建审核  >  上传  ✓  >  解析  ●  >  审核  ○  >  完成  ○               |
|                       ─────────                                          |
|                                                                            |
|   📄 MSA_ABC_2026_v3.docx   2.3 MB   80 页   sha256: 8f3a…               |
|   Playbook: 标准 MSA v3 (命中 8 规则)                                    |
|                                                                            |
|   解析进度                                                                  |
|   ┌──────────────────────────────────────────────────────────────────┐    |
|   | ✓ ① 安全检查       已完成 · 0.3s  · R-7 扫描通过                |    |
|   | ● ② OCR 与版面     进行中 · 11s   · 第 23/80 页                  |    |
|   | ○ ③ 段落切分       等待中                                          |    |
|   | ○ ④ 表格与元数据   等待中                                          |    |
|   └──────────────────────────────────────────────────────────────────┘    |
|                                                                            |
|   整体进度: ████████░░░░░░░░░░░░  35%   预计剩余 1 min                   |
|                                                                            |
|   当前步骤详情:                                                            |
|   - 已识别: 23 页 · 41 段 · 2 表格 · 3 图表                              |
|   - OCR 平均置信度: 0.97 (扫描件若有, 单独显示)                          |
|   - 实时日志:                                                              |
|     10:42:15  安全检查通过                                                 |
|     10:42:18  OCR 开始 · Tesseract 5 + 表格模型                          |
|     10:42:29  第 23/80 页完成 · 置信度 0.98                              |
|                                                                            |
|   详细 trace (开发者视图):  [▼ 展开]                                      |
|                                                                            |
|   ⚠ 解析过程由 AI 自动完成, 仅供参考;请勿在此页面做任何签字决策         |
|                                                                            |
|   [暂停]   [取消]                                          [查看 trace]  |
+----------------------------------------------------------------------------+
```

**元素说明**：

| 元素 | 来源 / 防御规则 | 备注 |
|---|---|---|
| 顶部步骤条更新 | §4.2 状态机 | 当前 `parsing` → 第 3 步高亮 |
| 4 步 stepper | 02 §3 通用 SaaS 进度模式 | 每步带：图标 / 名称 / 状态 / 时长 / 详情 |
| 整体进度条 + 预计剩余 | 通用 UX 模式（Filestack / LogRocket） | 避免"黑盒等待"焦虑 |
| 当前步骤实时数字 | 02 §4.2 避坑 7 OCR 置信度 | 必须显式呈现 OCR 置信度 |
| 实时日志 | LangSmith 风格（02 §4.1 借鉴 6） | 满足 R-3 AuditTrace 必留 |
| 详细 trace 折叠 | §6.1 R-3 + LangSmith 风格 | 默认折叠；展开可见 AgentStep |
| 「AI 仅供参考」黄条 | §6.1 R-6 | 全程可见 |
| [暂停] / [取消] | §3.2 异常分支 | 暂停 = 保留状态 5 min；取消 = `cancelled` 终态 |

#### 4.2.2 批量版

```
+----------------------------------------------------------------------------+
|  doc-audit-agent                                            [P-C 头像▾]   |
+----------------------------------------------------------------------------+
|                                                                            |
|   批量解析  >  30 份合同  >  进度总览                                       |
|   ────────                                                                |
|                                                                            |
|   整体: ✓ 8 完成   ● 18 解析中   ⏳ 3 排队   ✕ 1 失败                       |
|   总耗时: 06:23   预计剩余: 04:12                                          |
|                                                                            |
|   +----------------+----------+-------+----------+--------+---------+      |
|   | 文件           | 大小     | 状态  | 进度     | 耗时   | 操作    |      |
|   +----------------+----------+-------+----------+--------+---------+      |
|   | 01_NDA_A.docx  | 0.4 MB   | ✓     | 100%     | 0:18   | [查看]  |      |
|   | 02_MSA_B.pdf   | 2.3 MB   | ✓     | 100%     | 0:42   | [查看]  |      |
|   | 03_服务_C.docx | 1.1 MB   | ✓     | 100%     | 0:31   | [查看]  |      |
|   | 04_NDA_D.pdf   | 0.5 MB   | ●     | 67%  ·OCR| 0:24   | [暂停]  |      |
|   | 05_MSA_E.docx  | 2.7 MB   | ●     | 45%      | 0:19   | [暂停]  |      |
|   | ...  (共 30 行, 此处折叠)                                          |      |
|   | 28_合同_X.docx | 0.8 MB   | ⏳    | 排队 #1  | —      | [取消]  |      |
|   | 29_合同_Y.pdf  | 3.2 MB   | ⏳    | 排队 #2  | —      | [取消]  |      |
|   | 30_扫描_Z.tiff | 4.5 MB   | ✕     | 失败     | 0:08   | [重试]  |      |
|   |                |          |       | OCR置信度|        | [移除]  |      |
|   |                |          |       | 0.42     |        | [下载]  |      |
|   +----------------+----------+-------+----------+--------+---------+      |
|                                                                            |
|   失败 1 份: 30_扫描_Z.tiff - OCR 置信度过低 (0.42), 已自动中止           |
|                                                                            |
|   ⚠ 批量审核结果仅供参考, 请逐份打开查看后再做 Accept                     |
|                                                                            |
|                              [全部暂停]   [取消全部]   [进入 Portfolio]   |
+----------------------------------------------------------------------------+
```

**元素说明**：

| 元素 | 来源 / 防御规则 | 备注 |
|---|---|---|
| 整体统计 (8/18/3/1) | 通用批量进度模式 | 4 个数字 = 一眼总览 |
| 表格行 (5 状态) | §4.2 状态机 | ✓ / ● / ⏳ / ✕ / ⏸（暂停） 5 态色码 |
| 失败行突出显示 | §3.2 异常分支 | 红色 + 失败原因 + 3 操作 |
| OCR 置信度单独列 | 02 §4.2 避坑 7 | **必须** 在批量场景中显式 |
| 「批量仅供参考」提示 | §6.1 R-6 + 02 §4.2 避坑 4 | 强调批量 ≠ 自动通过 |
| [进入 Portfolio] 按钮 | §3.2 UC-2 | 完成时高亮；Teammate 2 范围 |

---

## 参考资料

| # | 标题 / 来源 | 用途 |
|---|---|---|
| 1 | [Ironclad Jurist: In-House Counsel's AI Contract Partner](https://ironcladapp.com/product/ai-assistant/legal) | 上传区 UI 参考（"Add files you want to work with, accepted: docx and pdf"）；OCR + chunking 实时处理描述；"无上传数量上限"作为对照 |
| 2 | [Spellbook - AI Contract Review & Drafting](https://spellbook.com) | Word 插件入口的轻量化范式（4,500+ 团队），支持作为本文件 §1.3 场景三的设计依据 |
| 3 | [人人都是产品经理 — 从用户体验五要素分析智能合同审查产品（MeCheck）](https://www.woshipm.com/pmd/4009852.html) | MeCheck「合同上传 / 合同审查」二段式结构 + 「不犯错设计」（仅 docx） + 三色 UI 来源 |
| 4 | [LogRocket Blog — UI patterns for async workflows, background jobs, and data pipelines](https://blog.logrocket.com/ux-design/ui-patterns-for-async-workflows-background-jobs-and-data-pipelines) | 进度页 stepper + 实时日志 + 重试透明度的通用 SaaS 范式（§4.2 stepper 与日志设计依据） |
| 5 | [Evidently AI — What is prompt injection?](https://www.evidentlyai.com/llm-guide/prompt-injection-llm) | Prompt Injection 防御的 threat model（R-7 扫描设计依据） |
| 6 | [Truefoundry — Prompt Injection Defense at the AI Gateway](https://www.truefoundry.com/blog/prompt-injection-defense-llm-gateway) | "indirect injection via uploaded documents" 的 mcp_pre_tool / mcp_post_tool 防御模式参考（提示：本文件 R-7 扫描应放在"文档入解析队列前"） |

---

## 附录 A：与下游层的交付清单

### A.1 给 `06_系统架构设计`

- **入口点（5 种）**：
  1. 拖拽上传（SaaS 前端）
  2. 点击选择文件
  3. 邮件导入（IMAP / SMTP webhook）
  4. API 接入（γ 模式，对应 Harvey Vault API）
  5. Word 插件调用（α 模式，对应 Spellbook 路径）
- **上传 + 解析的微服务边界**：
  - Upload Service（同步入口）
  - Security Gate（R-7 扫描 + 病毒）
  - Parse Queue（异步）
  - Parse Agent（OCR / 段落 / 表格 / 元数据）
  - AuditTrace Service（R-3 必留）
- **状态机位置**：Document 状态机由 Parse Job 编排服务持有，状态变更必须落 DB + 写 AuditTrace

### A.2 给 `07_数据模型`

- 5 个上传入口 → DocumentUpload 实体（type 枚举：drag / click / email / api / word_addin）
- R-7 扫描结果 → SecurityScanReport 实体（hash 引用，**不存原文**）
- OCR 置信度 → Clause.confidence 字段（来自 02 §4.2 避坑 7）
- 4 步解析 → AgentStep.type 枚举（parse_ocr / parse_segment / parse_table / parse_meta）
- 重试 → ParseAttempt 表（一对多关联 Document）

### A.3 给 `08_API规范`

- `POST /api/v1/documents` （上传，返回 DocumentId + parseJobId）
- `GET /api/v1/documents/{id}/parse-status` （SSE 或长轮询，返回 step / percent / currentClause）
- `POST /api/v1/documents/{id}/parse-retry` （parsing_failed → pending）
- `POST /api/v1/documents/{id}/cancel`
- 校验层强制：格式 / 大小 / 数量；R-7 扫描 hash 不一致时拒绝

### A.4 给 `09_前端实现计划`

- 2 个关键页面：上传页、解析进度页（单文件 + 批量两种布局）
- 组件：DragDropZone / FileList / PlaybookSelector / ParseStepper / ConfidenceBadge / FailureCard / BatchProgressMatrix
- 强制 UX 规则：拖拽区格式 / 大小限制必须可见；Playbook 必选；opt-in 复选框默认关闭；红字 AI 免责声明全程可见

### A.5 给 `10_后端实现计划`

- 异步队列选型：SQS / Redis / Celery（具体由 06 决定，本文件不绑定）
- 解析 Agent 4 步均需写 AgentStep span（满足 R-3 + 02 §4.2 避坑 18）
- 超时控制：解析默认 10 min（可配置）
- 病毒扫描 + R-7 扫描必须 **串行** 在上传后、解析前（不能在解析中异步）
- 重试语义：解析失败重试 = 同一 fileRef + 新 ParseAttempt，不创建新 Document

---

## 收尾声明

- 本文件**仅做"上传 + 解析"链路设计**，不涉及 Agent 审核（Teammate 2）、不涉及人工审批（Teammate 3）。
- 本文件**未引入新事实**——所有规则可追溯到 `problem-statement-20260610.md` §4.2 / §6.1 与 `analysis_summary.md` §3 / §4.2。
- 本文件**不写技术选型**——框架 / 队列 / 部署方案留给 06 / 10 阶段。
- 本文件**不写表结构**——字段与索引留给 07 阶段（仅给 A.2 提示）。
- 本文件对应 [CLAUDE.md](../../../CLAUDE.md) 13 分层中的 **`04_核心交互链路设计`** 子模块。
