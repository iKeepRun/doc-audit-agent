---
title: 数据模型 — 人机交互 + 审计 + 用户
role: Teammate 3 / 数据建模师
generated_at: 2026-06-10
version: 1.0
scope: 6 张表（reviewer / review / review_action / signature_record / audit_trace / agent_step）
upstream:
  - ../../03_业务问题建模/problem-statement-20260610.md §4.2 §6.1
  - ../../04_核心交互链路设计/teammate3_human_approval.md
  - ../../04_核心交互链路设计/interaction_summary.md T3 §3.1 §3.2
  - ../../06_系统架构设计/adr-0001-langchain-hitl-workflow-v1.0.md §4.3 §4.4 §4.5
  - ../../06_系统架构设计/architecture-overview-v1.0.md §2.1 §3.5
  - ../../04_核心交互链路设计/langchain_hitl_arch-v1.0.md C-1~C-8
out_of_scope:
  - 上传 / 任务状态表（Teammate 1 范围）
  - 审核规则 / 风险项 / 引用表（Teammate 2 范围）
  - 完整 DDL 脚本（Lead 统一写）
---

# 数据模型 — 人机交互 + 审计 + 用户

> **文档定位**：本文件定义 doc-audit-agent 在"人机交互 + 审计 + 用户"三个维度的 6 张核心表，
> 全部服务于 [03 §4.2](../../03_业务问题建模/problem-statement-20260610.md) 的 Review / RiskItem 状态机 +
> 03 §6.1 的 R-3 / R-4 / R-6 / R-8 / R-9 业务不变量 + [06 adr-0001 §4.3](../../06_系统架构设计/adr-0001-langchain-hitl-workflow-v1.0.md) 的
> LangGraph `thread_id` 映射 + AU-1 不可变日志。
>
> **范围声明**：
> - **包含**：reviewer / review / review_action / signature_record / audit_trace / agent_step
> - **不含**：document / document_upload / security_scan_report / parse_attempt（T1 范围）、
>   risk_item / citation / rule / playbook（T2 范围）
> - **不含**：完整 MySQL DDL（Lead 统一收口）

---

## 1. ER 图（Mermaid）

```mermaid
erDiagram
    %% ===== T1 / T2 范围（只展示本表用到的外键，结构在 T1/T2 文件中定义）=====
    DOCUMENT["document (T1)"] ||--o{ REVIEW : "1:N"
    PLAYBOOK_VERSION["playbook_version (T2)"] ||--o{ REVIEW : "1:N (R-8 锁)"
    RISK_ITEM["risk_item (T2)"] ||--o{ REVIEW_ACTION : "1:N"
    REVIEWER ||--o{ REVIEW : "1:N (current_reviewer_id)"
    REVIEWER ||--o{ REVIEW_ACTION : "1:N (reviewer_id)"
    REVIEWER ||--o{ SIGNATURE_RECORD : "1:N (reviewer_id)"

    %% ===== 本文件 6 张表的完整关系 =====
    REVIEW ||--o{ REVIEW_ACTION : "1:N"
    REVIEW ||--|| AUDIT_TRACE : "1:1 (root trace)"
    AUDIT_TRACE ||--o{ AGENT_STEP : "1:N (span tree)"
    REVIEW ||--o{ SIGNATURE_RECORD : "1:N (可多律师会签 EX-3)"

    %% ===== 表定义（精简）=====
    REVIEWER {
        string reviewer_id PK
        string persona_role "p_a / p_b / p_c / p_d"
        string display_name
        string email
        string status
    }

    REVIEW {
        string review_id PK
        string document_id FK
        string playbook_version_id FK "R-8 锁"
        string status "5 态"
        string current_reviewer_id FK
        string thread_id "R-9 必填 (LangGraph)"
        timestamp sla_expires_at
    }

    REVIEW_ACTION {
        string review_action_id PK
        string review_id FK
        string risk_item_id FK
        string reviewer_id FK
        string type "5 动作"
        string signature "R-4 必填"
        boolean disclaimer_ack "R-6 必填"
        timestamp undo_window_expires_at "30s 撤销窗"
        string reverted_from FK
    }

    SIGNATURE_RECORD {
        string signature_id PK
        string review_id FK
        string reviewer_id FK
        string method "platform_digital / third_party_ca"
        text signature_blob
        string hash_of_document "EX-9 必填"
        timestamp timestamp
        boolean disclaimer_ack
    }

    AUDIT_TRACE {
        string trace_id PK
        string review_id FK
        string root_trace_id
        string type "review / sign / undo / reclassify"
        string status
        int span_count
    }

    AGENT_STEP {
        string step_id PK
        string trace_id FK
        string step_type "11 枚举"
        string model_version "AU-4 必填"
        int latency_ms "AU-4 必填"
        int token_count "AU-4 必填"
        string langsmith_trace_id "R-3 LangSmith 映射"
        timestamp started_at
        timestamp ended_at
        string status
        string error_code
    }
```

**ER 关系说明**：
- `review` 通过 `document_id` 引用 T1 的 `document` 表（不在本文件定义）；通过 `playbook_version_id`
  引用 T2 的 `playbook_version` 表（**R-8 锁版本**：Review 创建时锁定，运行中不切换）
- `audit_trace` 是 Review 的"根 span"；`agent_step` 是 AuditTrace 的"子 span"——形成完整 span tree
- `review_action.reverted_from` 是自引用 FK（指向被撤销的 review_action_id），用于 EX-2 撤销链

---

## 2. 表 schema 详情

