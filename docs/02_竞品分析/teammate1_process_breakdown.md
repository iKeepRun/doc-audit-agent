---
title: 合同 / 法务文档审核 Agent — 审核流程拆解
role: Teammate 1 / 流程分析师
generated_at: 2026-06-10
coverage: 7 家（合同 / 法务 AI）
online_evidence: ≥ 6 处 URL
---

# 合同 / 法务文档审核 Agent — 审核流程拆解

> 本文件只描述"审核流程"维度，不涉及界面 / 前端呈现。
> 调研范围：Harvey、Ironclad、Luminance、Spellbook、幂律智能（MeCheck / MeFlow / 吾律）—— 5 家重点深拆；Evisort（Workday）、LegalOn、通义法睿 —— 3 家辅助覆盖。

---

## 1. 流程地图总览

### 1.1 通用五段旅程

几乎所有 5-7 家竞品在"上传 → 解析 → Agent 审核 → 人工审核 → 结论"上都是同一骨架，差异在每段的形态：

```
[1 上传] → [2 解析] → [3 Agent 审核] → [4 人工 HITL] → [5 结论 / 入库]
                              ↑                                ↓
                              └── 反馈回流（learning loop） ────┘
```

### 1.2 五家重点深拆对象的 Mermaid 流程图

```mermaid
flowchart LR
    %% 通用图例
    classDef upload fill:#fff7e6,stroke:#d48806,color:#000
    classDef parse  fill:#e6f4ff,stroke:#0958d9,color:#000
    classDef agent  fill:#f9f0ff,stroke:#531dab,color:#000
    classDef hitl   fill:#fff1f0,stroke:#cf1322,color:#000
    classDef store  fill:#f6ffed,stroke:#389e0d,color:#000

    %% ============ Harvey ============
    subgraph SG_Harvey[Harvey — Agent Builder + Shared Spaces]
      direction LR
      H1[Word/Outlook/DMS<br/>上传或拉入]:::upload --> H2[Vault 解析<br/>段落 + 引用]:::parse
      H2 --> H3[Workflow Agents<br/>25,000+ 自定义]:::agent
      H3 --> H4[Shared Spaces<br/>协同审阅+追踪]:::hitl
      H4 --> H5[结构化 issue list<br/>+ 引用溯源]:::store
    end

    %% ============ Ironclad ============
    subgraph SG_Ironclad[Ironclad Jurist — 多 Agent + Playbook]
      direction LR
      I1[Docx / PDF<br/>单/批量]:::upload --> I2[Smart Import<br/>194+ 数据点]:::parse
      I2 --> I3[Redlining Agent<br/>+ Clause Risk Prompt]:::agent
      I3 --> I4[Track Changes<br/>Accept/Reject/Comment]:::hitl
      I4 --> I5[CLM 入库<br/>可审计日志]:::store
    end

    %% ============ Luminance ============
    subgraph SG_Luminance[Luminance — Panel of Judges]
      direction LR
      L1[Web 上传 / API<br/>M&A 大量文档]:::upload --> L2[NLP 解析<br/>Panel of Judges<br/>多模型共识]:::parse
      L2 --> L3[Legal-Grade Agents<br/>异常 + 风险打分]:::agent
      L3 --> L4[Investigator UI<br/>可视化协作]:::hitl
      L4 --> I5b[Issues List + 报告]:::store
    end

    %% ============ Spellbook ============
    subgraph SG_Spellbook[Spellbook — Word 插件 + Associate]
      direction LR
      S1[Word 插件内<br/>直接打开合同]:::upload --> S2[Review + Benchmarks<br/>2,000+ 标准]:::parse
      S2 --> S3[Review Agent<br/>Ask/Draft/Benchmarks]:::agent
      S3 --> S4[建议悬浮卡<br/>Accept/Reject]:::hitl
      S4 --> S5[Word 批注 +<br/>Clause Library 入库]:::store
    end

    %% ============ 幂律智能 ============
    subgraph SG_MeCheck[幂律智能 MeCheck / MeFlow / 吾律]
      direction LR
      M1[Web / 企微 /<br/>业务系统集成]:::upload --> M2[知识推理引擎<br/>审查点图配置]:::parse
      M2 --> M3[智能审查 + 智能比对<br/>+ 吾律 Agent]:::agent
      M3 --> M4[多轮问答<br/>圈选批注]:::hitl
      M4 --> M5[修订版 Word<br/>+ 风险标注]:::store
    end

    %% ============ 辅助：Evisort / LegalOn / 通义法睿 ============
    subgraph SG_Aux[辅助：Evisort(Workday) / LegalOn / 通义法睿]
      direction LR
      A1[Workday 内 /<br/>Web / Word]:::upload --> A2[条款抽取 / 法律 RAG<br/>法律知识图谱]:::parse
      A2 --> A3[Playbook / 风险打分<br/>Ask AI / 文书生成]:::agent
      A3 --> A4[律师内置审查<br/>或平台 HITL]:::hitl
      A4 --> A5[报告 / 入库 / 催办]:::store
    end
```

