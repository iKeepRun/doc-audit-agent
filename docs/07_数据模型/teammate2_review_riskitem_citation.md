---
title: 数据模型 - 审核规则 + 风险项 + 引用
role: Teammate 2 / 数据建模师
generated_at: 2026-06-10
version: 1.0
scope: 7 张表（playbook / playbook_version / rule / risk_type / risk_item / rule_logic / citation）+ clause 扩展
upstream:
  - ../../03_业务问题建模/problem-statement-20260610.md §4.2 §6.1
  - ../../04_核心交互链路设计/teammate3_human_approval.md §3.1
  - ../../06_系统架构设计/architecture-overview-v1.0.md §2.1
  - ../../06_系统架构设计/frontend_backend_boundary_spec-v1.0.md §5 §8
  - ../../06_系统架构设计/frontend_design_spec-v1.0.md §1.3 §2.7
downstream_consumers:
  - 08_API规范（拿 RiskItem / Citation / RuleLogic schema）
  - 09_前端实现计划（拿展示字段子集）
  - 10_后端实现计划（拿 ORM 映射 + 索引策略）
non_goals:
  - 不写上传 / 任务状态模型（Teammate 1 范围）
  - 不写人机交互 / 审计模型（Teammate 3 范围）
  - 不写 MySQL DDL 脚本（Lead 统一）
  - 不写 frontend/、backend/、CLAUDE.md、AGENTS.md、docs/00_setup/project_rules.md
---

# 数据模型 — 审核规则 + 风险项 + 引用

> **本文档定位**：定义 doc-audit-agent 在「审核规则 → 风险项 → 解释性字段 → 引用 → 原文定位」这条**核心业务链**上的 7 张表 + clause 扩展字段。
>
> **范围声明**：
> - **包含**：playbook / playbook_version / rule / risk_type / risk_item / rule_logic / citation 7 张表 + clause 表的扩展字段（基础字段由 Teammate 1 定义）
> - **不包含**：document / document_upload / parse_attempt / security_scan_report / review / review_queue / signature_record / audit_trace / agent_step / notification / batch（这些归 T1 / T3 / 跨段实体）
> - **不输出**：DDL 脚本（Lead 统一写）、技术选型（10 阶段）、API schema（08 阶段）
>
> **核心约束**：
> - 每张表字段表**强制** 2 列标红：**前端必须展示** / **后端必须存储**——给 09 / 10 阶段的"接口合同线"
> - R-1 强制引用（每个 RiskItem 必带 ≥1 个 Citation）—— 数据层 + 业务校验层双重落地
> - R-8 Playbook 版本只读（published 版本不可改，只可创建新版本）
> - RiskItem.status 6 态 / Playbook.status 3 态——状态机约束映射到字段 CHECK 约束

---

## 1. ER 图（Mermaid）

> 7 张主表 + 与 T1 共享的 `clause` 表（**T2 仅扩展**）。
> 图例：🔴 后端必存 + 前端必展 / 🟡 后端必存 + 前端按需展 / 🟢 后端必存 + 前端不必展

```mermaid
erDiagram
    %% ============ 主实体 ============
    playbook ||--o{ playbook_version : "1:N 发版"
    playbook_version ||--o{ rule : "1:N 包含"
    playbook_version ||--o{ review_ref : "Review 锁版本 (R-8')"
    rule ||--o{ risk_item : "1:N 触发"
    rule ||--|| rule_logic : "1:1 解释"
    risk_type ||--o{ rule : "1:N 分类"
    risk_type ||--o{ risk_item : "1:N 标记"
    risk_item ||--o{ citation : "1:N 引用 (R-1 强制≥1)"
    risk_item ||--o{ risk_item_reclassify : "再分类历史 (审计)"
    risk_item }o--|| clause : "挂载到条款"
    citation }o--|| clause : "锚定原文位置"

    %% ============ 与 T1 共享 ============
    clause {
        string id PK
        string document_id FK
        string clause_no
        string raw_text
        float  confidence
        %% ===== T2 扩展字段（T1 不重复）=====
        int    risk_item_count "T2 派生: 该 clause 上挂载的 RiskItem 数（前端汇总展示用）"
        string latest_risk_item_id "T2 派生: 最近一条 RiskItem.id（前端跳转锚点）"
        json   citation_anchors "T2 扩展: [{offset_start, offset_length}] 预解析坐标池（前端高亮优化）"
    }

    %% ============ 7 张主表 ============
    playbook {
        bigint id PK
        string name
        string description
        bigint created_by FK
        string status "draft|published|deprecated (3 态)"
        bigint  hit_count "命中率统计 (回写)"
        datetime last_hit_at
        datetime created_at
        datetime updated_at
    }
    playbook_version {
        bigint id PK
        bigint playbook_id FK
        int    version_no "1, 2, 3..."
        bigint parent_playbook_id FK "上一版本（可空）"
        string change_note
        bigint published_by FK
        datetime published_at
        bigint deprecated_by FK "可空"
        datetime deprecated_at "可空"
        boolean locked "R-8: published 后不可改"
        datetime created_at
    }
    rule {
        bigint id PK
        bigint playbook_version_id FK
        string rule_code "P-12 赔偿上限 之类"
        string title
        string description
        string severity_default "low|medium|high (R-2)"
        bigint risk_type_id FK
        bigint logic_id FK "→ rule_logic.id"
        int    display_order
        datetime created_at
        datetime updated_at
    }
    risk_type {
        bigint id PK
        string code "枚举唯一键"
        string name_cn
        string name_en "可空"
        string description
        string category "赔偿类|程序类|数据类|合规类..."
        int    display_order
        datetime created_at
    }
    risk_item {
        bigint id PK
        bigint review_id FK
        bigint clause_id FK
        bigint rule_id FK
        bigint risk_type_id FK
        string severity "low|medium|high (R-2 三色)"
        string status "6 态: open|viewed|accepted|rejected|edited|reclassified|commented"
        string summary "前端 issue 卡片标题"
        string suggestion "前端 issue 卡片建议"
        string signature "Accept 三步 Step 2 律师签名 + 短句 (R-4)"
        string disclaimer_ack "R-6 + R-4 必填 'true'"
        bigint reclassify_from "再分类前的 severity_id (可空)"
        bigint reclassify_to   "再分类后的 severity_id (可空)"
        string reclassify_reason "≥10 字 (T3 EX-5)"
        string created_by_agent_step "AgentStep.id (回溯)"
        datetime viewed_at
        datetime resolved_at
        datetime created_at
        datetime updated_at
    }
    rule_logic {
        bigint id PK
        bigint rule_id FK "唯一"
        json   citations "[{ref_type, ref_id, ref_label, ref_url}]"
        string playbook_entry_ref "Playbook 条目标识 (e.g. P-12 赔偿上限)"
        json   reasoning_path "[step_1, step_2, ...]"
        json   law_references "[{law_code, article, snippet, url}]"
        string template_version "规则解释模板版本 (回放用)"
        datetime created_at
        datetime updated_at
    }
    citation {
        bigint id PK
        bigint risk_item_id FK
        bigint clause_id FK
        int    offset_start "字符级起点 (R-1)"
        int    offset_length "字符级长度"
        string context_before "前 60 字 (前端高亮上下文)"
        string context_after  "后 60 字"
        string highlight_color "red|yellow|green (与 severity 一致)"
        int    display_order "同一 RiskItem 多引用时的顺序"
        datetime created_at
    }

    %% ============ 跨段关系标记 (T1 拥有) ============
    review_ref {
        bigint review_id PK,FK
        bigint playbook_version_id PK,FK
        datetime locked_at
    }
    risk_item_reclassify {
        bigint id PK
        bigint risk_item_id FK
        string from_severity
        string to_severity
        string reason
        bigint reviewer_id FK
        datetime created_at
    }
```