> **字段标注规则**：每张表的字段表**必含 2 列标红**——
> - **🔴 前端必须展示**（FE Display）：该字段需要在 04 已落地的页面上渲染
> - **🔴 后端必须存储**（BE Store）：该字段必须在数据库列上持久化（不可为瞬时计算）
>
> 标注格式：`<字段名> [FE🟥/BE🟥/FE🟥+BE🟥/—]`

### 2.1 reviewer（用户/审核员）

**业务定位**：系统中的人类用户；承载 03 §2.3 的 4 类 Persona（P-A / P-B / P-C / P-D）
+ 04 T3 §1 三条平行旅程的责任人字段。

| 字段 | 类型 | 必填 | 索引 | 标注 | 含义 / 约束 |
|---|---|---|---|---|---|
| `reviewer_id` | VARCHAR(64) | ✅ | PK | — | 全局唯一；UUID v7 |
| `persona_role` | ENUM('p_a','p_b','p_c','p_d') | ✅ | IDX | FE🟥 + BE🟥 | 03 §2.3 四类角色；前端顶部菜单按角色显示入口；后端 RBAC 基础 |
| `display_name` | VARCHAR(128) | ✅ | — | FE🟥 + BE🟥 | 显示名（如"张律师"）；出现在 P-07 顶部、Issue 列表决策人列、终签页 |
| `email` | VARCHAR(255) | ✅ | UNIQUE | BE🟥 | 唯一索引；通知服务寻址（04 §6.1 Notification Service） |
| `role` | VARCHAR(64) | ✅ | — | BE🟥 | 业务岗（如"senior_counsel" / "paralegal" / "compliance_auditor"）；可与 persona_role 1:N |
| `status` | ENUM('active','suspended','offboarded') | ✅ | IDX | FE🟥 + BE🟥 | FE：UI 灰显停用账号；BE：登录校验前置 |
| `tenant_id` | VARCHAR(64) | ✅ | IDX | BE🟥 | 多租户隔离（06 §1.1 C4 Context） |
| `created_at` | TIMESTAMP | ✅ | — | FE🟥 | 审计导出时显示（UC-6） |
| `updated_at` | TIMESTAMP | ✅ | — | — | 自动维护 |

**关键约束**：
- **persona_role 必须 4 选 1**（ENUM）—— 与 03 §2.3 严格对齐，**不**支持自定义角色
- `email` 全局唯一（UNIQUE 索引）—— 一人多租户场景必须用 `tenant_id + email` 联合唯一
- `status='offboarded'` 后**不可逆**（offboarded 是终态）—— 保护审计责任链（03 R-3）

---

### 2.2 review（**含 thread_id 必填 R-9**）

**业务定位**：一次完整的审核会话；03 §4.1 概念词典定义为"聚合根"。
本表是 HITL 编排的中枢——通过 `thread_id` 与 LangGraph checkpointer 双向锚定。

| 字段 | 类型 | 必填 | 索引 | 标注 | 含义 / 约束 |
|---|---|---|---|---|---|
| `review_id` | VARCHAR(64) | ✅ | PK | — | 全局唯一；UUID v7 |
| `document_id` | VARCHAR(64) | ✅ | FK + IDX | — | → T1 `document.id`；T1 范围，不在本文件展开 |
| `playbook_version_id` | VARCHAR(64) | ✅ | FK + IDX | FE🟥 + BE🟥 | → T2 `playbook_version.id`；**R-8 锁**：Review 创建时锁定，**运行中不切换**（04 T3 §3.3 EX-8 异常分支即围绕此字段） |
| `status` | ENUM('in_progress','awaiting_human','completed','aborted','revoked') | ✅ | IDX | FE🟥 + BE🟥 | **5 态枚举**（与 03 §4.2 Review 状态机严格对齐，**不**包含 `created`，初始即 `in_progress`） |
| `current_reviewer_id` | VARCHAR(64) | ⚠️ 条件必填 | IDX | FE🟥 + BE🟥 | 条件必填：`status='awaiting_human'` 时必填；`status='completed'/'aborted'/'revoked'` 时允许为 NULL（责任已转移 / 已终止） |
| `thread_id` | VARCHAR(128) | ✅ | UNIQUE | BE🟥 | **R-9 HITL 不可绕过**：必填；模板 `"review-{review_id}"`（06 adr-0001 §4.3.1） |
| `sla_expires_at` | TIMESTAMP | ⚠️ 条件必填 | IDX | FE🟥 + BE🟥 | 条件必填：`status='awaiting_human'` 时必填（律师 24h 提醒 / 48h aborted）；其他状态允许 NULL |
| `tenant_id` | VARCHAR(64) | ✅ | IDX | BE🟥 | 多租户隔离 |
| `created_at` | TIMESTAMP | ✅ | IDX | FE🟥 | UC-6 审计导出显示 |
| `updated_at` | TIMESTAMP | ✅ | — | — | 状态机变更时自动维护 |
| `completed_at` | TIMESTAMP | ❌ | — | FE🟥 | 终签完成时间；UC-6 显示 + 监管审计 |
| `abort_reason` | VARCHAR(64) | ⚠️ 条件必填 | — | FE🟥 | 条件必填：`status='aborted'` 时必填（律师超时 / 用户撤回 / Agent 失败）；其他状态 NULL |

**关键约束**：