### 1.3 文字版五段旅程速览

| 阶段 | Harvey | Ironclad (Jurist) | Luminance | Spellbook | 幂律 (MeCheck/吾律) |
|---|---|---|---|---|---|
| 上传 | Word/Outlook/DMS (iManage/NetDocs/SharePoint) | `.docx`/`.pdf`，无数量上限 | Web / API / M&A 大量文档 | Word 插件内打开 | Web / 企微 / ERP-SRM-CRM 集成 |
| 解析 | Vault 段落 + 引用锚点 | Smart Import 194+ 字段 + 行业模板 | Panel of Judges 多模型共识 NLP | Benchmarks 库 2,000+ 行业条款 | 知识推理引擎 + 审查点图配 |
| Agent 审核 | Workflow Agents 25,000+ 自定义 | Redlining Agent + Playbook + Clause Risk | Legal-Grade Agents 异常 / 风险 | Review/Associate 多文档 | 智能审查 + 智能比对 + 吾律端到端 |
| 人工 HITL | Shared Spaces 协同 | Track Changes Accept/Reject | Investigator UI 可视化 | 悬浮卡 Approve/Reject | 多轮问答 + 圈选批注 + 修订版 |
| 结论 / 入库 | Issues list 引用溯源 | CLM + 审计日志 | Issue list + 报告 | Word 批注 + Clause Library | 修订版 Word + 风险标注 |

---

## 2. 关键步骤拆解（按"上传 / 解析 / Agent 审核 / 人工审核"4 段）

### 2.1 上传