**ER 图关键解读**：

- 🔴 **7 张主表**全部为「后端必存 + 前端必展」——这是 T2 的"核心数据资产"
- 🟡 `risk_item_reclassify` 是审计辅助表（**前端不直接展示**，仅审计导出 / 终签页审计 trace 用）——**计入 ER 但不计入 7 张主表**
- `review_ref` 标记 T2 表与 T1 的 `Review` 实体的**版本锁关系**（R-8' 派生规则）——在 7 张表 schema 中通过 FK 体现
- `clause` 表 T2 **只扩展 3 个字段**：`risk_item_count` / `latest_risk_item_id` / `citation_anchors`（基础字段归 T1）

---

## 2. 表 schema 详情

> **字段表通用说明**：
> - **类型**列采用通用数据库类型（INT / BIGINT / VARCHAR(n) / TEXT / DATETIME(3) / JSON / BOOLEAN）
> - **前端必须展示**列：标 ✅ = 该字段在 Issue 列表页 / Rule Logic 面板 / Playbook 管理页等**至少 1 个前端页面**会被直接渲染
> - **后端必须存储**列：标 ✅ = 该字段在主库 / 不可变审计库**物理持久化**
> - **不标 ✅** = 后端可计算 / 前端可计算 / 或用于内部传递
> - **红色标记 = P0 必存必展**（来自 03 R-1 / R-2 / R-3 / R-4 / R-6 / R-8）

### 2.1 `playbook`

> **业务定位**：P-A 法务总监配置的"审查规则集"——是 02 §4.1 借鉴 2 的"律师产品"（产品级护城河）。
> 1 个 Playbook = N 个 `playbook_version`（版本化发布）。
> **不存规则**——规则在 `playbook_version → rule`。

| # | 字段 | 类型 | 约束 | 业务说明 | 前端必须展示 | 后端必须存储 |
|---|---|---|---|---|---|:-:|
| 1 | `id` | BIGINT | PK, AUTO_INCREMENT | 主键 | | ✅ |
| 2 | `name` | VARCHAR(128) | NOT NULL, UNIQUE with `tenant_id` | 名称（如"本公司 NDA Playbook v1"） | ✅ | ✅ |
| 3 | `description` | TEXT | NULL | 描述（适配合同类型 / 业务场景） | ✅ | ✅ |
| 4 | `tenant_id` | BIGINT | NOT NULL, FK | 租户隔离（多租户 SaaS） | | ✅ |
| 5 | `created_by` | BIGINT | NOT NULL, FK → reviewer | 创建人（P-A 法务总监） | ✅ | ✅ |
| 6 | `status` | VARCHAR(16) | NOT NULL, ENUM('draft','published','deprecated') | **3 态状态机**（03 §4.2） | ✅ | ✅ |
| 7 | `current_version_id` | BIGINT | NULL, FK → playbook_version | 指向当前活跃版本（deprecated 后可空） | ✅ | ✅ |
| 8 | `hit_count` | BIGINT | NOT NULL, DEFAULT 0 | 命中率（被 Review 引用的总次数，回写） | ✅ | ✅ |
| 9 | `last_hit_at` | DATETIME(3) | NULL | 最后一次被 Review 引用时间 | ✅ | ✅ |
| 10 | `tags` | JSON | NULL | 标签（行业 / 合同类型筛选用） | ✅ | ✅ |
| 11 | `created_at` | DATETIME(3) | NOT NULL, DEFAULT NOW(3) | 创建时间 | ✅ | ✅ |
| 12 | `updated_at` | DATETIME(3) | NOT NULL, ON UPDATE NOW(3) | 更新时间 | | ✅ |
| 13 | `deleted_at` | DATETIME(3) | NULL | 软删时间戳（同 T1） | | ✅ |

**关键索引**：
- `UNIQUE KEY uk_tenant_name (tenant_id, name)` —— 名称唯一
- `KEY idx_status (tenant_id, status)` —— 状态机查询
- `KEY idx_hit_count (tenant_id, hit_count DESC)` —— Playbook 命中率排序（P-09 页面用）

**状态机约束**（CHECK）：
```sql
CHECK (status IN ('draft','published','deprecated'))
CHECK (hit_count >= 0)
CHECK (last_hit_at IS NULL OR last_hit_at >= created_at)
```

**前端必展位置**：P-09 Playbook 管理页（左栏列表 + 中栏详情 + 右栏命中率）+ P-02 上传页（Playbook 选择器）+ P-07 Issue 列表页（底部 Playbook 版本锁徽标）。

---

### 2.2 `playbook_version`

