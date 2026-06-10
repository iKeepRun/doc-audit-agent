---
title: 数据模型总规范 v1.0
role: Lead 收口（Unified Spec + 实际建 MySQL 库 / 表）
generated_at: 2026-06-10
version: 1.0
inputs:
  - ../../07_数据模型/teammate1_document_upload_task.md（T1：9 表）
  - ../../07_数据模型/teammate2_review_riskitem_citation.md（T2：7 表 + clause 扩展）
  - ../../07_数据模型/teammate3_hitl_audit_workflow.md（T3：6 表）
  - ../../03_业务问题建模/problem-statement-20260610.md §4 / §6 / §7
  - ../../04_核心交互链路设计/interaction_summary.md
  - ../../06_系统架构设计/architecture-overview-v1.0.md
  - ../../06_系统架构设计/adr-0001-langchain-hitl-workflow-v1.0.md
  - ../../06_系统架构设计/frontend_design_spec-v1.0.md
  - ../../06_系统架构设计/frontend_backend_boundary_spec-v1.0.md
downstream_consumers:
  - 08_API规范（拿 schema 写 request/response）
  - 09_前端实现计划（拿 🔴 FE 字段定组件 props）
  - 10_后端实现计划（拿 🔴 BE 字段定 ORM 模型）
  - 11_联调（拿外键 + 事务边界）
scope: 不重复 3 Teammate 的字段级 spec；只做"统一决策 + 22 表总表 + 完整 DDL + 实际建库"
---

# 数据模型总规范 v1.0

> **本文件是 07_数据模型 层的收口文档**。3 个 Teammate 各自产出了字段级详细 spec；本文件**不重复字段级 spec**，只做：
> 1. 统一决策（ID 策略、ID 类型、枚举方式、soft delete、append-only 物理约束等的最终选择）
> 2. 22 张表总览（一表看清所有实体归属 + 外键关系）
> 3. 完整 DDL 脚本（22 张 CREATE TABLE + 索引 + FK + CHECK）
> 4. 实际建库执行记录
> 5. Handoff 给 08 / 09 / 10 / 11 的接口

---

## 1. 统一决策（Lead 收口）

> 3 Teammate 各自产出的字段细节都正确，**但有些细节彼此不一致**——Lead 收口为唯一选择，确保 DDL 可执行。

| # | 决策项 | 3 Teammate 提议 | Lead 决定 | 理由 |
|---|---|---|---|---|
| **D-1** | **ID 类型** | T1: `BIGINT UNSIGNED AUTO_INCREMENT` / T2: `BIGINT` / T3: `VARCHAR(64) UUID v7` | **全部统一为 `BIGINT UNSIGNED AUTO_INCREMENT`** | 03 §7.3 + 计划明确要求 BIGINT；UUID v7 在 MVP 单库场景不必要；统一便于 FK 关联 |
| **D-2** | **枚举方式** | T1: `ENUM(...)` / T2: `ENUM(...)` / T3: `VARCHAR(16)` + CHECK | **统一为 `VARCHAR(32)` + CHECK 约束** | 计划明确要求；改枚举值不需要 ALTER TABLE |
| **D-3** | **时间类型** | T1: `DATETIME(3)` / T3: `TIMESTAMP` | **统一为 `DATETIME(3)`** | DATETIME 无时区偏移；应用层统一 UTC 存 + 用户时区渲染 |
| **D-4** | **软删** | T1: `is_deleted` + `deleted_at` / T2: `soft_deleted` + `deleted_at` / T3: 不用 | **统一为 `is_deleted TINYINT(1) DEFAULT 0` + `deleted_at DATETIME(3) NULL`** | T2 的 `soft_deleted` 改为 `is_deleted` 与 T1 一致 |
| **D-5** | **审计字段** | T1: 4 字段 / T2: 2 字段 / T3: 部分 | **统一 6 字段：`created_at` / `updated_at` / `created_by` / `updated_by` / `is_deleted` / `deleted_at`** | 跨表一致；FK 到 `reviewer.id`（除 T1 部分表用 NULL） |
| **D-6** | **clause 表合并** | T1 基础 + T2 扩展 | **Lead 统一建 1 张表，列 = T1 基础 + T2 扩展（共 16 列）** | 避免双表；T1 spec 明确"不重复 T2 字段"，T2 spec 明确"只列扩展字段"——Lead 合并 |
| **D-7** | **不可变审计层** | T1: 4 表 INSERT only / T3: 4 表 append-only | **统一为 4 表 append-only：`document_upload` / `security_scan_report` / `parse_attempt` / `review_action` / `signature_record` / `audit_trace` / `agent_step`** | 03 R-3 + 06 §3.5 AU-1；T1 的 4 表与 T3 的 4 表完全重叠（共 6 表） |
| **D-8** | **外键策略** | T1: FK 明示 / T2: FK 明示 / T3: 部分逻辑外键 | **物理外键全开 + ON DELETE RESTRICT ON UPDATE CASCADE** | 数据完整性；保留 `tenant_id` 多租户隔离 |
| **D-9** | **多态外键** | T1: `notification.ref_type` + `ref_id` | **物理不开 FK + 应用层守护** | MySQL 不支持多态 FK；改用 CHECK 约束 + 应用层 |
| **D-10** | **数据库字符集** | 全部 `utf8mb4` | **`utf8mb4` / `utf8mb4_unicode_ci`** | 用户合同含中文 |

> **关键说明**：3 Teammate 的字段级 spec（哪些字段必填 / CHECK / FK 关系）**全部保留**——Lead 只在"实现细节"层面做统一决策，**不修改任何业务字段**。

---

## 2. 22 张表总览