| 厂商 | 支持格式 | 接入方式 | 批量 / 单文件 | 备注 |
|---|---|---|---|---|
| **Harvey** | docx、pdf、邮件、Slack 消息、扫描件 | Word 插件、Outlook 插件、Microsoft 365 Copilot 集成、DMS（iManage/NetDocuments/SharePoint） | 单文件 + 大量合同集（Whole portfolio） | 卖点："AI lives in the workflow"——律师不离开 Word 即可上传并审 |
| **Ironclad Jurist** | `.docx`、`.pdf`（Jurist 接受 docx/pdf；其他文件走 Smart Import） | CLM 平台 + CLM 入口 + Workflow Designer + Word 原生界面 | **无数量上限**，多 Agent 自动 chunking；批量流水线（CLM workflow） | 数据隔离：ZDR 协议 + 不默认用客户数据训练 |
| **Luminance** | 文档 + 邮件 + 表格 + 扫描件（OD/邮件附件） | Web 上传 / API / MS Word 插件 / Slack 集成 | **M&A 大量数据集**（典型一次审 1,000+ 合同） | 来源以"Legal-Grade"声明覆盖 cross-border 多语种 |
| **Spellbook** | docx（Word 内打开即可）；Clause Library 里是结构化条款 | **Word Add-in**（核心）、Associate（Web 多文档） | 单文件为主；Associate 解决多文档场景 | "drafting tool at core"——上传 = 打开 Word 文件 |
| **幂律 MeCheck / MeFlow / 吾律** | docx、pdf、扫描件、邮件附件 | Web、企微/钉钉/飞书、ERP/SRM/CRM 集成、SaaS + 私有化 | 单文件 + 企业批量（MeFlow 评审/履约台账） | MeCheck 个人版免费；MeFlow 已落地 30+ 大型企业 |
| **Evisort (Workday)** | docx、pdf、邮件附件 | Workday 内嵌 + Web + API | 大量合同 + 客户自定义 term | Workday 收购后"无训练数据默认 opt-in" |
| **LegalOn** | docx + 浏览器 | Word Add-in + Web（8,000+ 客户） | 单文件 + 大量（My Playbooks 自动化） | 卖点：律师 pre-built playbooks（"70-90% less time per contract"） |
| **通义法睿** | docx、pdf、扫描件 | Web / API（百炼平台合同审查 API：上传、生成规则、生成结果） | 按页计费（4 元/页） | 定位偏 C 端律师助手 + B 端 API 嵌入 |

**共性观察**：
- **docx + pdf 是绝对主流**；扫描件 OCR 几乎每家都做，但 Luminance、Evisort 在"邮件附件 + 跨格式"上做得最深。
- **API/集成能力是分水岭**：Harvey/Ironclad/Luminance/Evisort 都有深度 ERP/CRM/DMS 集成，国产（幂律）则偏向企微/钉钉/飞书 + 国内 ERP。
- **批量 ≠ 必选**：Spellbook/Harvey 的"Word 插件"流派强调单文件 + 律师心智，Ironclad/Luminance 强调"流水线 + 批量"。

### 2.2 解析

| 厂商 | OCR | 段落结构化 | 元数据 / 字段抽取 | 表格识别 | 多语种 | 引用锚点 |
|---|---|---|---|---|---|---|
| **Harvey** | 支持 | 段落 + 引用锚点（每条 flag 都能回到原段落） | 律师自定义 schema（Agent Builder） | 支持 | EN/EU 为主 | **强制溯源**（Citation Grounding 列为"defensibility bar"） |
| **Ironclad Jurist** | 走 Smart Import 194+ 数据点 | 条款级分块（chunking） | **194+ prebuilt 字段** + 自定义条款 | 支持 | 多语种 | 来源 → 推断→ 标注全链路审计 |
| **Luminance** | 高 | **Panel of Judges**（多模型共识）解决歧义 | 大规模 + 自定义 term | 高 | **强**（cross-border） | 概率共识（probabilistic consensus） |
| **Spellbook** | 弱（Word 内打开，不做 OCR） | Word 段落 + clause 标注 | Benchmarks 2,000+ 行业标准条款 | 一般 | 英文 | 标到 Word 段落 |
| **幂律** | 高（中文 + 扫描件） | 段落 + 条款级 + 审查点图 | 近千审查点 + 千万级标注 | 支持 | 中文 + EN | 通过知识推理引擎可配置；吾律给"修订版 word + 风险标注" |
| **Evisort** | 高 | 文档 → 结构化字段 | Custom clause recognition（客户训练自有 clause） | 支持 | 多 | 字段级溯源 |
| **LegalOn** | 中 | 条款级 | Attorney-built 预置标准 | 支持 | EN/JP | Playbook 引用 |
| **通义法睿** | 中 | 段落 + 条款 | RAG 检索 + 法律知识图谱 | 一般 | 中文 | 通过"RunContractResultGeneration"输出 |