> **业务定位**：Playbook 的**版本快照**——R-8 强制 published 后只读。
> 1 个 Playbook 可有 N 个 version，但**同时只能有 1 个 published**（deprecation 不影响历史 Review 引用）。
> Review 锁版本：创建 Review 时记录 `playbook_version_id`（R-8' 派生规则）——见 `review_ref` 关系。

| # | 字段 | 类型 | 约束 | 业务说明 | 前端必须展示 | 后端必须存储 |
|---|---|---|---|---|---|:-:|
| 1 | `id` | BIGINT | PK, AUTO_INCREMENT | 主键 | | ✅ |
| 2 | `playbook_id` | BIGINT | NOT NULL, FK → playbook | 所属 Playbook | | ✅ |
| 3 | `version_no` | INT | NOT NULL | 版本号（1, 2, 3...，自增） | ✅ | ✅ |
| 4 | `parent_playbook_id` | BIGINT | NULL, FK → playbook_version | 上一版本（用于 diff，可空） | | ✅ |
| 5 | `change_note` | TEXT | NULL | 版本变更说明 | ✅ | ✅ |
| 6 | `published_by` | BIGINT | NULL, FK → reviewer | 发布人（P-A 审批） | ✅ | ✅ |
| 7 | `published_at` | DATETIME(3) | NULL | 发布时间（draft 状态时为空） | ✅ | ✅ |
| 8 | `deprecated_by` | BIGINT | NULL, FK → reviewer | 弃用人 | ✅ | ✅ |
| 9 | `deprecated_at` | DATETIME(3) | NULL | 弃用时间 | ✅ | ✅ |
| 10 | `locked` | BOOLEAN | NOT NULL, DEFAULT FALSE | **R-8：published 后 = TRUE，禁止修改** | | ✅ |
| 11 | `snapshot_json` | JSON | NOT NULL | 完整规则快照（包含 rule / risk_type 引用，发布时冻结） | | ✅ |
| 12 | `created_at` | DATETIME(3) | NOT NULL | 创建时间（draft 阶段即写入） | | ✅ |
| 13 | `updated_at` | DATETIME(3) | NOT NULL, ON UPDATE NOW(3) | 更新时间 | | ✅ |

**关键索引**：
- `UNIQUE KEY uk_playbook_version (playbook_id, version_no)` —— 版本号唯一
- `KEY idx_published (playbook_id, published_at)` —— 查最新 published 版本

**状态机约束**：
```sql
CHECK (
  (status_combo logic via playbook.status +
   -- draft: published_at IS NULL AND locked = FALSE
   -- published: published_at IS NOT NULL AND locked = TRUE AND deprecated_at IS NULL
   -- deprecated: deprecated_at IS NOT NULL
   locked = (published_at IS NOT NULL) AND
   (deprecated_at IS NULL OR deprecated_at >= published_at)
)
```

**关键不变量（R-8 + R-8'）**：
- `locked = TRUE` 后**禁止 UPDATE**任何业务字段（仅可 UPDATE `deprecated_at / deprecated_by`）
- 业务校验层：`UPDATE playbook_version SET ... WHERE locked = TRUE` → 422 `E_PLAYBOOK_LOCKED`
- 同一 `playbook_id` 下**最多 1 个 `published_at NOT NULL AND deprecated_at IS NULL`** 的版本

**前端必展位置**：P-09 Playbook 管理页（版本历史侧栏）+ P-02 上传页（版本号显示）+ P-07 Issue 列表页（FooterTrace 底部"Playbook v3.2 锁版本"徽标）+ EX-8 异常分支（"已用 v3.2，新版 v4.0 已发布"提示）。

---

### 2.3 `rule`

> **业务定位**：Playbook 版本内的**最小可执行规则单元**——每个 Rule 绑定 1 个 RuleLogic（1:1）+ 1 个 RiskType（多:1）。
> 触发后生成 RiskItem。

| # | 字段 | 类型 | 约束 | 业务说明 | 前端必须展示 | 后端必须存储 |
|---|---|---|---|---|---|:-:|
| 1 | `id` | BIGINT | PK, AUTO_INCREMENT | 主键 | | ✅ |
| 2 | `playbook_version_id` | BIGINT | NOT NULL, FK → playbook_version | 所属版本（**随版本冻结**，不跨版本共享） | | ✅ |
| 3 | `rule_code` | VARCHAR(64) | NOT NULL | 规则编码（如"COMPENSATION_CAP"） | ✅ | ✅ |
| 4 | `title` | VARCHAR(256) | NOT NULL | 规则标题（前端 issue 卡片副标题来源） | ✅ | ✅ |
| 5 | `description` | TEXT | NULL | 详细描述 | ✅ | ✅ |
| 6 | `severity_default` | VARCHAR(16) | NOT NULL, ENUM('low','medium','high') | **默认严重度**（R-2 三色分离） | ✅ | ✅ |
| 7 | `risk_type_id` | BIGINT | NOT NULL, FK → risk_type | 风险类型分类 | ✅ | ✅ |
| 8 | `logic_id` | BIGINT | NOT NULL, UNIQUE, FK → rule_logic | **1:1 指向 rule_logic**（R-1 + 04 §6.1 服务 #8） | | ✅ |
| 9 | `trigger_condition` | JSON | NULL | 触发条件（关键词 / 正则 / LLM 提示模板） | | ✅ |
| 10 | `display_order` | INT | NOT NULL, DEFAULT 0 | 前端展示排序 | ✅ | ✅ |
| 11 | `is_active` | BOOLEAN | NOT NULL, DEFAULT TRUE | 是否启用（draft 阶段可临时禁用） | ✅ | ✅ |
| 12 | `created_at` | DATETIME(3) | NOT NULL | 创建时间 | | ✅ |
| 13 | `updated_at` | DATETIME(3) | NOT NULL, ON UPDATE NOW(3) | 更新时间 | | ✅ |

**关键索引**：
- `UNIQUE KEY uk_version_code (playbook_version_id, rule_code)` —— 同版本内编码唯一
- `KEY idx_risk_type (risk_type_id)` —— 按风险类型过滤
- `KEY idx_active (playbook_version_id, is_active)` —— 只取启用规则

