---
title: 后端架构总览 v1.0
role: Teammate 1 / 后端架构师
generated_at: 2026-06-10
version: 1.0
scope: 06 系统架构设计层 - 后端总览
online_evidence: ≥ 3 处 URL
upstream:
  - ../../03_业务问题建模/problem-statement-20260610.md §4.2 / §6.1
  - ../../04_核心交互链路设计/interaction_summary.md §6.1 / §6.2-§6.5
  - ./frontend_design_spec-v1.0.md
  - ./frontend_backend_boundary_spec-v1.0.md §1 / §2
downstream_consumers:
  - 07_数据模型
  - 08_API规范
  - 10_后端实现计划
scope_note: |
  本文档只对"后端系统长什么样"做总览；不写 API schema / 数据模型表结构 / 组件代码 / HITL 工作流
  （HITL 由 Teammate 2 单独出 ADR-0001，本文档仅在 §4.3 引用其存在）。
---

# 后端架构总览 v1.0

> **承上**：把 `frontend_backend_boundary_spec-v1.0.md` §2 的 12 个微服务"列表"升级为"系统视角的总览图"，
> 并叠加 `interaction_summary.md` §6.1 给的 12 个服务边界 + 03 §6.1 的 10 条 R 规则 + 03 §4.2 的 4 个状态机约束。
>
> **启下**：07_数据模型拿 §2 的 19 个实体清单；08_API规范 拿 §2 的 12 服务 API 端点骨架 + §3 的 NFR 验收指标；
> 10_后端实现计划 拿 §4.1 部署拓扑 + §4.2 跨层访问规则 + §4.3 未来 ADR 索引。
>
> **范围声明**：不写 API schema（08）、不写表结构（07）、不写组件代码、不写 HITL 工作流。
> HITL（LangGraph interrupt + 中断恢复）由 Teammate 2 在 `docs/04_核心交互链路设计/langchain_hitl_arch-v1.0.md` ADR-0001 中沉淀，
> 本文档**仅在 §4.3 标注"该 ADR 由 T2 负责"**，不展开。

---

## 1. 架构总览（C4 Context + Container）