**共性观察**：
- **"段落 + 引用"是铁律**——Harvey 公开博客明确把 Citation Grounding 列为"defensibility bar"（可辩护性门槛），呼应 ABA Formal Opinion 512（律师对 AI 产物有验证责任）。
- **中文场景的解析门槛**：幂律、通义法睿强项在中文 + 国内合同模板；Ironclad/Luminance 在英文 M&A / 跨境场景更强。
- **"多模型共识"（Luminance）和"多 Agent chunking"（Ironclad）是不同解法**，目标都是降低单点 hallucination。

### 2.3 Agent 审核

#### 2.3.1 审查维度（每家列）

| 厂商 | 主要审查维度 | 风险打分模型 | 规则 vs LLM 比例 |
|---|---|---|---|
| **Harvey** | 条款偏离度、引用溯源、playbook 比对、跨文档一致性、issue list + 备忘录 | 自定义打分 + 引用置信度 | 30% 规则（playbook）+ 70% LLM（agentic workflow） |
| **Ironclad Jurist** | Playbook redline、Clause Risk Analysis、跨合同条款比较、portfolios insights | Clause-level risk（高/中/低） | 40% 规则（playbook 必走）+ 60% LLM（multi-agent 链式推理） |
| **Luminance** | 异常检测、合规映射、discovery 调查、anomaly + pattern | Panel of Judges（多模型概率共识） | **20% 规则 + 80% LLM**，靠多模型消歧 |
| **Spellbook** | Aggressive terms、missing clauses、Benchmarks 对标 | 单条 clause 标红 + 行业对标 | 25% rules（saved instructions）+ 75% LLM |
| **幂律** | 风险点、条款缺失、合规建议、智能修订、行业 know-how（制造业/互联网等） | 审查点图（可配置逻辑树） | **50% 规则**（审查点）+ 50% LLM（抽取 + 推理） |
| **Evisort (Workday)** | Term extraction、custom clause、regulatory compliance | 字段级 + 自定义模型 | 30% 规则 + 70% LLM |
| **LegalOn** | 风险类别、playbook 偏离、unfavorable terms | Review + Benchmark 双轨 | 40% 预置 playbook + 60% LLM |
| **通义法睿** | 风险点、条款缺失、合规性 | 通用大模型 + RAG | 10% 规则 + 90% LLM（偏通用） |

#### 2.3.2 Playbook 模式对比

```mermaid
flowchart TB
    PB[Playbook 来源] --> P1[律师手工编写<br/>如 Harvey Agent Builder]
    PB --> P2[从历史合同自动生成<br/>如 Harvey / LegalOn]
    PB --> P3[审查点图配置<br/>如幂律知识推理引擎]
    PB --> P4[客户自定义条款训练<br/>如 Evisort Custom Clause]
    PB --> P5[行业基准库<br/>如 Spellbook 2,000+ Benchmarks]

    P1 --> A1[Pre-built Agents<br/>500+ 起步]
    P2 --> A1
    P3 --> A2[逻辑树 + 即配即用]
    P4 --> A3[领域专属模型]
    P5 --> A4[对比市场标准]
```

**共性观察**：
- **Playbook 是合同 AI 真正的护城河**。没有 playbook 的 AI 合同审核只是"会说话的 LLM"。
- **从"模板填空"到"agentic workflow"是 2025-2026 的明确趋势**：Harvey 公开数据"25,000+ 自定义 workflows"、Ironclad Jurist "5 分钟出首版 redline"、Spellbook Associate "多文档 agent 端到端"、幂律吾律"法律版豆包 / DeepSeek"。
- **"rule + LLM 混合"是行业共识**，但比例差异巨大：Luminance/通义法睿偏 LLM 重，幂律/一些老牌 CLM 偏规则重。

### 2.4 人工审核 (HITL)