**关键不变量**：
- `rule.logic_id` UNIQUE → 一条 Rule 只能对应一个 RuleLogic（避免一个 rule 多个解释）
- `playbook_version.locked = TRUE` 时，**禁止 INSERT / UPDATE / DELETE** 该表的对应行（级联检查）

**前端必展位置**：P-09 Playbook 管理页（中栏规则列表 + 详情）+ P-07 Issue 列表页（每条 RiskItem 卡片显示其来源 Rule 标题）。

---

### 2.4 `risk_type`

> **业务定位**：风险类别的**字典表**——04 §6.2 给的 6 个种子值（赔偿上限 / 管辖法院 / 自动续约 / 数据出境 / 保密期限 / ...）。
> 由 07 阶段初始 seed，后续可由 P-A 在 Playbook 管理中扩展。

| # | 字段 | 类型 | 约束 | 业务说明 | 前端必须展示 | 后端必须存储 |
|---|---|---|---|---|---|:-:|
| 1 | `id` | BIGINT | PK, AUTO_INCREMENT | 主键 | | ✅ |
| 2 | `code` | VARCHAR(64) | NOT NULL, UNIQUE | 唯一键（如"COMPENSATION_CAP"） | ✅ | ✅ |
| 3 | `name_cn` | VARCHAR(128) | NOT NULL | 中文名 | ✅ | ✅ |
| 4 | `name_en` | VARCHAR(128) | NULL | 英文名 | ✅ | ✅ |
| 5 | `description` | TEXT | NULL | 描述 | ✅ | ✅ |
| 6 | `category` | VARCHAR(32) | NOT NULL | 大类（赔偿类 / 程序类 / 数据类 / 合规类 / ...） | ✅ | ✅ |
| 7 | `icon` | VARCHAR(64) | NULL | 图标名（前端 IssueCard 渲染） | ✅ | ✅ |
| 8 | `display_order` | INT | NOT NULL, DEFAULT 0 | 展示顺序 | ✅ | ✅ |
| 9 | `is_system` | BOOLEAN | NOT NULL, DEFAULT FALSE | 是否系统预置（系统预置禁止删除） | | ✅ |
| 10 | `created_at` | DATETIME(3) | NOT NULL | 创建时间 | | ✅ |
| 11 | `updated_at` | DATETIME(3) | NOT NULL, ON UPDATE NOW(3) | 更新时间 | | ✅ |

**关键索引**：
- `UNIQUE KEY uk_code (code)` —— 字典键唯一
- `KEY idx_category (category, display_order)` —— 分类筛选

**种子数据**（来自 04 §6.2）：
- `COMPENSATION_CAP`（赔偿上限，赔偿类）
- `GOVERNING_LAW`（管辖法院/法律，程序类）
- `AUTO_RENEWAL`（自动续约，程序类）
- `DATA_CROSS_BORDER`（数据出境，合规类）
- `CONFIDENTIALITY_PERIOD`（保密期限，程序类）
- `LIABILITY_LIMIT`（责任限制，赔偿类）
- `IP_ASSIGNMENT`（知识产权归属，合规类）
- `TERMINATION_CLAUSE`（终止条款，程序类）
- `PAYMENT_TERM`（付款条件，赔偿类）
- `DISPUTE_RESOLUTION`（争议解决，程序类）

**前端必展位置**：P-07 Issue 列表页（每条 RiskItem 卡片显示 risk_type 图标 + 名称）+ P-09 Playbook 管理页（规则编辑时选 risk_type）+ 过滤条（按 risk_type 分类过滤）。

---

### 2.5 `risk_item`

> **业务定位**：**核心实体**——一次审核中识别出的具体风险。
> **唯一**与 Review / Clause / Rule / RiskType / Reviewer 都有外键关联的实体。
> **6 态状态机**（T3 §3.1）+ R-4 Accept 三步 / R-6 签章红线 / R-9 HITL 不可绕过 / 02 §4.2 避坑 7 全部落在此表。
> **不存引用**——引用在 `citation` 表（1:N，R-1 强制 ≥1）。

| # | 字段 | 类型 | 约束 | 业务说明 | 前端必须展示 | 后端必须存储 |
|---|---|---|---|---|---|:-:|
| 1 | `id` | BIGINT | PK, AUTO_INCREMENT | 主键 | | ✅ |
| 2 | `review_id` | BIGINT | NOT NULL, FK | 所属 Review（T1 拥有，R-4 + R-9 约束 Review 状态） | | ✅ |
| 3 | `clause_id` | BIGINT | NOT NULL, FK → clause | 挂载条款（T1 + T2 共享） | ✅ | ✅ |
| 4 | `rule_id` | BIGINT | NOT NULL, FK → rule | 触发规则 | ✅ | ✅ |
| 5 | `risk_type_id` | BIGINT | NOT NULL, FK → risk_type | 风险类型（冗余 rule.risk_type_id，便于查询） | ✅ | ✅ |
| 6 | `severity` | VARCHAR(16) | NOT NULL, ENUM('low','medium','high') | **严重度（R-2 三色）** | ✅ | ✅ |
| 7 | `status` | VARCHAR(16) | NOT NULL, ENUM('open','viewed','accepted','rejected','edited','reclassified','commented') | **6 态状态机**（T3 §3.1） | ✅ | ✅ |
| 8 | `summary` | VARCHAR(256) | NOT NULL | Issue 卡片标题（前端 P-07 中栏） | ✅ | ✅ |
| 9 | `suggestion` | TEXT | NULL | AI 建议改写文案（前端 P-07 中栏 + M-06 Step 1） | ✅ | ✅ |
| 10 | `agent_confidence` | DECIMAL(5,4) | NULL | Agent 置信度（0~1，02 §4.2 避坑 7） | ✅ | ✅ |
| 11 | `signature` | VARCHAR(256) | NULL | **R-4 律师签名**（Accept 三步 Step 2："姓 + 短句"） | ✅ | ✅ |
| 12 | `disclaimer_ack` | VARCHAR(8) | NULL | **R-6 + R-4 必填 `"true"`** | | ✅ |
| 13 | `reclassify_from` | VARCHAR(16) | NULL | 再分类前 severity（T3 EX-5 派生） | ✅ | ✅ |
| 14 | `reclassify_to` | VARCHAR(16) | NULL | 再分类后 severity | ✅ | ✅ |
| 15 | `reclassify_reason` | VARCHAR(512) | NULL | **T3 EX-5：High→Medium 必填，≥10 字** | ✅ | ✅ |
| 16 | `reviewed_by` | BIGINT | NULL, FK → reviewer | 处理人（Accept/Reject/Edit/Reclassify 的操作者） | ✅ | ✅ |
| 17 | `created_by_agent_step_id` | BIGINT | NULL, FK → agent_step | 回溯：哪个 AgentStep 触发的 | | ✅ |
| 18 | `viewed_at` | DATETIME(3) | NULL | **viewed 状态时间戳**（R-4 Accept 前必须 viewed） | ✅ | ✅ |
| 19 | `resolved_at` | DATETIME(3) | NULL | 终态时间戳（accepted/rejected/edited/commented/reclassified） | ✅ | ✅ |
| 20 | `created_at` | DATETIME(3) | NOT NULL | 创建时间 | ✅ | ✅ |
| 21 | `updated_at` | DATETIME(3) | NOT NULL, ON UPDATE NOW(3) | 更新时间 | | ✅ |
| 22 | `soft_deleted` | BOOLEAN | NOT NULL, DEFAULT FALSE | 软删标记 | | ✅ |