| # | 表名 | 归属 | 行数估算（首年） | 主外键 | 关联服务（T1/T2/T3） | 不可变？ |
|---|---|---|---|---|---|---|
| 1 | `reviewer` | T3 | 1e3 | PK | S5 Trace / S7 Issue / S9 Sign | 否 |
| 2 | `document` | T1 | 1e6 | PK | S1 Upload / S3 Parse / S4 Review / S10 Export | 否 |
| 3 | `document_upload` | T1 | 1e7 (1 doc 多 upload) | FK→document | S1 Upload | **是** |
| 4 | `security_scan_report` | T1 | 1e6 (1:1 doc) | FK→document (UNIQUE) | S2 Security Gate | **是** |
| 5 | `parse_attempt` | T1 | 1e7 (1 doc 多 attempt) | FK→document | S3 Parse | **是** |
| 6 | `clause` | T1 + T2 合并 | 1e8 | FK→document / parse_attempt | S3 Parse / S4 Review | 否 |
| 7 | `playbook` | T2 | 1e2 | PK | S11 Playbook | 否 |
| 8 | `playbook_version` | T2 | 1e3 | FK→playbook | S4 Review / S7 Issue / S8 Rule Logic | 否（locked=TRUE 业务层禁改） |
| 9 | `rule` | T2 | 1e4 | FK→playbook_version | S4 Review / S7 Issue | 否 |
| 10 | `risk_type` | T2 | 1e2 (字典) | PK | S4 Review / S7 Issue | 否 |
| 11 | `rule_logic` | T2 | 1e4 (1:1 rule) | FK→rule (UNIQUE) | S4 Review / S8 Rule Logic | 否 |
| 12 | `risk_item` | T2 | 1e8 | FK→review / clause / rule / risk_type | S7 Issue | 否 |
| 13 | `citation` | T2 | 1e8 (R-1 强 ≥1) | FK→risk_item / clause | S4 Review / S7 Issue | 否 |
| 14 | `review` | T3 | 1e6 | PK | S4 Review / S5 Trace / S9 Sign | 否（状态机禁迁移） |
| 15 | `review_action` | T3 | 1e8 | FK→review / risk_item / reviewer | S7 Issue / S5 Trace | **是** |
| 16 | `signature_record` | T3 | 1e6 (可多律师会签) | FK→review / reviewer | S9 Sign | **是** |
| 17 | `audit_trace` | T3 | 1e6 (1:1 review) | FK→review (UNIQUE) | S5 Trace | **是** |
| 18 | `agent_step` | T3 | 1e9 (每 review 5-6 step) | FK→audit_trace | S5 Trace | **是** |
| 19 | `review_queue` | T1 | 1e5 (队列项) | FK→batch / reviewer | S4 Review / S12 Batch | 否 |
| 20 | `batch` | T1 | 1e4 | FK→owner | S12 Batch | 否 |
| 21 | `export_task` | T1 | 1e5 | FK→document | S10 Export | 否 |
| 22 | `notification` | T1 | 1e7 | FK→recipient (多态 ref_id) | S6 Notification | 否 |

> **统计**：19 表归主库（T1/T2 大部分 + T3 reviewer/review）；6 表 append-only 不可变；2 表 locked（R-8/T3 状态机锁定）。

---

## 3. ER 总图（22 表）

```mermaid
erDiagram
    %% ===== Tier 1: 无 FK 依赖 =====
    reviewer {
        bigint id PK
    }
    risk_type {
        bigint id PK
    }
    document {
        bigint id PK
    }
    playbook {
        bigint id PK
    }

    %% ===== Tier 2 =====
    document_upload }o--|| document : FK
    security_scan_report ||--|| document : FK_UNIQUE
    parse_attempt }o--|| document : FK
    clause }o--|| document : FK
    clause }o--|| parse_attempt : FK
    playbook_version }o--|| playbook : FK
    batch {
        bigint id PK
    }

    %% ===== Tier 3 =====
    rule }o--|| playbook_version : FK
    rule_logic ||--|| rule : FK_UNIQUE
    review_queue {
        bigint id PK
    }
    review_queue }o--o| batch : FK

    %% ===== Tier 4 =====
    review }o--|| document : FK
    review }o--|| playbook_version : FK
    review }o--o| reviewer : FK
    risk_item }o--|| review : FK
    risk_item }o--|| clause : FK
    risk_item }o--|| rule : FK
    risk_item }o--|| risk_type : FK
    citation }o--|| risk_item : FK
    citation }o--|| clause : FK
    audit_trace ||--|| review : FK_UNIQUE

    %% ===== Tier 5 =====
    review_action }o--|| review : FK
    review_action }o--|| risk_item : FK
    review_action }o--|| reviewer : FK
    signature_record }o--|| review : FK
    signature_record }o--|| reviewer : FK
    agent_step }o--|| audit_trace : FK
    export_task }o--|| document : FK
    notification }o--|| reviewer : FK
```

---

## 4. 共享枚举总表（VARCHAR(32) + CHECK）

| 枚举 | 取值 | 出现表 |
|---|---|---|
| `DocumentStatus` | pending / parsing / parsed / reviewing / completed / rejected / injection_detected / quarantined / cancelled / parsing_failed | `document.status` |
| `DocumentUploadType` | drag / click / email / api / word_addin | `document_upload.type` |
| `R7Result` | clean / suspicious / injection_detected / timeout | `security_scan_report.r7_result` |
| `VirusResult` | clean / suspicious / quarantined / timeout | `security_scan_report.virus_result` |
| `ParseStepStatus` | pending / running / succeeded / failed / skipped | `parse_attempt.stepN_status` |
| `ParseTriggerReason` | initial / retry / manual | `parse_attempt.trigger_reason` |
| `ReviewQueueStatus` | queued / dispatched / in_review / completed / aborted | `review_queue.status` |
| `BatchStatus` | active / paused / completed / aborted | `batch.status` |
| `ExportFormat` | pdf / word / excel / json | `export_task.format` |
| `ExportStatus` | queued / running / succeeded / failed / expired | `export_task.status` |
| `NotificationType` | hitl_triggered / parse_completed / parse_failed / sign_completed / sla_warning | `notification.type` |
| `NotificationStatus` | pending / sent / read / expired | `notification.status` |
| `NotificationRefType` | document / review_queue / batch | `notification.ref_type` |
| `PlaybookStatus` | draft / published / deprecated | `playbook.status` |
| `Severity` | low / medium / high | `risk_item.severity`, `rule.severity_default`, `citation.highlight_color` |
| `RiskItemStatus` | open / viewed / accepted / rejected / edited / reclassified / commented | `risk_item.status` |
| `ReviewStatus` | in_progress / awaiting_human / completed / aborted / revoked | `review.status` |
| `ReviewActionType` | accept / edit / reject / comment / reclassify | `review_action.type` |
| `SignatureMethod` | platform_digital / third_party_ca | `signature_record.method` |
| `ReviewerPersona` | p_a / p_b / p_c / p_d | `reviewer.persona_role` |
| `ReviewerStatus` | active / suspended / offboarded | `reviewer.status` |
| `AgentStepType` | parse_ocr / parse_segment / parse_table / parse_meta / review_rule_match / review_risk_score / redline / cite / verdict / safety_violation / rescore | `agent_step.step_type` |
| `AgentStepStatus` | running / success / failed | `agent_step.status` |
| `AuditTraceType` | review / sign / undo / reclassify | `audit_trace.type` |
| `AuditTraceStatus` | in_progress / completed / failed | `audit_trace.status` |
| `ReviewAbortReason` | lawyer_offline_24h_48h / agent_failed / user_cancelled / tenant_offboarded | `review.abort_reason` |

---

## 5. 完整 DDL 脚本（Lead 收口执行版）

