---
title: 数据模型 - 文档上传 + 任务状态
role: Teammate 1 / 数据建模师
generated_at: 2026-06-10
version: 1.0
scope: 9 张表（document / document_upload / security_scan_report / clause 基础 / parse_attempt / review_queue / batch / export_task / notification）
upstream: 03 §4.2 §6.1 §7.3 + 04 §6.1 + 06 architecture §2.1 + boundary §5 §8
---

# 数据模型 - 文档上传 + 任务状态

> **文档定位**：本文件定义 `doc-audit-agent` 系统 9 张核心表的字段、约束、关系与状态机映射，**专责"文档上传 + 任务状态"领域**。
> **不负责**范围：审核/风险/引用模型（Teammate 2 范围）、人机交互/审计/签章模型（Teammate 3 范围）、MySQL DDL（Lead 统一写）。
> **范围声明**：不修改 `frontend/` / `backend/` / `CLAUDE.md` / `AGENTS.md` / `docs/00_setup/project_rules.md` / `docs/07_数据模型/index.md`；不写 `docs/06_系统架构设计/data_model_spec-v1.0.md`（Lead 活）。

---

## 0. 阅读路径

| 读者 | 关注章节 |
|---|---|
| 后端实现 | §2 全部 + §3 + §4 |
| API 规范 | §2.1 ~ §2.9 的「字段表」 + §3 状态机 |
| 前端实现 | 各表的 **前端必须展示** 列 + §1 ER 图 |
| 架构 / Lead | §1 ER + §3 状态机 + §4 兼容性 |

---

## 1. ER 图（Mermaid）

```mermaid
erDiagram
    %% ============ T1 范围 9 表 ============
    document ||--o{ document_upload : "id (FK)"
    document ||--|| security_scan_report : "document_id (FK, 1:1)"
    document ||--o{ parse_attempt : "document_id (FK, 1:N)"
    document ||--o{ clause : "document_id (FK, 1:N, 基础)"
    document }o--|| review_queue : "queued as (FK, 多:1)"
    review_queue }o--o{ document : "aggregates (M:N)"
    batch ||--o{ review_queue : "batch_id (FK, 1:N)"
    batch ||--o{ document : "covers (FK, 1:N)"
    document ||--o{ export_task : "document_id (FK, 1:N)"
    notification }o--o{ document : "refers (M:N, polymorphic)"
    notification }o--o{ review_queue : "refers (M:N, polymorphic)"

    document {
        bigint id PK
        string status "5+3 态"
        string sha256 "UNIQUE"
        bigint uploaded_by FK
        bigint playbook_version_id FK "nullable"
        int page_count
        decimal confidence_avg
    }
    document_upload {
        bigint id PK
        bigint document_id FK
        string type "5 枚举"
        bigint uploaded_by FK
        json entry_meta
        datetime created_at
    }
    security_scan_report {
        bigint id PK
        bigint document_id FK
        string r7_result "enum"
        string virus_result "enum"
        string threat_hash "UNIQUE, 不存原文"
        string scanner_version
    }
    clause {
        bigint id PK
        bigint document_id FK
        int page_num
        int offset_start
        int offset_end
        decimal confidence
        string text_excerpt
    }
    parse_attempt {
        bigint id PK
        bigint document_id FK
        int attempt_no
        string step1_status
        string step2_status
        string step3_status
        string step4_status
        int step1_ms
        int step2_ms
        int step3_ms
        int step4_ms
    }
    review_queue {
        bigint id PK
        bigint review_id "UNIQUE, 业务外键"
        int position
        int priority
        datetime enqueued_at
        string status "enum"
    }
    batch {
        bigint id PK
        int total
        int completed
        int partial
        int failed
        bigint owner_id FK
        string status "enum"
    }
    export_task {
        bigint id PK
        bigint document_id FK
        string format "4 选 4 枚举"
        string status "5 态"
        string file_url
        datetime expires_at
    }
    notification {
        bigint id PK
        string type "5 种"
        bigint recipient_id FK
        json payload
        datetime read_at
        string status "enum"
    }
```

**ER 关键观察**：
- `document` 是 T1 范围的**聚合根**——所有其他表（除 `notification`）都挂在它下面。
- `security_scan_report` 与 `document` 是 **1:1**（一份文档最多一份扫描报告）—— 见 03 §6.1 R-7。
- `clause` 是 T1 范围**只定义基础字段**（page_num / offset / confidence / text_excerpt），T2 会扩展挂 Citation / RiskItem 关联——见 §2.4 注释。
- `review_queue` 是 **business-side 视角** 的"待审 Review 队列"实体（来自 04 §6.1 + boundary spec §8.1 业务对象），与 T2 主导的 `Review` 实体**有别**：本表只管"队列位置 / 优先级 / 入队时间"，不持有 Review 状态机（状态机由 T2 范围 Review 聚合根持有）。
- `notification` 与 `document` / `review_queue` 是**多态引用**——见 §2.9 注释。

---

## 2. 表 schema 详情

> **字段表列说明**：
> - **标红 1（前端必须展示）**：必须在某个页面（前端设计规范的 P-01~P-12 + M-01~M-09）展示。
> - **标红 2（后端必须存储）**：必须有物理列存于主库 / 不可变审计库，由后端落库。
> - **NEED** 标记：列首 `**前端**` / `**后端**` 标红。
> - 不在前端直接展示但后端必须有的字段（如内部 ID 关联）也属「后端必须存储」。

### 2.1 `document`（文档聚合根）

> **上游引用**：03 §4.2 状态机（Document 5 态 + 3 终态扩展）、03 §4.1 核心实体、03 §6.1 R-7 命中入 `injection_detected` 终态、04 §6.1 S1 Upload Service 产出、06 architecture §2.1 S1。
> **T1 范围**：5 态（pending / parsing / parsed / reviewing / completed）+ 3 终态（rejected / injection_detected / quarantined / cancelled）。
> **T2 / T3 扩展位**：`playbook_version_id`（FK 由 S11 Playbook Service 持有）、`confidence_avg`（T2 写、T3 用）。

| 字段 | 类型 | 长度 | 默认 | 必填 | 注释 | **前端必须展示** | **后端必须存储** |
|---|---|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | 20 | AUTO_INC | ✓ | 主键 | | **后端** |
| `status` | ENUM | — | `pending` | ✓ | 5+3 态（见 §3.1） | **前端**（状态徽标 P-03/04/05/07） | **后端** |
| `sha256` | CHAR | 64 | — | ✓ | 文件指纹（S1 计算）；**UNIQUE** | **前端**（FooterTrace / 历史去重 P-11） | **后端** |
| `original_filename` | VARCHAR | 512 | — | ✓ | 原始文件名 | **前端**（P-03/04/05/07/11 标题） | **后端** |
| `mime_type` | VARCHAR | 128 | — | ✓ | MIME（application/pdf 等） | **前端**（P-04 批量列表） | **后端** |
| `byte_size` | BIGINT UNSIGNED | 20 | — | ✓ | 字节数 | **前端**（P-04 批量列表） | **后端** |
| `page_count` | INT UNSIGNED | — | NULL | ✗ | 解析后回填（T1 step2 产物） | **前端**（P-03 stepper / P-11 历史） | **后端** |
| `uploaded_by` | BIGINT UNSIGNED | 20 | — | ✓ | FK → `reviewer.id`（T3 持有），本表只存 ID | **前端**（P-11 列表"上传人"列） | **后端** |
| `playbook_version_id` | BIGINT UNSIGNED | 20 | NULL | ✗ | FK → T3 范围 `playbook_version.id`；NULL = 仅解析不审核 | **前端**（FooterTrace / P-07 底部版本锁） | **后端** |
| `confidence_avg` | DECIMAL | (4,3) | NULL | ✗ | 解析/审核 4 步平均置信度（0.000~1.000） | **前端**（P-02 上传后 / P-04 OCR 置信度列） | **后端** |
| `object_key` | VARCHAR | 512 | — | ✓ | 对象存储 key（合同原文物理位置） | | **后端** |
| `language` | CHAR | 8 | `zh-CN` | ✗ | BCP-47；MVP 限定 zh / en | | **后端** |
| `opt_in_train` | TINYINT(1) | — | 0 | ✓ | 03 R-5 opt-out 默认（boundary §4.3） | **前端**（P-02 复选框） | **后端** |
| `opt_in_train_approver_id` | BIGINT UNSIGNED | 20 | NULL | ✗ | opt-in=true 时必填（法务总监 ID） | | **后端** |
| `is_deleted` | TINYINT(1) | — | 0 | ✓ | 软删标记 | | **后端** |
| `deleted_at` | DATETIME(3) | — | NULL | ✗ | 软删时间 | | **后端** |
| `created_at` | DATETIME(3) | — | NOW(3) | ✓ | 创建时间 | **前端**（P-11 历史时间） | **后端** |
| `updated_at` | DATETIME(3) | — | NOW(3) ON UPDATE | ✓ | 更新时间 | | **后端** |