| 约束 ID | 规则 | 来源 |
|---|---|---|
| **C-REV-1** | `thread_id` 全表 UNIQUE 索引，**NULL 不允许**（`NOT NULL`） | 04 C-8 + 06 adr-0001 §4.3.1 |
| **C-REV-2** | `status='awaiting_human'` 时 `current_reviewer_id` 与 `sla_expires_at` 必须同时非空 | 03 §4.2 + 04 T3 §3.2 |
| **C-REV-3** | `status='completed'` 时 `completed_at` 必填且 `current_reviewer_id` 可保留（责任追溯） | 03 §6.1 R-3 |
| **C-REV-4** | `status='aborted'` 时 `abort_reason` 必填；枚举值：`lawyer_offline_24h_48h` / `agent_failed` / `user_cancelled` / `tenant_offboarded` | 04 T3 §3.3 EX-1 + T2 E-1~E-9 |
| **C-REV-5** | **禁止迁移**：`in_progress → completed`（绕过 HITL） / `aborted → completed`（绕过 HITL） | 03 R-9 / 04 T2 §3.1 禁止迁移清单 |
| **C-REV-6** | `playbook_version_id` 创建后**不可改**（R-8 锁） | 03 R-8 / R-8' |
| **C-REV-7** | `thread_id` 格式必须匹配正则 `^review-[a-zA-Z0-9_-]{1,64}$` | 06 adr-0001 §4.3.1 模板化 |

**前端展示位置**（04 T3 已落地）：
- P-07 Issue 列表页底栏徽标："Playbook v3.2 (锁版本)"（对应 `playbook_version_id`）
- P-07 底部 SLA 倒计时："HIGH 剩 22h 触发 aborted"（对应 `sla_expires_at`）
- 04 T3 §3.3 EX-8 异常分支：`playbook_version_id` 显示橙色"已用 v3.2，新版 v4.0 已发布"

---

### 2.3 review_action（**含 signature + disclaimer_ack 必填 R-4/R-6**）

**业务定位**：律师 / 业务人员对 RiskItem 的处置（Accept / Edit / Reject / Comment / Reclassify）；
与 04 T3 §3.1 RiskItem 状态机的 5 种终态一一对应。
本表是"决策落地"的不可变凭证——**写后不改**（R-3 派生 R-3'）。

| 字段 | 类型 | 必填 | 索引 | 标注 | 含义 / 约束 |
|---|---|---|---|---|---|
| `review_action_id` | VARCHAR(64) | ✅ | PK | — | 全局唯一；UUID v7 |
| `review_id` | VARCHAR(64) | ✅ | FK + IDX | — | → `review.review_id` |
| `risk_item_id` | VARCHAR(64) | ✅ | FK + IDX | — | → T2 `risk_item.id`；本表是 RiskItem 状态机迁移的事件流 |
| `reviewer_id` | VARCHAR(64) | ✅ | FK + IDX | FE🟥 + BE🟥 | 操作人；前端 AuditTrace 树显示责任人 |
| `type` | ENUM('accept','edit','reject','comment','reclassify') | ✅ | IDX | FE🟥 + BE🟥 | **5 动作枚举**（严格对齐 04 T3 §3.1 + 06 adr-0001 §4.2.1 决策类型映射） |
| `signature` | VARCHAR(512) | ✅ | — | FE🟥 + BE🟥 | **R-4 强制**：律师姓 + 短句（如"张律师 / 我确认接受该风险"）；`type IN ('accept','edit','reject')` 时必填；`type='comment'` 时允许占位符 `'n/a'`，`type='reclassify'` 时必填（理由 ≥ 10 字） |
| `disclaimer_ack` | BOOLEAN | ✅ | — | FE🟥 + BE🟥 | **R-6 强制**：AI 责任豁免声明 ACK；`type IN ('accept','edit','reject')` 时**必须为 true**（CHECK 约束）；其他类型允许 false |
| `undo_window_expires_at` | TIMESTAMP | ⚠️ 条件必填 | IDX | FE🟥 | 条件必填：`type IN ('accept','edit','reject')` 时必填；`now() < undo_window_expires_at` 时前端"撤销"按钮可见；`type='comment'/'reclassify'` 时 NULL（不可撤销，EX-2 异常分支即围绕此字段） |
| `reverted_from` | VARCHAR(64) | ❌ | FK | BE🟥 | 自引用：本字段非空表示"这是撤销动作"，指向被撤销的 `review_action_id`（EX-2 撤销链） |
| `payload_json` | JSON | ⚠️ 条件必填 | — | FE🟥 + BE🟥 | 条件必填：`type='edit'` 时存 `{editedText, annotation, diffHash}`；`type='reject'` 时存 `{reason}`；`type='reclassify'` 时存 `{oldSeverity, newSeverity, reason}`；`type='comment'` 时存 `{text}`；`type='accept'` 时允许空 `{}` |
| `rule_logic_snapshot_hash` | CHAR(64) | ⚠️ 条件必填 | IDX | BE🟥 | 条件必填：`type='accept'` 时必填；存当时 `rule_logic` 的 SHA-256（用于 R-1 强引用的不可变快照） |
| `tenant_id` | VARCHAR(64) | ✅ | IDX | BE🟥 | 多租户隔离 |
| `created_at` | TIMESTAMP | ✅ | IDX | FE🟥 | 04 T3 §2.2 Step 3 显示"ts: 2026-06-10T14:32:11+08:00" |

**关键约束**：

| 约束 ID | 规则 | 来源 |
|---|---|---|
| **C-ACT-1** | `type IN ('accept','edit','reject')` → `signature != '' AND signature != 'n/a' AND disclaimer_ack = true` | 03 R-4 + 03 R-6 |
| **C-ACT-2** | `type='accept'` → `rule_logic_snapshot_hash` 必填 | 03 R-1 强引用 |
| **C-ACT-3** | `type='reclassify'` → `payload_json.newSeverity` 必填，且与 `payload_json.reason.length >= 10`（校验层） | 04 T3 §3.1 "Reclassify 弹窗" |
| **C-ACT-4** | **append-only**（写后不改） | 03 R-3 + AU-1 不可变日志 |
| **C-ACT-5** | `reverted_from` 非空时，**必须有新的一行** `reverted_from IS NULL AND type='comment' AND payload_json.text` 含"已撤销"说明（撤销 = 新增 comment，**不**修改原行） | 03 R-3' 派生（"修正"通过 append correction） |
| **C-ACT-6** | 同一 `(review_id, risk_item_id)` 只能有**一条** `type='accept'`（UNIQUE 索引 + WHERE type='accept'） | 03 R-9：Accept 是终态决策 |
| **C-ACT-7** | `undo_window_expires_at` 默认值 = `created_at + INTERVAL 30 SECOND` | 04 T3 §3.3 EX-2 |