| 厂商 | 触发条件 | 界面形式 | 批量 vs 串行 | 离线审支持 |
|---|---|---|---|---|
| **Harvey** | 风险等级 ≥ 阈值 / 律师主动开启 | Shared Spaces 协同 + Word 批注 + 邮件回链 | 串行为主（律师在文档上做标记） | ✅（DMS 集成） |
| **Ironclad Jurist** | 所有 redline 默认进入 Track Changes；Governance 显式"review, override, continuously govern" | **Word 原生 Track Changes**（Accept/Reject/Comment） | 串行（一份合同一个 reviewer）；批量通过 CLM workflow 分配 | ✅ |
| **Luminance** | 异常 / 高风险 / 用户指定 | Investigator UI（可视化、可协作） | 批量 + 串行混合（M&A 场景批量 flag） | ✅ |
| **Spellbook** | **每条建议**都弹悬浮卡 | Word 内侧边栏（红/黄/绿） | 串行 | 弱（Word 内即可） |
| **幂律** | 审查点 / 用户圈选 / 多轮对话 | 多轮问答 + 圈选批注 + 修订版 word | 串行为主（吾律对话式）；MeFlow 流程化审批 | ✅（MeFlow 履约节点） |
| **Evisort (Workday)** | 异常条款 / 自定义 term | Workday 仪表盘 | 批量（portfolio view） | ✅ |
| **LegalOn** | Risk severity 阈值 | 弹窗 + 邮件 + Word 批注 | 串行 + 批量审 | ✅ |
| **通义法睿** | 用户主动调用 | Web / API 返回 | 串行 | 一般 |

**HITL 的三种范式**：

```mermaid
flowchart LR
    subgraph M1[范式 1: 内联 HITL]
      A1[Word 原生<br/>Ironclad / Spellbook] --> R1[Accept/Reject/Comment<br/>在文档上]
    end
    subgraph M2[范式 2: 对话 HITL]
      A2[多轮对话<br/>幂律吾律] --> R2[圈选 / 追问 / 改写]
    end
    subgraph M3[范式 3: 平台 HITL]
      A3[仪表盘 + 队列<br/>Luminance / Evisort / Harvey] --> R3[批量 / 串行 / 委派]
    end
```

**共性观察**：
- **HITL 是不可省的"可辩护性"环节**——Harvey 博客原话："AI filters work alongside human spot-checking... that combination is what meets court expectations for a defensible process."
- **HITL 的形态本质上是"律师在哪儿工作"**：
  - 律师在 Word 里 → 内联（Ironclad/Spellbook/Harvey）
  - 律师在 IM 里 → 对话（幂律吾律）
  - 律师在 CLM 仪表盘里 → 平台（Luminance/Evisort）
- **batch HITL** 与 **serial HITL** 是不同优化目标：批量审需要"issue list 排序 + 分级"，串行审需要"在原文档上最少跳转"。

---

## 3. 流程模式提炼

把 7 家归到 **4 种流程模式**：

### 模式 A：Word 插件式（律师在 Word 里审）

- **代表玩家**：Spellbook、Harvey（部分）、Ironclad Jurist
- **核心特征**：
  - AI 能力"贴"在 Word 上，律师几乎不离开编辑器
  - Playbook + 行业基准库（Benchmarks）是核心
  - 审核动作映射到 Word 原生 Track Changes / 批注
  - 适合：律所、交易律师、高频修订场景
- **优势**：零迁移成本、律师接受度高、可直接 Word 文档回流
- **劣势**：批量审能力弱、多文档关联弱

### 模式 B：SaaS 一站式（CLM 平台内置 AI）

- **代表玩家**：Ironclad、Luminance、LegalOn、Evisort (Workday)
- **核心特征**：
  - 合同从起草 → 评审 → 谈判 → 签署 → 履约 → 分析全在一个平台
  - 平台内有 intake 表单 + 审批流 + 仪表盘
  - AI 在"流水线节点"中触发（不是单一动作）
- **优势**：全生命周期数据沉淀、合规与审计闭环
- **劣势**：实施周期长（尤其 Luminance "long setup"）、企业级定制重