**主键 / 外键 / 索引 / CHECK 约束**：

| 项目 | 详情 |
|---|---|
| **PRIMARY KEY** | `id` |
| **UNIQUE** | `uk_sha256` (`sha256`) — 防重复上传；sha256 命中 → 复用旧 Document |
| **FOREIGN KEY** | `uploaded_by` → `reviewer.id`（T3 持有，逻辑外键）<br>`playbook_version_id` → `playbook_version.id`（T3 持有，逻辑外键） |
| **INDEX** | `idx_status_created` (`status`, `created_at` DESC) — P-04 批量查询 / Dashboard 待办<br>`idx_uploaded_by` (`uploaded_by`, `created_at` DESC) — P-11 我的上传<br>`idx_playbook` (`playbook_version_id`) — Playbook 命中率 |
| **CHECK** | `chk_status_enum` CHECK (`status` IN ('pending','parsing','parsed','reviewing','completed','rejected','injection_detected','quarantined','cancelled'))<br>`chk_confidence_range` CHECK (`confidence_avg` IS NULL OR (`confidence_avg` >= 0 AND `confidence_avg` <= 1))<br>`chk_optin_approver` CHECK (`opt_in_train` = 0 OR `opt_in_train_approver_id` IS NOT NULL`) — 03 R-5' |
| **软删** | `is_deleted` + `deleted_at`；删除时同时记录 `AuditTrace`（R-3） |

**状态机约束**（来自 04 §3 跨链路状态机合并图）：
- 允许迁移：`pending → parsing` / `parsing → parsed` / `parsing → parsing_failed` / `parsing → cancelled` / `parsed → reviewing` / `parsing_failed → pending`（重试）/ 终态不可迁出
- **禁止迁移**：`pending → parsed`（跳过解析）/ `parsed → parsing`（已解析不能重入）

---

### 2.2 `document_upload`（上传入口记录）

> **上游引用**：04 §6.1 上传 5 入口（拖拽 / 点击 / 邮件 / API / Word 插件）、04 §6.1 I-11 R-7 Injection 入口、boundary spec §8.5 `DocumentUploadType` 枚举、06 architecture §2.1 S1 Upload Service。
> **T1 范围**：type 枚举 5 种 + 入口元数据（来源 IP / 客户端 UA / email message-id / API key id / Word 插件版本）。

| 字段 | 类型 | 长度 | 默认 | 必填 | 注释 | **前端必须展示** | **后端必须存储** |
|---|---|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | 20 | AUTO_INC | ✓ | 主键 | | **后端** |
| `document_id` | BIGINT UNSIGNED | 20 | — | ✓ | FK → `document.id` | | **后端** |
| `type` | ENUM | — | — | ✓ | 5 入口枚举（见 §3.2） | **前端**（P-11 历史"来源"列 / P-12 通知） | **后端** |
| `uploaded_by` | BIGINT UNSIGNED | 20 | — | ✓ | FK → `reviewer.id` | **前端**（P-11 "上传人"列） | **后端** |
| `entry_meta` | JSON | — | NULL | ✗ | 入口元数据（见下） | | **后端** |
| `client_ip` | VARCHAR | 45 | NULL | ✗ | IPv4/IPv6（API 入口必填；email 入口 = SMTP 客户端） | | **后端** |
| `user_agent` | VARCHAR | 512 | NULL | ✗ | 浏览器 / 插件 UA | | **后端** |
| `email_message_id` | VARCHAR | 255 | NULL | ✗ | type=email 时必填 | | **后端** |
| `api_key_id` | BIGINT UNSIGNED | 20 | NULL | ✗ | type=api 时必填（来自 09 鉴权表） | | **后端** |
| `word_addin_version` | VARCHAR | 32 | NULL | ✗ | type=word_addin 时必填 | | **后端** |
| `created_at` | DATETIME(3) | — | NOW(3) | ✓ | 入库时间 | **前端**（P-11 时间） | **后端** |

**`entry_meta` JSON 结构**（type-specific）：

| type | 推荐字段 |
|---|---|
| `drag` / `click` | `{ "browser": "Chrome 126", "os": "macOS 14.5", "screen": "2560x1440" }` |
| `email` | `{ "from": "a@corp.com", "to": "audit@corp.com", "subject": "MSA v3", "attachments": 1 }` |
| `api` | `{ "endpoint": "POST /v1/documents", "request_id": "req-xxx", "client_app": "CLM-X 2.1" }` |
| `word_addin` | `{ "doc_title": "MSA v3", "addin_version": "1.4.2", "word_version": "16.0" }` |

**主键 / 外键 / 索引 / CHECK 约束**：

| 项目 | 详情 |
|---|---|
| **PRIMARY KEY** | `id` |
| **FOREIGN KEY** | `document_id` → `document.id`（CASCADE ON DELETE，逻辑外键）<br>`uploaded_by` → `reviewer.id`（T3 持有）<br>`api_key_id` → `api_key.id`（09 鉴权范围） |
| **INDEX** | `idx_doc` (`document_id`)<br>`idx_uploader_created` (`uploaded_by`, `created_at` DESC) — P-11 "我最近上传"<br>`idx_type_created` (`type`, `created_at` DESC) — 入口统计 |
| **CHECK** | `chk_type_enum` CHECK (`type` IN ('drag','click','email','api','word_addin'))<br>`chk_email_msgid` CHECK (`type` <> 'email' OR `email_message_id` IS NOT NULL`)<br>`chk_api_key` CHECK (`type` <> 'api' OR `api_key_id` IS NOT NULL`)<br>`chk_word_version` CHECK (`type` <> 'word_addin' OR `word_addin_version` IS NOT NULL`) |
| **不可变** | 一旦创建不可 UPDATE（写后只读，R-3 派生）—— DB role 限制 |

---

### 2.3 `security_scan_report`（安全扫描报告）

> **上游引用**：03 §6.1 R-7（"命中只存 hash 不存原文"——01 §4.5.3 + 02 §4.3 P0 防御）、04 §6.1 S2 Security Gate、06 architecture §3.3 R-7 落点、boundary spec §3.2 R-7 真防御。
> **T1 范围**：R-7 Prompt Injection + 病毒扫描结果。**只存 hash 不存原文**是硬约束（03 §6.1 R-7）。