**前端展示位置**：
- 04 T3 §2.2 Step 3 完成态：显示"type: accept / reviewer: 张律师 (P-B) / ts: 2026-06-10T14:32:11+08:00 / ruleLogicSnapshot: hash 0xab12... / AuditTrace: written to span a-93f2..."
- 04 T3 §4.2 Step 2 输入框：律师签名 + 确认短句
- Issue 列表返回后：该 issue 标绿/黄/红/灰（按 type 对应 RiskItem 终态）

---

### 2.4 signature_record（**含 hash_of_document 必填 EX-9**）

**业务定位**：终签凭证（数字签 + 时间戳 + AI 责任声明 ACK）；
与 04 T3 §2.4 终签时序 + §4.3 终签页 + EX-3 多律师会签异常分支对齐。
**关键防御**：`hash_of_document` 与上传时一致——防"签 A 文档封 B 文档"（EX-9 防御）。

| 字段 | 类型 | 必填 | 索引 | 标注 | 含义 / 约束 |
|---|---|---|---|---|---|
| `signature_id` | VARCHAR(64) | ✅ | PK | — | 全局唯一；UUID v7 |
| `review_id` | VARCHAR(64) | ✅ | FK + IDX | — | → `review.review_id` |
| `reviewer_id` | VARCHAR(64) | ✅ | FK + IDX | FE🟥 + BE🟥 | 签字人；EX-3 多律师会签场景下可多行 |
| `method` | ENUM('platform_digital','third_party_ca') | ✅ | — | FE🟥 + BE🟥 | 04 T3 §4.3 "签字方式 3 选 1"中的 2 种 MVP 实现（手写扫描留 P1） |
| `signature_blob` | TEXT | ✅ | — | BE🟥 | 签名数据；`method='platform_digital'` 时存签名值哈希；`method='third_party_ca'` 时存 CA 返回的 signature_id + 时间戳 |
| `hash_of_document` | CHAR(64) | ✅ | UNIQUE per (review_id, reviewer_id) | BE🟥 | **EX-9 防御**：SHA-256；**必须与上传时计算的 `document.content_hash` 一致**；不一致时 Sign Service 拒绝（04 T3 §2.4 时序：`SignSvc → 校验: 文档 hash 与上传时一致`） |
| `hash_of_risk_items` | CHAR(64) | ✅ | — | BE🟥 | Review 终签时所有 RiskItem 终态的快照哈希（防"先签后改 issue"） |
| `timestamp` | TIMESTAMP | ✅ | IDX | FE🟥 | 签字时间（带时区，Asia/Shanghai） |
| `disclaimer_ack` | BOOLEAN | ✅ | — | FE🟥 + BE🟥 | **R-6 强制**：AI 责任豁免声明 ACK；必须为 true（CHECK 约束） |
| `tenant_id` | VARCHAR(64) | ✅ | IDX | BE🟥 | 多租户隔离 |
| `created_at` | TIMESTAMP | ✅ | IDX | FE🟥 | UC-6 审计导出显示 |

**关键约束**：

| 约束 ID | 规则 | 来源 |
|---|---|---|
| **C-SIG-1** | `hash_of_document` 与 `document.content_hash` 必须一致（Sign Service 校验） | 04 T3 §2.4 / EX-9 防御 |
| **C-SIG-2** | `disclaimer_ack = true`（CHECK 约束） | 03 R-6 |
| **C-SIG-3** | **append-only** | 03 R-3 + AU-1 |
| **C-SIG-4** | 同一 `(review_id, reviewer_id)` 只能有一条（UNIQUE 索引）—— 防"双签"；多律师会签用**不同 reviewer_id**（EX-3） | 04 T3 §4.3 "已点击即写 AuditTrace（防双签）" |
| **C-SIG-5** | `method='third_party_ca'` 时 `signature_blob` 必须含 CA 返回的 `ca_signature_id` + `ca_timestamp`（结构化 JSON） | 06 §1.1 C4 CA 集成 |

**前端展示位置**（04 T3 §4.3 终签页）：
- "文档 hash: 0xab12cd34... (与上传时一致 ✓)"——`hash_of_document` + 校验状态
- "预期时间戳: 系统将以 [Asia/Shanghai] 时区记录"——`timestamp`
- "签字方式: ⦿ 平台数字签  ◯ 第三方 CA (法大大 / e签宝)"——`method`
- 两个必勾 checkbox → `disclaimer_ack`

---

### 2.5 audit_trace（**append-only AU-1**）

**业务定位**：Review 的"根 trace"——标识一次审核的完整轨迹；
每个 `audit_trace` 行**关联 N 个 agent_step**（span tree）。
物理上**不可修改**（AU-1 不可变日志）。

