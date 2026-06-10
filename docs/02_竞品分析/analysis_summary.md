---
title: 合同 / 法务文档审核 Agent — 竞品分析综合汇总
role: Lead 汇总（流程 × 呈现 双视角合成）
generated_at: 2026-06-10
inputs:
  - teammate1_process_breakdown.md（流程分析师，4 种流程模式，12 处引用）
  - teammate2_result_presentation.md（界面分析师，5 种呈现范式，15 处引用）
scope: Lead 仅做"矩阵化 / 定位 / 启示"，不写主题内容
---

# 合同 / 法务文档审核 Agent — 竞品分析综合汇总

> **本文件是 Lead（主会话）的合成产出**。不包含新的事实调研，仅基于 Teammate 1（流程）与 Teammate 2（呈现）两份产出做交叉矩阵、竞品定位、doc-audit-agent 的差异化建议。
> 详细事实论证、引用源、截图 URL 见两份原始产出：
> - [teammate1_process_breakdown.md](./teammate1_process_breakdown.md)
> - [teammate2_result_presentation.md](./teammate2_result_presentation.md)

---

## 1. 调研范围回顾

| 维度 | Teammate 1（流程） | Teammate 2（呈现） |
|---|---|---|
| 覆盖玩家 | 7 家：Harvey、Ironclad、Luminance、Spellbook、幂律（MeCheck / MeFlow / 吾律）+ 辅助 Evisort（Workday）、LegalOn、通义法睿 | 8 家：在 7 家基础上加入 Icertis（NegotiateAI）、Agiloft + Screens |
| 拆解维度 | 上传 / 解析 / Agent 审核 / 人工 HITL | 风险项 / 原文定位 / 中间数据 / 辅助呈现 |
| 提炼 | **4 种流程模式** | **5 种呈现范式** |
| 借鉴清单 | 8 条 | 10 条 |
| 避坑清单 | 10 条 | 10 条 |
| 联网证据 | 12 处 URL（含 2 处 LangChain 官方） | 15 处 URL（含 1 处 LangChain 官方） |

**两方覆盖有 1 家差异**（Teammate 2 多看了 Icertis / Agiloft），但**流程模式与呈现范式是独立维度**——所以可以矩阵化合并。

---

## 2. 流程模式 × 呈现范式 交叉矩阵

把 Teammate 1 的 **4 种流程模式**（行）和 Teammate 2 的 **5 种呈现范式**（列）做交叉：

| | A. 律师风格<br/>密度高 / 引用驱动 | B. 销售 / CLM 风格<br/>卡片化 / 决策导向 | C. 工程师 / Trace 风格<br/>步骤透明 / 可下钻 | D. 合规 / 审计风格<br/>矩阵化 / 留痕 | E. 通用 / 模板化风格<br/>轻量 / 业务友好 |
|---|---|---|---|---|---|
| **α. Word 插件式** | **Spellbook** ⭐ | **Ironclad Jurist** ⭐ | **Harvey**（部分，Vault + Command Center） | — | — |
| **β. SaaS 一站式** | **Luminance** ⭐ | **Ironclad / LegalOn / Evisort** ⭐ | — | **Icertis / Agiloft-Screens** ⭐ | **幂律 MeCheck** ⭐ |
| **γ. API 嵌入式** | **Harvey Vault API** | — | — | — | **通义法睿** ⭐ |
| **δ. 多 Agent 对话** | — | — | **Spellbook Associate / 幂律吾律** | — | **幂律吾律**（也归 E） |

⭐ = 该玩家在公开材料中明确占该格

### 矩阵的 3 个非平凡观察（Lead 提炼）

1. **"流程"和"呈现"是松耦合**——同一个流程模式可以配不同呈现范式（Spellbook 用 Word 插件 + 工程师 Trace 风格；Icertis 用 SaaS + 合规风格）。这意味着 doc-audit-agent **可以独立选择流程和呈现**，不必绑死。
2. **"δ 多 Agent 对话"几乎都落在"工程师 / Trace 风格"格子里**——多 Agent 长链路天然需要 trace 透明度，否则用户无法信任。这是反方调研中"596 起事故"暴露的根因之一。
3. **"通用 / 模板化"风格**几乎只在中国玩家中出现（幂律、通义法睿）——这反映**中国市场的"业务人员自助"心智比海外强**（海外是"律师主导"心智）。这是产品定位的天然差异点。

---

## 3. 5-7 家重点竞品在矩阵中的定位