| 字段 | 类型 | 长度 | 默认 | 必填 | 注释 | **前端必须展示** | **后端必须存储** |
|---|---|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | 20 | AUTO_INC | ✓ | 主键 | | **后端** |
| `document_id` | BIGINT UNSIGNED | 20 | — | ✓ | FK → `document.id`；**UNIQUE**（1:1） | | **后端** |
| `r7_result` | ENUM | — | — | ✓ | 4 态（见 §3.3） | **前端**（M-01 警告 / P-04 状态色 / P-12 通知摘要） | **后端** |
| `virus_result` | ENUM | — | `clean` | ✓ | 4 态（见 §3.3） | **前端**（P-04 / M-01） | **后端** |
| `threat_hash` | CHAR | 64 | NULL | ✗ | 命中特征 hash（SHA-256 of 触发片段指纹）—— **不存原文**（R-7） | | **后端** |
| `threat_category` | VARCHAR | 64 | NULL | ✗ | 命中类别（jailbreak / prompt_injection / malware_sign） | **前端**（M-01 警告文案） | **后端** |
| `scanner_version` | VARCHAR | 32 | — | ✓ | R-7 扫描器版本 | **前端**（审计导出 trace 元数据） | **后端** |
| `scan_started_at` | DATETIME(3) | — | — | ✓ | 扫描起始 | | **后端** |
| `scan_completed_at` | DATETIME(3) | — | — | ✓ | 扫描完成 | **前端**（P-03 stepper 时长） | **后端** |
| `scan_latency_ms` | INT UNSIGNED | — | — | ✓ | 扫描耗时 | | **后端** |
| `raw_signal_hash` | CHAR | 64 | NULL | ✗ | 原始信号摘要 hash（用于复盘）—— **不存原文** | | **后端** |
| `created_at` | DATETIME(3) | — | NOW(3) | ✓ | 落库时间 | | **后端** |

**主键 / 外键 / 索引 / CHECK 约束**：

| 项目 | 详情 |
|---|---|
| **PRIMARY KEY** | `id` |
| **UNIQUE** | `uk_document_id` (`document_id`) — 1:1 |
| **FOREIGN KEY** | `document_id` → `document.id`（CASCADE，逻辑外键） |
| **INDEX** | `idx_r7_result` (`r7_result`, `created_at` DESC) — 命中统计 / 监管导出<br>`idx_threat_hash` (`threat_hash`) — 命中去重 / 黑名单 |
| **CHECK** | `chk_r7_enum` CHECK (`r7_result` IN ('clean','suspicious','injection_detected','timeout'))<br>`chk_virus_enum` CHECK (`virus_result` IN ('clean','suspicious','quarantined','timeout'))<br>`chk_threat_no_raw` —— **应用层**校验：禁止任何 TEXT/BLOB 字段存原文（DDL 由 Lead 保证） |
| **不可变** | append-only，03 R-3 + R-7 双约束 |

**物理约束注释**：
- 表中**无 TEXT / BLOB / MEDIUMTEXT 字段**——只存 hash，不存原文（03 R-7 硬约束）
- `threat_hash` 索引用于跨文档黑名单去重（同一威胁指纹二次上传 → 直接拒绝）

---

### 2.4 `clause`（条款 — 基础字段）

> **上游引用**：03 §4.1 核心实体 Clause（"Document 的最小可标注单元"）、03 §6.2 R-1' 派生、04 §6.1 Parse Agent 4 步 step2 段落产物、boundary spec §5.3 OCR 置信度。
> **T1 范围**：**基础字段**（page_num / offset_start / offset_end / confidence / text_excerpt）。T2 会**扩展**挂 Citation / RiskItem 关联 / RiskType 分类——本表预留字段 + T2 自己加列，不冲突。

| 字段 | 类型 | 长度 | 默认 | 必填 | 注释 | **前端必须展示** | **后端必须存储** |
|---|---|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | 20 | AUTO_INC | ✓ | 主键 | | **后端** |
| `document_id` | BIGINT UNSIGNED | 20 | — | ✓ | FK → `document.id` | | **后端** |
| `clause_index` | INT UNSIGNED | — | — | ✓ | 文档内序号（1-based） | **前端**（P-07 列表"章节"列） | **后端** |
| `page_num` | INT UNSIGNED | — | NULL | ✗ | 所在页码（OCR 后回填） | **前端**（P-07 高亮跳转 / 引用页码） | **后端** |
| `offset_start` | INT UNSIGNED | — | — | ✓ | 字符级起始偏移 | | **后端** |
| `offset_end` | INT UNSIGNED | — | — | ✓ | 字符级结束偏移 | | **后端** |
| `text_excerpt` | VARCHAR | 1024 | — | ✓ | 条款摘要（≤ 1024 字符，全文存对象存储） | **前端**（P-07 列表项摘要） | **后端** |
| `confidence` | DECIMAL | (4,3) | — | ✓ | 解析置信度 0.000~1.000（02 §4.2 避坑 7） | **前端**（P-04 OCR 置信度列 / ConfidenceBadge） | **后端** |
| `clause_type` | VARCHAR | 64 | NULL | ✗ | 条款类型（heading / body / table_cell / signature_block）—— T1 step2 段落切分产物 | **前端**（P-07 列表图标） | **后端** |
| `language` | CHAR | 8 | `zh-CN` | ✗ | BCP-47 | | **后端** |
| `parse_attempt_id` | BIGINT UNSIGNED | 20 | — | ✓ | FK → `parse_attempt.id`（标识哪次解析产物；T1 重试 → 新 ParseAttempt，旧 Clause 通过 is_current 软失效） | | **后端** |
| `is_current` | TINYINT(1) | — | 1 | ✓ | 当前有效标记（重试时旧 Clause 标 0） | | **后端** |
| `created_at` | DATETIME(3) | — | NOW(3) | ✓ | 解析时间 | | **后端** |

**T2 扩展位**（T2 后续会加，本表**预留**但不创建）：
- `clause.citation_id`（FK → T2 `citation.id`）—— T2 范围
- `clause.risk_item_id`（FK → T2 `risk_item.id`，nullable）—— T2 范围
- `clause.normalized_text_hash` —— T2 范围

> 本表**不预先**创建这些列，避免 T1 / T2 命名冲突。T2 在自己 spec 中 ALTER。

**主键 / 外键 / 索引 / CHECK 约束**：

| 项目 | 详情 |
|---|---|
| **PRIMARY KEY** | `id` |
| **FOREIGN KEY** | `document_id` → `document.id`<br>`parse_attempt_id` → `parse_attempt.id` |
| **UNIQUE** | `uk_doc_attempt_index` (`document_id`, `parse_attempt_id`, `clause_index`) — 同次解析不重号 |
| **INDEX** | `idx_doc_current` (`document_id`, `is_current`) — P-07 列表查 "document 下当前有效的条款"<br>`idx_confidence_low` (`document_id`, `confidence`) — 低置信度强制二次确认（02 §4.2 避坑 7）<br>`idx_offset` (`document_id`, `offset_start`, `offset_end`) — 字符级定位 |
| **CHECK** | `chk_offset_range` CHECK (`offset_start` < `offset_end`)<br>`chk_confidence_range` CHECK (`confidence` >= 0 AND `confidence` <= 1)<br>`chk_offset_nonneg` CHECK (`offset_start` >= 0 AND `offset_end` >= 0) |

---

### 2.5 `parse_attempt`（解析尝试）

> **上游引用**：04 §6.1 S3 Parse Agent 4 步（OCR / 段落 / 表格 / 元数据）、04 §A.5 重试语义（"同一 fileRef + 新 ParseAttempt"）、boundary spec §5.3 stepper 数据源。
> **T1 范围**：4 步状态 + 4 步耗时。**重试创建新 ParseAttempt，不创建新 Document**（04 T1 §A.5 明确）。