| 字段 | 类型 | 必填 | 索引 | 标注 | 含义 / 约束 |
|---|---|---|---|---|---|
| `trace_id` | VARCHAR(64) | ✅ | PK | — | 全局唯一；UUID v7 |
| `review_id` | VARCHAR(64) | ✅ | FK + UNIQUE | — | → `review.review_id`；**1:1 关系**（一个 Review 一个根 trace） |
| `root_trace_id` | VARCHAR(64) | ⚠️ 条件必填 | IDX | BE🟥 | 条件必填：本表自引用（子 trace 场景）；MVP 通常等于 `trace_id`（根）；预留扩展给 06 §4.2.3 subgraph 嵌套（批量审子图根 trace） |
| `type` | ENUM('review','sign','undo','reclassify') | ✅ | IDX | FE🟥 + BE🟥 | 4 类型：review（主审核）/ sign（终签事件）/ undo（撤销事件，对应 EX-2）/ reclassify（重分类事件，对应 EX-5） |
| `status` | ENUM('in_progress','completed','failed') | ✅ | IDX | FE🟥 + BE🟥 | 与 review.status 同步；终签后 = 'completed' |
| `span_count` | INT | ✅ | — | FE🟥 + BE🟥 | 关联的 `agent_step` 总数；LangSmith 风格 trace 树渲染时用（04 T2 §4.1 已借鉴 LangSmith Details view） |
| `langsmith_root_run_id` | VARCHAR(64) | ❌ | IDX | BE🟥 | LangSmith 根 run 映射；**R-3 必留**——后端审计 / 监管导出时使用（前端不展示） |
| `tenant_id` | VARCHAR(64) | ✅ | IDX | BE🟥 | 多租户隔离 |
| `created_at` | TIMESTAMP | ✅ | IDX | FE🟥 | UC-6 审计导出 |
| `ended_at` | TIMESTAMP | ❌ | — | FE🟥 | status != 'in_progress' 时必填 |

**关键约束**：

| 约束 ID | 规则 | 来源 |
|---|---|---|
| **C-AUD-1** | **append-only**（物理上仅 INSERT，无 UPDATE / DELETE 权限） | 06 §3.5 AU-1 |
| **C-AUD-2** | `review_id` UNIQUE——一个 Review 一个根 trace | 03 §4.1 AuditTrace 实体定义 |
| **C-AUD-3** | `status='completed'` 时 `ended_at` 必填 | 03 R-3 |
| **C-AUD-4** | `langsmith_root_run_id` 非空时，必须在 LangSmith 中可查（外部一致性校验在 10 阶段实现） | 06 adr-0001 §4.5.3 |

**前端展示位置**：
- 04 T3 §4.3 终签页"Agent 步骤: parse(2) → review(5) → redline(3) → cite(8)"——`span_count` 聚合
- 04 T3 §4.3 "查看完整 AuditTrace"按钮 → 跳 LangSmith 风格 trace 树（按 `agent_step` 渲染）
- P-05 顶部 trace 摘要（`type` + `status`）

---

### 2.6 agent_step（**含 modelVersion + latencyMs + tokenCount + trace_id**）

**业务定位**：AuditTrace 的一个节点；对应 1 次 LLM call / tool run / 决策点。
每个 `agent_step` 对应 1-2 个 LangSmith span（06 adr-0001 §4.5.3）——`langsmith_trace_id` 字段
是两者间的桥梁。

| 字段 | 类型 | 必填 | 索引 | 标注 | 含义 / 约束 |
|---|---|---|---|---|---|
| `step_id` | VARCHAR(64) | ✅ | PK | — | 全局唯一；UUID v7 |
| `trace_id` | VARCHAR(64) | ✅ | FK + IDX | — | → `audit_trace.trace_id`（span tree 的父节点） |
| `step_type` | ENUM('parse_ocr','parse_segment','parse_table','parse_meta','review_rule_match','review_risk_score','redline','cite','verdict','safety_violation','rescore') | ✅ | IDX | FE🟥 + BE🟥 | **11 枚举**（来自 06 §3.5 AU-7：parse 4 步 + review 2 步 + redline + cite + verdict + safety_violation + rescore） |
| `model_version` | VARCHAR(64) | ✅ | — | BE🟥 | **AU-4 强制**：LLM 模型版本号（如 `claude-sonnet-4.5` / `gpt-5`）；前端不展示（仅后端 / 运维用） |
| `latency_ms` | INT | ✅ | — | BE🟥 | **AU-4 强制**：该步骤端到端耗时（毫秒）；前端不展示 |
| `token_count` | INT | ✅ | — | BE🟥 | **AU-4 强制**：输入 + 输出总 token 数；前端不展示 |
| `langsmith_trace_id` | VARCHAR(64) | ✅ | UNIQUE per (trace_id, step_type) | BE🟥 | **R-3 必留**：LangSmith span 映射（06 adr-0001 §4.5.3："每个 AgentStep 实体 = 1-2 个 LangSmith span；任一缺失都视为违反 R-3"） |
| `started_at` | TIMESTAMP | ✅ | IDX | FE🟥 | 步骤开始时间；前端 trace 时间线显示 |
| `ended_at` | TIMESTAMP | ⚠️ 条件必填 | IDX | FE🟥 | 条件必填：`status='success'/'failed'` 时必填；`status='running'` 时 NULL |
| `status` | ENUM('running','success','failed') | ✅ | IDX | FE🟥 + BE🟥 | 步骤状态；前端步骤时间线显示 |
| `error_code` | VARCHAR(64) | ⚠️ 条件必填 | — | FE🟥 | 条件必填：`status='failed'` 时必填（如 `E_LLM_TIMEOUT` / `E_TOOL_FAILED`） |
| `payload_json` | JSON | ❌ | — | BE🟥 | 步骤输入 / 输出快照（结构化，详情由 10 阶段定义） |
| `tenant_id` | VARCHAR(64) | ✅ | IDX | BE🟥 | 多租户隔离 |
| `created_at` | TIMESTAMP | ✅ | IDX | — | 入库时间 |