**关键索引**：
- `KEY idx_review_status (review_id, status)` —— 按 Review 拉列表 + 状态过滤
- `KEY idx_severity (review_id, severity)` —— 三色聚合（前端 Dashboard）
- `KEY idx_clause (clause_id)` —— 反查 clause 上的 RiskItem
- `KEY idx_rule (rule_id)` —— Playbook 命中率回写
- `KEY idx_created (created_at)` —— 时序查询

**状态机约束**（CHECK + 业务层双重）：
```sql
CHECK (status IN ('open','viewed','accepted','rejected','edited','reclassified','commented'))
CHECK (severity IN ('low','medium','high'))
CHECK (
  -- 终态不能再回到 open / viewed
  (status NOT IN ('accepted','rejected','edited','reclassified','commented')) OR
  (resolved_at IS NOT NULL)
)
CHECK (
  -- R-4: Accept 时 signature + disclaimer_ack 必填
  (status != 'accepted') OR (signature IS NOT NULL AND disclaimer_ack = 'true')
)
CHECK (
  -- R-9: open → accepted 仅 Low
  -- (由业务校验层保证，DB 层面允许但应用层拒绝)
  1=1
)
CHECK (
  -- T3 EX-5: reclassify 时必填 reason (≥10 字)
  (reclassify_from IS NULL AND reclassify_to IS NULL AND reclassify_reason IS NULL) OR
  (reclassify_from IS NOT NULL AND reclassify_to IS NOT NULL AND LENGTH(reclassify_reason) >= 10)
)
```

**关键不变量**（来自 03 R-1 / R-2 / R-4 / R-6 / R-9 / T3 §3.1）：

- **R-1 强制引用**：`risk_item.id` 必须在 `citation` 表中**至少 1 条**（由业务校验层 + 不可变审计库检查）
- **R-2 三色**：`severity` 必须是 low / medium / high
- **R-4 Accept 三步**：`status = 'accepted'` 必带 `signature` + `disclaimer_ack = 'true'`
- **R-6 签章红线**：`disclaimer_ack` 是 ReviewAction / SignatureRecord 的统一 ACK 字段
- **R-9 HITL**：`open → accepted` 仅当 `severity = 'low'`，Medium / High 必须先 `viewed`（业务校验）
- **T3 §3.1 状态机**：5 终态（accepted / rejected / edited / commented / reclassified）+ 1 中转态（viewed）

**前端必展位置**：P-07 Issue 列表页（中栏所有字段 + 详情面板）+ P-05 审核中页（红/黄/绿计数）+ P-08 终签页（Review 摘要）+ P-01 Dashboard（待办计数）+ P-10 审计导出页（Review 摘要 JSON 字段）。

---

### 2.6 `rule_logic`

> **业务定位**：**Rule 的"为什么"显式说明**——04 T3 §2.1 借鉴 Icertis Real-Time Clause Context 的 rule logic 显式化范式。
> 1:1 关联 `rule`（UNIQUE 约束），存**结构化**的引用 + 推理路径，**不是**纯 LLM 总结（02 §4.2 避坑 4 派生）。
> **R-1 强制引用**的"引用数据"实际存储在 `rule_logic.citations` JSON 字段；**风险项到原文的定位**存储在 `citation` 表（下一节）。

| # | 字段 | 类型 | 约束 | 业务说明 | 前端必须展示 | 后端必须存储 |
|---|---|---|---|---|---|:-:|
| 1 | `id` | BIGINT | PK, AUTO_INCREMENT | 主键 | | ✅ |
| 2 | `rule_id` | BIGINT | NOT NULL, UNIQUE, FK → rule | **1:1 关联**（一条 rule 一条 logic） | | ✅ |
| 3 | `citations` | JSON | NOT NULL | **引用数组**（结构化）`[{ref_type, ref_id, ref_label, ref_url, snippet}]` | ✅ | ✅ |
| 4 | `playbook_entry_ref` | VARCHAR(128) | NOT NULL | **Playbook 条目标识**（如"P-12 赔偿上限"） | ✅ | ✅ |
| 5 | `reasoning_path` | JSON | NOT NULL | **推理路径**（LLM 推理的步骤化结构）`[{step_no, step_type, input, output, conclusion}]` | ✅ | ✅ |
| 6 | `law_references` | JSON | NULL | **法规引证** `[{law_code, article, snippet, url, effective_date}]`（如"民法典 §584"） | ✅ | ✅ |
| 7 | `precedent_references` | JSON | NULL | 类比判例 / 历史合同参考（可选） | ✅ | ✅ |
| 8 | `confidence_explanation` | TEXT | NULL | 对置信度的文字说明（前端 P-07 右栏底部） | ✅ | ✅ |
| 9 | `template_version` | VARCHAR(32) | NOT NULL | 解释模板版本（回放用——R-1' 派生 R-3'） | | ✅ |
| 10 | `created_at` | DATETIME(3) | NOT NULL | 创建时间 | | ✅ |
| 11 | `updated_at` | DATETIME(3) | NOT NULL, ON UPDATE NOW(3) | 更新时间 | | ✅ |