| 字段 | 类型 | 长度 | 默认 | 必填 | 注释 | **前端必须展示** | **后端必须存储** |
|---|---|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | 20 | AUTO_INC | ✓ | 主键 | | **后端** |
| `document_id` | BIGINT UNSIGNED | 20 | — | ✓ | FK → `document.id` | | **后端** |
| `attempt_no` | INT UNSIGNED | — | 1 | ✓ | 1-based 重试序号 | **前端**（P-03 stepper "第 N 次"） | **后端** |
| `step1_status` | ENUM | — | `pending` | ✓ | OCR 状态（4 态，见 §3.4） | **前端**（P-03 stepper step 1） | **后端** |
| `step2_status` | ENUM | — | `pending` | ✓ | 段落切分 | **前端**（P-03 stepper step 2） | **后端** |
| `step3_status` | ENUM | — | `pending` | ✓ | 表格抽取 | **前端**（P-03 stepper step 3） | **后端** |
| `step4_status` | ENUM | — | `pending` | ✓ | 元数据 | **前端**（P-03 stepper step 4） | **后端** |
| `step1_ms` | INT UNSIGNED | — | NULL | ✗ | step1 耗时（毫秒） | **前端**（P-03 stepper 时长） | **后端** |
| `step2_ms` | INT UNSIGNED | — | NULL | ✗ | step2 耗时 | **前端**（P-03） | **后端** |
| `step3_ms` | INT UNSIGNED | — | NULL | ✗ | step3 耗时 | **前端**（P-03） | **后端** |
| `step4_ms` | INT UNSIGNED | — | NULL | ✗ | step4 耗时 | **前端**（P-03） | **后端** |
| `total_ms` | INT UNSIGNED | — | NULL | ✗ | 4 步总耗时 | **前端**（P-03 整体进度 / P-11 历史） | **后端** |
| `trigger_reason` | ENUM | — | `initial` | ✓ | 触发原因：initial / retry / manual | **前端**（P-04 失败行 hover） | **后端** |
| `error_code` | VARCHAR | 64 | NULL | ✗ | 失败时记录（来自 04 §6.3 T1 12 种错误码） | **前端**（P-04 失败行 / P-12 通知） | **后端** |
| `error_detail` | VARCHAR | 1024 | NULL | ✗ | 失败详情（白话） | **前端**（M-04 单份失败详情） | **后端** |
| `started_at` | DATETIME(3) | — | — | ✓ | 解析开始 | **前端**（P-03 / P-11） | **后端** |
| `completed_at` | DATETIME(3) | — | NULL | ✗ | 解析完成 | **前端**（P-03） | **后端** |
| `created_at` | DATETIME(3) | — | NOW(3) | ✓ | 记录创建 | | **后端** |

**主键 / 外键 / 索引 / CHECK 约束**：

| 项目 | 详情 |
|---|---|
| **PRIMARY KEY** | `id` |
| **FOREIGN KEY** | `document_id` → `document.id`（CASCADE） |
| **UNIQUE** | `uk_doc_attempt` (`document_id`, `attempt_no`) — 同文档 attempt_no 唯一 |
| **INDEX** | `idx_doc_started` (`document_id`, `started_at` DESC) — 取最新一次 attempt<br>`idx_error_code` (`error_code`, `created_at` DESC) — 错误码统计 |
| **CHECK** | `chk_step_status_enum` 4 个 CHECK 分别约束 step1~4 ∈ ('pending','running','succeeded','failed','skipped')<br>`chk_attempt_no_pos` CHECK (`attempt_no` >= 1)<br>`chk_total_ms` CHECK (`total_ms` IS NULL OR `total_ms` >= 0) |

**与 Document.status 的关系**（应用层强制）：
- 至少 1 个 ParseAttempt 的 `step1_status='succeeded'` + step2~4 全部 succeeded → Document.status 可进入 `parsed`
- 任一 step failed 且未重试 → Document.status = `parsing_failed`
- 04 T1 §A.5：重试 = 同一 Document.id + 新 ParseAttempt（attempt_no++）+ 把旧 Clause.is_current=0

---

### 2.6 `review_queue`（审核队列）

> **上游引用**：04 §6.1 S4 Review Queue + Review Agent、04 §6.2 给 07 的核心实体（`ReviewQueue`）、boundary spec §8.1 / §9.1 业务对象。
> **T1 范围**：**只管"队列位置 / 优先级 / 入队时间"**——Review 状态机由 T2 范围持有（Document → Review 转换后，Review 实体在 T2 spec 详细定义；本表是"队列项"非"Review 聚合根"）。

| 字段 | 类型 | 长度 | 默认 | 必填 | 注释 | **前端必须展示** | **后端必须存储** |
|---|---|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | 20 | AUTO_INC | ✓ | 主键 | | **后端** |
| `review_id` | BIGINT UNSIGNED | 20 | — | ✓ | 业务外键 → T2 范围 `review.id`；**UNIQUE** | | **后端** |
| `position` | INT UNSIGNED | — | — | ✓ | 队列位置（1-based；priority 排序后重排） | **前端**（P-01 待办顺序 / 审核员"我在第 N 位"） | **后端** |
| `priority` | TINYINT UNSIGNED | — | 5 | ✓ | 0-9（0=最高）；初始按风险预判 + 用户角色 | **前端**（P-01 列表 / P-12 通知） | **后端** |
| `enqueued_at` | DATETIME(3) | — | NOW(3) | ✓ | 入队时间 | **前端**（P-01 Dashboard / P-11 历史） | **后端** |
| `status` | ENUM | — | `queued` | ✓ | 5 态（见 §3.5） | **前端**（P-01 / P-12 通知徽标） | **后端** |
| `batch_id` | BIGINT UNSIGNED | 20 | NULL | ✗ | FK → `batch.id`；NULL = 单份（非批量） | **前端**（P-06 Portfolio 行 = queue） | **后端** |
| `assigned_to` | BIGINT UNSIGNED | 20 | NULL | ✗ | 分配给的审核员（FK → T3 `reviewer.id`） | **前端**（P-01 "我的待办"过滤） | **后端** |
| `sla_deadline` | DATETIME(3) | — | NULL | ✗ | SLA 倒计时锚点（24h 提醒 / 48h aborted，03 §3.2 EX-1） | **前端**（P-07 底部 SLA 倒计时） | **后端** |
| `risk_predicted` | ENUM | — | NULL | ✗ | 预判风险等级（low/medium/high）—— 04 T2 §2.1 预判 | **前端**（P-01 高风险优先显示） | **后端** |
| `is_deleted` | TINYINT(1) | — | 0 | ✓ | 软删 | | **后端** |
| `created_at` | DATETIME(3) | — | NOW(3) | ✓ | 记录创建 | | **后端** |
| `updated_at` | DATETIME(3) | — | NOW(3) ON UPDATE | ✓ | 队列位置变更时 | | **后端** |

**主键 / 外键 / 索引 / CHECK 约束**：

| 项目 | 详情 |
|---|---|
| **PRIMARY KEY** | `id` |
| **UNIQUE** | `uk_review_id` (`review_id`) — 一个 Review 只入队一次 |
| **FOREIGN KEY** | `review_id` → T2 范围 `review.id`（逻辑外键）<br>`batch_id` → `batch.id`<br>`assigned_to` → T3 `reviewer.id`（逻辑外键） |
| **INDEX** | `idx_status_priority_pos` (`status`, `priority` ASC, `position` ASC) — 队列扫描<br>`idx_assigned` (`assigned_to`, `status`, `sla_deadline`) — 我的待办<br>`idx_batch` (`batch_id`, `status`) — Portfolio 行<br>`idx_sla` (`sla_deadline`, `status`) — SLA 警告定时 |
| **CHECK** | `chk_status_enum` CHECK (`status` IN ('queued','dispatched','in_review','completed','aborted'))<br>`chk_priority_range` CHECK (`priority` BETWEEN 0 AND 9)<br>`chk_sla_after_enqueue` CHECK (`sla_deadline` IS NULL OR `sla_deadline` > `enqueued_at`) |

**队列位置重排**（应用层逻辑）：
- 触发时机：① 新 Review 入队 ② 优先级变化 ③ 状态变更（completed/aborted 移除）
- 排序键：`(priority ASC, enqueued_at ASC)` —— position 字段在重排时整体刷新
- 高频重排性能：建议 position 字段在重排时用"分数制"（如 priority * 1e10 + epoch_ms）避免整列 UPDATE

---

### 2.7 `batch`（批量任务）

> **上游引用**：04 §6.1 S12 Batch / Portfolio Service、03 §3.2 UC-2（100 份 30 页合同 ≤ 30 min）、04 T1 §4.2.2 P-04 批量进度矩阵、04 T2 §3.3 批量完成 3 模式（total / completed / partial / failed）。