**关键约束**：

| 约束 ID | 规则 | 来源 |
|---|---|---|
| **C-STEP-1** | **append-only** | 06 §3.5 AU-1 |
| **C-STEP-2** | `model_version != ''` / `latency_ms >= 0` / `token_count >= 0`（CHECK 约束） | 06 §3.5 AU-4 |
| **C-STEP-3** | `langsmith_trace_id != ''`（NOT NULL） | 06 adr-0001 §4.5.3 / 03 R-3 |
| **C-STEP-4** | `status='success'/'failed'` → `ended_at` 必填；`status='running'` → `ended_at IS NULL` | 自然约束 |
| **C-STEP-5** | `status='failed'` → `error_code` 必填（映射 T2 §3.2 错误码表 30+ 种） | 04 T2 §3.2 |
| **C-STEP-6** | `step_type='safety_violation'` 时，AuditTrace 必须含**对应对话上下文快照**（payload_json 必含原文 + 检测结果） | 04 T3 §3.3 EX-7 |
| **C-STEP-7** | 同一 `(trace_id, step_type)` 只能有一条 `status='running'`（防重入）；终态可多条（如重试） | AU-2 强制 |

**前端展示位置**：
- 04 T2 §4.1 审核中页面"步骤时间线 + LLM call 可下钻"——`step_type` + `started_at` + `status` 渲染
- P-05 顶部 trace 摘要（按 step_type 聚合）
- 前端**不**展示 `model_version` / `latency_ms` / `token_count`——这些仅后端 / 运维 + 监管导出 JSON 用
  （04 langchain_hitl_arch §5.2 已显式标注"前端不展示"）

---

## 3. 状态机字段映射

### 3.1 Review status 5 态

| 状态值 | 触发迁移 | 下一允许状态 | 来源 |
|---|---|---|---|
| `in_progress` | 创建 / T1 parsed 文档传入 | `awaiting_human` / `aborted` / `revoked` | 03 §4.2 |
| `awaiting_human` | Agent 触发 HITL（High 风险 → LangGraph `interrupt()`） | `in_progress`（决策完成）/ `aborted`（48h 超时） | 06 adr-0001 §4.3.3 |
| `completed` | P-A 终签成功 | （终态） | 04 T3 §3.2 |
| `aborted` | 律师 48h 离线 / Agent 失败 / 用户取消 | （终态） | 04 T3 §3.3 EX-1 / T2 E-1~E-9 |
| `revoked` | 客户中途撤回 | （终态） | 03 §5.1 异常分支 |

**禁止迁移**：
- `in_progress → completed`（绕过 HITL，违反 03 R-9）
- `aborted → completed`（绕过 HITL，违反 03 R-9）
- `completed → *`（终态后**不可**改；只能 append correction 记录，03 R-3'）

### 3.2 ReviewAction type 5 态

| type 值 | 对应 LangChain 决策类型 | 对应 RiskItem 终态 | 必填字段 | 来源 |
|---|---|---|---|---|
| `accept` | `approve` | `accepted` | signature + disclaimer_ack + rule_logic_snapshot_hash | 04 T3 §3.1 + 06 adr-0001 §4.2.1 |
| `edit` | `edit` | `edited` | signature + disclaimer_ack + payload_json.{editedText, diffHash, annotation} | 同上 |
| `reject` | `reject` | `rejected` | signature + disclaimer_ack + payload_json.reason | 同上 |
| `comment` | `respond` | `commented` | payload_json.text；signature 允许 `'n/a'`；disclaimer_ack 允许 false | 同上（Comment 不构成最终决策） |
| `reclassify` | **不经 interrupt** | `reclassified`（再回到 `viewed`） | signature（理由 ≥ 10 字）+ payload_json.{oldSeverity, newSeverity, reason} | 04 T3 §3.1 "Reclassify 弹窗" |

### 3.3 AuditTrace 不可变约束（AU-1）

| 维度 | 约束 | 来源 |
|---|---|---|
| **物理层** | DB role 权限分离：`agent_step_writer` / `audit_trace_writer` 角色仅授予 `INSERT` / `SELECT`；无 `UPDATE` / `DELETE` 权限 | 06 §3.5 AU-1 |
| **触发器** | BEFORE UPDATE / BEFORE DELETE 触发器抛异常 `E_AUDIT_IMMUTABLE` | 同上 |
| **应用层** | ORM / Repository 层无 `update()` / `delete()` 方法（Code Review 强制） | 03 R-3 |
| **纠错路径** | "修正"通过 append 新一行（`type='undo'` 或新 `review_action`）；**不**修改原行 | 03 R-3' |

### 3.4 AgentStep step_type 11 枚举

| step_type | 触发节点 | 来自 Agent | 来源 |
|---|---|---|---|
| `parse_ocr` | 解析 Agent 第 1 步 | Parse Agent | 06 §3.5 AU-7 |
| `parse_segment` | 解析 Agent 第 2 步 | Parse Agent | 同上 |
| `parse_table` | 解析 Agent 第 3 步 | Parse Agent | 同上 |
| `parse_meta` | 解析 Agent 第 4 步 | Parse Agent | 同上 |
| `review_rule_match` | 审查 Agent 规则匹配 | Review Agent | 同上 |
| `review_risk_score` | 审查 Agent 风险打分 | Review Agent | 同上 |
| `redline` | 修订 Agent diff 视图 | Redline Agent | 同上 |
| `cite` | 引用 Agent Rule Logic | Cite Agent | 同上 |
| `verdict` | 终签 Agent 终态判定 | Verdict Agent | 同上 |
| `safety_violation` | Prompt Injection 检测 | Security Gate | 04 T3 §3.3 EX-7 |
| `rescore` | Edit 后 Agent 二次评分 | Review Agent | 04 T3 §3.3 EX-6 |