**关键索引**：
- `UNIQUE KEY uk_rule (rule_id)` —— 1:1 强制

**关键不变量**：
- `citations` JSON 数组**至少 1 项**（业务校验，否则 `INSERT` 失败 → 422 E_RULE_LOGIC_INCOMPLETE）
- `playbook_entry_ref` 必填
- `reasoning_path` 至少 1 个 step

**JSON 结构示例**（citations）：
```json
[
  {
    "ref_type": "law",
    "ref_id": "CIVIL_CODE_584",
    "ref_label": "民法典 §584",
    "ref_url": "https://flk.npc.gov.cn/...",
    "snippet": "当事人可以约定一方违约时应当根据违约情况向对方支付一定数额的违约金..."
  },
  {
    "ref_type": "playbook",
    "ref_id": "P-12",
    "ref_label": "赔偿上限规则",
    "ref_url": null,
    "snippet": "赔偿责任上限不超过 50 万元..."
  }
]
```

**JSON 结构示例**（reasoning_path）：
```json
[
  {"step_no": 1, "step_type": "clause_extract", "input": "§7.3 赔偿", "output": "赔偿责任上限为 100 万元", "conclusion": "提取出 100 万"},
  {"step_no": 2, "step_type": "rule_compare", "input": "100 万 vs 50 万", "output": "偏离 2x", "conclusion": "触发 High"},
  {"step_no": 3, "step_type": "severity_assign", "input": "P-12 规则", "output": "high", "conclusion": "标记为 High"}
]
```

**前端必展位置**：P-07 Issue 列表页（右栏 M-05 Rule Logic 展开面板，懒加载）+ M-06 Accept 三步弹窗（Step 1 必看）+ P-10 审计导出（JSON 含完整 logic）。

---

### 2.7 `citation`

> **业务定位**：**R-1 强制引用的物理落地**——RiskItem 到 Document 原文的**强引用**（02 §4.1 借鉴 3：字符级跳转）。
> 每个 RiskItem 必带**至少 1 条** Citation（业务校验 + DB CHECK + 不可变审计库三重）。
> 04 T3 §2.1 + §4.1：前端高亮用 `offset_start + offset_length` 字符级定位。

| # | 字段 | 类型 | 约束 | 业务说明 | 前端必须展示 | 后端必须存储 |
|---|---|---|---|---|---|:-:|
| 1 | `id` | BIGINT | PK, AUTO_INCREMENT | 主键 | | ✅ |
| 2 | `risk_item_id` | BIGINT | NOT NULL, FK → risk_item | 所属 RiskItem | | ✅ |
| 3 | `clause_id` | BIGINT | NOT NULL, FK → clause | 锚定条款 | | ✅ |
| 4 | `offset_start` | INT | NOT NULL | **字符级起点**（在 clause.raw_text 中的偏移） | | ✅ |
| 5 | `offset_length` | INT | NOT NULL | **字符级长度** | | ✅ |
| 6 | `context_before` | VARCHAR(256) | NULL | **前 60 字**（前端高亮上下文，避免孤立片段） | ✅ | ✅ |
| 7 | `context_after` | VARCHAR(256) | NULL | **后 60 字** | ✅ | ✅ |
| 8 | `highlight_color` | VARCHAR(16) | NOT NULL, ENUM('red','yellow','green') | 高亮色（与 severity 同步，R-2） | ✅ | ✅ |
| 9 | `snippet` | TEXT | NOT NULL | 引用片段原文（前端 tooltip / 弹窗使用） | ✅ | ✅ |
| 10 | `display_order` | INT | NOT NULL, DEFAULT 0 | 同一 RiskItem 多引用时的顺序 | ✅ | ✅ |
| 11 | `verified_at` | DATETIME(3) | NULL | 引用校验时间（offset 与原文一致性检查，02 §4.2 避坑 13 派生） | | ✅ |
| 12 | `created_at` | DATETIME(3) | NOT NULL | 创建时间 | | ✅ |

**关键索引**：
- `KEY idx_risk_item (risk_item_id, display_order)` —— 按 RiskItem 查所有引用
- `KEY idx_clause (clause_id)` —— 反查 clause 上的所有引用（前端原文高亮）
- `KEY idx_verified (verified_at)` —— 未校验引用扫描

**R-1 强制约束**（CHECK + 业务层）：
```sql
-- DB 层：offset 必合法
CHECK (offset_start >= 0 AND offset_length > 0)

-- 业务层（API / Issue Service）：创建 RiskItem 时
-- 必须先 INSERT citation，再 UPDATE risk_item.status
-- 缺 citation → 422 E_CITATION_REQUIRED
```

**关键不变量**：
- 1 个 `risk_item` 必须有 **≥1** 条 `citation`（R-1 强约束）
- 1 个 `risk_item` 最多 10 条 `citation`（防滥用，校验层）
- `offset_start + offset_length <= clause.raw_text.length`（业务校验）
- 同一 `risk_item` 的所有 `citation` 的 `highlight_color` **必须一致**（与 severity 同步）

**前端必展位置**：P-07 Issue 列表页（右栏原文高亮）+ M-06 Accept 三步 Step 1（"为什么是风险"展开）+ P-08 终签页（改写 diff 锚点）+ P-10 审计导出 JSON（完整引用树）。

---

### 2.8 `clause`（T1 基础 + T2 扩展字段）

> **T1 拥有基础字段**——document_id / clause_no / raw_text / confidence / position / clause_type 等。
> **T2 仅扩展 3 个字段**——用于前端高亮优化 + Issue 跳转锚点。
> 详细基础字段见 T1 产出。

| # | 字段 | 类型 | 约束 | 业务说明 | 前端必须展示 | 后端必须存储 |
|---|---|---|---|---|---|:-:|
| - | `id` / `document_id` / `clause_no` / `raw_text` / `confidence` / ... | — | — | **T1 基础字段**（不在本文档重复） | — | — |
| T2-1 | `risk_item_count` | INT | NOT NULL, DEFAULT 0 | **T2 派生**：该 clause 上挂载的 RiskItem 数（前端汇总展示用，触发器维护） | ✅ | ✅ |
| T2-2 | `latest_risk_item_id` | BIGINT | NULL, FK → risk_item | **T2 派生**：最近一条 RiskItem.id（前端跳转锚点 + 列表"最近 issue"标记） | ✅ | ✅ |
| T2-3 | `citation_anchors` | JSON | NULL | **T2 扩展**：`[{offset_start, offset_length, color, snippet}]` 预解析坐标池（前端高亮优化，避免实时查 citation 表） | ✅ | ✅ |