| 字段 | 类型 | 长度 | 默认 | 必填 | 注释 | **前端必须展示** | **后端必须存储** |
|---|---|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | 20 | AUTO_INC | ✓ | 主键 | | **后端** |
| `batch_name` | VARCHAR | 255 | NULL | ✗ | 用户命名（默认 = "批次-{created_at}"） | **前端**（P-04 / P-06 标题） | **后端** |
| `owner_id` | BIGINT UNSIGNED | 20 | — | ✓ | FK → T3 `reviewer.id`（创建者） | **前端**（P-04 / P-06 顶部"操作人"） | **后端** |
| `total` | INT UNSIGNED | — | 0 | ✓ | 总合同数 | **前端**（P-04 顶部 "✓ 8 / ● 18 / ⏳ 3 / ✕ 1"） | **后端** |
| `completed` | INT UNSIGNED | — | 0 | ✓ | 已完成数 | **前端**（P-04 / P-06 进度条） | **后端** |
| `partial` | INT UNSIGNED | — | 0 | ✓ | 部分失败 / 解析 OK 但审核未完 | **前端**（P-06 Portfolio 状态） | **后端** |
| `failed` | INT UNSIGNED | — | 0 | ✓ | 完全失败数 | **前端**（P-04 / P-06） | **后端** |
| `status` | ENUM | — | `active` | ✓ | 4 态（见 §3.6） | **前端**（P-04 / P-06 徽标） | **后端** |
| `playbook_version_id` | BIGINT UNSIGNED | 20 | NULL | ✗ | 批量统一 Playbook（03 R-8 版本锁） | **前端**（P-04 顶 / FooterTrace） | **后端** |
| `sla_deadline` | DATETIME(3) | — | NULL | ✗ | 批量 SLA（30 min 出首版，03 §3.2 UC-2） | **前端**（P-04 倒计时） | **后端** |
| `started_at` | DATETIME(3) | — | NULL | ✗ | 首批入队时间 | **前端**（P-04 启动时刻） | **后端** |
| `finished_at` | DATETIME(3) | — | NULL | ✗ | 全部完成 / 终止 | **前端**（P-06 收尾时间） | **后端** |
| `is_deleted` | TINYINT(1) | — | 0 | ✓ | 软删 | | **后端** |
| `created_at` | DATETIME(3) | — | NOW(3) | ✓ | 记录创建 | **前端**（P-11 历史） | **后端** |
| `updated_at` | DATETIME(3) | — | NOW(3) ON UPDATE | ✓ | 计数变化时 | | **后端** |

**主键 / 外键 / 索引 / CHECK 约束**：

| 项目 | 详情 |
|---|---|
| **PRIMARY KEY** | `id` |
| **FOREIGN KEY** | `owner_id` → T3 `reviewer.id`<br>`playbook_version_id` → T3 `playbook_version.id` |
| **INDEX** | `idx_owner_status` (`owner_id`, `status`, `created_at` DESC) — 我的批次<br>`idx_status_sla` (`status`, `sla_deadline`) — SLA 扫描 |
| **CHECK** | `chk_status_enum` CHECK (`status` IN ('active','paused','completed','aborted'))<br>`chk_count_sum` CHECK (`completed` + `partial` + `failed` <= `total`)<br>`chk_total_pos` CHECK (`total` >= 1)<br>`chk_sla_after_create` CHECK (`sla_deadline` IS NULL OR `sla_deadline` > `created_at`) |

**与 review_queue / document 的关系**（应用层）：
- `batch` ←1:N→ `review_queue`（一批的队列项）
- `batch` ←1:N→ `document`（一个 document 只属于 0 或 1 个 batch；批量场景 = 1，单份场景 = 0）
- 计数同步：每收到一条 review_queue 状态变更事件 → 异步更新 `batch.completed` / `partial` / `failed`（事件驱动，避免行锁竞争）

---

### 2.8 `export_task`（导出任务）

> **上游引用**：03 §4.1 ExportFormat 枚举（PDF / Word / Excel / JSON）、03 §3.2 UC-6 审计导出、04 §6.1 S10 Export Service、boundary spec §8.6 `ExportFormat`、06 architecture §3.4 X-3 导出吞吐。
> **T1 范围**：4 选 4 格式 + 状态机 + 文件 URL 过期。

| 字段 | 类型 | 长度 | 默认 | 必填 | 注释 | **前端必须展示** | **后端必须存储** |
|---|---|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | 20 | AUTO_INC | ✓ | 主键 | | **后端** |
| `document_id` | BIGINT UNSIGNED | 20 | — | ✓ | FK → `document.id` | | **后端** |
| `format` | ENUM | — | — | ✓ | 4 选 4（pdf/word/excel/json） | **前端**（P-08 块 4 多选 / P-10 列表） | **后端** |
| `status` | ENUM | — | `queued` | ✓ | 5 态（见 §3.7） | **前端**（P-10 实时进度 / P-08 终签后） | **后端** |
| `requested_by` | BIGINT UNSIGNED | 20 | — | ✓ | FK → T3 `reviewer.id` | **前端**（P-10 "申请人"列） | **后端** |
| `file_url` | VARCHAR | 1024 | NULL | ✗ | 对象存储 pre-signed URL（成功后回填） | **前端**（P-10 下载按钮） | **后端** |
| `file_size` | BIGINT UNSIGNED | 20 | NULL | ✗ | 导出文件字节数 | **前端**（P-10 列表） | **后端** |
| `file_hash_sha256` | CHAR | 64 | NULL | ✗ | 导出文件指纹（用于审计） | **前端**（P-10 / P-12 通知） | **后端** |
| `expires_at` | DATETIME(3) | — | NULL | ✗ | URL 过期（24h，04 §6.2 P-10 描述） | **前端**（P-10 "下载链接剩余 X 小时"） | **后端** |
| `error_code` | VARCHAR | 64 | NULL | ✗ | 失败时记录 | **前端**（P-10 失败行 / P-12 通知） | **后端** |
| `error_detail` | VARCHAR | 1024 | NULL | ✗ | 失败详情 | **前端**（P-10 失败行 hover） | **后端** |
| `started_at` | DATETIME(3) | — | NULL | ✗ | 开始生成 | | **后端** |
| `completed_at` | DATETIME(3) | — | NULL | ✗ | 生成完成 / 失败 | **前端**（P-10 完成时间） | **后端** |
| `created_at` | DATETIME(3) | — | NOW(3) | ✓ | 任务创建 | **前端**（P-10 申请时间） | **后端** |

**主键 / 外键 / 索引 / CHECK 约束**：

| 项目 | 详情 |
|---|---|
| **PRIMARY KEY** | `id` |
| **FOREIGN KEY** | `document_id` → `document.id`<br>`requested_by` → T3 `reviewer.id` |
| **INDEX** | `idx_doc_format` (`document_id`, `format`) — "这份合同已导出过哪些格式" 防重复<br>`idx_status_expires` (`status`, `expires_at`) — 过期清理 / 定时器<br>`idx_requester` (`requested_by`, `created_at` DESC) — 我的导出 |
| **CHECK** | `chk_format_enum` CHECK (`format` IN ('pdf','word','excel','json'))<br>`chk_status_enum` CHECK (`status` IN ('queued','running','succeeded','failed','expired'))<br>`chk_file_url_when_succeeded` CHECK (`status` <> 'succeeded' OR `file_url` IS NOT NULL) |

**与 `document` 的关系**：一份 document 可对应多个 export_task（不同 format 多次导出）；同一 (document_id, format) 短时间内不重复生成（应用层去重，索引兜底）。

---

### 2.9 `notification`（通知）

> **上游引用**：03 §4.2（无显式状态机，参考 04 §3 + 03 §6.1 R-3 派生）、03 §4.1 Reviewer 概念、04 §6.1 S6 Notification Service、04 §4.1 共性（"通知触发时机"）、boundary spec §5.11 P-12 通知中心、06 architecture §2.1 S6。
> **T1 范围**：5 种通知类型 + 多态引用（ref_type + ref_id 指向 document / review_queue / batch 等）。