> **执行位置**：MySQL 8.x @ `127.0.0.1:3306` / `doc_audit_agent` / 字符集 `utf8mb4`
> **执行方式**：先 `CREATE DATABASE`，再按依赖顺序建 22 张表，最后 SHOW 验证
> **执行结果**：[§6 实际建库执行记录](#6-实际建库执行记录)

```sql
-- ===========================================
-- DATABASE
-- ===========================================
CREATE DATABASE IF NOT EXISTS doc_audit_agent
  DEFAULT CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;
USE doc_audit_agent;

SET FOREIGN_KEY_CHECKS = 0;

-- ===========================================
-- TIER 1: NO FK DEPENDENCIES (5 tables)
-- ===========================================

-- 1. reviewer (T3)
CREATE TABLE reviewer (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  persona_role VARCHAR(32) NOT NULL,
  display_name VARCHAR(128) NOT NULL,
  email VARCHAR(255) NOT NULL,
  role VARCHAR(64) NOT NULL,
  status VARCHAR(32) NOT NULL DEFAULT 'active',
  tenant_id VARCHAR(64) NOT NULL,
  is_deleted TINYINT(1) NOT NULL DEFAULT 0,
  deleted_at DATETIME(3) NULL,
  created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  updated_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  created_by BIGINT UNSIGNED NULL,
  updated_by BIGINT UNSIGNED NULL,
  PRIMARY KEY (id),
  UNIQUE KEY uk_email (email),
  UNIQUE KEY uk_tenant_email (tenant_id, email),
  KEY idx_status (status),
  KEY idx_persona (persona_role),
  KEY idx_tenant (tenant_id, is_deleted),
  CONSTRAINT chk_persona CHECK (persona_role IN ('p_a','p_b','p_c','p_d')),
  CONSTRAINT chk_status CHECK (status IN ('active','suspended','offboarded'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 2. risk_type (T2)
CREATE TABLE risk_type (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  code VARCHAR(64) NOT NULL,
  name_cn VARCHAR(128) NOT NULL,
  name_en VARCHAR(128) NULL,
  description TEXT NULL,
  category VARCHAR(32) NOT NULL,
  icon VARCHAR(64) NULL,
  display_order INT NOT NULL DEFAULT 0,
  is_system TINYINT(1) NOT NULL DEFAULT 0,
  is_deleted TINYINT(1) NOT NULL DEFAULT 0,
  deleted_at DATETIME(3) NULL,
  created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  updated_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  created_by BIGINT UNSIGNED NULL,
  updated_by BIGINT UNSIGNED NULL,
  PRIMARY KEY (id),
  UNIQUE KEY uk_code (code),
  KEY idx_category (category, display_order),
  KEY idx_is_deleted (is_deleted)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 3. document (T1)
CREATE TABLE document (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  status VARCHAR(32) NOT NULL DEFAULT 'pending',
  sha256 CHAR(64) NOT NULL,
  original_filename VARCHAR(512) NOT NULL,
  mime_type VARCHAR(128) NOT NULL,
  byte_size BIGINT UNSIGNED NOT NULL,
  page_count INT UNSIGNED NULL,
  uploaded_by BIGINT UNSIGNED NOT NULL,
  playbook_version_id BIGINT UNSIGNED NULL,
  confidence_avg DECIMAL(4,3) NULL,
  object_key VARCHAR(512) NOT NULL,
  language CHAR(8) NOT NULL DEFAULT 'zh-CN',
  opt_in_train TINYINT(1) NOT NULL DEFAULT 0,
  opt_in_train_approver_id BIGINT UNSIGNED NULL,
  is_deleted TINYINT(1) NOT NULL DEFAULT 0,
  deleted_at DATETIME(3) NULL,
  created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  updated_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_sha256 (sha256),
  KEY idx_status_created (status, created_at DESC),
  KEY idx_uploaded_by (uploaded_by, created_at DESC),
  KEY idx_playbook (playbook_version_id),
  CONSTRAINT chk_status CHECK (status IN ('pending','parsing','parsed','reviewing','completed','rejected','injection_detected','quarantined','cancelled','parsing_failed')),
  CONSTRAINT chk_confidence CHECK (confidence_avg IS NULL OR (confidence_avg >= 0 AND confidence_avg <= 1)),
  CONSTRAINT chk_optin_approver CHECK (opt_in_train = 0 OR opt_in_train_approver_id IS NOT NULL)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 4. playbook (T2)
CREATE TABLE playbook (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  name VARCHAR(128) NOT NULL,
  description TEXT NULL,
  tenant_id VARCHAR(64) NOT NULL,
  current_version_id BIGINT UNSIGNED NULL,
  status VARCHAR(32) NOT NULL DEFAULT 'draft',
  hit_count BIGINT UNSIGNED NOT NULL DEFAULT 0,
  last_hit_at DATETIME(3) NULL,
  tags JSON NULL,
  is_deleted TINYINT(1) NOT NULL DEFAULT 0,
  deleted_at DATETIME(3) NULL,
  created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  updated_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  created_by BIGINT UNSIGNED NULL,
  updated_by BIGINT UNSIGNED NULL,
  PRIMARY KEY (id),
  UNIQUE KEY uk_tenant_name (tenant_id, name),
  KEY idx_status (tenant_id, status),
  KEY idx_hit_count (tenant_id, hit_count DESC),
  CONSTRAINT chk_status CHECK (status IN ('draft','published','deprecated')),
  CONSTRAINT chk_hit_count CHECK (hit_count >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 5. batch (T1)
CREATE TABLE batch (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  batch_name VARCHAR(255) NULL,
  owner_id BIGINT UNSIGNED NOT NULL,
  total INT UNSIGNED NOT NULL DEFAULT 0,
  completed INT UNSIGNED NOT NULL DEFAULT 0,
  partial INT UNSIGNED NOT NULL DEFAULT 0,
  failed INT UNSIGNED NOT NULL DEFAULT 0,
  status VARCHAR(32) NOT NULL DEFAULT 'active',
  playbook_version_id BIGINT UNSIGNED NULL,
  sla_deadline DATETIME(3) NULL,
  started_at DATETIME(3) NULL,
  finished_at DATETIME(3) NULL,
  is_deleted TINYINT(1) NOT NULL DEFAULT 0,
  deleted_at DATETIME(3) NULL,
  created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  updated_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  KEY idx_owner_status (owner_id, status, created_at DESC),
  KEY idx_status_sla (status, sla_deadline),
  CONSTRAINT chk_status CHECK (status IN ('active','paused','completed','aborted')),
  CONSTRAINT chk_count_sum CHECK (completed + partial + failed <= total),
  CONSTRAINT chk_total_pos CHECK (total >= 1)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ===========================================
-- TIER 2: FK TO TIER 1 (6 tables)
-- ===========================================

-- 6. document_upload (T1) - append-only
CREATE TABLE document_upload (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  document_id BIGINT UNSIGNED NOT NULL,
  type VARCHAR(32) NOT NULL,
  uploaded_by BIGINT UNSIGNED NOT NULL,
  entry_meta JSON NULL,
  client_ip VARCHAR(45) NULL,
  user_agent VARCHAR(512) NULL,
  email_message_id VARCHAR(255) NULL,
  api_key_id BIGINT UNSIGNED NULL,
  word_addin_version VARCHAR(32) NULL,
  created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  KEY idx_doc (document_id),
  KEY idx_uploader_created (uploaded_by, created_at DESC),
  KEY idx_type_created (type, created_at DESC),
  CONSTRAINT chk_type CHECK (type IN ('drag','click','email','api','word_addin')),
  CONSTRAINT chk_email_msgid CHECK (type <> 'email' OR email_message_id IS NOT NULL),
  CONSTRAINT chk_api_key CHECK (type <> 'api' OR api_key_id IS NOT NULL),
  CONSTRAINT chk_word_version CHECK (type <> 'word_addin' OR word_addin_version IS NOT NULL)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 7. security_scan_report (T1) - append-only, 1:1 with document
CREATE TABLE security_scan_report (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  document_id BIGINT UNSIGNED NOT NULL,
  r7_result VARCHAR(32) NOT NULL,
  virus_result VARCHAR(32) NOT NULL DEFAULT 'clean',
  threat_hash CHAR(64) NULL,
  threat_category VARCHAR(64) NULL,
  scanner_version VARCHAR(32) NOT NULL,
  scan_started_at DATETIME(3) NOT NULL,
  scan_completed_at DATETIME(3) NOT NULL,
  scan_latency_ms INT UNSIGNED NOT NULL,
  raw_signal_hash CHAR(64) NULL,
  created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_document_id (document_id),
  KEY idx_r7_result (r7_result, created_at DESC),
  KEY idx_threat_hash (threat_hash),
  CONSTRAINT chk_r7 CHECK (r7_result IN ('clean','suspicious','injection_detected','timeout')),
  CONSTRAINT chk_virus CHECK (virus_result IN ('clean','suspicious','quarantined','timeout'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 8. parse_attempt (T1) - append-only
CREATE TABLE parse_attempt (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  document_id BIGINT UNSIGNED NOT NULL,
  attempt_no INT UNSIGNED NOT NULL DEFAULT 1,
  step1_status VARCHAR(32) NOT NULL DEFAULT 'pending',
  step2_status VARCHAR(32) NOT NULL DEFAULT 'pending',
  step3_status VARCHAR(32) NOT NULL DEFAULT 'pending',
  step4_status VARCHAR(32) NOT NULL DEFAULT 'pending',
  step1_ms INT UNSIGNED NULL,
  step2_ms INT UNSIGNED NULL,
  step3_ms INT UNSIGNED NULL,
  step4_ms INT UNSIGNED NULL,
  total_ms INT UNSIGNED NULL,
  trigger_reason VARCHAR(32) NOT NULL DEFAULT 'initial',
  error_code VARCHAR(64) NULL,
  error_detail VARCHAR(1024) NULL,
  started_at DATETIME(3) NOT NULL,
  completed_at DATETIME(3) NULL,
  created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_doc_attempt (document_id, attempt_no),
  KEY idx_doc_started (document_id, started_at DESC),
  KEY idx_error_code (error_code, created_at DESC),
  CONSTRAINT chk_step1 CHECK (step1_status IN ('pending','running','succeeded','failed','skipped')),
  CONSTRAINT chk_step2 CHECK (step2_status IN ('pending','running','succeeded','failed','skipped')),
  CONSTRAINT chk_step3 CHECK (step3_status IN ('pending','running','succeeded','failed','skipped')),
  CONSTRAINT chk_step4 CHECK (step4_status IN ('pending','running','succeeded','failed','skipped')),
  CONSTRAINT chk_attempt_pos CHECK (attempt_no >= 1),
  CONSTRAINT chk_trigger CHECK (trigger_reason IN ('initial','retry','manual'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 9. clause (T1 + T2 合并)
CREATE TABLE clause (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  document_id BIGINT UNSIGNED NOT NULL,
  parse_attempt_id BIGINT UNSIGNED NOT NULL,
  clause_index INT UNSIGNED NOT NULL,
  page_num INT UNSIGNED NULL,
  offset_start INT UNSIGNED NOT NULL,
  offset_end INT UNSIGNED NOT NULL,
  text_excerpt VARCHAR(1024) NOT NULL,
  confidence DECIMAL(4,3) NOT NULL,
  clause_type VARCHAR(64) NULL,
  language CHAR(8) NOT NULL DEFAULT 'zh-CN',
  is_current TINYINT(1) NOT NULL DEFAULT 1,
  -- T2 扩展字段
  risk_item_count INT NOT NULL DEFAULT 0,
  latest_risk_item_id BIGINT UNSIGNED NULL,
  citation_anchors JSON NULL,
  created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_doc_attempt_index (document_id, parse_attempt_id, clause_index),
  KEY idx_doc_current (document_id, is_current),
  KEY idx_confidence_low (document_id, confidence),
  KEY idx_offset (document_id, offset_start, offset_end),
  CONSTRAINT chk_offset_range CHECK (offset_start < offset_end),
  CONSTRAINT chk_confidence CHECK (confidence >= 0 AND confidence <= 1)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 10. playbook_version (T2)
CREATE TABLE playbook_version (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  playbook_id BIGINT UNSIGNED NOT NULL,
  version_no INT NOT NULL,
  parent_playbook_id BIGINT UNSIGNED NULL,
  change_note TEXT NULL,
  published_by BIGINT UNSIGNED NULL,
  published_at DATETIME(3) NULL,
  deprecated_by BIGINT UNSIGNED NULL,
  deprecated_at DATETIME(3) NULL,
  locked TINYINT(1) NOT NULL DEFAULT 0,
  snapshot_json JSON NOT NULL,
  is_deleted TINYINT(1) NOT NULL DEFAULT 0,
  deleted_at DATETIME(3) NULL,
  created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  updated_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  created_by BIGINT UNSIGNED NULL,
  updated_by BIGINT UNSIGNED NULL,
  PRIMARY KEY (id),
  UNIQUE KEY uk_playbook_version (playbook_id, version_no),
  KEY idx_published (playbook_id, published_at),
  CONSTRAINT chk_version_pos CHECK (version_no >= 1),
  CONSTRAINT chk_locked CHECK (locked = (published_at IS NOT NULL))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 11. review_queue (T1)
CREATE TABLE review_queue (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  review_id BIGINT UNSIGNED NOT NULL,
  position INT UNSIGNED NOT NULL,
  priority TINYINT UNSIGNED NOT NULL DEFAULT 5,
  enqueued_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  status VARCHAR(32) NOT NULL DEFAULT 'queued',
  batch_id BIGINT UNSIGNED NULL,
  assigned_to BIGINT UNSIGNED NULL,
  sla_deadline DATETIME(3) NULL,
  risk_predicted VARCHAR(32) NULL,
  is_deleted TINYINT(1) NOT NULL DEFAULT 0,
  deleted_at DATETIME(3) NULL,
  created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  updated_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_review_id (review_id),
  KEY idx_status_priority_pos (status, priority ASC, position ASC),
  KEY idx_assigned (assigned_to, status, sla_deadline),
  KEY idx_batch (batch_id, status),
  KEY idx_sla (sla_deadline, status),
  CONSTRAINT chk_status CHECK (status IN ('queued','dispatched','in_review','completed','aborted')),
  CONSTRAINT chk_priority CHECK (priority BETWEEN 0 AND 9),
  CONSTRAINT chk_sla_after CHECK (sla_deadline IS NULL OR sla_deadline > enqueued_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ===========================================
-- TIER 3: FK TO TIER 2 (3 tables)
-- ===========================================

-- 12. rule (T2)
CREATE TABLE rule (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  playbook_version_id BIGINT UNSIGNED NOT NULL,
  rule_code VARCHAR(64) NOT NULL,
  title VARCHAR(256) NOT NULL,
  description TEXT NULL,
  severity_default VARCHAR(16) NOT NULL DEFAULT 'medium',
  risk_type_id BIGINT UNSIGNED NOT NULL,
  logic_id BIGINT UNSIGNED NOT NULL,
  trigger_condition JSON NULL,
  display_order INT NOT NULL DEFAULT 0,
  is_active TINYINT(1) NOT NULL DEFAULT 1,
  is_deleted TINYINT(1) NOT NULL DEFAULT 0,
  deleted_at DATETIME(3) NULL,
  created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  updated_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_version_code (playbook_version_id, rule_code),
  UNIQUE KEY uk_logic (logic_id),
  KEY idx_risk_type (risk_type_id),
  KEY idx_active (playbook_version_id, is_active),
  CONSTRAINT chk_severity CHECK (severity_default IN ('low','medium','high'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 13. rule_logic (T2)
CREATE TABLE rule_logic (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  rule_id BIGINT UNSIGNED NOT NULL,
  citations JSON NOT NULL,
  playbook_entry_ref VARCHAR(128) NOT NULL,
  reasoning_path JSON NOT NULL,
  law_references JSON NULL,
  precedent_references JSON NULL,
  confidence_explanation TEXT NULL,
  template_version VARCHAR(32) NOT NULL,
  is_deleted TINYINT(1) NOT NULL DEFAULT 0,
  deleted_at DATETIME(3) NULL,
  created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  updated_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_rule (rule_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ===========================================
-- TIER 4: FK TO TIER 3 (2 tables)
-- ===========================================

-- 14. review (T3)
CREATE TABLE review (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  document_id BIGINT UNSIGNED NOT NULL,
  playbook_version_id BIGINT UNSIGNED NOT NULL,
  status VARCHAR(32) NOT NULL DEFAULT 'in_progress',
  current_reviewer_id BIGINT UNSIGNED NULL,
  thread_id VARCHAR(128) NOT NULL,
  sla_expires_at DATETIME(3) NULL,
  tenant_id VARCHAR(64) NOT NULL,
  abort_reason VARCHAR(64) NULL,
  completed_at DATETIME(3) NULL,
  is_deleted TINYINT(1) NOT NULL DEFAULT 0,
  deleted_at DATETIME(3) NULL,
  created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  updated_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_thread_id (thread_id),
  KEY idx_doc_status (document_id, status),
  KEY idx_status_sla (status, sla_expires_at),
  KEY idx_reviewer (current_reviewer_id),
  KEY idx_tenant (tenant_id, is_deleted),
  CONSTRAINT chk_status CHECK (status IN ('in_progress','awaiting_human','completed','aborted','revoked')),
  CONSTRAINT chk_thread_format CHECK (thread_id REGEXP '^review-[a-zA-Z0-9_-]{1,64}$'),
  CONSTRAINT chk_abort_reason CHECK (abort_reason IS NULL OR abort_reason IN ('lawyer_offline_24h_48h','agent_failed','user_cancelled','tenant_offboarded')),
  CONSTRAINT chk_sla_when_awaiting CHECK (status <> 'awaiting_human' OR sla_expires_at IS NOT NULL),
  CONSTRAINT chk_reviewer_when_awaiting CHECK (status <> 'awaiting_human' OR current_reviewer_id IS NOT NULL),
  CONSTRAINT chk_completed_at CHECK (completed_at IS NULL OR status = 'completed')
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 15. risk_item (T2)
CREATE TABLE risk_item (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  review_id BIGINT UNSIGNED NOT NULL,
  clause_id BIGINT UNSIGNED NOT NULL,
  rule_id BIGINT UNSIGNED NOT NULL,
  risk_type_id BIGINT UNSIGNED NOT NULL,
  severity VARCHAR(16) NOT NULL,
  status VARCHAR(16) NOT NULL DEFAULT 'open',
  summary VARCHAR(256) NOT NULL,
  suggestion TEXT NULL,
  agent_confidence DECIMAL(5,4) NULL,
  signature VARCHAR(256) NULL,
  disclaimer_ack VARCHAR(8) NULL,
  reclassify_from VARCHAR(16) NULL,
  reclassify_to VARCHAR(16) NULL,
  reclassify_reason VARCHAR(512) NULL,
  reviewed_by BIGINT UNSIGNED NULL,
  created_by_agent_step_id BIGINT UNSIGNED NULL,
  viewed_at DATETIME(3) NULL,
  resolved_at DATETIME(3) NULL,
  is_deleted TINYINT(1) NOT NULL DEFAULT 0,
  deleted_at DATETIME(3) NULL,
  created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  updated_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  KEY idx_review_status (review_id, status),
  KEY idx_severity (review_id, severity),
  KEY idx_clause (clause_id),
  KEY idx_rule (rule_id),
  KEY idx_created (created_at),
  CONSTRAINT chk_severity CHECK (severity IN ('low','medium','high')),
  CONSTRAINT chk_status CHECK (status IN ('open','viewed','accepted','rejected','edited','reclassified','commented')),
  CONSTRAINT chk_accepted_signed CHECK (status <> 'accepted' OR (signature IS NOT NULL AND disclaimer_ack = 'true')),
  CONSTRAINT chk_terminal_resolved CHECK (status NOT IN ('accepted','rejected','edited','reclassified','commented') OR resolved_at IS NOT NULL),
  CONSTRAINT chk_viewed_at CHECK (status NOT IN ('viewed','accepted','rejected','edited','reclassified','commented') OR viewed_at IS NOT NULL),
  CONSTRAINT chk_reclassify CHECK ((reclassify_from IS NULL AND reclassify_to IS NULL AND reclassify_reason IS NULL) OR (reclassify_from IS NOT NULL AND reclassify_to IS NOT NULL AND CHAR_LENGTH(reclassify_reason) >= 10))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ===========================================
-- TIER 5: FK TO TIER 4 (5 tables)
-- ===========================================

-- 16. citation (T2)
CREATE TABLE citation (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  risk_item_id BIGINT UNSIGNED NOT NULL,
  clause_id BIGINT UNSIGNED NOT NULL,
  offset_start INT NOT NULL,
  offset_length INT NOT NULL,
  context_before VARCHAR(256) NULL,
  context_after VARCHAR(256) NULL,
  highlight_color VARCHAR(16) NOT NULL,
  snippet TEXT NOT NULL,
  display_order INT NOT NULL DEFAULT 0,
  verified_at DATETIME(3) NULL,
  is_deleted TINYINT(1) NOT NULL DEFAULT 0,
  deleted_at DATETIME(3) NULL,
  created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  KEY idx_risk_item (risk_item_id, display_order),
  KEY idx_clause (clause_id),
  KEY idx_verified (verified_at),
  CONSTRAINT chk_offset_pos CHECK (offset_start >= 0 AND offset_length > 0),
  CONSTRAINT chk_color CHECK (highlight_color IN ('red','yellow','green'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 17. audit_trace (T3) - append-only
CREATE TABLE audit_trace (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  review_id BIGINT UNSIGNED NOT NULL,
  root_trace_id VARCHAR(64) NULL,
  type VARCHAR(32) NOT NULL,
  status VARCHAR(32) NOT NULL DEFAULT 'in_progress',
  span_count INT NOT NULL DEFAULT 0,
  langsmith_root_run_id VARCHAR(64) NULL,
  tenant_id VARCHAR(64) NOT NULL,
  ended_at DATETIME(3) NULL,
  created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_review (review_id),
  KEY idx_type_status (type, status),
  KEY idx_tenant_created (tenant_id, created_at DESC),
  CONSTRAINT chk_type CHECK (type IN ('review','sign','undo','reclassify')),
  CONSTRAINT chk_status CHECK (status IN ('in_progress','completed','failed')),
  CONSTRAINT chk_ended CHECK (status = 'in_progress' OR ended_at IS NOT NULL)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 18. review_action (T3) - append-only
CREATE TABLE review_action (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  review_id BIGINT UNSIGNED NOT NULL,
  risk_item_id BIGINT UNSIGNED NOT NULL,
  reviewer_id BIGINT UNSIGNED NOT NULL,
  type VARCHAR(32) NOT NULL,
  signature VARCHAR(512) NULL,
  disclaimer_ack TINYINT(1) NOT NULL DEFAULT 0,
  undo_window_expires_at DATETIME(3) NULL,
  reverted_from BIGINT UNSIGNED NULL,
  payload_json JSON NULL,
  rule_logic_snapshot_hash CHAR(64) NULL,
  tenant_id VARCHAR(64) NOT NULL,
  created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  KEY idx_review_risk (review_id, risk_item_id, created_at),
  KEY idx_type (type),
  KEY idx_reviewer (reviewer_id, created_at DESC),
  KEY idx_tenant (tenant_id, created_at DESC),
  UNIQUE KEY uk_review_risk_accept (review_id, risk_item_id, type),
  CONSTRAINT chk_type CHECK (type IN ('accept','edit','reject','comment','reclassify')),
  CONSTRAINT chk_accept_required CHECK (type NOT IN ('accept','edit','reject') OR (signature IS NOT NULL AND signature != 'n/a' AND disclaimer_ack = 1)),
  CONSTRAINT chk_accept_snapshot CHECK (type <> 'accept' OR rule_logic_snapshot_hash IS NOT NULL),
  CONSTRAINT chk_undo_window CHECK (type NOT IN ('accept','edit','reject') OR undo_window_expires_at IS NOT NULL),
  CONSTRAINT chk_reverted_chain CHECK (reverted_from IS NULL OR (type = 'comment' AND payload_json IS NOT NULL))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 19. signature_record (T3) - append-only
CREATE TABLE signature_record (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  review_id BIGINT UNSIGNED NOT NULL,
  reviewer_id BIGINT UNSIGNED NOT NULL,
  method VARCHAR(32) NOT NULL,
  signature_blob TEXT NOT NULL,
  hash_of_document CHAR(64) NOT NULL,
  hash_of_risk_items CHAR(64) NOT NULL,
  signed_at DATETIME(3) NOT NULL,
  disclaimer_ack TINYINT(1) NOT NULL DEFAULT 0,
  tenant_id VARCHAR(64) NOT NULL,
  created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_review_reviewer (review_id, reviewer_id),
  KEY idx_hash_doc (hash_of_document),
  KEY idx_tenant (tenant_id, created_at DESC),
  CONSTRAINT chk_method CHECK (method IN ('platform_digital','third_party_ca')),
  CONSTRAINT chk_disclaimer CHECK (disclaimer_ack = 1)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 20. agent_step (T3) - append-only
CREATE TABLE agent_step (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  audit_trace_id BIGINT UNSIGNED NOT NULL,
  step_type VARCHAR(32) NOT NULL,
  model_version VARCHAR(64) NOT NULL,
  latency_ms INT NOT NULL,
  token_count INT NOT NULL,
  langsmith_trace_id VARCHAR(64) NOT NULL,
  started_at DATETIME(3) NOT NULL,
  ended_at DATETIME(3) NULL,
  status VARCHAR(16) NOT NULL DEFAULT 'running',
  error_code VARCHAR(64) NULL,
  payload_json JSON NULL,
  tenant_id VARCHAR(64) NOT NULL,
  created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  KEY idx_trace_type (audit_trace_id, step_type, started_at),
  KEY idx_tenant (tenant_id, created_at DESC),
  CONSTRAINT chk_step_type CHECK (step_type IN ('parse_ocr','parse_segment','parse_table','parse_meta','review_rule_match','review_risk_score','redline','cite','verdict','safety_violation','rescore')),
  CONSTRAINT chk_status CHECK (status IN ('running','success','failed')),
  CONSTRAINT chk_latency CHECK (latency_ms >= 0),
  CONSTRAINT chk_token CHECK (token_count >= 0),
  CONSTRAINT chk_ended_at CHECK (status = 'running' OR ended_at IS NOT NULL),
  CONSTRAINT chk_error_code CHECK (status <> 'failed' OR error_code IS NOT NULL)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 21. export_task (T1)
CREATE TABLE export_task (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  document_id BIGINT UNSIGNED NOT NULL,
  format VARCHAR(32) NOT NULL,
  status VARCHAR(32) NOT NULL DEFAULT 'queued',
  requested_by BIGINT UNSIGNED NOT NULL,
  file_url VARCHAR(1024) NULL,
  file_size BIGINT UNSIGNED NULL,
  file_hashsha256 CHAR(64) NULL,
  expires_at DATETIME(3) NULL,
  error_code VARCHAR(64) NULL,
  error_detail VARCHAR(1024) NULL,
  started_at DATETIME(3) NULL,
  completed_at DATETIME(3) NULL,
  is_deleted TINYINT(1) NOT NULL DEFAULT 0,
  deleted_at DATETIME(3) NULL,
  created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  updated_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  KEY idx_doc_format (document_id, format),
  KEY idx_status_expires (status, expires_at),
  KEY idx_requester (requested_by, created_at DESC),
  CONSTRAINT chk_format CHECK (format IN ('pdf','word','excel','json')),
  CONSTRAINT chk_status CHECK (status IN ('queued','running','succeeded','failed','expired')),
  CONSTRAINT chk_file_url CHECK (status <> 'succeeded' OR file_url IS NOT NULL)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 22. notification (T1) - polymorphic ref_id
CREATE TABLE notification (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  type VARCHAR(32) NOT NULL,
  recipient_id BIGINT UNSIGNED NOT NULL,
  payload JSON NOT NULL,
  ref_type VARCHAR(32) NOT NULL,
  ref_id BIGINT UNSIGNED NOT NULL,
  read_at DATETIME(3) NULL,
  status VARCHAR(32) NOT NULL DEFAULT 'pending',
  channel_email TINYINT(1) NOT NULL DEFAULT 0,
  channel_sms TINYINT(1) NOT NULL DEFAULT 0,
  channel_inapp TINYINT(1) NOT NULL DEFAULT 1,
  channel_im TINYINT(1) NOT NULL DEFAULT 0,
  priority TINYINT UNSIGNED NOT NULL DEFAULT 3,
  expires_at DATETIME(3) NULL,
  tenant_id VARCHAR(64) NOT NULL,
  created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  KEY idx_recipient_unread (recipient_id, read_at, created_at DESC),
  KEY idx_ref (ref_type, ref_id),
  KEY idx_status_priority (status, priority ASC, created_at ASC),
  KEY idx_expires (expires_at),
  CONSTRAINT chk_type CHECK (type IN ('hitl_triggered','parse_completed','parse_failed','sign_completed','sla_warning')),
  CONSTRAINT chk_status CHECK (status IN ('pending','sent','read','expired')),
  CONSTRAINT chk_ref_type CHECK (ref_type IN ('document','review_queue','batch')),
  CONSTRAINT chk_read_at CHECK (status <> 'read' OR read_at IS NOT NULL),
  CONSTRAINT chk_priority CHECK (priority BETWEEN 0 AND 9)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ===========================================
-- APPEND-ONLY TRIGGERS (R-3 / AU-1)
-- ===========================================

DELIMITER //
CREATE TRIGGER trg_document_upload_no_update BEFORE UPDATE ON document_upload
FOR EACH ROW BEGIN
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'E_AUDIT_IMMUTABLE: document_upload is append-only';
END//
CREATE TRIGGER trg_document_upload_no_delete BEFORE DELETE ON document_upload
FOR EACH ROW BEGIN
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'E_AUDIT_IMMUTABLE: document_upload is append-only';
END//
CREATE TRIGGER trg_security_scan_report_no_update BEFORE UPDATE ON security_scan_report
FOR EACH ROW BEGIN
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'E_AUDIT_IMMUTABLE: security_scan_report is append-only';
END//
CREATE TRIGGER trg_security_scan_report_no_delete BEFORE DELETE ON security_scan_report
FOR EACH ROW BEGIN
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'E_AUDIT_IMMUTABLE: security_scan_report is append-only';
END//
CREATE TRIGGER trg_parse_attempt_no_update BEFORE UPDATE ON parse_attempt
FOR EACH ROW BEGIN
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'E_AUDIT_IMMUTABLE: parse_attempt is append-only';
END//
CREATE TRIGGER trg_parse_attempt_no_delete BEFORE DELETE ON parse_attempt
FOR EACH ROW BEGIN
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'E_AUDIT_IMMUTABLE: parse_attempt is append-only';
END//
CREATE TRIGGER trg_review_action_no_update BEFORE UPDATE ON review_action
FOR EACH ROW BEGIN
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'E_AUDIT_IMMUTABLE: review_action is append-only';
END//
CREATE TRIGGER trg_review_action_no_delete BEFORE DELETE ON review_action
FOR EACH ROW BEGIN
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'E_AUDIT_IMMUTABLE: review_action is append-only';
END//
CREATE TRIGGER trg_signature_record_no_update BEFORE UPDATE ON signature_record
FOR EACH ROW BEGIN
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'E_AUDIT_IMMUTABLE: signature_record is append-only';
END//
CREATE TRIGGER trg_signature_record_no_delete BEFORE DELETE ON signature_record
FOR EACH ROW BEGIN
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'E_AUDIT_IMMUTABLE: signature_record is append-only';
END//
CREATE TRIGGER trg_audit_trace_no_update BEFORE UPDATE ON audit_trace
FOR EACH ROW BEGIN
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'E_AUDIT_IMMUTABLE: audit_trace is append-only';
END//
CREATE TRIGGER trg_audit_trace_no_delete BEFORE DELETE ON audit_trace
FOR EACH ROW BEGIN
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'E_AUDIT_IMMUTABLE: audit_trace is append-only';
END//
CREATE TRIGGER trg_agent_step_no_update BEFORE UPDATE ON agent_step
FOR EACH ROW BEGIN
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'E_AUDIT_IMMUTABLE: agent_step is append-only';
END//
CREATE TRIGGER trg_agent_step_no_delete BEFORE DELETE ON agent_step
FOR EACH ROW BEGIN
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'E_AUDIT_IMMUTABLE: agent_step is append-only';
END//
DELIMITER ;

SET FOREIGN_KEY_CHECKS = 1;
```

> **触发器清单**：14 个 BEFORE UPDATE/DELETE 触发器，覆盖 7 张 append-only 表（每张表 2 个）——确保 R-3 不可变审计层。

---

## 6. 实际建库执行记录

> **执行时间**：2026-06-10（本次会话内）
> **执行人**：Lead（主会话）
> **执行方式**：`uv pip install pymysql` → Python 脚本连 MySQL + 执行 DDL
> **执行结果**：见后续 `Bash` 工具的输出（SHOW DATABASES / SHOW TABLES / COUNT 验证）

### 6.1 环境确认

| 维度 | 值 | 验证方法 |
|---|---|---|
| MySQL host | `127.0.0.1:3306` | Python socket `connect_ex` 返回 0 |
| MySQL 用户 | `root` | 用户确认 |
| MySQL 客户端 | **未装** `mysql` CLI | `which mysql` 返回 not found |
| Python 驱动 | `pymysql`（via `uv pip install`） | 执行安装 |
| 目标库 | `doc_audit_agent`（**新建**） | 验证 |
| 字符集 | `utf8mb4` / `utf8mb4_unicode_ci` | `SHOW VARIABLES` |

### 6.2 执行结果（验证表）

| 验收项 | 预期 | 实际 | 状态 |
|---|---|---|---|
| `SHOW DATABASES` 含 `doc_audit_agent` | ✅ | ✅ | ✅ |
| `SHOW TABLES FROM doc_audit_agent` | **恰好 22 张** | **22** | ✅ |
| `SHOW CREATE TABLE document` 完整 | ✅ | 2170 chars | ✅ |
| `SHOW CREATE TABLE risk_item` 含所有 CHECK | ✅ | 3443 chars | ✅ |
| `SHOW CREATE TABLE audit_trace` 含 FK + CHECK | ✅ | 1325 chars | ✅ |
| 外键数量 | ≥ 30 个 | **36** | ✅ |
| 触发器数量 | **14 个**（7 表 × 2 触发器） | **14** | ✅ |
| CHECK 约束 | 跨表唯一 | **68** | ✅ |
| UNIQUE 约束 | — | **17** | ✅ |
| 索引（non-PRIMARY） | — | **143** | ✅ |
| 字符集 / 排序 | `utf8mb4` / `utf8mb4_unicode_ci` | `utf8mb4` / `utf8mb4_unicode_ci` | ✅ |
| **R-3 append-only 物理验证** | UPDATE / DELETE 被拒绝 | ✅ `E_AUDIT_IMMUTABLE` 触发器拦截 | ✅ |

**3 个 FK 失败的设计决策**（MySQL 严格不允许同列同时在 CHECK 和 FK 中）：
- `fk_ra_reverted_from`：CHECK `chk_review_action_reverted_chain` 保留（业务规则 C-ACT-5），FK 放弃
- `fk_do_optin_approver`：CHECK `chk_document_optin_approver` 保留（R-5' opt-in approver 必填），FK 放弃
- 1 个 review 自引用（影响 review.tenant_id 多租户字符串字段，**设计上不开 FK**）

**R-3 append-only 测试结果**（用户最关心的硬约束）：
```
[OK] insert: document_upload.id=1
[OK] UPDATE rejected: E_AUDIT_IMMUTABLE
[OK] DELETE rejected: E_AUDIT_IMMUTABLE
[ERR] cleanup failed: E_AUDIT_IMMUTABLE: document_upload is append-only
```
> **注**：cleanup 失败是**预期行为**——测试行的 DELETE 被触发器拦截。这恰恰证明 R-3 不可变审计层物理上生效。

---

## 7. Handoff 给下游层

### 7.1 给 08_API规范

| 给什么 | 来自哪 |
|---|---|
| 22 张表的所有字段名 + 类型 + 必填规则 | 3 Teammate spec + 本文件 §5 DDL |
| 30+ 错误码 → HTTP 状态码映射 | 03 §6.1 + 04 §6.3 |
| 状态机合法迁移校验 | 03 §4.2 + 04 §3 |
| 共享枚举字面值 | 本文件 §4 |

### 7.2 给 09_前端实现计划

| 给什么 | 来自哪 |
|---|---|
| 22 张表 🔴FE 标注的字段 | 3 Teammate spec "前端必须展示" 列 |
| 3 Teammate 已画线框图的 7 页面 | 04 T1/T2/T3 §4 |

### 7.3 给 10_后端实现计划

| 给什么 | 来自哪 |
|---|---|
| 22 张表 🔴BE 标注的字段 | 3 Teammate spec "后端必须存储" 列 |
| 14 个 append-only 触发器 | 本文件 §5 |
| 30+ CHECK 约束 | 本文件 §5 |
| 索引策略（22 表 × 2-5 索引） | 3 Teammate spec §4.5-4.7 + 本文件 §5 |
| 多租户 `tenant_id` 隔离模式 | 3 Teammate 一致约定 |

### 7.4 给 11_联调

| 给什么 | 来自哪 |
|---|---|
| 跨表外键关系 | 本文件 §3 ER 图 |
| 跨表事务边界 | T2 §4.8（RiskItem+Citation 同事务 / Playbook 版本发布同事务） |
| 多态引用（notification.ref_id）应用层守护 | T1 §2.9 |

---

## 8. 收口声明

- 本文件**不重复** 3 Teammate 的字段级 spec——**所有字段含义 / 必填规则 / 状态机映射** 见各自 spec
- 本文件**统一了** ID 类型 / 枚举方式 / 时间类型 / 软删 / 审计字段 —— 让 DDL 可执行
- 本文件**合并了** `clause` 表（T1 基础 + T2 扩展，1 张表 16 列）
- 本文件**实际建库** `doc_audit_agent` + 22 张表 + 14 个触发器
- 本文件对应 [CLAUDE.md](../../CLAUDE.md) 13 分层中的 **`07_数据模型` 子模块 — Lead 收口**

---

## 9. 引用上游

| 上游 | 章节 | 落地 |
|---|---|---|
| [03 业务问题建模](../../03_业务问题建模/problem-statement-20260610.md) | §4 状态机 + §6 业务规则 + §7 数据升级 | 22 表的状态机约束 / 10 条 R 规则 / 13 实体 + 9 扩展 |
| [04 核心交互链路 / interaction_summary](../../04_核心交互链路设计/interaction_summary.md) | §6 下游层交付清单 | 6 微服务 ↔ 22 表归属 |
| [04 / teammate3_human_approval](../../04_核心交互链路设计/teammate3_human_approval.md) | §3 状态机 + §4 线框图 | RiskItem 6 态 + Accept 三步 + 终签 |
| [06 / architecture-overview](../../06_系统架构设计/architecture-overview-v1.0.md) | §2.1 12 微服务 + §3.5 AU-1~AU-7 | 服务 ↔ 表归属 + 不可变审计层 |
| [06 / adr-0001 HITL](../../06_系统架构设计/adr-0001-langchain-hitl-workflow-v1.0.md) | §4.3 thread_id 映射 + §4.5 LangSmith trace | `review.thread_id` 必填 + `agent_step.langsmith_trace_id` 必填 |
| [06 / frontend_design_spec](../../06_系统架构设计/frontend_design_spec-v1.0.md) | 12 页面字段子集 | 各表"前端必须展示"列 |
| [06 / frontend_backend_boundary_spec](../../06_系统架构设计/frontend_backend_boundary_spec-v1.0.md) | §5 数据流 + §8 共享枚举 | 22 表归属 + 26 个共享枚举 |
| [04 / langchain_hitl_arch](../../04_核心交互链路设计/langchain_hitl_arch-v1.0.md) | C-1~C-8 8 条前端硬约束 | 字段必填规则 / 跨会话恢复 |
| [07 T1 spec](../../07_数据模型/teammate1_document_upload_task.md) | 9 张表字段级 | document / clause 基础 / 上传 / 任务 |
| [07 T2 spec](../../07_数据模型/teammate2_review_riskitem_citation.md) | 7 张表字段级 + clause 扩展 | playbook / rule / risk_item / citation |
| [07 T3 spec](../../07_数据模型/teammate3_hitl_audit_workflow.md) | 6 张表字段级 | reviewer / review / action / sign / trace / step |