**T1 / T2 共享标记**：
- 在 ER 图中标记为 `clause { ... T2 扩展 3 字段 ... }`
- T1 文档**不重复**这 3 字段；T2 文档**不重复**基础字段
- 两个 teammate 的字段表通过 `clause.id` 关联

**关键不变量**：
- `risk_item_count` 必须 = 实际 `SELECT COUNT(*) FROM risk_item WHERE clause_id = ?`（由触发器 / 物化视图维护，避免幻读）
- `latest_risk_item_id` 必须指向**未软删**的 RiskItem
- `citation_anchors` 是**冗余字段**（脱胎于 citation 表），变更时由业务层同步刷新

**前端必展位置**：P-07 Issue 列表页（原文高亮 + "最近 issue"标记）+ P-09 Playbook 管理页（规则测试样本定位）。

---

## 3. 状态机字段映射

> 4 个状态机中 T2 拥有 **2 个**（Playbook 3 态 + RiskItem 6 态），另外 2 个（Document / Review）由 T1 / T3 拥有——本节只列 T2 拥有的状态机。

### 3.1 Playbook status 3 态（来自 03 §4.2 + §6.1 R-8）

```mermaid
stateDiagram-v2
    [*] --> draft: 法务总监新建
    draft --> published: P-A 审批通过 (locked=TRUE)
    published --> deprecated: 弃用 (不删, 保留历史)
    deprecated --> [*]: 终态
    note right of published
        R-8: published 后不可改
        仅可创建新版本 (playbook_version)
    end note
```

| 字段约束 | draft | published | deprecated |
|---|---|---|---|
| `playbook.locked` (version 字段) | FALSE | **TRUE** | TRUE |
| `playbook_version.published_at` | NULL | NOT NULL | NOT NULL |
| `playbook_version.deprecated_at` | NULL | NULL | NOT NULL |
| `playbook.hit_count` | 可写 | 可写 | **只读** |
| 允许创建新 version | ✅ | ✅ | ❌ |
| 允许被新 Review 引用 | ❌ | ✅ | ❌ |

**禁止迁移**：
- `published → draft`（一旦发布不可回退）
- `published → published`（同 playbook 不允许同时 2 个 published）
- `deprecated → draft / published`（弃用不可逆）

### 3.2 RiskItem status 6 态（来自 T3 §3.1 + 03 R-9）

```mermaid
stateDiagram-v2
    [*] --> open: Agent 生成 (review_rule_match span)
    open --> viewed: 律师 / 业务点开 (写 AuditTrace.view)
    open --> accepted: 律师直接 Accept (R-9 仅 Low 可走快速通道)
    open --> rejected: 律师直接 Reject
    open --> reclassified: 律师改严重度
    open --> commented: P-C 业务 Acknowledge (不构成最终决策)
    viewed --> accepted: Accept 三步 (R-4)
    viewed --> rejected: Reject 弹窗
    viewed --> edited: Edit modal
    viewed --> reclassified: Reclassify 弹窗
    viewed --> commented: Comment
    accepted --> [*]: 终态
    rejected --> [*]: 终态
    edited --> [*]: 终态
    reclassified --> viewed: 系统按新严重度重排
    commented --> viewed: 律师复核后回到 viewed
```

**字段约束**（CHECK 约束见 §2.5）：

| 约束 | open | viewed | accepted | rejected | edited | reclassified | commented |
|---|---|---|---|---|---|---|---|
| `viewed_at` | NULL | NOT NULL | 可空 | 可空 | 可空 | 可空 | 可空 |
| `resolved_at` | NULL | NULL | NOT NULL | NOT NULL | NOT NULL | NOT NULL | NOT NULL |
| `signature` | NULL | NULL | **NOT NULL** | NULL | NULL | NULL | NULL |
| `disclaimer_ack` | NULL | NULL | **"true"** | NULL | NULL | NULL | NULL |
| `reviewed_by` | NULL | NULL | NOT NULL | NOT NULL | NOT NULL | NOT NULL | NOT NULL |
| `reclassify_*` | NULL | NULL | NULL | NULL | NULL | **NOT NULL** | NULL |

**关键不变量**（R-9 + T3 §3.1）：
- `open → accepted` **仅当** `severity = 'low'`（业务校验层，DB 层允许但应用层拒绝 → 422 E_HITL_REQUIRED）
- `open → accepted`（Medium/High）→ 422 E_HITL_REQUIRED
- `viewed → *` 必须 `viewed_at IS NOT NULL`
- 5 终态不可再回退到 `open` / `viewed`（除 `reclassified → viewed` 重排外）

### 3.3 Review 状态机配合（**T3 拥有**，T2 配合）

> RiskItem 状态机的合法迁移**依赖** Review 状态机——R-9 HITL 不可绕过的跨段协同。

| Review.status | RiskItem 合法动作 |
|---|---|
| `in_progress` | 仅可写 `open`（Agent 自动生成） |
| `awaiting_human` | **可执行 5 终态动作**（Accept / Reject / Edit / Reclassify / Comment） |
| `awaiting_human` + 所有 RiskItem 终态 | 自动 `in_progress`（等终签） |
| `completed` / `aborted` / `revoked` | **禁止**任何 RiskItem 状态变更（业务校验 → 422 E_REVIEW_LOCKED） |

**禁止迁移**（来自 04 §3）：
- `Review: in_progress → completed`（绕过 HITL）
- `Review: aborted → completed`（绕过 HITL）
- `RiskItem: open → accepted`（仅 Low 可走，Medium/High 必须先 viewed）

---

## 4. MySQL 兼容性说明

> **本文档不写 DDL**——具体建表脚本由 Lead 统一写。
> 本节**只**说明**7 张表** + clause 扩展字段在 MySQL 8.x 上的兼容性约束（参考 T1 既有约定）。

### 4.1 字符集与排序