| 字段 | 类型 | 长度 | 默认 | 必填 | 注释 | **前端必须展示** | **后端必须存储** |
|---|---|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | 20 | AUTO_INC | ✓ | 主键 | | **后端** |
| `type` | ENUM | — | — | ✓ | 5 种（见 §3.8） | **前端**（P-12 通知类型图标） | **后端** |
| `recipient_id` | BIGINT UNSIGNED | 20 | — | ✓ | FK → T3 `reviewer.id`（收件人） | **前端**（P-12 列表 / P-01 Dashboard 通知数） | **后端** |
| `payload` | JSON | — | — | ✓ | 业务负载（见下） | **前端**（P-12 通知详情） | **后端** |
| `ref_type` | ENUM | — | — | ✓ | 引用类型：document / review_queue / batch | | **后端** |
| `ref_id` | BIGINT UNSIGNED | 20 | — | ✓ | 多态外键（指向 document.id / review_queue.id / batch.id） | | **后端** |
| `read_at` | DATETIME(3) | — | NULL | ✗ | 已读时间 | **前端**（P-12 "未读 / 全部"过滤） | **后端** |
| `status` | ENUM | — | `pending` | ✓ | 4 态（见 §3.9） | **前端**（P-12 状态色） | **后端** |
| `channel_email` | TINYINT(1) | — | 0 | ✓ | 邮件渠道是否投递 | **前端**（P-12 渠道图标） | **后端** |
| `channel_sms` | TINYINT(1) | — | 0 | ✗ | SMS 渠道（MVP 不启用） | | **后端** |
| `channel_inapp` | TINYINT(1) | — | 1 | ✓ | 站内信 / SSE 推送 | **前端**（P-12 红点徽标） | **后端** |
| `channel_im` | TINYINT(1) | — | 0 | ✗ | 钉钉 / 企微（用户配置） | | **后端** |
| `priority` | TINYINT UNSIGNED | — | 3 | ✓ | 0-9（高优先级插队 SSE） | | **后端** |
| `created_at` | DATETIME(3) | — | NOW(3) | ✓ | 创建时间 | **前端**（P-12 时间） | **后端** |
| `expires_at` | DATETIME(3) | — | NULL | ✗ | 过期时间（30 天后清理已读） | | **后端** |

**`type` 5 种**（来自 04 §4.1 共性 / P-12 §2.12）：
1. `hitl_triggered` —— High 风险触发人工审批
2. `parse_completed` —— 解析完成
3. `parse_failed` —— 解析失败
4. `sign_completed` —— 终签完成
5. `sla_warning` —— SLA 警告（24h 提醒 / 48h aborted 前置）

**`payload` JSON 结构**（type-specific 示例）：

| type | payload 推荐字段 |
|---|---|
| `hitl_triggered` | `{ "document_id": 123, "filename": "MSA_v3.docx", "high_count": 3, "review_queue_id": 456, "sla_deadline": "2026-06-11T18:00:00Z" }` |
| `parse_completed` | `{ "document_id": 123, "filename": "NDA.docx", "page_count": 30, "confidence_avg": 0.92 }` |
| `parse_failed` | `{ "document_id": 124, "filename": "Scan.pdf", "error_code": "E_PARSE_OCR_UNREADABLE", "attempt_no": 2 }` |
| `sign_completed` | `{ "review_id": 456, "document_id": 123, "signer_id": 789, "method": "third_party_ca" }` |
| `sla_warning` | `{ "review_queue_id": 456, "document_id": 123, "remaining_hours": 4, "deadline": "..." }` |

**主键 / 外键 / 索引 / CHECK 约束**：

| 项目 | 详情 |
|---|---|
| **PRIMARY KEY** | `id` |
| **FOREIGN KEY** | `recipient_id` → T3 `reviewer.id`<br>`ref_id` 逻辑外键（多态，应用层根据 ref_type 路由） |
| **INDEX** | `idx_recipient_unread_created` (`recipient_id`, `read_at`, `created_at` DESC) — "我的未读通知"<br>`idx_ref` (`ref_type`, `ref_id`) — 多态反查<br>`idx_status_priority` (`status`, `priority` ASC, `created_at` ASC) — 推送队列<br>`idx_expires` (`expires_at`) — 定时清理 |
| **CHECK** | `chk_type_enum` CHECK (`type` IN ('hitl_triggered','parse_completed','parse_failed','sign_completed','sla_warning'))<br>`chk_status_enum` CHECK (`status` IN ('pending','sent','read','expired'))<br>`chk_ref_type_enum` CHECK (`ref_type` IN ('document','review_queue','batch'))<br>`chk_read_at_when_read` CHECK (`status` <> 'read' OR `read_at` IS NOT NULL)<br>`chk_priority_range` CHECK (`priority` BETWEEN 0 AND 9) |

**多态引用约束**（应用层 + 文档化）：
- `ref_type='document'` → `ref_id` 必须存在于 `document.id`
- `ref_type='review_queue'` → `ref_id` 必须存在于 `review_queue.id`
- `ref_type='batch'` → `ref_id` 必须存在于 `batch.id`
- **强一致性**：删除 `document` / `review_queue` / `batch` 时**先**软删 / 归档相关 `notification`（FK 物理禁用，应用层守护）

---

## 3. 状态机字段映射

### 3.1 `document.status` —— 5 态 + 3 终态扩展

> 来源：03 §4.2 状态机（5 态）+ boundary spec §8.1 扩展（2 终态）+ 03 §6.1 R-7 命中（injection_detected）+ 04 T1 §3.2 病毒命中（quarantined）+ 用户取消（cancelled）

| 状态 | 含义 | 终态？ | 前端展示 | 来源 |
|---|---|---|---|---|
| `pending` | 刚上传 / R-7 扫描中 | 否 | 黄色 "等待中" | 04 §3 |
| `parsing` | 4 步解析中 | 否 | 蓝色 "解析中" | 04 §3 |
| `parsed` | 解析完成 / 等待 T2 启动 | 否 | 绿色 "已解析" | 04 §3 |
| `reviewing` | T2 启动审核 | 否 | 蓝色 "审核中" | 03 §4.2 |
| `completed` | 终签完成 | **是** | 绿色 "已完成" | 04 §3 |
| `rejected` | 校验失败（格式 / 大小） | **是** | 灰色 "已拒绝" | 04 §3 |
| `injection_detected` | R-7 命中 Prompt Injection | **是** | 红色 "已拦截" | 03 §6.1 R-7 |
| `quarantined` | 病毒命中 | **是** | 红色 "已隔离" | 04 §3 病毒 |
| `cancelled` | 用户取消 / 重传 | **是** | 灰色 "已取消" | 04 §3 |
| `parsing_failed` | 4 步解析异常 | 否（可重试 → pending） | 红色 "解析失败" | 04 T1 §3.2 |

**前端展示映射**（来自 boundary spec §7.1 + 04 §3 状态色码）：
- pending / parsing / reviewing → **蓝**（进行中）
- parsed → **绿**（成功）
- completed → **绿**（完成）
- rejected / injection_detected / quarantined / cancelled → **红/灰**（终态）
- parsing_failed → **红**（可重试）

### 3.2 `document_upload.type` —— 5 入口

> 来源：boundary spec §8.5 `DocumentUploadType` + 04 §6.1 S1

| 值 | 含义 | 触发页面 |
|---|---|---|
| `drag` | 浏览器拖拽 | P-02 |
| `click` | 点击文件选择 | P-02 |
| `email` | 邮件导入（audit@corp.com 收件箱） | SMTP gateway |
| `api` | 第三方 API 推送 | 09 鉴权 + S1 |
| `word_addin` | Word 插件上传当前文档 | UC-4 / Word 侧边栏 |

### 3.3 `security_scan_report` 双结果枚举

> 来源：03 §6.1 R-7 + 04 T1 §3.2 病毒扫描

| 字段 | 枚举值 |
|---|---|
| `r7_result` | `clean` / `suspicious` / `injection_detected` / `timeout` |
| `virus_result` | `clean` / `suspicious` / `quarantined` / `timeout` |