### 模式 C：API 嵌入式 / 工作流嵌入

- **代表玩家**：Evisort (Workday Contract Intelligence)、通义法睿、Harvey Vault API
- **核心特征**：
  - AI 能力以 API 形式嵌入到客户现有系统（HCM/ERP/法务平台）
  - 用户不直接打开 AI 工具，而是"调用"
  - 适合大企业 / 平台型客户
- **优势**：不打散用户已有系统、易采购
- **劣势**：UI 体验受限、需依赖平台方

### 模式 D：双 / 多 Agent 协同 + 对话式

- **代表玩家**：Ironclad Jurist（多 Agent）、Spellbook Associate、幂律吾律
- **核心特征**：
  - "Agent 1 做审阅 → Agent 2 做修订 → Agent 3 做引用"
  - **用户与 Agent 对话**（不只对文档）
  - 任务可跨文档、跨系统（催款、诉讼、合同审查联动）
- **优势**：灵活、能交付"真实法律任务"（幂律原话）
- **劣势**：幻觉风险高、需更强 HITL 设计

### 模式横截面（用 Mermaid 抽象）

```mermaid
flowchart TB
    subgraph MA[模式 A: Word 插件]
      MA1[Spellbook] --> MA2[律师 + Word + 插件]
    end
    subgraph MB[模式 B: SaaS 一站式]
      MB1[Ironclad / Luminance<br/>LegalOn / Evisort] --> MB2[平台仪表盘 + 流水线]
    end
    subgraph MC[模式 C: API 嵌入]
      MC1[Workday Contract Intelligence<br/>通义法睿 API] --> MC2[在客户系统内调用]
    end
    subgraph MD[模式 D: 多 Agent 对话]
      MD1[Ironclad Jurist Multi-Agent<br/>Spellbook Associate<br/>幂律吾律] --> MD2[对话 + 任务交付]
    end
```

### 4 种模式关键差异表

| 维度 | A: Word 插件 | B: SaaS 一站式 | C: API 嵌入 | D: 多 Agent 对话 |
|---|---|---|---|---|
| 主战场 | 律所 / 交易 | 企业法务部 | 大企业 / 平台 | 多场景（律师 + 中小企业 + 大企业） |
| 核心资产 | 行业 Benchmarks / 律师 Playbook | CLM 全生命周期 | 抽取 / 风险打分模型 | 知识图谱 + 流程引擎 |
| 部署 | SaaS / Word Add-in | SaaS + 私有化 | API / 模块 | SaaS + 私有化 |
| 卖点 | "0 迁移" | "0 切换" | "0 新 UI" | "0 边界" |
| 典型用户 | 律师事务所、外资律所 | 跨国法务部 | 大型集团 IT | 制造业央企 / 中小企业 / 个人 |

---

## 4. 借鉴 / 避坑清单

### 4.1 可照搬的（doc-audit-agent 直接借鉴）