---

## 4. MySQL 兼容性说明

> 本文件不写完整 DDL 脚本（Lead 统一收口）。本节只标注与 T1 / T2 对齐的 MySQL 兼容要点 + 本表新增的物理约束。

### 4.1 通用约定（与 T1 / T2 一致）

| 维度 | 约定 | 来源 |
|---|---|---|
| **字符集** | `utf8mb4` + `utf8mb4_unicode_ci` | 项目基线 |
| **存储引擎** | `InnoDB`（事务 + 外键） | 项目基线 |
| **时间字段** | `TIMESTAMP(3)`（毫秒精度）；带时区 `Asia/Shanghai` | 项目基线 |
| **ID 生成** | `UUID v7`（CHAR(36) 存字符串 / BINARY(16) 存二进制，本表用 VARCHAR(64) 兼容历史） | 项目基线 |
| **JSON 字段** | `JSON` 类型（MySQL 5.7+）；GIN 等价索引用 `JSON_EXTRACT` 函数索引 | 项目基线 |
| **租户隔离** | 复合索引 `(tenant_id, ...)` 始终为前缀 | 06 §1.1 C4 多租户 |

### 4.2 append-only 物理约束（**本表新增**）

> 与 T1 / T2 的"普通表"不同，本文件的 `audit_trace` / `agent_step` / `review_action` / `signature_record` 是**不可变日志**。
> 物理约束由 Lead 在最终 DDL 脚本中统一施加。

**约束 1：DB role 权限分离**

```sql
-- 仅授予 INSERT + SELECT；无 UPDATE / DELETE
-- 此处为示意，具体 DDL 由 Lead 收口
GRANT INSERT, SELECT ON doc_audit.audit_trace TO 'app_writer'@'%';
GRANT INSERT, SELECT ON doc_audit.agent_step TO 'app_writer'@'%';
GRANT INSERT, SELECT ON doc_audit.review_action TO 'app_writer'@'%';
GRANT INSERT, SELECT ON doc_audit.signature_record TO 'app_writer'@'%';
-- 显式拒绝
REVOKE UPDATE, DELETE ON doc_audit.audit_trace FROM 'app_writer'@'%';
REVOKE UPDATE, DELETE ON doc_audit.agent_step FROM 'app_writer'@'%';
REVOKE UPDATE, DELETE ON doc_audit.review_action FROM 'app_writer'@'%';
REVOKE UPDATE, DELETE ON doc_audit.signature_record FROM 'app_writer'@'%';
```

**约束 2：BEFORE UPDATE / BEFORE DELETE 触发器拦截**

```sql
-- 示意：审计表触发器抛异常
DELIMITER //
CREATE TRIGGER audit_trace_no_update BEFORE UPDATE ON audit_trace
FOR EACH ROW BEGIN
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'E_AUDIT_IMMUTABLE: audit_trace is append-only';
END//
DELIMITER ;
-- agent_step / review_action / signature_record 同理
```

**约束 3：应用层 Repository 无 update / delete 方法**（Code Review 强制）

### 4.3 索引建议（Lead 收口时确认）

| 表 | 索引 | 用途 |
|---|---|---|
| `review` | UNIQUE(`thread_id`) | R-9 必填；LangGraph checkpointer 寻址 |
| `review` | IDX(`status`, `sla_expires_at`) | 律师超时 cron 扫描 `awaiting_human` |
| `review` | IDX(`document_id`, `status`) | UC-6 导出"该文档的审核历史" |
| `review_action` | IDX(`review_id`, `risk_item_id`, `created_at`) | Issue 列表 + RiskItem 状态机迁移事件流 |
| `review_action` | UNIQUE(`review_id`, `risk_item_id`, `type`) WHERE type='accept' | C-ACT-6 防止重复 Accept |
| `signature_record` | UNIQUE(`review_id`, `reviewer_id`) | C-SIG-4 防双签 |
| `signature_record` | IDX(`hash_of_document`) | EX-9 防御；快速校验"是否签过同一 hash 的文档" |
| `audit_trace` | UNIQUE(`review_id`) | C-AUD-2 1:1 关系 |
| `audit_trace` | IDX(`tenant_id`, `status`, `created_at`) | UC-6 导出"tenant 在某时段的审核清单" |
| `agent_step` | IDX(`trace_id`, `step_type`, `started_at`) | LangSmith 风格 trace 树渲染（按 step_type 聚合） |
| `agent_step` | UNIQUE(`trace_id`, `step_type`) WHERE status='running' | C-STEP-7 防重入 |

---

## 引用章节

### 上游文档（必引）