按"流程 + 呈现"组合，对每家给出 Lead 视角的"产品定位一句话"：

| 玩家 | 流程 | 呈现 | Lead 一句话定位 |
|---|---|---|---|
| **Harvey** | α Word 插件 / γ API 嵌入 | A 律师风格 / C 工程师 | **"AI lives in your workflow"**——律师在 Word 里与 AI 共事，重在引用与 grounded 来源 |
| **Ironclad Jurist** | α Word 插件 / β SaaS | B 销售 / CLM | **"surgical redline + Playbook-as-product"**——把律所的合同审核标准做成产品化的卡片 |
| **Luminance** | β SaaS 一站式 | A 律师风格 | **"math-grade 异常检测"**——M&A 大量文档异常发现，probabilistic consensus 是技术 IP |
| **Spellbook** | α Word 插件 / δ 多 Agent | C 工程师 | **"$99-199/月 Word 插件 + GPT-5 透明"**——把律师工作流廉价化，靠"技术品牌 + 公开准确率" |
| **幂律智能** | β SaaS / δ 多 Agent | E 通用 | **"中国版合同 AI 任务交付"**——吾律率先把"出律师函 / 起诉状"做成可落地产品 |
| **Icertis NegotiateAI** | β SaaS | D 合规 / 审计 | **"rule logic 显式 + 审计留痕"**——目前呈现透明度最高的产品之一 |
| **Evisort (Workday)** | β SaaS / γ API | B / E | **"post-signature intelligence"**——被 Workday 收购后转为 HCM 内嵌 |
| **LegalOn** | β SaaS | B 销售 / CLM | **"8,000 客户 + 70+ 律师预置 Playbook"**——以 playbook 数量取胜 |
| **通义法睿** | γ API 嵌入 | E 通用 | **"4 元/页 阿里云 API"**——以低价 + 阿里云生态切入 |

### 矩阵留白的格子（"机会窗口"）

- **α Word 插件 + D 合规风格**：无人占位 → 律师在 Word 里审，但带合规审计痕迹
- **δ 多 Agent 对话 + A 律师风格**：无人占位 → 律师与 AI 多轮对话，但引用严格 grounded
- **γ API 嵌入 + D 合规风格**：无人占位 → 大企业内部 API 调用 + 审计留痕

→ **这三个空白格是 doc-audit-agent 可能的差异化空间**（详见 §4）

---

## 4. 对 doc-audit-agent 的启示

### 4.1 推荐的产品流程（**做哪 1-2 种流程模式**）

**推荐：以"β SaaS 一站式"为基线 + "α Word 插件"作为可选入口**

理由：
- β SaaS 一站式是最多玩家占据的格子，意味着**客户已有认知基础**，教育成本低
- α Word 插件是律师最高频的入口（不离开 Word）—— 作为"轻量入口"可大幅降低获客成本
- **不做 γ API 嵌入**作为初期主打（依赖客户平台、UI 受限、价值感弱）
- **不做 δ 多 Agent 对话**作为初期主打（幻觉风险高、需更强 HITL 设计，超出 MVP 范围）

### 4.2 推荐的结果呈现（**用哪 1-2 种呈现范式**）

**推荐：主界面用"通用 / 模板化"风格（左右三栏），高级 / 合规模块借鉴"合规 / 审计"风格**

理由：
- **通用风格适合 MVP**：上传 → 三色反馈 → 详情，3 步完成审查（幂律 MeCheck 已证明）
- **合规风格借鉴**（Icertis Real-Time Clause Context）：把 rule logic 显式呈现，作为"专业模式"开关——**这是与反方 §4.3 自动化偏见对抗的关键 UI 决策**
- **不做"纯文字叙述"（Harvey 风格）**——反方调研 596 起事故 + Georgetown CSET 报告已证明：纯叙述 + 高频用户 = auto-accept 衰减

### 4.3 必须避开的 3-5 个坑（综合两份清单 + 反方调研）

> 来源：Teammate 1 避坑 10 条 + Teammate 2 避坑 10 条 + 反方 01_业务调研 §4 五大风险