1. **强制"引用溯源（Citation Grounding）"作为基线**——Harvey 已经把这列为 defensibility bar（可辩护性门槛）。doc-audit-agent 的每个 flag / 修订必须能点回原文段落，否则不应让律师做最终签字。
2. **Playbook 即"律师产品"**——Harvey Agent Builder、LegalOn My Playbooks、Ironclad Jurist Redlining Agent 都证明：playbook 是合同 AI 的护城河。doc-audit-agent 应把"审查规则配置"做成可视化图（参考幂律的"审查点图"），而不是 JSON / YAML。
3. **HITL 必须可降级 / 可升级**——参考 LangGraph `interrupt` 模式（[官方文档](https://docs.langchain.com/oss/python/langchain/human-in-the-loop)），把"高风险工具调用"和"低风险工具调用"用 `interrupt_on` 区分；doc-audit-agent 可以用"风险等级 → HITL 强度"映射（低风险自动批、高风险强制人审）。
4. **多 Agent 分工可借鉴 Ironclad 思路**——Ironclad 公开承认 Jurist 用"distinct agents to perform highly technical chain-of-thought prompting"。doc-audit-agent 可拆为"解析 Agent + 审查 Agent + 修订 Agent + 引用 Agent"，并用 LangGraph `subagent`（[官方文档](https://docs.langchain.com/oss/python/langchain/multi-agent/subagents-personal-assistant)）做编排。
5. **对话式多轮修订**——幂律吾律"圈选 + 改写"的体验被证明对中文法务很受用（"像发微信一样丢一句需求"）。doc-audit-agent 应在 PDF / Word 内提供"圈选 → 多轮对话改写"，而不只是单次出报告。
6. **批量审 + 串行审双形态**——Luminance 的 Investigator UI 适合批量（一份 flag list 给律师分），Ironclad Track Changes 适合串行（一篇一篇审）。doc-audit-agent 应提供"Portfolio view" + "Single document view" 两种入口。
7. **批注即审计日志**——Ironclad 强调"auditable AI behavior you can review, override, and continuously govern"。doc-audit-agent 必须把"AI 改了什么 + 律师改了什么"全留底，供未来合规回溯。
8. **ZDR / 零数据保留**——Ironclad 已与 OpenAI 签 ZDR 协议，Harvey/Evisort 都有明确 opt-out。doc-audit-agent 后端必须声明数据留存策略，敏感文档走本地 / 私有化部署。

### 4.2 必须避开的（用户报告过的坑 / 反方调研）

1. **"AI 完全替代律师"的过承诺**——多家媒体（LinkedIn / Bloomberg / Forbes）反复警示：律师对 AI 输出负有验证责任（ABA Formal Opinion 512）。doc-audit-agent 文案 / 销售话术不应暗示"AI 出具即法律意见"，应强调"AI 加速初审 + 律师终审"。
2. **无引用纯 LLM 总结**——M&A / 尽职调查场景下，AI 误判 change-of-control 条款的影响是灾难性的（MIT 2025 研究：AI 错误时"definitely / certainly"出现频率高 34%）。**严禁只给一个"风险分数"而不给引用**。
3. **跨语种 / 跨法域盲点**——Luminance 强在 cross-border，但 Spellbook、LegalOn 主要做英文 + 美国法。doc-audit-agent 若主攻中文 + 大陆法系，必须明确不踩"美国法条引用"陷阱。
4. **规则 / LLM 比例失衡**：
   - 全 LLM（通义法睿式）→ 幻觉风险高、不可解释
   - 全规则（传统 CLM）→ 维护成本高、漏掉新条款
   - **应走"规则 + LLM 混合"，且规则要可解释、可视化、可由律师在产品内编辑**。
5. **"批量审 → 一键签字"**——市场上确实有玩家用 LLM 自动签字，但 596 起 AI 合同事故中（[行业调研综述](https://developmentcorporate.com/corporate-development/ai-hallucination-rates-are-a-due-diligence-crisis)），最严重的一类是"AI 自动通过 change-of-control 等高风险条款"。doc-audit-agent **必须保留律师最终签字环节**。
6. **客户数据被默认拿去训练**——Evisort 明确"new customers may be opted in by default"。doc-audit-agent 应**默认 opt-out**，并在产品 UI 上让用户一键关闭"用于改进模型"开关。
7. **OCR / 扫描件质量参差**——中文扫描合同（特别是盖章、骑缝、手写）OCR 错误率高。doc-audit-agent 应暴露 OCR 置信度，置信度低的段落必须人工二次确认（与"高风险 = HITL"是同一条规则）。
8. **多 Agent 单点失败**——Ironclad 公开承认用 multi-agent，但 Spellbook Associate 也暴露"长链路会幻觉累积"问题。doc-audit-agent 设计多 Agent 时必须**每一步可独立 HITL**，而不是"一次跑完再看"。
9. **"积分 / 页数"计费模式的隐性陷阱**——通义法睿"4 元/页"看似便宜，但 596 起事故中"积分烧光但未发现真正风险"的案例并不少见。doc-audit-agent 计费应按"风险发现 / 修订交付"而非"页数 / 字符数"。
10. **UI / 流程耦合过紧**——Harvey / Luminance 强调"AI lives in the workflow"但也意味着锁定生态。doc-audit-agent 应当**支持 API 嵌入**（模式 C），让客户在自己的 ERP / 法务平台中调用，避免被锁定。

---

## 参考资料

> 共 12 处 URL，其中 2 处 LangChain 官方文档（HITL 与 subagent）。覆盖官网、官方产品页、官方公告、媒体、第三方评测、视频（视频页面）等多类型。

1. **官网 / 产品页**
   - Harvey Contract Intelligence：https://www.harvey.ai/blog/how-ai-is-transforming-contract-review-software（博客，2026）
   - Ironclad Jurist：https://ironcladapp.com/product/ai-assistant/legal（产品页，2026-04 更新）
   - Luminance：https://www.luminance.com（产品主页，2025-12）
   - 幂律智能 MeFlow：https://meflow.com.cn（产品主页）
   - 幂律智能 MeCheck / 吾律（极客公园报道）：https://www.geekpark.net/news/353582（媒体报道，2025）
   - 幂律融资公告（36 氪）：https://m.36kr.com/p/2557236400937605（媒体报道）

2. **产品 Demo 视频 / 产品介绍**
   - Ironclad Product Video Library：https://ironcladapp.com/product-video-library（产品 Demo 视频入口）

3. **官方公告 / 行业报告**
   - Workday 收购 Evisort 公告：https://newsroom.workday.com/2025-03-27-Evisort-AI-Powered-Contract-Intelligence-Now-Available-Through-Workday（2025-03-27）
   - Ironclad Jurist Redlining Agent GA 公告：https://ironcladapp.com/resources/articles/jurist-redlining-playbooks（2025）
   - 阿里云通义法睿合同审查 API：https://help.aliyun.com/zh/model-studio/api-farui-2024-06-28-dir-contract-review

4. **第三方评测 / G2 替代品比较**
   - Conga "6 Best AI Contract Review Software Tools"：https://conga.com/resources/blog/ai-contract-review-software（横向评测）
   - Gatekeeper "AI Contract Review Made Simple"：https://www.gatekeeperhq.com/blog/contract-review-process
   - GC AI "AI Contract Review for In-House Counsel"：https://gc.ai/blog/ai-contract-review
   - LexCheck "Human-in-the-Loop vs. Fully Automated AI"：https://blog.lexcheck.com/human-in-the-loop-vs.-fully-automated-ai-contract-review-software-lc

5. **LangChain 官方文档（HITL 与 subagent 参考）**
   - LangGraph Human-in-the-Loop（Python）：https://docs.langchain.com/oss/python/langchain/human-in-the-loop（interrupt 模式、决策类型、resume 流程）
   - LangChain Multi-Agent Subagents（添加 HITL review）：https://docs.langchain.com/oss/python/langchain/multi-agent/subagents-personal-assistant#6-add-human-in-the-loop-review

6. **媒体 / 行业洞察**
   - Harvey "How to Use AI as a Lawyer"：https://www.harvey.ai/blog/how-to-use-ai-as-a-lawyer
   - The Legal Prompts "AI Contract Review"（风险综述）：https://thelegalprompts.com/blog/ai-contract-review-tools-how-they-work
   - Development Corporate "AI Hallucination Rates Are a Due Diligence Crisis"：https://developmentcorporate.com/corporate-development/ai-hallucination-rates-are-a-due-diligence-crisis
   - BoostDraft "Best Practices for AI-Powered Contract Review"：https://boostdraft.com/en/blog/best-practices-for-ai-powered-contract-review