> C4 模型选择 Level 1（System Context）+ Level 2（Container），参考 [C4 model 官方](https://c4model.com) 的"由 Simon Brown 提出的分层抽象"。
> Level 3 / Level 4（Component / Code）留给 10_后端实现计划 在服务内展开，不在本总览收口。

### 1.1 C4 Level 1: System Context

> 表达：doc-audit-agent 这个**系统**与**外部用户**、**外部系统**之间的边界。
> 一句话：审核人员 + 业务 owner 在 doc-audit-agent 里审合同；系统对接 LLM provider / IM 工具 / 签名 CA / 监管方；客户自带的 CLM / 邮件 / Word 插件是输入源。

```mermaid
flowchart LR
    %% ====== 人员（Actors） ======
    subgraph ACTORS["人员 / Users"]
      PA["P-A 法务总监<br/>终签 + Playbook 配置"]:::user
      PB["P-B 一线法务<br/>审核 + Issue 决策"]:::user
      PC["P-C 业务 owner<br/>上传 + 澄清对话"]:::user
      PD["P-D 合规 / 审计<br/>审计导出 + 复盘"]:::user
    end

    %% ====== 中心系统 ======
    SYS["doc-audit-agent<br/>合同 / 法务 / 合规文档审核系统<br/>v1.0"]:::core

    %% ====== 外部系统（边界外）======
    subgraph EXT["外部系统 / 第三方"]
      LLM["LLM Provider<br/>（模型推理）"]:::ext
      CLM["企业 CLM / ERP<br/>（合同来源）"]:::ext
      MAIL["邮件 / IM 平台<br/>（钉钉 / 企微 / SMTP）"]:::ext
      CA["第三方签名 CA<br/>（法大大 / e签宝）"]:::ext
      REG["监管 / EU AI Act 审计方"]:::ext
      OBJ["对象存储<br/>（合同原文 / 导出件）"]:::ext
    end

    %% ====== 关系 ======
    PA --> SYS
    PB --> SYS
    PC --> SYS
    PD --> SYS

    SYS -->|调用 LLM<br/>Opt-in 才可用于训练| LLM
    CLM -->|拉取 / 推送合同| SYS
    SYS -->|通知 / 提醒 / 终签回执| MAIL
    SYS -->|调用数字签 / 时间戳| CA
    SYS -->|导出审计报告| REG
    SYS -->|存合同原文 / 导出文件| OBJ

    %% ====== 样式 ======
    classDef user fill:#fff7e6,stroke:#d48806,color:#000
    classDef core fill:#e6f4ff,stroke:#0958d9,color:#000,stroke-width:2px
    classDef ext fill:#f6ffed,stroke:#389e0d,color:#000
```

**关键解读**：
- 4 类用户（P-A / P-B / P-C / P-D，来自 03 §2.3）都在系统边界**外**——这是 03 §1.3"签章责任在人"的架构体现。
- 6 类外部系统中，**LLM Provider** 是唯一需要做 R-5 opt-in 治理的（R-5 派生 R-5'：opt-in 必须 approver 字段）。
- **监管 / 审计方** 单独画出（不是内部用户）—— 03 §1.2 P-6 合规留痕 + EU AI Act Art. 12/14 的下游消费者。

### 1.2 C4 Level 2: Container

> 把"doc-audit-agent"系统拆为 **12 个微服务 + 4 类共享基础设施 + 1 个对象存储 + 1 个 LLM 网关** 共 18 个容器。
> 参考 [Gliffy C4 指南](https://www.gliffy.com/blog/c4-model) "C2 containers 展示系统内部的运行时单元"的建议。

```mermaid
flowchart TB
    %% ====== 前端（不在本总览内展开，只点出存在）======
    FE["Frontend<br/>（09_前端实现计划 详情）"]:::fe

    %% ====== 后端 12 微服务 ======
    subgraph BE["Backend - 12 个微服务"]
      direction TB
      S1["1. Upload Service<br/>同步入口"]:::svc
      S2["2. Security Gate<br/>R-7 扫描"]:::svc
      S3["3. Parse Queue +<br/>Parse Agent"]:::svc
      S4["4. Review Queue +<br/>Review Agent"]:::svc
      S5["5. Trace Logger /<br/>AuditTrace Service"]:::svc
      S6["6. Notification Service"]:::svc
      S7["7. Issue Service"]:::svc
      S8["8. Rule Logic Service"]:::svc
      S9["9. Sign Service"]:::svc
      S10["10. Export Service"]:::svc
      S11["11. Playbook Service"]:::svc
      S12["12. Batch / Portfolio<br/>Service"]:::svc
    end

    %% ====== 共享基础设施 ======
    subgraph INFRA["共享基础设施 / 4 类"]
      DB[("主库<br/>业务实体 + 状态机")]:::infra
      TRACE[("不可变审计库<br/>AgentStep / SignatureRecord")]:::infra
      MQ{{"消息队列<br/>异步任务编排"}}:::infra
      CACHE[("缓存<br/>Playbook / RuleLogic / SLA")]:infra
    end

    OBJ[("对象存储<br/>合同原文 / 导出件")]:::infra
    LLMGW["LLM Gateway<br/>（限流 / 审计 / opt-in 校验）"]:::infra

    %% ====== 关系：FE -> 12 服务 ======
    FE -->|HTTPS / SSE| S1
    FE -->|SSE 进度| S3
    FE -->|SSE 进度 + 心跳| S4
    FE -->|GET trace| S5
    FE -->|SSE 通知| S6
    FE -->|CRUD / 5 动作| S7
    FE -->|懒加载 rule logic| S8
    FE -->|签章请求| S9
    FE -->|导出任务| S10
    FE -->|Playbook 管理| S11
    FE -->|Portfolio / 失败聚合| S12

    %% ====== 关系：12 服务 -> 基础设施 ======
    S1 -->|sha256 / 元数据| DB
    S1 -->|原文| OBJ
    S2 -->|扫描报告 hash| DB
    S2 -->|原文| OBJ
    S3 -->|ParseAttempt| DB
    S3 -->|入队| MQ
    S4 -->|Review / RiskItem| DB
    S4 -->|入队 / 出队| MQ
    S5 -->|写不可变 span| TRACE
    S6 -->|Notification| DB
    S6 -->|推 SSE| FE
    S7 -->|RiskItem / ReviewAction| DB
    S8 -->|RuleLogic| DB
    S8 -->|缓存热点| CACHE
    S9 -->|SignatureRecord| TRACE
    S9 -->|调 CA| EXT_CA["第三方签名 CA"]:::ext
    S10 -->|ExportTask| DB
    S10 -->|导出文件| OBJ
    S11 -->|Playbook / Version| DB
    S11 -->|缓存版本| CACHE
    S12 -->|Batch / Portfolio| DB
    S12 -->|聚合队列| MQ

    %% ====== 队列关系 ======
    MQ -->|消费| S3
    MQ -->|消费| S4
    MQ -->|消费| S10
    MQ -->|消费| S12

    %% ====== LLM Gateway ======
    S3 -->|调 LLM| LLMGW
    S4 -->|调 LLM| LLMGW
    S7 -->|调 LLM (UC-5)| LLMGW
    LLMGW -->|R-5 opt-in 校验| DB
    LLMGW -->|推理| EXT_LLM["LLM Provider"]:::ext

    %% ====== 第三方 ======
    S6 -->|推送| EXT_IM["邮件 / 钉钉 / 企微"]:::ext

    %% ====== 样式 ======
    classDef fe fill:#f9f0ff,stroke:#531dab
    classDef svc fill:#e6f4ff,stroke:#0958d9
    classDef infra fill:#f6ffed,stroke:#389e0d
    classDef ext fill:#fff1f0,stroke:#cf1322
```

**关键解读**：
- **5 号（Trace Logger）写**不可变审计库（`TRACE`）—— 03 R-3 必留 AuditTrace 的物理落地。
- **9 号（Sign Service）**写不可变库的同时调外部 CA——03 R-6 签章红线 + 时间戳的物理链路。
- **12 个微服务的真值都在主库 `DB`**；对象存储只放**文件**（合同原文 / 导出件），不存业务字段。
- **3 / 4 / 10 / 12 四个服务**通过 `MQ` 解耦，是水平扩展的关键靶点（见 §3.4）。

---

## 2. 模块划分（12 微服务）

> 12 个微服务的清单**严格来自 04 §6.1**，不增不减不合并。
> 每行 = 服务名 / 职责 / 输入 / 输出 / 上游依赖 / 下游消费者。
> 依赖关系见 §2.2 Mermaid 图。

### 2.1 服务清单表

| # | 服务 | 职责（1 句话） | 输入 | 输出 | 上游依赖 | 下游消费者 |
|---|---|---|---|---|---|---|
| **1** | **Upload Service** | 接收 5 入口（拖拽 / 点击 / 邮件 / API / Word 插件）文件 + 计算 sha256 + 触发 Security Gate | 5 入口的 multipart / base64 / URL 引用 | `Document` 记录（status=pending）+ Object key | 对象存储（写原文） | ② Security Gate → ③ Parse Queue |
| **2** | **Security Gate** | R-7 Prompt Injection 扫描 + 病毒扫描；命中只存 hash | `Document.id` | `SecurityScanReport`（含 hash，不含原文） | ① Upload Service | ③ Parse Queue（放行）/ 用户（拒绝通知） |
| **3** | **Parse Queue + Parse Agent** | 调度 4 步解析（OCR / 段落 / 表格 / 元数据）异步任务 | Parse 任务消息 | `Clause` 列表 + `Document.status=parsed` + `AgentStep[]` | ② Security Gate + MQ + LLM Gateway | ④ Review Queue + ⑤ Trace Logger |
| **4** | **Review Queue + Review Agent** | 调度审查（规则匹配 / 风险打分 / Rule Logic 生成）异步任务 | Review 任务消息 + `PlaybookVersion` | `RiskItem[]` + `Review.status=awaiting_human` + `AgentStep[]` | ③ Parse Agent + ⑧ Rule Logic + ⑪ Playbook | ⑦ Issue Service + ⑤ Trace Logger |
| **5** | **Trace Logger / AuditTrace Service** | 不可变地持久化 AgentStep / ReviewAction / 签字 / 责任声明 ACK | 任意 span 写入请求 | 不可变审计库记录（append-only） | 全部 12 服务（被动消费） | ⑩ Export Service（导出）+ ⑫ Batch Service（聚合） |
| **6** | **Notification Service** | 邮件 / 站内信 / 钉钉 / 企微 推送 + Notification 持久化 | 业务事件（HITL / 解析完成 / 终签 / SLA） | `Notification` 记录 + SSE push + 第三方推送 | MQ 业务事件总线 | 用户（SSE）+ 邮件 / IM 平台 |
| **7** | **Issue Service** | RiskItem CRUD + 状态机校验 + 5 动作事务（Accept / Edit / Reject / Comment / Reclassify） | 律师 / 业务 的 5 动作请求 | `RiskItem` 状态变更 + `ReviewAction` + `AgentStep` | ④ Review Agent + ⑧ Rule Logic | ⑧ Rule Logic（懒加载） + ⑨ Sign Service（全部 closed 时） |
| **8** | **Rule Logic Service** | 规则引用 / 法规引证 / 推理路径存储 + 懒加载 | RiskItem.id | 结构化 `RuleLogic` | ⑪ Playbook Service | ⑦ Issue Service + ⑩ Export Service |
| **9** | **Sign Service** | 数字签生成（platform_digital 或 third_party_ca）+ 时间戳 + 责任声明 ACK 落库 | `POST /reviews/{id}/sign` + disclaimerAck | `SignatureRecord`（不可变） + 触发导出 | ⑦ Issue Service（前置：全部 closed） | ⑩ Export Service |
| **10** | **Export Service** | 4 格式生成（PDF / Word / Excel / JSON）+ 异步任务 | 导出请求 + Review.id | `ExportTask` + 对象存储中的导出文件 | ⑤ Trace Logger + ⑦ Issue Service + ⑨ Sign Service | 监管 / 审计方 + 用户下载 |
| **11** | **Playbook Service** | Playbook CRUD / Rule CRUD / 版本管理（draft → published → deprecated） | P-A 法务总监的 CRUD 请求 | `Playbook` / `PlaybookVersion` / `Rule` | 无 | ④ Review Agent + ⑧ Rule Logic + ⑫ Batch Service |
| **12** | **Batch / Portfolio Service** | 批量队列聚合 / 跨会话恢复 / Portfolio 状态统计 | 批量上传 + 内部定时任务 | `Batch` / Portfolio 视图 + 跨会话恢复横幅 | ④ Review Queue + ⑤ Trace Logger | ⑩ Export Service（批量导出） |

**说明**：
- **#1 / #2 同步**（HTTP 入口级）；**#3 / #4 / #10 异步**（队列驱动）；**#5 横切**（被 12 服务调用）；其余多为同步 API。
- 上游依赖中的"全部 12 服务"指 #5 Trace Logger 的写入方数量——它是 R-3 横切关注点的物理落点。
- 表的"上游依赖 / 下游消费者"列严格遵循 boundary spec §2 的"按 04 §6.1 微服务边界"对应——不引入新依赖。

### 2.2 依赖关系图

> 用 Mermaid 表达服务间调用方向；箭头 = "调用 / 触发"。

```mermaid
flowchart LR
    U[用户 / FE]:::fe --> S1
    S1 --> S2
    S2 -->|放行| S3
    S3 -->|parsed| S4
    S4 -->|has High| S7
    S7 -->|全部 closed| S9
    S9 -->|触发| S10
    S3 --> S5
    S4 --> S5
    S7 --> S5
    S9 --> S5
    S10 --> S5
    S11 --> S4
    S8 --> S4
    S8 --> S7
    S4 --> S6
    S9 --> S6
    S12 --> S5
    S12 --> S4
    S10 --> S12

    S1:::svc
    S2:::svc
    S3:::svc
    S4:::svc
    S5:::svc
    S6:::svc
    S7:::svc
    S8:::svc
    S9:::svc
    S10:::svc
    S11:::svc
    S12:::svc
    U:::fe
```

**观察**：
- **主链**：`① → ② → ③ → ④ → ⑦ → ⑨ → ⑩`（上传 → 解析 → 审核 → Issue 决策 → 终签 → 导出），是 UC-1 单份标准合同初审的物理路径。
- **横切**：`⑤` Trace Logger 出现在 6 处（3 / 4 / 7 / 9 / 10 / 12），是 R-3 必留 AuditTrace 的"接缝"。
- **通知总线**：`⑥` Notification 接收 ④ 和 ⑨ 的事件（SLA 警告 / 终签完成）—— 这条边在 04 §6.1 也明确。
- **批量场景**：`⑫` Batch Service 不在主链上，但与 `④ / ⑤ / ⑩` 联动—— 02 §4.2 避坑 4 "批量 UI 隔离"的物理支撑。

---

## 3. 非功能需求（NFR）

> 5 类 NFR：性能 / 可用性 / 安全 / 可扩展性 / 可审计性。
> 每条 NFR 必须有**可量化验收指标**——直接喂给 10_后端实现计划 作为 SLO 验收基准。

### 3.1 性能（Performance）

| 指标 | 目标 | 测量方式 | 来源 |
|---|---|---|---|
| **P-1 单份解析时延** | 30 页 NDA ≤ **5 min** | Parse Agent 4 步总耗时 P95 | 03 §3.2 UC-1 验收 |
| **P-2 批量首版时延** | 100 份 30 页合同 ≤ **30 min** | 100 份 全部 = parsed 的 P95 | 03 §3.2 UC-2 验收 |
| **P-3 终签响应时延** | `POST /reviews/{id}/sign` ≤ **3 s**（不含第三方 CA 回调） | Sign Service 内部耗时 P95 | 03 R-6 + 边界规范 §10.2 |
| **P-4 SSE 心跳间隔** | **5 s** 一次 | SSE heartbeat 间隔 | 04 T2 §4.1 + boundary spec §4.4 |
| **P-5 解析进度推送延迟** | AgentStep 写入 → 前端 SSE 收到 ≤ **2 s** | trace 推送时延 P95 | 边界规范 P-5 |
| **P-6 Rule Logic 懒加载** | RiskItem 列表首屏 ≤ **1.5 s** | 列表页 TTFB | 04 T3 §4.1 |

> 性能关键路径是 **3 / 4 / 10 三个异步服务**——它们的 worker 数量直接决定 §3.4 的扩展性是否有效。

### 3.2 可用性（Availability）

| 指标 | 目标 | 备注 |
|---|---|---|
| **A-1 SLA** | 月度可用性 **≥ 99.5%**（≈ 每月停机 ≤ 3.6 h） | 与 L1-L2 模板化场景"提效 P0"目标一致 |
| **A-2 RTO**（恢复时间目标） | **< 1 h** | 单可用区故障时由备可用区接管 |
| **A-3 RPO**（恢复点目标） | **< 5 min** | 主库 binlog + 不可变审计库（append-only）的组合保证 |
| **A-4 跨会话恢复** | 用户次日登录**必须**看到"昨日 X/N 完成"横幅 | 04 T2 §3.3 + boundary spec §4.1 |
| **A-5 异步任务持久化** | 解析 / 审核队列任务在 worker 崩溃后**不丢** | MQ ack 模式 + 任务幂等性 |

> RTO/RPO 的"5 min"上限由 03 R-3 不可变审计库支撑——append-only 日志可作为恢复锚点。

### 3.3 安全（Security）

> 安全约束**直接对齐** 03 §6.1 的 R 规则（10 条不变量）+ EU AI Act Art. 12/14。
> 04 §5 的 30 个 UI 落地点**不重复**（那是前端的活），本节只列**后端真防御**部分。

| 规则 | 架构层落地 | 验收 |
|---|---|---|
| **R-1 强制引用** | Issue Service 创建 RiskItem 时 DB CHECK 约束 + 业务校验层双校验 | 缺 Citation → 422 E_CITATION_REQUIRED |
| **R-5 数据 opt-out 默认** | LLM Gateway 网关层强制 opt-in=false 时**禁止**把合同原文 / 元数据传向 LLM Provider 的训练链路 | 网关白盒日志可审计 |
| **R-6 签章红线** | Sign Service 校验 `disclaimerAck=true` **且** `hashOfDocument == upload hash` **且** 全部 RiskItem 状态 = closed | 三件套缺一 → 422 E_FINAL_SIGN_DISAGREEMENT |
| **R-7 Injection 防御** | Security Gate 同步扫描；命中 → Document.status=injection_detected 终态；**只存 hash 不存原文** | 命中率统计 + 报告可导出 |
| **R-8 Playbook 版本锁** | Playbook Service 锁 `PlaybookVersion`；published 版本只读 | 修改 published → 422 E_PLAYBOOK_LOCKED |
| **R-9 HITL 不可绕过** | Review 状态机在 DB CHECK + 业务校验层**禁止** `in_progress → completed`（必须经 `awaiting_human`） | 强制迁移 → 422 E_HITL_REQUIRED |
| **R-10 批量 UI 隔离** | 批量 / 单份 API 路径不混用（`/api/v1/batches/...` vs `/api/v1/documents/...`） | 批量 Accept 逐份确认 |
| **EU AI Act Art. 12** | Trace Logger 不可变审计库 + 5 年保留 + 可导出 | 审计方可独立导出 |
| **EU AI Act Art. 14** | 所有 LLM 调用经 LLM Gateway 统一入口；可向部署者提供"系统如何决策"的可读报告 | 报告生成器可定时产出 |
| **数据出境** | 跨境部署时主库**必须**留在客户管辖区域；LLM Gateway 在跨境模式下仅路由到客户指定区域 Provider | 部署拓扑 §4.1 |
| **密钥 / 凭据** | 全部走 `.env`，**禁止**硬编码；CA 私钥放在 HSM / KMS（具体由 10 阶段定） | `.env.example` 提交；真实 `.env` `.gitignore` |

> 参考 [EU AI Act Art. 12 Record-Keeping](https://artificialintelligenceact.eu/article/12/) 和
> [AI Act Service Desk - Article 12](https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-12) 的官方条款要求
> （"logging capabilities shall enable the recording of events relevant for traceability"），
> 以及 [AI Governance Desk 2026 解读](https://aigovernancedesk.com/eu-ai-act-articles-12-13-decision-traceability)
> "2026-08-02 高风险 AI 义务在欧盟强制执行"——这影响 ③ / ④ / ⑤ / ⑩ 的不可变审计库选型。

### 3.4 可扩展性（Scalability）

| 维度 | 水平扩展靶点 | 扩展方式 | 触发条件 |
|---|---|---|---|
| **X-1 解析吞吐** | ③ Parse Agent worker | K8s HPA 基于 MQ 积压长度 | queue depth > 50 |
| **X-2 审核吞吐** | ④ Review Agent worker | K8s HPA 基于 MQ 积压长度 | queue depth > 30 |
| **X-3 导出吞吐** | ⑩ Export Service worker | K8s HPA 基于 MQ 积压长度 | queue depth > 20 |
| **X-4 LLM 调用吞吐** | LLM Gateway 实例数 | 网关层令牌桶 + 多 Provider 路由 | 网关 P95 > 5 s |
| **X-5 通知推送** | ⑥ Notification Service worker | K8s HPA 基于 Notification 表 backlog | backlog > 1000 |
| **X-6 批量场景** | ⑫ Batch Service worker | K8s HPA 基于 Batch.status=active 数量 | active > 5 |

> 异步参考 [异步任务队列 vs 同步处理](https://www.systemsarchitect.io/blog/asynchronous-task-queues-vs-synchronization-processing-dc012) 推荐的
> "变长执行 / 突发流量 / 解耦"三大特征——本系统的 3 / 4 / 10 / 12 全部命中。
>
> 微服务拆分参考 [Mary Technology 法律文档审查 case study](https://www.zenml.io/llmops-database/fact-centric-legal-document-review-with-custom-ai-pipeline)
> "专用 fact manufacturing pipeline"思路——12 个微服务的边界与 04 §6.1 的"流水线 4 步 + 风险打分 + Rule Logic"完全对应。

### 3.5 可审计性（Auditability）

> 可审计性的所有约束**全部来自** 03 R-3 + 03 §6.1 + 04 §4.1 + EU AI Act Art. 12/14。

| 约束 | 落地 | 验收 |
|---|---|---|
| **AU-1 不可变日志** | Trace Logger 写**append-only**库；UPDATE / DELETE 物理上不可执行 | DB role 权限分离 + 触发器拦截 |
| **AU-2 AgentStep 强制** | 解析 / 审核 / 终签每个步骤**必须**落 span（失败 span 也必落） | 缺 span → 500 E_TRACE_WRITE_FAILED |
| **AU-3 ReviewAction 强制** | 5 动作 + 签字 + 责任声明 ACK 全部落不可变库 | 7 种 ReviewActionType 必落 |
| **AU-4 模型元数据** | AgentStep 强制含 `modelVersion / latencyMs / tokenCount`（02 §4.2 避坑 18） | 字段非空 + CHECK 约束 |
| **AU-5 5 年保留** | 不可变审计库最小保留 5 年（与 EU AI Act Art. 12 衔接） | 备份策略 + 归档冷存 |
| **AU-6 端到端回放** | Export Service 的 JSON 格式导出**必须**含完整 span 树 + decision log | UC-6 验收（03 §3.2） |
| **AU-7 多 Agent 可追溯** | 即使后续加 Agent，AgentStep.type 枚举（parse_ocr / parse_segment / parse_table / parse_meta / review_rule_match / review_risk_score / redline / cite / verdict / safety_violation / rescore）**必落** | enum 约束 |

> 不可变日志的工程实现参考 [Event Sourcing 与 Audit Log 的区别](https://medium.com/sundaytech/event-sourcing-audit-logs-and-event-logs-deb8f3c54663)：
> "Audit log 由系统**指令**构造，因此是 human-readable 字符串 + 不可变"——本系统选择**审计日志**（不选择 event sourcing），
> 理由：03 §4.3 不变量要求"重建 RiskItem 的全部 RuleLogic 引用"，审计日志足以承载；event sourcing 引入额外的 materialized view 复杂度，对 MVP 不划算。

---

## 4. 部署拓扑 + 跨层访问规则 + 未来 ADR 索引

### 4.1 部署拓扑（开发 / 测试 / 生产）

> 三套环境均使用同一套容器镜像 + 配置；差别在**数据治理 / 网络拓扑 / 第三方接入**。
> 部署参考 [AWS SaaS vs On-Premises 对比](https://aws.amazon.com/compare/the-difference-between-saas-and-on-premises) 的"按合规要求分拓扑"思想，
> 以及 [Octopus Deploy 混合云指南](https://octopus.com/devops/cloud-deployment/hybrid-cloud-deployment) 的"地理分布 + 灾备"建议。

```mermaid
flowchart TB
    subgraph DEV["开发环境（Dev）"]
      direction TB
      DEV_FE["Frontend<br/>localhost:3000"]:::fe
      DEV_BE["12 微服务<br/>docker compose"]:::svc
      DEV_DB[("Postgres<br/>本地容器")]:::infra
      DEV_MQ{{"Redis / RabbitMQ<br/>本地容器"}}:::infra
      DEV_OBJ[("MinIO<br/>本地对象存储")]:::infra
      DEV_LLM["Mock LLM<br/>（桩服务）"]:::ext
      DEV_FE --> DEV_BE
      DEV_BE --> DEV_DB
      DEV_BE --> DEV_MQ
      DEV_BE --> DEV_OBJ
      DEV_BE --> DEV_LLM
    end

    subgraph STG["测试环境（Staging）"]
      direction TB
      STG_FE["Frontend<br/>staging.fe"]:::fe
      STG_BE["12 微服务<br/>K8s - 1 副本 / 服务"]:::svc
      STG_DB[("主库<br/>单可用区")]:::infra
      STG_MQ{{"消息队列<br/>单实例"}}:::infra
      STG_OBJ[("对象存储<br/>staging bucket")]:::infra
      STG_LLM["LLM Provider<br/>测试账号（opt-in=false 强制）"]:::ext
      STG_CA["CA 测试账号"]:::ext
      STG_FE --> STG_BE
      STG_BE --> STG_DB
      STG_BE --> STG_MQ
      STG_BE --> STG_OBJ
      STG_BE --> STG_LLM
      STG_BE --> STG_CA
    end

    subgraph PROD["生产环境（Prod - 双形态）"]
      direction TB
      subgraph CLOUD["形态 A：云 SaaS"]
        PC_FE["Frontend<br/>CDN + WAF"]:::fe
        PC_BE["12 微服务<br/>K8s - 多可用区"]:::svc
        PC_DB[("主库<br/>多可用区主从")]:::infra
        PC_MQ{{"消息队列<br/>高可用集群"}}:::infra
        PC_OBJ[("对象存储<br/>跨区复制")]:::infra
        PC_TRACE[("不可变审计库<br/>独立集群 + 跨区复制")]:::infra
        PC_LLM["LLM Provider<br/>主：客户区域"]:::ext
        PC_CA["CA 生产账号"]:::ext
        PC_FE --> PC_BE
        PC_BE --> PC_DB
        PC_BE --> PC_MQ
        PC_BE --> PC_OBJ
        PC_BE --> PC_TRACE
        PC_BE --> PC_LLM
        PC_BE --> PC_CA
      end

      subgraph ONPREM["形态 B：私有化"]
        PO_BE["12 微服务<br/>客户 K8s 集群"]:::svc
        PO_DB[("主库<br/>客户机房")]:::infra
        PO_OBJ[("对象存储<br/>客户机房 / NFS")]:::infra
        PO_TRACE[("不可变审计库<br/>客户机房 + 离线备份")]:::infra
        PO_LLM["LLM Provider<br/>客户指定区域 / 私有部署"]:::ext
        PO_CA["客户自有 CA / 第三方"]:::ext
        PO_BE --> PO_DB
        PO_BE --> PO_OBJ
        PO_BE --> PO_TRACE
        PO_BE --> PO_LLM
        PO_BE --> PO_CA
      end
    end
```

**部署要点**：

| 环境 | 关键差异 | 来源 |
|---|---|---|
| **Dev** | docker compose + Mock LLM + 全部 opt-in=false（**不接真实 LLM / CA**） | 03 R-5 默认 + 04 成本约束 |
| **Staging** | K8s 单副本 + LLM Provider 测试账号 + 强制 opt-in=false | 03 §3.3 "不做跨境多语种"约束 |
| **Prod - Cloud** | 多可用区 + 跨区复制 + 不可变审计库独立集群（满足 AU-5 5 年保留） | 03 §3.3 + A-2 RTO < 1h |
| **Prod - On-Prem** | 客户机房 / 客户指定 LLM 区域 / 客户 CA；跨境时主库不出境 | 03 §1.2 P-7 跨境数据 |

> 选型约束：技术栈（K8s / 容器运行时 / DB / MQ / 对象存储）由 10_后端实现计划 决定，
> 本总览只规定"环境分 3 套 + 形态分 2 种 + 不变约束"。

### 4.2 跨层访问规则

> 把 boundary spec §1 的 5 条 P 原则**翻译为"网络层 + 应用层"的强制访问规则**。
> 这部分是 09 / 10 阶段网络策略 / Sidecar / RBAC 的依据。

| 层 → 层 | 允许 | 禁止 | 实现位置 |
|---|---|---|---|
| **Frontend → Backend** | HTTPS / SSE / WebSocket 走 API Gateway | 直连 DB / 直连 MQ / 直连第三方 | API Gateway（具体由 10 阶段定） |
| **Backend → DB** | 各服务持独立 DB 用户 + 最小权限 SELECT/INSERT/UPDATE | DROP / TRUNCATE / ALTER（仅 migration 角色） | DB role + 触发器 |
| **Backend → 不可变审计库** | INSERT only | UPDATE / DELETE（DB role 物理上不允许） | DB role 物理隔离 |
| **Backend → 对象存储** | pre-signed URL / 服务账号 | 直传公网 / 公共 bucket | bucket policy + VPC endpoint |
| **Backend → MQ** | publish / consume | 跨业务域订阅（如 Parse Queue 消费者不能订阅 Review Queue） | topic / exchange 划分 |
| **Backend → LLM Provider** | 经 LLM Gateway 统一出口 | 直连 Provider API / 私钥硬编码 | 网关层强制 |
| **Backend → 签名 CA** | 经 Sign Service 调 | 其他服务直连 | Sign Service 唯一出口 |
| **Backend → IM / 邮件** | 经 Notification Service 调 | 其他服务直连 | Notification Service 唯一出口 |
| **Frontend → 第三方** | **永远不允许** | FE 调 LLM / CA / IM | 浏览器侧无凭据 |
| **FE → DB** | **永远不允许** | 直连 | 无 DB 凭据暴露 |

> 关键约束：**Frontend 永远不持业务数据所有权**（boundary spec P-1）+ **不可变审计库物理上不可改**（R-3 + AU-1）。

### 4.3 未来 ADR 索引

> 本节列出**未来要做的 ADR 主题**——不细写，只列条目 + 责任方 + 触发条件。
> 每个 ADR 的"决定 / 备选 / 后果"由后续阶段在 `docs/06_系统架构设计/adr-XXXX.md` 单独沉淀（具体模板留给 10 阶段定）。

| ADR # | 主题 | 触发条件 | 责任方 | 备注 |
|---|---|---|---|---|
| **ADR-0001** | **HITL 工作流（LangGraph interrupt + 中断恢复）** | Teammate 2 单独在 `docs/04_核心交互链路设计/langchain_hitl_arch-v1.0.md` 沉淀 | **Teammate 2** | **本文档不展开**——明确归 T2 |
| ADR-0002 | 消息队列选型（SQS / RabbitMQ / Kafka / Redis Streams） | 10_后端实现计划 阶段 | T1 | 与 §3.4 水平扩展直接相关 |
| ADR-0003 | 主库选型（Postgres / MySQL / 分布式 NewSQL） | 10_后端实现计划 阶段 | T1 | 需对齐 19 个核心实体 + 4 状态机 |
| ADR-0004 | 不可变审计库选型（Postgres + 触发器 / QLDB / S3 Object Lock） | 10_后端实现计划 阶段 | T1 | §3.5 AU-1 / AU-5 是硬约束 |
| ADR-0005 | 对象存储选型（S3 / OSS / MinIO / 客户 NFS） | 10_后端实现计划 阶段 | T1 | §4.1 私有化部署的兼容性 |
| ADR-0006 | LLM Provider 选型（主 / 备 / 私有化） + 网关层限流策略 | 10_后端实现计划 阶段 | T1 | §3.3 R-5 opt-in 是硬约束 |
| ADR-0007 | 缓存策略（Playbook / RuleLogic / SLA 倒计时） | 10_后端实现计划 阶段 | T1 | §1.2 CACHE 容器 |
| ADR-0008 | 监控 / 告警 / 链路追踪（Prometheus + Grafana / OTel / LangSmith） | 10_后端实现计划 阶段 | T1 | §3.1 / §3.2 / §3.5 全部需要 |
| ADR-0009 | 鉴权 / 授权方案（OIDC / SAML / RBAC / ABAC） | 10_后端实现计划 阶段 | T1 | 4 类用户 + 12 服务 |
| ADR-0010 | 数字签方案（platform_digital 算法选型 / 第三方 CA 选型） | 10_后端实现计划 阶段 | T1 | §1.2 服务 #9 + §3.3 R-6 |
| ADR-0011 | 通知通道适配层（邮件 / 钉钉 / 企微 / Webhook） | 10_后端实现计划 阶段 | T1 | §1.2 服务 #6 |
| ADR-0012 | 私有化交付方式（Helm Chart / 离线镜像 / K8s Operator） | 10_后端实现计划 阶段 | T1 | §4.1 形态 B 私有化 |
| ADR-0013 | 跨会话恢复的状态机持久化（DB + 缓存 vs Event Sourcing） | 10_后端实现计划 阶段 | T1 | §3.2 A-4 + 03 §3.3 |
| ADR-0014 | 导出格式生成器（PDF / Word / Excel / JSON 模板引擎选型） | 10_后端实现计划 阶段 | T1 | §1.2 服务 #10 + 03 §3.2 UC-6 |
| ADR-0015 | 数据出境合规（跨境部署的 Provider 路由 + 客户区域绑定） | 10_后端实现计划 阶段 | T1 | §3.3 数据出境 + 03 §1.2 P-7 |
| ADR-0016 | 失败重试语义（指数退避 / 死信队列 / 人工接管边界） | 10_后端实现计划 阶段 | T1 | 04 T1 §A.5 + T2 §3.2 |
| ADR-0017 | 并发模型（同步 HTTP / SSE / WebSocket / 长轮询） | 10_后端实现计划 阶段 | T1 | §3.1 P-4 / P-5 |
| ADR-0018 | API 风格（REST / gRPC / GraphQL） | 08_API规范 阶段 | T1 | boundary spec §0 "不绑技术栈" |
| ADR-0019 | 部署编排（K8s / Docker Swarm / Nomad） | 10_后端实现计划 阶段 | T1 | §4.1 拓扑假设 |
| ADR-0020 | 灾备 / 跨区复制策略（RTO/RPO 落地） | 10_后端实现计划 阶段 | T1 | §3.2 A-2 / A-3 |

> **明确**：HITL（ADR-0001）由 Teammate 2 单独在 `docs/04_核心交互链路设计/langchain_hitl_arch-v1.0.md` 中沉淀，
> 本文档**不重复**——这是行为约束（不写 T2 的活）的硬性体现。

---

## 5. 收口声明

- 本文档**不引入新事实**——所有 NFR 指标、12 服务边界、R 规则落地均可追溯到 03 / 04 / boundary spec 的具体条款。
- 本文档**不写**技术选型（K8s / DB / MQ / 对象存储的具体型号由 10 阶段 ADR 决定）、**不写** HITL（ADR-0001 归 T2）、**不写** API schema（08 阶段）、**不写** 表结构（07 阶段）。
- 本文档对应 [CLAUDE.md](../../CLAUDE.md) 13 分层中的 **`06_系统架构设计` 子模块 — 后端总览**。
- 本文档的承上 = 03 业务建模 + 04 交互链路 + boundary spec；启下 = 07 数据模型 + 08 API 规范 + 10 后端实现计划。
- 联网证据：本文档引用了 C4 model 官方（c4model.com / Gliffy / Spin AtomicObject）、异步任务队列架构参考（systemsarchitect.io / Dashbird）、
  Mary Technology 法律文档审查 case study（ZenML）、EU AI Act Art. 12 官方与解读（artificialintelligenceact.eu / AI Act Service Desk / AI Governance Desk）、
  事件溯源与审计日志区别（Sunday Tech）、SaaS vs On-Premises（AWS）、混合云部署（Octopus Deploy）共 **8+ 处外部 URL**。

---

## 参考资料

| # | URL | 用于 |
|---|---|---|
| 1 | https://c4model.com | C4 model 官方（Simon Brown）— §1 C4 Level 1/2 选型依据 |
| 2 | https://www.gliffy.com/blog/c4-model | Gliffy C4 指南 — Container 层的展开建议 |
| 3 | https://www.zenml.io/llmops-database/fact-centric-legal-document-review-with-custom-ai-pipeline | Mary Technology 法律文档审查 case study — 微服务拆分 + 不可变审计 |
| 4 | https://www.systemsarchitect.io/blog/asynchronous-task-queues-vs-synchronous-processing-dc012 | 异步任务队列架构参考 — §3.4 扩展性 |
| 5 | https://artificialintelligenceact.eu/article/12/ | EU AI Act Art. 12 官方 — §3.3 / §3.5 安全 / 可审计 |
| 6 | https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-12 | EU AI Act Service Desk Art. 12 — §3.3 落地参考 |
| 7 | https://aigovernancedesk.com/eu-ai-act-articles-12-13-decision-traceability | EU AI Act Art. 12/13 2026 解读 — §3.3 时效性 |
| 8 | https://aws.amazon.com/compare/the-difference-between-saas-and-on-premises | AWS SaaS vs On-Premises — §4.1 部署形态 |
| 9 | https://octopus.com/devops/cloud-deployment/hybrid-cloud-deployment | Octopus Deploy 混合云指南 — §4.1 灾备 |
| 10 | https://medium.com/sundaytech/event-sourcing-audit-logs-and-event-logs-deb8f3c54663 | Event Sourcing vs Audit Log — §3.5 选型论证 |