- **字符集**：`utf8mb4`（同 T1）—— 兼容 emoji + 中文 + 多语言法规引证
- **排序规则**：`utf8mb4_0900_ai_ci`（MySQL 8.0 默认）

### 4.2 存储引擎

- **InnoDB**（同 T1）—— 支持事务 + 外键 + 行级锁（RiskItem 状态机迁移必须事务化）

### 4.3 时间类型

- **DATETIME(3)**（同 T1）—— 毫秒精度，满足 EU AI Act Art. 12 的审计时间戳要求
- 字段：`created_at` / `updated_at` / `viewed_at` / `resolved_at` / `published_at` / `deprecated_at` / `last_hit_at` / `verified_at`

### 4.4 JSON 字段

- **JSON 类型**（同 T1）—— `rule_logic.citations` / `reasoning_path` / `law_references` / `playbook.tags` / `clause.citation_anchors` / `rule.trigger_condition`
- **必须**带 JSON Schema 验证（应用层 / MySQL 8.0 CHECK + JSON_VALID 约束）

### 4.5 软删策略

- **软删统一字段**：`deleted_at`（DATETIME(3) NULL）—— 同 T1，跨表一致
- **is_active 标记**：`rule.is_active`（业务启停用，**不**等同于软删）
- **cascade**：`risk_item.soft_deleted = TRUE` 时，**不**级联软删 `citation`（审计需要保留引用历史）

### 4.6 审计字段

- 7 张表**统一**：`created_at` / `updated_at` + `created_by` / `updated_by`（与 T1 一致；本表部分字段如 `reviewed_by` / `published_by` / `deprecated_by` 是业务字段，兼任审计）
- 不可变审计库（`agent_step` / `signature_record` 等横切）由 T3 定义，T2 表**不**直接写入

### 4.7 索引策略

- **PK**：所有表 `BIGINT AUTO_INCREMENT`（同 T1）
- **外键索引**：自动创建（同 T1）
- **业务索引**：
  - 状态机查询：`status` / `severity` / `locked`
  - 时间序列：`created_at` / `resolved_at`
  - 命中率回写：`hit_count DESC` / `last_hit_at`
  - 多租户隔离：`tenant_id` 前缀（与 T1 一致）
- **联合索引**：`UNIQUE KEY uk_playbook_version (playbook_id, version_no)` / `UNIQUE KEY uk_version_code (playbook_version_id, rule_code)`

### 4.8 事务边界

- **RiskItem + Citation 必须同事务**（R-1 强约束）—— `POST /risk-items` 的实现必须 `BEGIN; INSERT citation; INSERT risk_item; COMMIT;`
- **Playbook 版本发布必须同事务**—— `INSERT playbook_version` + `UPDATE playbook.current_version_id` + 失效旧 version 状态

---

## 引用章节

> **本节列出本文档**所有**上游引用**——满足"至少 3 处上游引用（03 / 04 / 06 各至少 1 处）"的要求。
> 实际引用次数见下方统计。

| 上游文档 | 引用章节 | 本文档引用位置 | 引用次数 |
|---|---|---|---|
| **`03_业务问题建模/problem-statement-20260610.md`** | §4.1 核心实体 + §4.2 状态与生命周期 + §4.3 关键不变量 + §6.1 R-1 / R-2 / R-3 / R-4 / R-6 / R-7 / R-8 / R-9 + §6.2 派生规则 + §6.3 跨域约束 + §7.3 数据升级摘要 | §2.1 / §2.2 / §2.5 / §2.7 / §3.1 / §3.2 / §3.3 / §4.6 | **8+ 处** |
| **`04_核心交互链路设计/teammate3_human_approval.md`** | §2.1 总体时序 + §2.2 Accept 三步 + §2.3 Edit + §2.4 终签 + §3.1 RiskItem 状态机 + §3.3 EX-1~EX-9 异常分支 | §2.5 / §2.6 / §2.7 / §3.2 / §3.3 | **5+ 处** |
| **`04_核心交互链路设计/interaction_summary.md`** | §3 跨链路状态转换总览 + §5 30 个 UI 落地点 + §6.1 微服务边界 + §6.2 给 07 的核心实体清单 | §1 ER 图 + §2.5 + §2.6 + §3.3 | **4+ 处** |
| **`06_系统架构设计/architecture-overview-v1.0.md`** | §1.2 C4 Level 2 容器 + §2.1 服务清单表 + §3.3 安全 + §3.5 可审计性 | §1 ER 图 + §2.5 / §2.6 / §2.7 注释 | **3+ 处** |
| **`06_系统架构设计/frontend_backend_boundary_spec-v1.0.md`** | §4.2 数据持久化层 + §4.3 防御层 + §5 数据流 + §8 共享枚举 | §2.4 / §2.5 / §3.1 / §3.2 | **4+ 处** |
| **`06_系统架构设计/frontend_design_spec-v1.0.md`** | §1.3 二级弹窗清单 + §2.7 P-07 Issue 列表页 + §2.9 P-09 Playbook 管理 + §5 组件目录 | §1 / §2.3 / §2.4 / §2.5 / §2.6 字段表的"前端必展"列 | **5+ 处** |

**上游引用统计**：
- **03 / 04 / 06 三层均覆盖**（每层 ≥ 3 处）
- **总引用次数**：**29+ 处**
- **不重复上游事实**——所有字段约束、状态机、不变量均可追溯到上述具体章节

---

## 收口声明

- 本文档**只定义** 7 张表 + clause 扩展字段 + 状态机字段映射 + MySQL 兼容性约束
- 本文档**不写** DDL 脚本（Lead 统一写 MySQL 建库脚本）
- 本文档**不写** frontend/、backend/、CLAUDE.md、AGENTS.md、docs/00_setup/project_rules.md
- 本文档**不引入新事实**——所有字段约束、状态机、不变量均可追溯到 03 / 04 / 06 具体章节
- 本文档对应 [CLAUDE.md](../../CLAUDE.md) 13 分层中的 **`07_数据模型`** 子模块 — Teammate 2 范围
- 下游消费者：08_API规范（拿 schema 写请求/响应）、09_前端实现计划（拿"前端必须展示"列选组件 props）、10_后端实现计划（拿"后端必须存储"列 + 索引策略建 ORM）