**Document.status 联动**（应用层）：
- `r7_result='injection_detected'` → `document.status='injection_detected'`
- `virus_result='quarantined'` → `document.status='quarantined'`
- `r7_result='clean'` AND `virus_result='clean'` → 允许进入 `parsing`

### 3.4 `parse_attempt.stepN_status` —— 4 步状态（每步独立）

> 来源：04 §6.1 S3 4 步（OCR / 段落 / 表格 / 元数据）

| 值 | 含义 |
|---|---|
| `pending` | 未开始 |
| `running` | 执行中 |
| `succeeded` | 成功 |
| `failed` | 失败 |
| `skipped` | 跳过（前置 step failed 时） |

**Document.status 联动**：
- 4 步全部 succeeded → 可入 `parsed`
- 任一 step failed 且未重试 → `parsing_failed`

### 3.5 `review_queue.status` —— 5 态

> 来源：04 §3 状态机 + 04 §6.1 S4 + boundary spec §8.1

| 值 | 含义 | 终态？ |
|---|---|---|
| `queued` | 入队等待 | 否 |
| `dispatched` | 已分配审核员 | 否 |
| `in_review` | T3 启动（已 viewed / accept 流程） | 否 |
| `completed` | 终签完成 | **是** |
| `aborted` | 失败 / SLA 超时 / 取消 | **是** |

### 3.6 `batch.status` —— 4 态

> 来源：04 T1 §4.2.2 + 04 T2 §3.3 批量完成 3 模式

| 值 | 含义 | 终态？ |
|---|---|---|
| `active` | 进行中 | 否 |
| `paused` | 用户暂停 | 否 |
| `completed` | 全部 succeeded | **是** |
| `aborted` | 主动取消 / 全部失败 | **是** |

### 3.7 `export_task.status` —— 5 态

> 来源：04 §6.1 S10 + boundary spec §8.6

| 值 | 含义 | 终态？ |
|---|---|---|
| `queued` | 入队 | 否 |
| `running` | 生成中 | 否 |
| `succeeded` | 已生成 | **是**（可下载至 expires_at） |
| `failed` | 生成失败 | **是** |
| `expired` | URL 过期 | **是** |

### 3.8 `notification.type` —— 5 种

> 来源：04 §4.1 共性 / P-12 §2.12

| 值 | 含义 | 触发时机 |
|---|---|---|
| `hitl_triggered` | High 风险触发人工审批 | T2 → 04 T2 §2.1 命中 High |
| `parse_completed` | 解析完成 | S3 step4 succeeded |
| `parse_failed` | 解析失败 | S3 任一 step failed |
| `sign_completed` | 终签完成 | T3 Sign Service 落库 |
| `sla_warning` | SLA 警告 | 定时器 24h 提醒 / 48h aborted 前置 |

### 3.9 `notification.status` —— 4 态

| 值 | 含义 | 终态？ |
|---|---|---|
| `pending` | 待推送 | 否 |
| `sent` | 已推送（至少一个 channel 成功） | 否 |
| `read` | 用户已读 | **是** |
| `expired` | 过期清理 | **是** |

---

## 4. MySQL 兼容性说明

> 本节给 Lead 写 DDL 时的兼容性约束。**T1 不写 DDL**（Lead 统一写），但约束在此声明。

### 4.1 字符集 / 引擎

| 项 | 设定 | 理由 |
|---|---|---|
| 字符集 | `utf8mb4` / `utf8mb4_0900_ai_ci` | 03 §4.1 多语种（zh / en）+ 表情符号 / 法律符号 |
| 引擎 | `InnoDB` | 事务 + FK + 行锁（状态机迁移需要） |
| 主键 | `BIGINT UNSIGNED AUTO_INCREMENT` | 19 个核心实体规模预估 1e9+ |
| 时间精度 | `DATETIME(3)` | 毫秒精度（03 §6.1 R-3 不可变日志需要） |
| 时区 | 全部存 UTC，应用层按用户时区渲染 | 跨境部署（03 §1.2 P-7） |

### 4.2 数据类型选型

| 用途 | MySQL 类型 | 备注 |
|---|---|---|
| 字符串（短） | `VARCHAR(N)` | N 按业务最大长度 |
| 字符串（定长） | `CHAR(N)` | sha256=64 / threat_hash=64 / hashOfDoc=64 |
| 字符串（枚举） | `ENUM(...)` | **不**用 `SET`（防 bit flag 误用） |
| 整数 | `BIGINT UNSIGNED` / `INT UNSIGNED` / `TINYINT UNSIGNED` | 按量级选最小 |
| 布尔 | `TINYINT(1)` | MySQL 5.7+ 推荐，0/1 |
| 精度小数 | `DECIMAL(p,s)` | confidence / 比例类 |
| JSON | `JSON` | entry_meta / payload（MySQL 5.7+ 原生 JSON 校验） |
| 时间 | `DATETIME(3)` | 不存时区；应用层 UTC |
| 大文本 | **不用** TEXT/BLOB | 03 R-7 硬约束：扫描报告 / threat 不存原文 |
| 大字段（文件） | 不入库 | 走对象存储（`document.object_key`） |

### 4.3 软删 + 审计字段（所有表统一）

| 字段 | 类型 | 默认 | 备注 |
|---|---|---|---|
| `is_deleted` | `TINYINT(1)` | 0 | 软删标记 |
| `deleted_at` | `DATETIME(3)` | NULL | 软删时间 |
| `created_at` | `DATETIME(3)` | `NOW(3)` | 创建时间 |
| `updated_at` | `DATETIME(3)` | `NOW(3) ON UPDATE NOW(3)` | 更新时间 |

> T1 9 张表**全部**加 `is_deleted` / `deleted_at` / `created_at` / `updated_at` 4 个审计字段。
> 例外：`document_upload` 是 append-only，不加 `is_deleted`（03 R-3 派生 + 06 §4.2 不可变）—— 一律物理保留，删除通过审计日志标识。

### 4.4 不可变审计层（物理隔离）

> 06 §3.5 AU-1 / AU-5 + 04 §6.2 给 10 阶段硬约束。

| 表 | 是否在不可变库 | 物理约束 |
|---|---|---|
| `document` | 主库 | 普通 UPDATE 允许（状态机迁移） |
| `document_upload` | **不可变库** | INSERT only；DB role 物理禁 UPDATE/DELETE |
| `security_scan_report` | **不可变库** | INSERT only；append-only |
| `clause` | 主库 | UPDATE 允许（is_current 切换） |
| `parse_attempt` | **不可变库** | INSERT only；每次重试 = 新行 |
| `review_queue` | 主库 | UPDATE 允许（position / status 变化） |
| `batch` | 主库 | UPDATE 允许（计数 / 状态） |
| `export_task` | 主库 | UPDATE 允许（status / file_url 回填） |
| `notification` | 主库 | UPDATE 允许（read_at） |

> Lead 写 DDL 时按此分配 schema / DB role（详见 06 §4.2 跨层访问规则）。

### 4.5 索引策略总览

| 表 | 高频查询 | 推荐索引 |
|---|---|---|
| `document` | P-11 我的上传 / P-04 批量 / Dashboard | `idx_status_created` / `idx_uploaded_by_created` / `uk_sha256` |
| `document_upload` | P-11 "我最近上传" / 入口统计 | `idx_uploader_created` / `idx_type_created` |
| `security_scan_report` | 命中统计 / 监管导出 | `idx_r7_result_created` / `idx_threat_hash` |
| `clause` | P-07 列表 / 低置信度二次确认 / 字符级定位 | `idx_doc_current` / `idx_confidence_low` / `idx_offset` |
| `parse_attempt` | 取最新一次 attempt | `idx_doc_started` |
| `review_queue` | 队列扫描 / 我的待办 / SLA | `idx_status_priority_pos` / `idx_assigned` / `idx_sla` |
| `batch` | 我的批次 / SLA | `idx_owner_status` / `idx_status_sla` |
| `export_task` | 防重复生成 / 过期清理 | `idx_doc_format` / `idx_status_expires` |
| `notification` | 未读通知 / 多态反查 / 推送队列 | `idx_recipient_unread_created` / `idx_ref` / `idx_status_priority` |