| # | 坑 | 来源 | 防御设计 |
|---|---|---|---|
| 1 | **Accept 一键通过** = auto-accept 温床 | Teammate 2 避坑 2；反方 §4.3 | Accept 必须"查看 rule logic → 二次确认 → Accept"三步；按钮 + 输入框 + 时间戳三件套 |
| 2 | **缺失条款用红 = 风险条款** | Teammate 2 避坑 5 | 三色必须区分：红=风险 / 黄=缺失或待审 / 绿=合规；色盲友好用图标冗余 |
| 3 | **客户合同被默认拿去训练** | Teammate 1 避坑 6 | 默认 opt-out；UI 一键关闭"用于改进模型"开关；Evisort 教训 |
| 4 | **批量 / 单文档 UI 混用** | Teammate 2 避坑 10 | Portfolio view（表格，行=文档） + Single document view（左右栏）必须分开 |
| 5 | **无 trace 的多 Agent** | Teammate 2 避坑 3；反方 §4.2 | 即便 MVP 不做多 Agent，只要做多步就**强制 LangSmith-equivalent trace 留底** |

### 4.4 三个**产品决策**应该尽早定

1. **MVP 主战场**：是"中国中小企业法务自助"（对标幂律 MeCheck）还是"中大型企业 CLM 嵌入"（对标 Ironclad / Icertis）？这决定流程模式的优先级。
2. **Playbook 是产品还是配置**：Harvey / LegalOn 把 playbook 当产品（用户付费买律师的 playbook）；Icertis / 幂律把 playbook 当配置（用户自配）。这决定商业模式。
3. **签约责任"红线措辞"**：UI 上是否强制显示"AI 意见为参考，不构成决策依据；最终签章由律师负责"——这条文案由 596 起事故 + ABA Formal Opinion 512 倒逼，**不能省**。

---

## 5. 引用章节索引

| 议题 | 看哪份 |
|---|---|
| 7 家流程地图 Mermaid 图 | [teammate1 §1](./teammate1_process_breakdown.md) |
| 上传 / 解析 / Agent 审核 / HITL 四段细节 | [teammate1 §2](./teammate1_process_breakdown.md) |
| 4 种流程模式（Word 插件 / SaaS / API / 多 Agent） | [teammate1 §3](./teammate1_process_breakdown.md) |
| 流程可借鉴 8 条 | [teammate1 §4.1](./teammate1_process_breakdown.md) |
| 流程避坑 10 条 | [teammate1 §4.2](./teammate1_process_breakdown.md) |
| 8 家呈现横向对比表 | [teammate2 §1.1](./teammate2_result_presentation.md) |
| 风险项 / 原文定位 / 中间数据 / 辅助呈现 4 段细节 | [teammate2 §2](./teammate2_result_presentation.md) |
| 5 种呈现范式（律师 / 销售 / 工程师 / 合规 / 通用） | [teammate2 §3](./teammate2_result_presentation.md) |
| 呈现可借鉴 10 条 | [teammate2 §4.1](./teammate2_result_presentation.md) |
| 呈现避坑 10 条 | [teammate2 §4.2](./teammate2_result_presentation.md) |
| 反方 §4 五大风险（误报 / 漏报 / HITL / 基准 / 监管） | [../01_业务调研/teammate2_adversarial_review.md](../01_业务调研/teammate2_adversarial_review.md) |
| Lead 上一阶段综合判断（行业成熟度 / 风险 P0-P2） | [../01_业务调研/business_summary.md](../01_业务调研/business_summary.md) |

---

## 6. Lead 的元结论

竞品分析给本项目最大的启示**不是"我们要抄谁"**，而是 **"我们要占哪个空格子"**：

> 矩阵的 **3 个空白格**（α+D / δ+A / γ+D）就是 doc-audit-agent 的差异化空间——它们都是**"高合规 / 强可解释 / 留审计"**方向，恰好对应反方调研的 P0 风险防御需求。
> 也就是说：**把"高合规 + 高可解释"当产品形态而非合规补丁**，是 doc-audit-agent 区别于"国内 MeCheck 通用化"和"海外 Ironclad CLM 闭环"的**第三种打法**。

这个定位也直接回应了上一阶段 [business_summary.md §5.1](../01_业务调研/business_summary.md) 提出的"架构默认按合同 / 法务级安全为基线"——**产品层把这件事当卖点，不是当负担**。

---

## 7. 收尾声明

- 本调研属于项目 `02_竞品分析` 分层的产出，对应 [CLAUDE.md](../../CLAUDE.md) 13 分层中的 **`02_竞品分析`**。
- 本调研**未写任何前后端代码**——符合用户原指令。
- Lead 仅做"去重 / 矩阵化 / 定位 / 启示"，所有事实论证与外部引用见两份原始产出。
- 本阶段输出**不构成最终产品决策**——它是输入之一，后续阶段（03_业务问题建模、04_核心交互链路设计）会基于本调研再深化。