| 引用 | 章节 | 用于 |
|---|---|---|
| [03 业务问题建模](../../03_业务问题建模/problem-statement-20260610.md) | §4.1 概念词典（Review / ReviewAction / AuditTrace / AgentStep） | 表实体定义来源 |
| [03 业务问题建模](../../03_业务问题建模/problem-statement-20260610.md) | §4.2 Review 状态机（5 态） | review.status 枚举 |
| [03 业务问题建模](../../03_业务问题建模/problem-statement-20260610.md) | §6.1 R-3 必留 AuditTrace | audit_trace / agent_step 不可变约束 |
| [03 业务问题建模](../../03_业务问题建模/problem-statement-20260610.md) | §6.1 R-4 Accept 三步 | review_action.signature 必填 |
| [03 业务问题建模](../../03_业务问题建模/problem-statement-20260610.md) | §6.1 R-6 签章责任红线 | review_action.disclaimer_ack + signature_record.disclaimer_ack |
| [03 业务问题建模](../../03_业务问题建模/problem-statement-20260610.md) | §6.1 R-8 Playbook 版本只读 | review.playbook_version_id 锁 |
| [03 业务问题建模](../../03_业务问题建模/problem-statement-20260610.md) | §6.1 R-9 HITL 不可绕过 | review.thread_id 必填 + 状态机禁止迁移 |
| [04 核心交互链路 / interaction_summary](../../04_核心交互链路设计/interaction_summary.md) | T3 §3.1 RiskItem 状态机 + §3.2 Review 状态机 | review_action.type 5 态 + review.status 5 态 |
| [04 核心交互链路 / interaction_summary](../../04_核心交互链路设计/interaction_summary.md) | §6.1 给 07 的核心实体清单 | 本表 + T1/T2 表的关系 |
| [04 核心交互链路 / teammate3_human_approval](../../04_核心交互链路设计/teammate3_human_approval.md) | §2.2 Accept 三步时序 | review_action.signature + disclaimer_ack 必填 |
| [04 核心交互链路 / teammate3_human_approval](../../04_核心交互链路设计/teammate3_human_approval.md) | §2.4 终签时序 | signature_record.hash_of_document 校验（EX-9） |
| [04 核心交互链路 / teammate3_human_approval](../../04_核心交互链路设计/teammate3_human_approval.md) | §3.1 RiskItem 状态机 | review_action.type 与 RiskItem 状态映射 |
| [04 核心交互链路 / teammate3_human_approval](../../04_核心交互链路设计/teammate3_human_approval.md) | §3.3 EX-1 至 EX-9 异常分支 | review.abort_reason 枚举 + signature_record 多律师会签 |
| [04 核心交互链路 / langchain_hitl_arch](../../04_核心交互链路设计/langchain_hitl_arch-v1.0.md) | C-1 至 C-8 8 条前端硬约束 | thread_id 必填 + 跨会话恢复 |
| [06 架构 / adr-0001 HITL](../../06_系统架构设计/adr-0001-langchain-hitl-workflow-v1.0.md) | §4.3.1 顶层 thread_id 映射 | review.thread_id 模板 `"review-{review_id}"` |
| [06 架构 / adr-0001 HITL](../../06_系统架构设计/adr-0001-langchain-hitl-workflow-v1.0.md) | §4.4.2 PostgresSaver 集成 | 跨会话恢复持久化 |
| [06 架构 / adr-0001 HITL](../../06_系统架构设计/adr-0001-langchain-hitl-workflow-v1.0.md) | §4.5.2 Trace 元数据 | agent_step.modelVersion / latencyMs / tokenCount |
| [06 架构 / adr-0001 HITL](../../06_系统架构设计/adr-0001-langchain-hitl-workflow-v1.0.md) | §4.5.3 trace 与 AuditTrace 关系 | agent_step.langsmith_trace_id 必填（R-3） |
| [06 架构 / architecture-overview](../../06_系统架构设计/architecture-overview-v1.0.md) | §2.1 服务清单（9 号 Sign Service / 5 号 Trace Logger） | signature_record + audit_trace / agent_step 物理落点 |
| [06 架构 / architecture-overview](../../06_系统架构设计/architecture-overview-v1.0.md) | §3.5 AU-1 不可变日志 | audit_trace / agent_step 物理 append-only 约束 |
| [06 架构 / architecture-overview](../../06_系统架构设计/architecture-overview-v1.0.md) | §3.5 AU-2 AgentStep 强制 | agent_step 缺 span → 500 E_TRACE_WRITE_FAILED |
| [06 架构 / architecture-overview](../../06_系统架构设计/architecture-overview-v1.0.md) | §3.5 AU-3 ReviewAction 强制 | review_action 7 种 ReviewActionType 必落（本表 5 种 + signature + ACK） |
| [06 架构 / architecture-overview](../../06_系统架构设计/architecture-overview-v1.0.md) | §3.5 AU-4 模型元数据 | agent_step.modelVersion / latencyMs / tokenCount 字段非空 + CHECK |
| [06 架构 / architecture-overview](../../06_系统架构设计/architecture-overview-v1.0.md) | §3.5 AU-7 多 Agent 可追溯 | agent_step.step_type 11 枚举 |

### 下游消费者

| 消费者 | 拿什么 |
|---|---|
| **08_API规范** | 6 张表的字段名 + 必填规则 + 校验规则（写 endpoint request/response schema） |
| **09_前端实现计划** | 每表的 🔴 FE 标注字段（决定组件 props / state shape） |
| **10_后端实现计划** | 每表的 🔴 BE 标注字段（决定 ORM 模型 / 仓储接口） + 不可变日志的物理实现 |
| **11_联调** | 跨表外键 + 跨表事务边界 |

---

## 收口声明

- 本文档**不引入新事实**——6 张表的所有字段、枚举、约束均可追溯到 03 / 04 / 06 的具体章节。
- 本文档**不写完整 DDL**——仅在 §4 给出 MySQL 兼容性说明 + 索引建议；完整 DDL 由 Lead 收口。
- 本文档**不写 T1 / T2 范围的表**——`document` / `risk_item` / `citation` / `playbook_version` 等仅以 FK 形式引用。
- 本文档对应 [CLAUDE.md](../../CLAUDE.md) 13 分层中的 **`07_数据模型` 子模块 — 人机交互 / 审计 / 用户维度**。
- 收口自检：6 张表 + 1 张 ER 图 + 4 块结构（ER / schema / 状态机 / MySQL 兼容）——全部完成。