### 4.6 CHECK 约束总览（应用层 + DB 层双校验）

| 类别 | 例子 |
|---|---|
| 枚举值 | 4 个 ENUM 字段的 CHECK |
| 范围 | confidence 0~1 / priority 0~9 / position ≥ 1 |
| 引用完整性 | opt-in 必须有 approver / email 必须有 message_id / api 必须有 api_key_id |
| 时序 | sla_deadline > enqueued_at / offset_start < offset_end |
| 计数一致性 | batch.completed + partial + failed ≤ total |

> 03 §6.3 跨域约束要求"DB 层 + 业务校验层双校验"——本 spec 已注明哪些在 DB CHECK（高确定性）、哪些在应用层（多态引用 / 跨表一致性）。

### 4.7 命名规范

| 类别 | 规范 | 例子 |
|---|---|---|
| 表名 | `snake_case` 复数或单数（核心实体单数） | `document` / `document_upload` / `clause` |
| 列名 | `snake_case` | `sha256` / `opt_in_train` / `playbook_version_id` |
| 索引 | `idx_` / `uk_` 前缀 + 描述 | `idx_status_created` / `uk_sha256` |
| 枚举值 | `snake_case` | `injection_detected` / `word_addin` |
| 外键 | `_id` 后缀 | `uploaded_by` / `document_id` |
| 时间字段 | `_at` 后缀 | `created_at` / `expires_at` |
| 布尔字段 | `is_` / `has_` / `opt_in_` 前缀 | `is_deleted` / `opt_in_train` |
| JSON 字段 | `_meta` / `payload` / `entry_meta` | 语义化命名 |

---

## 引用章节

| # | 上游文档 | 引用章节 | 落地到本 spec |
|---|---|---|---|
| 1 | [03 业务问题建模](../../03_业务问题建模/problem-statement-20260610.md) | §4.1 核心实体（Document / Clause / Reviewer） | §2.1 / §2.4 / §2.2 |
| 2 | [03 业务问题建模](../../03_业务问题建模/problem-statement-20260610.md) | §4.2 状态机（Document 5 态） | §3.1 / §2.1 CHECK |
| 3 | [03 业务问题建模](../../03_业务问题建模/problem-statement-20260610.md) | §6.1 R-3 必留 AuditTrace | §4.4 不可变审计层 |
| 4 | [03 业务问题建模](../../03_业务问题建模/problem-statement-20260610.md) | §6.1 R-5 数据 opt-out 默认 | §2.1 `opt_in_train` + `opt_in_train_approver_id` |
| 5 | [03 业务问题建模](../../03_业务问题建模/problem-statement-20260610.md) | §6.1 R-7 Prompt Injection 防御（**只存 hash 不存原文**） | §2.3 全部 + §4.2 "不用 TEXT/BLOB" |
| 6 | [03 业务问题建模](../../03_业务问题建模/problem-statement-20260610.md) | §6.1 R-8 Playbook 版本只读 | §2.1 `playbook_version_id` + §2.6 `batch.playbook_version_id` |
| 7 | [03 业务问题建模](../../03_业务问题建模/problem-statement-20260610.md) | §7.3 数据升级摘要（13 实体 + 4 枚举 + 4 状态机） | 整体 §2 + §3 |
| 8 | [04 核心交互链路设计](../../04_核心交互链路设计/interaction_summary.md) | §6.1 12 微服务（S1~S12） | §2.1~§2.9 实体归属 |
| 9 | [04 核心交互链路设计](../../04_核心交互链路设计/interaction_summary.md) | §6.2 给 07 的核心实体（DocumentUpload / SecurityScanReport / ParseAttempt / ReviewQueue） | §2.2 / §2.3 / §2.5 / §2.6 |
| 10 | [04 核心交互链路设计](../../04_核心交互链路设计/interaction_summary.md) | §6.2 Clause.confidence（02 §4.2 避坑 7） | §2.4 `confidence` |
| 11 | [04 核心交互链路设计](../../04_核心交互链路设计/interaction_summary.md) | §3 跨链路状态机 + 禁止迁移清单 | §3.1 状态机 + §2.1 CHECK |
| 12 | [06 系统架构设计 - 后端总览](../../06_系统架构设计/architecture-overview-v1.0.md) | §2.1 12 微服务清单（S1 Upload / S2 Security Gate / S3 Parse / S4 Review / S6 Notification / S10 Export / S12 Batch） | §2.1~§2.9 服务归属 |
| 13 | [06 系统架构设计 - 后端总览](../../06_系统架构设计/architecture-overview-v1.0.md) | §3.3 R-5 / R-7 落地 | §2.1 opt-in / §2.3 扫描 |
| 14 | [06 系统架构设计 - 前后端边界](../../06_系统架构设计/frontend_backend_boundary_spec-v1.0.md) | §5 数据流（每个页面的展示数据来源） | §2.1~§2.9 "前端必须展示" 列 |
| 15 | [06 系统架构设计 - 前后端边界](../../06_系统架构设计/frontend_backend_boundary_spec-v1.0.md) | §8.1 状态机枚举（DocumentStatus 5+3 / DocumentUploadType 5 / ExportFormat 4） | §3.1 / §3.2 / §3.7 |
| 16 | [06 系统架构设计 - 前后端边界](../../06_系统架构设计/frontend_backend_boundary_spec-v1.0.md) | §8.5 DocumentUploadType 枚举 | §2.2 `type` |
| 17 | [06 系统架构设计 - 前后端边界](../../06_系统架构设计/frontend_backend_boundary_spec-v1.0.md) | §8.6 ExportFormat 枚举 | §2.8 `format` |
| 18 | [06 系统架构设计 - 前端设计](../../06_系统架构设计/frontend_design_spec-v1.0.md) | P-02 上传页字段（5 入口 / Playbook / opt-in） | §2.1 / §2.2 |
| 19 | [06 系统架构设计 - 前端设计](../../06_系统架构设计/frontend_design_spec-v1.0.md) | P-03 解析进度页字段（4 步 stepper / 置信度 / OCR） | §2.4 / §2.5 |
| 20 | [06 系统架构设计 - 前端设计](../../06_系统架构设计/frontend_design_spec-v1.0.md) | P-04 批量进度页（行=合同，状态色码） | §2.6 / §2.7 |
| 21 | [06 系统架构设计 - 前端设计](../../06_系统架构设计/frontend_design_spec-v1.0.md) | P-07 Issue 列表 / P-08 终签页（playbook 版本锁） | §2.1 / §2.6 |
| 22 | [06 系统架构设计 - 前端设计](../../06_系统架构设计/frontend_design_spec-v1.0.md) | P-10 审计导出页 / P-12 通知中心 | §2.8 / §2.9 |

**引用统计**：
- 03 业务问题建模：**7 处**（≥1 满足）
- 04 核心交互链路设计：**5 处**（≥1 满足）
- 06 系统架构设计：**10 处**（≥1 满足）
- **合计 ≥ 3 处**（满足最低要求）

---

## 收口声明

- 本文件**不引入新事实**——所有表 / 字段 / 状态机可追溯到 03 / 04 / 06 的具体条款。
- 本文件**不写 MySQL DDL**——Lead 统一写（§4 仅声明约束 / 兼容性 / 索引策略）。
- 本文件**不写 T2 / T3 范围的字段扩展位**——§2.4 预留 Clause 扩展位，§2.6 标注 `review_id` 业务外键由 T2 spec 定义。
- 本文件**对应 [CLAUDE.md](../../CLAUDE.md) 13 分层中的 `07_数据模型` 子模块 —— Teammate 1 / 数据建模师 — 文档上传 + 任务状态**。
- 本文件**严格遵守行为约束**：不修改 `frontend/` / `backend/` / `CLAUDE.md` / `AGENTS.md` / `docs/00_setup/project_rules.md` / `docs/07_数据模型/index.md`；不写 `docs/06_系统架构设计/data_model_spec-v1.0.md`；不创建 `.claude/agents/*.md`。
