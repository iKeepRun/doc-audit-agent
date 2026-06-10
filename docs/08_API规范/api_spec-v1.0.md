---
title: API 规范 v1.0
role: Lead 收口（不写代码 / 不绑框架；只定 endpoint 契约）
version: 1.0
generated_at: 2026-06-10
inputs:
  - ../../06_系统架构设计/data_model_spec-v1.0.md（22 表 schema）
  - ../../06_系统架构设计/architecture-overview-v1.0.md（12 微服务边界 + NFR + 跨层访问规则）
  - ../../06_系统架构设计/frontend_backend_boundary_spec-v1.0.md（数据流 + 操作流 + 错误码 + 共享枚举）
  - ../../06_系统架构设计/adr-0001-langchain-hitl-workflow-v1.0.md（HITL 决策 + thread_id 映射 + LangSmith trace）
  - ../../04_核心交互链路设计/langchain_hitl_arch-v1.0.md（8 条前端硬约束 C-1~C-8）
  - ../../04_核心交互链路设计/interaction_summary.md（3 段链路时序 + 30 错误码）
  - ../../03_业务问题建模/problem-statement-20260610.md（6 UC + 4 状态机 + 10 R 规则）
downstream_consumers:
  - 09_前端实现计划（拿 endpoint + 响应 schema 写 service client + Mock）
  - 10_后端实现计划（拿 endpoint 写 controller + ORM 映射）
  - 11_联调（拿错误码 + 联调顺序写测试用例）
scope: 不自主发散；所有 endpoint 来自 7 份上游文档的具体内容
---

# API 规范 v1.0

> **本文件是 08_API规范 层的**单一收口文档**，不写 OpenAPI YAML（那是 09 阶段的产物）。
> 内容：API 协议 / 端点目录 / 请求-响应 schema / 错误码 / SSE 实时约定 / **前后端联调接入顺序**。
>
> **目标读者**：
> - 09_前端实现计划：拿 endpoint 路径 + 响应 schema 写 service client（typescript-fetch / axios / etc.）
> - 10_后端实现计划：拿 endpoint 路径 + 请求 schema 写 controller（FastAPI / Spring / etc.）
> - 11_联调：拿联调顺序 + 错误码写测试用例

---

## 0. 文档元信息

| 维度 | 取值 | 来源 |
|---|---|---|
| 协议 | HTTPS / JSON（UTF-8）| 06 architecture §1.2 |
| Base URL（开发）| `https://dev.doc-audit-agent.local/api/v1` | 06 architecture §4.1 |
| Base URL（生产）| `https://api.doc-audit-agent.com/api/v1` | 06 architecture §4.1 |
| API 版本策略 | URL 路径前缀（`/api/v1/`）| 08 index.md §18 |
| 鉴权 | OIDC + JWT（Bearer Token in `Authorization` header）+ Tenant ID（`X-Tenant-Id` header）| 06 architecture §3.3 + §1.1 C4 |
| 多租户 | **所有 endpoint 必须含 `X-Tenant-Id` header**（隔离边界，DB 层 `tenant_id` 列兜底）| 06 §1.1 + boundary §1 P-4 |
| 实时推送 | Server-Sent Events (SSE)，`text/event-stream`，5s 心跳 | 04 §5 P-4 + 06 §4.1 |
| 长轮询 | **禁用**（仅 SSE 推送 + 主动 GET 拉取）| boundary §1 P-5 |
| 限流 | 全局 100 req/s per tenant；上传 5 req/s per tenant；导出 2 req/s per tenant | 06 architecture §3.4 X-4 |
| 分页 | `?page=1&page_size=20`，最大 100 | 08 index.md §19 |
| 排序 | `?sort=field,-field2`（`-` 前缀 = 降序）| 08 index.md §19 |
| 过滤 | `?filter[field]=value&filter[field__gte]=value`（`__gte` / `__lte` / `__in` / `__like`）| 08 index.md §19 |

---

## 1. 全局约定

### 1.1 鉴权（所有非公开 endpoint）

```http
GET /api/v1/documents
Authorization: Bearer <jwt_token>          # OIDC JWT，HS256/RS256
X-Tenant-Id: t_abc123                      # 多租户隔离
Content-Type: application/json; charset=utf-8
```

**JWT 载荷**（最小化）：
```json
{
  "sub": "reviewer_xyz",         // reviewer_id
  "tenant_id": "t_abc123",        // 与 X-Tenant-Id 必须一致
  "persona": "p_b",                // p_a / p_b / p_c / p_d（来自 reviewer.persona_role）
  "exp": 1749590400
}
```

**4 类 Persona 权限矩阵**（来自 06 §1.1 + 03 §2.3）：

| Persona | 端点范围 |
|---|---|
| **p_a**（法务总监）| 全部 + Playbook 管理 + 终签 + 审计导出 |
| **p_b**（一线法务）| Issue 操作（Accept/Edit/Reject/Comment/Reclassify）+ Issue 列表 + Review 详情 |
| **p_c**（业务 owner）| 上传 + Issue 列表（只读） + Comment + 历史 |
| **p_d**（合规 / 审计）| 审计导出 + 通知中心（只读）+ 历史 |

### 1.2 多租户隔离

- **必须**每个请求带 `X-Tenant-Id` header
- 后端**强制校验**：`X-Tenant-Id` 必须与 JWT `tenant_id` 一致（**不一致 → 401**）
- 所有 SQL 查询**必须**带 `WHERE tenant_id = ?` 过滤（应用层 + DB 层双校验）
- 跨租户访问 = **P0 安全事件**，触发 `E_PERM_TENANT_MISMATCH` 错误码 + 告警

### 1.3 时间约定

- 所有时间字段**服务器存 UTC**（`DATETIME(3)`）
- API 响应**统一返回 UTC**（ISO 8601：`2026-06-10T14:32:11.000Z`）
- 前端按用户时区渲染（`Asia/Shanghai` 默认）

### 1.4 ID 类型

- **统一 `BIGINT UNSIGNED AUTO_INCREMENT`**（来自 data_model_spec §1 D-1）
- API 层序列化为**字符串**（避免 JS Number 精度丢失）
- 例子：`"id": "12345678901234567"`（不是 number）

### 1.5 通用响应结构

**成功响应**（2xx）：
```json
{
  "data": <payload>,
  "request_id": "req_8x9k2m",
  "ts": "2026-06-10T14:32:11.000Z"
}
```

**分页响应**（list endpoint）：
```json
{
  "data": [...],
  "pagination": {
    "page": 1,
    "page_size": 20,
    "total": 234,
    "total_pages": 12,
    "has_next": true
  },
  "request_id": "req_8x9k2m",
  "ts": "2026-06-10T14:32:11.000Z"
}
```

**错误响应**（4xx / 5xx）：
```json
{
  "error": {
    "code": "E_LLM_TIMEOUT",                  // 业务错误码
    "http_status": 500,                          // HTTP 状态码（冗余，方便前端 log）
    "message": "LLM 服务响应超时（连续 3 次，每次 60s）",  // 白话（前端可直接展示）
    "internal_code": "openai_504_gateway_timeout", // 内部码（技术支持用）
    "request_id": "req_8x9k2m",                  // 关联日志 / trace
    "timestamp": "2026-06-10T14:32:11.000Z"
  }
}
```

> **设计原则**（来自 03 §6.3 跨域约束 + boundary §7）：前端**永不**自己读 HTTP 状态码判断业务错误，**统一**从 `error.code` 读业务错误码。

---

## 2. 端点目录（按 12 微服务分组）

> 完整服务边界见 [architecture-overview-v1.0.md §2.1](../../06_系统架构设计/architecture-overview-v1.0.md)；本节只列**前端可调用**的 HTTP / SSE 端点。

| # | 服务 | 端点数 | 端点路径前缀 |
|---|---|---|---|
| **S1** | Upload Service | 4 | `/api/v1/documents`, `/api/v1/document-uploads` |
| **S2** | Security Gate | 2 | `/api/v1/security` |
| **S3** | Parse Agent | 4 | `/api/v1/documents/{id}/parse-*` |
| **S4** | Review Agent | 3 | `/api/v1/reviews` |
| **S5** | Trace Logger / AuditTrace | 4 | `/api/v1/reviews/{id}/trace`, `/api/v1/audit-traces` |
| **S6** | Notification | 4 | `/api/v1/notifications` |
| **S7** | Issue Service | 6 | `/api/v1/risk-items` |
| **S8** | Rule Logic | 2 | `/api/v1/rule-logics` |
| **S9** | Sign Service | 2 | `/api/v1/reviews/{id}/sign` |
| **S10** | Export Service | 3 | `/api/v1/exports` |
| **S11** | Playbook Service | 8 | `/api/v1/playbooks`, `/api/v1/playbook-versions` |
| **S12** | Batch / Portfolio | 4 | `/api/v1/batches` |
| **共享** | Reviewer + Auth | 4 | `/api/v1/reviewers`, `/api/v1/auth` |
| **合计** | | **~50** | |

> 实时（SSE）端点单独在 §6 列出。

---

## 3. 端点详细规范

> 每端点：**HTTP method** / **path** / **auth** / **request schema** / **response schema** / **错误码** / **状态机约束**。
> 字段命名**与 07 表 schema 完全一致**（`snake_case`），前端展示层做 camelCase 转换。

### S1 · Upload Service（4 端点）

#### S1-1 `POST /api/v1/documents` — 单份上传 + 创建审核

**触发**：UC-1 / UC-2 入口（P-02 上传页提交）

**Auth**：需要（任意 persona）

**Request**：
```json
{
  "original_filename": "MSA_v3.docx",        // 必填
  "mime_type": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",  // 必填
  "byte_size": 2457600,                       // 必填
  "sha256": "8f3a...",                        // 必填（前端先计算）
  "object_key": "uploads/2026-06-10/abc.docx", // 必填（已上传到对象存储）
  "playbook_version_id": "42",                // 可选（NULL = 仅解析不审核）
  "language": "zh-CN",                        // 可选，默认 zh-CN
  "opt_in_train": false                       // 可选，默认 false（R-5 派生 R-5'）
}
```

**Response 202**：
```json
{
  "data": {
    "document_id": "12345678901234567",
    "status": "pending",                         // 立即返回，状态会变
    "upload_id": "98765432109876543",
    "created_at": "2026-06-10T14:32:11.000Z"
  }
}
```

**错误码**：
- `E_FILE_TOO_LARGE` (413) - byte_size > 50 MB
- `E_FORMAT_UNSUPPORTED` (415) - mime_type 不在白名单
- `E_DUPLICATE_SHA256` (409) - sha256 已存在；返回 `existing_document_id` 字段供前端选择复用
- `E_PERM_TENANT_MISMATCH` (401) - X-Tenant-Id ≠ JWT.tenant_id
- `E_VALIDATION_REQUIRED` (422) - 必填字段缺失

**状态机约束**：Document 状态机 → `pending` 起点

---

#### S1-2 `GET /api/v1/documents/{id}` — 文档详情

**Auth**：需要

**Response 200**：
```json
{
  "data": {
    "id": "12345678901234567",
    "status": "parsed",                           // 5+3 态
    "sha256": "8f3a...",
    "original_filename": "MSA_v3.docx",
    "mime_type": "application/...",
    "byte_size": 2457600,
    "page_count": 30,                            // 解析后回填
    "uploaded_by": "reviewer_xyz",               // reviewer_id
    "playbook_version_id": "42",                 // R-8 锁
    "confidence_avg": "0.920",                    // 0-1
    "language": "zh-CN",
    "opt_in_train": false,
    "created_at": "2026-06-10T14:32:11.000Z",
    "updated_at": "2026-06-10T14:35:22.000Z"
  }
}
```

**错误码**：
- `E_NOT_FOUND_DOCUMENT` (404)
- `E_PERM_TENANT_MISMATCH` (403) - 跨租户访问

---

#### S1-3 `GET /api/v1/documents` — 文档列表（P-11 历史合同 + P-01 Dashboard）

**Query 参数**：
- `status` - 过滤（多值：`?status=pending,parsing,parsed`）
- `uploaded_by` - 过滤（默认 = 当前 reviewer；P-A 可看全部）
- `created_at__gte` / `created_at__lte` - 时间范围
- `page` / `page_size` / `sort` - 标准分页排序

**Response 200**（分页结构）：
```json
{
  "data": [
    { "id": "12345", "original_filename": "...", "status": "parsed", ... },
    { "id": "12346", "original_filename": "...", "status": "reviewing", ... }
  ],
  "pagination": { "page": 1, "page_size": 20, "total": 234, "total_pages": 12, "has_next": true }
}
```

---

#### S1-4 `POST /api/v1/documents/batch` — 批量上传

**Request**：
```json
{
  "documents": [  // 最多 100 份
    { "original_filename": "...", "sha256": "...", "object_key": "...", "playbook_version_id": "42" },
    { "original_filename": "...", "sha256": "...", "object_key": "...", "playbook_version_id": "42" }
  ]
}
```

**Response 202**：
```json
{
  "data": {
    "batch_id": "55555555555555555",
    "document_ids": ["12345", "12346", ...],
    "status": "active"
  }
}
```

---

### S2 · Security Gate（2 端点）

#### S2-1 `POST /api/v1/security/scan` — 主动扫描

**触发**：UC-5 对话澄清时 EX-7 Prompt Injection in dialog 二次检测

**Request**：
```json
{
  "content": "<text to scan>",  // 或 "document_id": "12345"
  "scanner_type": "r7_injection"  // 'r7_injection' | 'r7_jailbreak' | 'virus'
}
```

**Response 200**：
```json
{
  "data": {
    "result": "clean",  // 'clean' | 'suspicious' | 'injection_detected' | 'timeout' (R-7)
    "threat_category": null,  // 'jailbreak' | 'prompt_injection' | 'malware_sign'
    "threat_hash": null,  // CHAR(64) 命中特征指纹（**不存原文**——R-7）
    "scanner_version": "r7-scanner-v2.4.1"
  }
}
```

---

#### S2-2 `GET /api/v1/security/scan-reports/{document_id}` — 文档扫描报告（P-04 / M-01 警告用）

**Response 200**：
```json
{
  "data": {
    "document_id": "12345",
    "r7_result": "injection_detected",
    "virus_result": "clean",
    "threat_category": "prompt_injection",
    "scanner_version": "r7-scanner-v2.4.1",
    "scan_latency_ms": 234,
    "scanned_at": "2026-06-10T14:32:11.000Z"
  }
}
```

---

### S3 · Parse Agent（4 端点）

#### S3-1 `GET /api/v1/documents/{id}/parse-status` — 解析状态（**SSE 推送**）

**触发**：P-03 / P-04 加载时订阅

**Headers**：`Accept: text/event-stream`

**SSE 事件**（来自 04 T1 §2.1 时序 + 06 §4.1 heartbeat）：
```
event: step_update
data: {"step": 2, "step_name": "OCR 与版面", "status": "running", "percent": 35, "current_page": 23, "total_pages": 80}

event: step_update
data: {"step": 3, "step_name": "段落切分", "status": "succeeded", "percent": 60}

event: document_status
data: {"document_id": "12345", "status": "parsed", "confidence_avg": "0.920"}

event: document_status
data: {"document_id": "12345", "status": "parsing_failed", "error_code": "E_PARSE_OCR_UNREADABLE"}

event: heartbeat
data: {"ts": "2026-06-10T14:32:15.000Z"}  // 5s 一次（04 P-4）
```

---

#### S3-2 `POST /api/v1/documents/{id}/parse-retry` — 解析重试（P-04 失败行按钮）

**触发**：04 T1 §A.5 重试语义

**Request**：
```json
{ "trigger_reason": "user_manual" }  // 'initial' | 'retry' | 'manual'
```

**Response 202**：
```json
{ "data": { "parse_attempt_id": "77777777777777777", "attempt_no": 2 } }
```

**错误码**：
- `E_STATE_PARSE_NOT_FAILED` (409) - 当前状态不是 parsing_failed
- `E_PARSE_RETRY_EXHAUSTED` (409) - 重试次数超限

**状态机约束**：Document.status: `parsing_failed` → `pending`（创建新 ParseAttempt）

---

#### S3-3 `POST /api/v1/documents/{id}/parse-cancel` — 取消解析

**Request**：`{}`

**Response 204**

**状态机约束**：Document.status → `cancelled`（终态）

---

#### S3-4 `GET /api/v1/documents/{id}/clauses` — 解析后的条款列表

**Query**：`?is_current=true`（默认只取当前有效）+ `?page=`

**Response 200**（分页）：
```json
{
  "data": [
    {
      "id": "111", "clause_index": 1, "page_num": 1,
      "offset_start": 234, "offset_end": 567,
      "text_excerpt": "赔偿责任上限为 100 万元...",
      "confidence": "0.970",
      "clause_type": "body",  // 'heading' | 'body' | 'table_cell' | 'signature_block'
      "risk_item_count": 1,  // T2 扩展：前端的"最近 issue"标记
      "latest_risk_item_id": "999"  // T2 扩展
    }
  ],
  "pagination": {...}
}
```

---

### S4 · Review Agent（3 端点）

#### S4-1 `POST /api/v1/reviews` — 创建 Review（T1 parsed → T2 启动）

**触发**：Document.status = `parsed` 后由系统自动创建（前端一般不直接调，但暴露给管理后台）

**Request**：
```json
{
  "document_id": "12345",
  "playbook_version_id": "42",   // R-8 锁（**必填**）
  "sla_hours": 24                 // 触发 48h aborted 倒计时
}
```

**Response 201**：
```json
{
  "data": {
    "id": "33333333333333333",
    "thread_id": "review-33333333333333333",  // 06 adr-0001 §4.3.1 模板
    "status": "in_progress",
    "sla_expires_at": "2026-06-11T14:32:11.000Z",
    "created_at": "2026-06-10T14:32:11.000Z"
  }
}
```

---

#### S4-2 `GET /api/v1/reviews/{id}` — Review 详情（P-07 Issue 列表 + 终签页 P-08）

**Response 200**：
```json
{
  "data": {
    "id": "33333",
    "document_id": "12345",
    "playbook_version_id": "42",  // R-8 锁版本（前端 P-07 底显示 "Playbook v3.2 锁版本"）
    "playbook_version_label": "MSA v3.2",  // 冗余便于展示
    "status": "awaiting_human",  // 5 态
    "current_reviewer_id": "reviewer_xyz",
    "thread_id": "review-33333",  // R-9 必填
    "sla_expires_at": "2026-06-11T14:32:11.000Z",
    "sla_remaining_hours": 22,  // 服务端计算，前端展示
    "abort_reason": null,
    "completed_at": null,
    "created_at": "2026-06-10T14:32:11.000Z"
  }
}
```

**错误码**：
- `E_NOT_FOUND_REVIEW` (404)
- `E_PERM_TENANT_MISMATCH` (403)

---

#### S4-3 `GET /api/v1/reviews` — Review 列表（P-01 Dashboard 待办 + P-11 历史）

**Query 参数**：
- `status` - 过滤（多值）
- `severity_predicted` - 'high' | 'medium' | 'low'
- `assigned_to` - 审核员 ID
- `sla_expires_at__lte` - 临近 SLA 警告
- `page` / `sort` - 标准分页排序

**Response 200**（分页）：
```json
{
  "data": [
    {
      "id": "33333",
      "document_id": "12345",
      "document_filename": "MSA_v3.docx",
      "status": "awaiting_human",
      "issue_count": {"high": 3, "medium": 8, "low": 5},
      "sla_remaining_hours": 22
    }
  ],
  "pagination": {...}
}
```

---

#### S4-4 `POST /api/v1/reviews/{id}/retry` — 审核重试（aborted 后）

**Request**：`{ "trigger_reason": "user_manual" }`

**状态机约束**：`aborted` → `in_progress`（创建新 AgentStep 序列）

---

### S5 · Trace Logger / AuditTrace（4 端点）

#### S5-1 `GET /api/v1/reviews/{id}/trace` — 完整 trace 树（P-07 底部 "ⓘ Trace" 按钮）

**Response 200**：
```json
{
  "data": {
    "trace_id": "trace_abc123",
    "review_id": "33333",
    "type": "review",  // 'review' | 'sign' | 'undo' | 'reclassify'
    "status": "completed",
    "span_count": 5,
    "langsmith_root_run_id": "ls_run_xyz",  // 06 adr-0001 §4.5.3
    "started_at": "2026-06-10T14:32:11.000Z",
    "ended_at": "2026-06-10T14:35:22.000Z",
    "agents": [
      {
        "step_id": "step_1",
        "step_type": "parse_ocr",  // 11 枚举
        "status": "success",  // 'running' | 'success' | 'failed'
        "model_version": "claude-sonnet-4.5",  // AU-4
        "latency_ms": 1230,
        "token_count": 2450,
        "langsmith_trace_id": "ls_run_1",
        "started_at": "...",
        "ended_at": "..."
      }
    ]
  }
}
```

---

#### S5-2 `GET /api/v1/reviews/{id}/trace/sse` — Trace 实时 SSE 推送（P-05 审核中页）

**SSE 事件**：
```
event: agent_step
data: {"step_type": "review_rule_match", "status": "success", "latency_ms": 2340, "token_count": 1820, "model_version": "claude-sonnet-4.5", "ts": "..."}
```

---

#### S5-3 `GET /api/v1/agent-steps/{step_id}` — 单个 agent_step 详情（含 payload）

---

#### S5-4 `GET /api/v1/reviews/{id}/audit-summary` — 终签前摘要（P-08 块 1）

**Response 200**：
```json
{
  "data": {
    "review_id": "33333",
    "issue_total": 12,
    "by_status": {"open": 0, "viewed": 12, "accepted": 8, "rejected": 2, "edited": 1, "reclassified": 1, "commented": 0},
    "by_severity": {"high": 3, "medium": 8, "low": 5},
    "agent_steps_count": 5,
    "diff_summary": "3 处 Edit，对方已确认 3/3"
  }
}
```

---

### S6 · Notification（4 端点）

#### S6-1 `GET /api/v1/notifications` — 通知中心列表（P-12）

**Query**：`?is_read=false` / `?type=hitl_triggered` / `?page=`

**Response 200**（分页）：
```json
{
  "data": [
    {
      "id": "111",
      "type": "hitl_triggered",  // 5 种
      "recipient_id": "reviewer_xyz",
      "ref_type": "document",
      "ref_id": "12345",
      "payload": {
        "document_id": "12345",
        "filename": "MSA_v3.docx",
        "high_count": 3,
        "sla_deadline": "2026-06-11T14:32:11.000Z"
      },
      "read_at": null,
      "status": "sent",
      "created_at": "2026-06-10T14:32:11.000Z"
    }
  ],
  "pagination": {...}
}
```

---

#### S6-2 `POST /api/v1/notifications/{id}/read` — 标已读

**Response 204**

---

#### S6-3 `POST /api/v1/notifications/read-all` — 全部标已读

**Response 200**：`{ "data": { "updated_count": 5 } }`

---

#### S6-4 `GET /api/v1/notifications/stream` — SSE 推送（P-01 通知铃铛 + P-12 实时）

**SSE 事件**：
```
event: new_notification
data: {"id": "111", "type": "hitl_triggered", "ref_type": "document", "ref_id": "12345", "summary": "MSA_v3.docx 需人工复核 (3 HIGH)", "ts": "..."}

event: heartbeat
data: {"ts": "..."}
```

---

### S7 · Issue Service（6 端点）

#### S7-1 `GET /api/v1/risk-items` — Issue 列表（P-07 中栏）

**Query**：
- `review_id` - 必填
- `status` - 多值过滤（'open' / 'viewed' / 'accepted' / ...）
- `severity` - 多值
- `risk_type_id` - 过滤
- `sort` - 默认 `-severity,clause_index`（severity 降序，clause 升序）

**Response 200**（分页）：
```json
{
  "data": [
    {
      "id": "999",
      "review_id": "33333",
      "clause_id": "111",
      "clause_index": 7,
      "rule_id": "42",
      "rule_title": "赔偿上限规则",
      "risk_type_id": "1",
      "risk_type_label": "COMPENSATION_CAP",
      "severity": "high",          // 3 档
      "status": "viewed",          // 6 态
      "summary": "赔偿责任上限为 100 万元 (建议 ≤ 50 万元)",
      "suggestion": "建议改为: 赔偿责任上限不超过 50 万元",
      "agent_confidence": "0.920",
      "viewed_at": "2026-06-10T14:35:00.000Z",
      "resolved_at": null,
      "citation_count": 1
    }
  ],
  "pagination": {...}
}
```

---

#### S7-2 `GET /api/v1/risk-items/{id}` — Issue 详情

**Response 200**：
```json
{
  "data": {
    "id": "999",
    // ... 全部 S7-1 字段
    "signature": null,  // 仅 accepted 时有值
    "disclaimer_ack": null,
    "reclassify_from": null,
    "reclassify_to": null,
    "reclassify_reason": null,
    "viewed_at": "...",
    "resolved_at": null,
    "reviewed_by": "reviewer_xyz"
  }
}
```

---

#### S7-3 `POST /api/v1/risk-items/{id}/view` — 标记已 view（P-07 打开 issue）

**触发**：前端 R-4 Accept 前置

**Request**：`{}`

**Response 204**

**状态机约束**：RiskItem.status: `open` → `viewed`

---

#### S7-4 `POST /api/v1/risk-items/{id}/review-actions` — **核心**：5 动作提交（Accept/Edit/Reject/Comment/Reclassify）

> **04 C-1 硬约束**：Accept 三步 = **1 次** `review-actions` 调用，**不**拆 3 次。
> **03 R-4 + R-6**：signature + disclaimer_ack 必填（accept/edit/reject）。
> **04 §3.3 Reclassify 不经 interrupt**：走独立 endpoint（S7-5）。
> **Comment**（respond）：signature='n/a'，disclaimer_ack=false。

**Request**（5 种 action 变体）：
```json
// accept
{
  "type": "accept",
  "signature": "张律师 / 我确认接受该风险",
  "disclaimer_ack": true,
  "rule_logic_snapshot_hash": "0xab12..."  // 03 R-1 强引用
}

// edit
{
  "type": "edit",
  "signature": "张律师 / 已修改",
  "disclaimer_ack": true,
  "edited_text": "赔偿责任上限不超过 50 万元",
  "annotation": "已与业务方达成一致",
  "diff_hash": "0xc4d3..."
}

// reject
{
  "type": "reject",
  "signature": "张律师 / 拒绝",
  "disclaimer_ack": true,
  "reason": "该条款与本公司标准严重不符"
}

// comment
{
  "type": "comment",
  "signature": "n/a",
  "disclaimer_ack": false,
  "text": "我已读，业务方说没问题"
}
```

**Response 200**：
```json
{
  "data": {
    "review_action_id": "44444444444444444",
    "risk_item_id": "999",
    "type": "accept",
    "reviewer_id": "reviewer_xyz",
    "created_at": "2026-06-10T14:32:11.000Z",
    "undo_window_expires_at": "2026-06-10T14:32:41.000Z"  // 30s 撤销窗（04 EX-2）
  }
}
```

**错误码**：
- `E_CITATION_REQUIRED` (422) - R-1：缺 Citation
- `E_SIGNATURE_REQUIRED` (422) - R-4：accept/edit/reject 缺 signature
- `E_DISCLAIMER_REQUIRED` (422) - R-6：disclaimer_ack=false
- `E_HITL_REQUIRED` (422) - R-9：open→accepted 时 severity != low
- `E_STATE_NOT_VIEWED` (409) - R-4：accept 前必须先 viewed
- `E_ALREADY_ACCEPTED` (409) - 同一 (review_id, risk_item_id) 重复 accept

**状态机约束**：见 04 T3 §3.1 + 03 §4.2 全部合法迁移

---

#### S7-5 `POST /api/v1/risk-items/{id}/reclassify` — Reclassify（**走独立 endpoint**，不经过 S7-4）

**触发**：04 §3.3 单独路径

**Request**：
```json
{
  "from_severity": "high",
  "to_severity": "medium",
  "reason": "经与业务方确认，本公司此类合同历史偏离基线"  // ≥ 10 字（03 EX-5）
}
```

**Response 200**：
```json
{ "data": { "risk_item_id": "999", "old_severity": "high", "new_severity": "medium", "reclassify_at": "..." } }
```

**错误码**：
- `E_RECLASSIFY_REASON_TOO_SHORT` (422) - reason < 10 字
- `E_RECLASSIFY_INVALID` (409) - 严重度变更非法

---

#### S7-6 `POST /api/v1/risk-items/{id}/undo` — 30 秒撤销窗（04 EX-2）

**Request**：
```json
{ "reason": "误点" }
```

**Response 204**

**错误码**：
- `E_UNDO_WINDOW_EXPIRED` (409) - 超过 30 秒

---

### S8 · Rule Logic（2 端点）

#### S8-1 `GET /api/v1/risk-items/{id}/rule-logic` — Rule Logic 懒加载（P-07 右栏）

**触发**：用户点开 Issue 卡片展开 R-1 引用

**Response 200**：
```json
{
  "data": {
    "rule_id": "42",
    "citations": [  // R-1 强制
      {
        "ref_type": "law",
        "ref_label": "民法典 §584",
        "ref_url": "https://flk.npc.gov.cn/...",
        "snippet": "当事人可以约定一方违约时应当..."
      },
      {
        "ref_type": "playbook",
        "ref_label": "P-12 赔偿上限规则",
        "snippet": "赔偿责任上限不超过 50 万元"
      }
    ],
    "playbook_entry_ref": "P-12 赔偿上限",
    "reasoning_path": [
      {"step_no": 1, "step_type": "clause_extract", "input": "§7.3 赔偿", "output": "赔偿责任上限为 100 万元", "conclusion": "提取出 100 万"},
      {"step_no": 2, "step_type": "rule_compare", "input": "100 万 vs 50 万", "output": "偏离 2x", "conclusion": "触发 High"},
      {"step_no": 3, "step_type": "severity_assign", "input": "P-12 规则", "output": "high", "conclusion": "标记为 High"}
    ],
    "law_references": [{"law_code": "CIVIL_CODE_584", "article": "584", "url": "..."}],
    "template_version": "rule-logic-tpl-v2.4",
    "confidence_explanation": "..."
  }
}
```

---

#### S8-2 `GET /api/v1/rule-logics/{rule_id}` — 通过 rule_id 直接查（少用）

---

### S9 · Sign Service（2 端点）

#### S9-1 `POST /api/v1/reviews/{id}/sign` — 终签（**R-6 签章红线** + EX-9 防御）

**触发**：P-08 终签页提交

**Request**：
```json
{
  "method": "platform_digital",  // 'platform_digital' | 'third_party_ca'
  "signature_blob": "sig_base64_encoded_value",  // 签名值
  "hash_of_document": "8f3a...",  // **必填**且**必须与上传时一致**（EX-9 防御）
  "disclaimer_ack": true,  // **必填 true**，2 checkbox 必勾
  "co_signers": [  // 可选：多律师会签（04 EX-3）
    {"reviewer_id": "reviewer_p_b", "method": "platform_digital"}
  ]
}
```

**Response 200**：
```json
{
  "data": {
    "signature_id": "66666666666666666",
    "review_id": "33333",
    "method": "platform_digital",
    "hash_of_document": "8f3a...",
    "signed_at": "2026-06-10T15:00:00.000Z",
    "disclaimer_ack": true,
    "triggered_exports": ["export_id_1", "export_id_2"]  // 触发 UC-6 异步导出
  }
}
```

**错误码**：
- `E_FINAL_SIGN_DISAGREEMENT` (422) - R-6：disclaimer_ack=false 或 hash 不匹配
- `E_HASH_MISMATCH` (422) - EX-9：hash_of_document ≠ document.sha256
- `E_INCOMPLETE_RISK_ITEMS` (409) - 还有 RiskItem 未 closed
- `E_SIGN_ALREADY_EXISTS` (409) - C-SIG-4 防双签
- `E_REVIEW_NOT_AWAITING_HUMAN` (409) - 不在 awaiting_human 状态

**状态机约束**：Review.status: `awaiting_human` → `completed`（**必经**）

---

#### S9-2 `POST /api/v1/reviews/{id}/signatures` — 多律师会签追加（04 EX-3）

**Request**：`{ "method": "platform_digital", "signature_blob": "..." }`

**Response 201**

---

### S10 · Export Service（3 端点）

#### S10-1 `POST /api/v1/exports` — 创建导出任务（UC-6）

**Request**：
```json
{
  "document_id": "12345",  // 必填
  "formats": ["pdf", "json"]  // 必填，1-4 个
}
```

**Response 202**：
```json
{ "data": { "export_task_ids": ["111", "112"], "status": "queued" } }
```

---

#### S10-2 `GET /api/v1/exports/{id}` — 导出任务详情（实时进度）

**Response 200**：
```json
{
  "data": {
    "id": "111",
    "format": "pdf",
    "status": "running",  // 'queued' | 'running' | 'succeeded' | 'failed' | 'expired'
    "file_url": null,  // succeeded 时回填（24h 过期）
    "file_size": null,
    "file_hash_sha256": null,
    "expires_at": null,
    "started_at": "2026-06-10T15:00:00.000Z",
    "completed_at": null,
    "error_code": null
  }
}
```

---

#### S10-3 `GET /api/v1/exports` — 导出任务列表（P-10 审计导出页）

**Query**：`?document_id=` / `?status=` / `?page=`

---

### S11 · Playbook Service（8 端点）

> 仅 P-A 法务总监可写（Playbook CRUD）；P-B 只读。

#### S11-1 `GET /api/v1/playbooks` — Playbook 列表（P-09 Playbook 管理页 + 上传页 Playbook 选择器）

**Query**：`?status=published`（默认只取 published）

**Response 200**（分页）：
```json
{
  "data": [
    {
      "id": "42",
      "name": "本公司 NDA Playbook",
      "description": "...",
      "status": "published",
      "current_version_id": "42",
      "current_version_no": 3,  // 冗余便于展示
      "hit_count": 1280,
      "last_hit_at": "2026-06-10T..."
    }
  ]
}
```

---

#### S11-2 `POST /api/v1/playbooks` — 新建 Playbook（draft 状态）

**Request**：
```json
{
  "name": "本公司 MSA Playbook",
  "description": "...",
  "tags": ["msa", "corporate"]
}
```

**Response 201**

---

#### S11-3 `GET /api/v1/playbooks/{id}` — 详情（含所有 versions）

**Response 200**：
```json
{
  "data": {
    "id": "42",
    "name": "...",
    "status": "published",
    "current_version_id": "42",
    "versions": [
      { "id": "40", "version_no": 1, "status": "deprecated", "deprecated_at": "..." },
      { "id": "41", "version_no": 2, "status": "deprecated" },
      { "id": "42", "version_no": 3, "status": "published", "published_at": "..." }
    ]
  }
}
```

---

#### S11-4 `POST /api/v1/playbooks/{id}/versions` — 创建新版本（draft）

**Request**：`{ "change_note": "新增保密期限规则" }`

**Response 201**

---

#### S11-5 `POST /api/v1/playbook-versions/{id}/publish` — 发布（R-8：locked=true）

**Request**：`{}`

**Response 200**：
```json
{ "data": { "playbook_version_id": "43", "locked": true, "published_at": "..." } }
```

**错误码**：
- `E_PERM_PLAYBOOK_LOCKED` (422) - R-8：已 published 不可再发布
- `E_VALIDATION_INCOMPLETE` (422) - 规则未填完整

---

#### S11-6 `POST /api/v1/playbook-versions/{id}/deprecate` — 弃用

**Request**：`{}`

**状态机约束**：PlaybookVersion.status: `published` → `deprecated`

---

#### S11-7 `GET /api/v1/playbook-versions/{id}/rules` — 版本内规则列表（P-09 中栏）

**Response 200**：
```json
{
  "data": [
    {
      "id": "100",
      "rule_code": "COMPENSATION_CAP",
      "title": "赔偿上限规则",
      "severity_default": "high",
      "risk_type_id": "1",
      "logic_id": "200",
      "is_active": true
    }
  ]
}
```

---

#### S11-8 `GET /api/v1/risk-types` — 风险类型字典（P-09 规则编辑 + P-07 过滤条）

**Response 200**（分页）：
```json
{
  "data": [
    { "id": "1", "code": "COMPENSATION_CAP", "name_cn": "赔偿上限", "name_en": "Compensation Cap", "category": "赔偿类", "icon": "..." }
  ]
}
```

---

### S12 · Batch / Portfolio（4 端点）

#### S12-1 `POST /api/v1/batches` — 创建批量任务（替代 S1-4 直接 batch 上传）

**Request**：同 S1-4

---

#### S12-2 `GET /api/v1/batches/{id}` — 批量详情（P-06 失败聚合页）

**Response 200**：
```json
{
  "data": {
    "id": "555",
    "batch_name": "Q3 续约批次",
    "owner_id": "reviewer_xyz",
    "total": 50,
    "completed": 44,
    "partial": 5,
    "failed": 1,
    "status": "active",  // 'active' | 'paused' | 'completed' | 'aborted'
    "sla_deadline": "2026-06-10T15:00:00.000Z",
    "started_at": "2026-06-10T14:00:00.000Z",
    "finished_at": null
  }
}
```

---

#### S12-3 `POST /api/v1/batches/{id}/pause` — 暂停

**Request**：`{}`

**状态机约束**：`active` → `paused`

---

#### S12-4 `POST /api/v1/batches/{id}/abort` — 中止

**Request**：`{ "reason": "..." }`

**状态机约束**：`active` / `paused` → `aborted`（终态）

---

### 共享 · Reviewer + Auth（4 端点）

#### AUTH-1 `POST /api/v1/auth/login` — OIDC 登录

**Request**：
```json
{ "username": "...", "password": "..." }  // 或 SSO callback
```

**Response 200**：
```json
{ "data": { "access_token": "eyJ...", "expires_in": 3600, "token_type": "Bearer" } }
```

---

#### AUTH-2 `POST /api/v1/auth/refresh` — 刷新 token

---

#### AUTH-3 `GET /api/v1/reviewers/me` — 当前 reviewer 信息（P-01 顶部头像）

**Response 200**：
```json
{
  "data": {
    "id": "reviewer_xyz",
    "persona_role": "p_b",
    "display_name": "张律师",
    "email": "zhang@corp.com",
    "role": "senior_counsel",
    "status": "active",
    "tenant_id": "t_abc123"
  }
}
```

---

#### AUTH-4 `GET /api/v1/reviewers` — 审核员列表（仅 P-A，可选）

---

## 4. 错误码总表（30 种 + 共享）

> 完整错误码分类（HTTP 4xx/5xx 映射 + 前端 UI）见 [frontend_backend_boundary_spec-v1.0.md §7](../../06_系统架构设计/frontend_backend_boundary_spec-v1.0.md)；本节列**完整清单**。

### 4.1 客户端输入错误（HTTP 4xx）

| 错误码 | HTTP | 触发场景 | 前端 UI |
|---|---|---|---|
| `E_FILE_TOO_LARGE` | 413 | byte_size > 50 MB | 红色 toast |
| `E_FORMAT_UNSUPPORTED` | 415 | mime_type 不在白名单 | 红色 toast |
| `E_UPLOAD_INTERRUPTED` | 408 | 客户端断点续传恢复 | 进度条 + 续传按钮 |
| `E_OCR_CONFIDENCE_TOO_LOW` | 422 | 扫描件置信度低 | 模态框 "是否继续?" |
| `E_DUPLICATE_SHA256` | 409 | sha256 已存在 | 提示"复用 / 新建" |
| `E_BATCH_PARTIAL_FAILURE` | 207 | 批量中部分失败 | P-06 Portfolio 行 |
| `E_VALIDATION_REQUIRED` | 422 | 必填字段缺失 | 红色 toast |
| `E_VALIDATION_INCOMPLETE` | 422 | Playbook 规则未填完整 | 模态框 |
| `E_RECLASSIFY_REASON_TOO_SHORT` | 422 | reclassify reason < 10 字 | 行内提示 |

### 4.2 权限错误（HTTP 4xx）

| 错误码 | HTTP | 触发场景 | 前端 UI |
|---|---|---|---|
| `E_PERM_TENANT_MISMATCH` | 401 | X-Tenant-Id ≠ JWT.tenant_id | 登出 + 跳登录 |
| `E_PERM_PLAYBOOK_LOCKED` | 422 | 试图改 published Playbook | 模态框 "联系 P-A" |
| `E_PERM_ROLE_INSUFFICIENT` | 403 | persona 权限不足 | 模态框 "权限不足" |

### 4.3 状态机非法迁移（HTTP 4xx）

| 错误码 | HTTP | 触发场景 | 前端 UI |
|---|---|---|---|
| `E_STATE_HITL_REQUIRED` | 409 | R-9：open→accepted 时 severity != low | 模态框 "需先 viewed" |
| `E_STATE_NOT_VIEWED` | 409 | R-4：accept 前未 viewed | 自动调 S7-3 + 重试 |
| `E_STATE_PARSE_NOT_FAILED` | 409 | 重试时不在 parsing_failed | 模态框 |
| `E_ALREADY_ACCEPTED` | 409 | 重复 accept | 模态框 "已 Accept" |
| `E_SIGN_ALREADY_EXISTS` | 409 | C-SIG-4 防双签 | 模态框 |
| `E_REVIEW_NOT_AWAITING_HUMAN` | 409 | 终签时不在 awaiting_human | 跳 P-07 |

### 4.4 资源不存在（HTTP 4xx）

| 错误码 | HTTP | 触发场景 |
|---|---|---|
| `E_NOT_FOUND_DOCUMENT` | 404 | 文档不存在 |
| `E_NOT_FOUND_REVIEW` | 404 | Review 不存在 |
| `E_NOT_FOUND_RISK_ITEM` | 404 | RiskItem 不存在 |
| `E_NOT_FOUND_PLAYBOOK` | 404 | Playbook 不存在 |
| `E_NOT_FOUND_USER` | 404 | Reviewer 不存在 |

### 4.5 业务错误可恢复（HTTP 5xx → 3 件套 UI）

| 错误码 | HTTP | 触发场景 | 3 件套 |
|---|---|---|---|
| `E_LLM_TIMEOUT` | 500 | LLM 60s 超时 × 3 | [重试] [改人工] [联系支持] |
| `E_TOOL_FAILED` | 500 | Tool 调用失败 | 同上 |
| `E_PARSE_AGENT_SECONDARY_FAILED` | 500 | OCR + 启发式回退均失败 | 同上 |
| `E_PARSE_OCR_UNREADABLE` | 500 | OCR 失败 | 同上 |
| `E_PARSE_TABLE_CORRUPTED` | 500 | 表格损坏 | 同上 |
| `E_PARSE_TIMEOUT` | 500 | 解析 > 10 min | 同上 |
| `E_NETWORK_3RD_PARTY` | 502 | LLM provider 5xx | 同上 |
| `E_DATA_INCONSISTENT` | 409 | 文件 hash 与已解析不一致 | 同上 |
| `E_QUOTA_EXHAUSTED` | 429 | 配额用尽 | 同上 |
| `E_USER_CANCELLED` | 499 | 用户主动取消 | 不显示（前端已主动） |
| `E_LAWYER_HITL_TIMEOUT` | 503 | 律师 SLA 超时 | 自动 aborted（前端跳转） |

### 4.6 业务错误不可恢复（HTTP 5xx）

| 错误码 | HTTP | 触发场景 | 前端 UI |
|---|---|---|---|
| `E_PROMPT_INJECTION_DETECTED` | 422 | R-7 命中 | M-01 红色模态框 "已拒绝" |
| `E_VIRUS_DETECTED` | 422 | 病毒命中 | 模态框 "已隔离" |
| `E_CITATION_REQUIRED` | 422 | R-1：缺 Citation | 重试 + 强提示 |
| `E_DISCLAIMER_REQUIRED` | 422 | R-6：disclaimer_ack=false | 强制勾选 |
| `E_SIGNATURE_REQUIRED` | 422 | R-4：accept/edit/reject 缺签名 | 强制输入 |
| `E_HASH_MISMATCH` | 422 | EX-9：终签 hash 与上传不一致 | 拒绝 + 红条 |

### 4.7 状态机迁移错误（HTTP 4xx）

| 错误码 | HTTP | 触发场景 |
|---|---|---|
| `E_INCOMPLETE_RISK_ITEMS` | 409 | 终签时还有未 closed RiskItem |
| `E_FINAL_SIGN_DISAGREEMENT` | 409 | EX-9 终签意见冲突 |
| `E_RECLASSIFY_INVALID` | 409 | 严重度变更非法 |
| `E_UNDO_WINDOW_EXPIRED` | 409 | EX-2 撤销超过 30s |

### 4.8 服务端内部错误（HTTP 5xx）

| 错误码 | HTTP | 触发场景 |
|---|---|---|
| `E_INTERNAL_TRACE_WRITE_FAILED` | 500 | R-3 trace 写入失败 |
| `E_INTERNAL_DB_ERROR` | 500 | DB 异常 |
| `E_INTERNAL_UPSTREAM_ERROR` | 502 | LLM provider 不可达 |

---

## 5. 错误码 → HTTP 状态码 映射总则

> 来自 [frontend_backend_boundary_spec-v1.0.md §7.1](../../06_系统架构设计/frontend_backend_boundary_spec-v1.0.md) + 04 共识。

| 错误类别 | 默认 HTTP | 例外 |
|---|---|---|
| 客户端输入 | **422**（语义错误）| `E_DUPLICATE_SHA256` → **409** Conflict |
| 权限 | **401 / 403** | — |
| 状态机非法 | **409** Conflict | — |
| 资源不存在 | **404** | — |
| 业务可恢复 | **500 / 502 / 503** | `E_USER_CANCELLED` → **499** |
| 业务不可恢复 | **422** | `E_LLM_TIMEOUT` 等 → 5xx |
| 服务端内部 | **500** | — |

> **关键**：HTTP 状态码**仅作网络层提示**，**前端永不**据此判断业务错误，**统一**读 `error.code` 业务错误码（来自 03 §6.3 跨域约束）。

---

## 6. 实时（SSE）约定

> 4 个 SSE 端点 + 1 个连接复用约定。

| 端点 | 事件类型 | 触发 | 心跳 | 客户端使用 |
|---|---|---|---|---|
| `GET /api/v1/documents/{id}/parse-status` | `step_update`, `document_status`, `heartbeat` | S3 解析阶段 | 5s | P-03 / P-04 |
| `GET /api/v1/reviews/{id}/trace/sse` | `agent_step`, `heartbeat` | S4/S5 审核中 | 5s | P-05 审核中 |
| `GET /api/v1/notifications/stream` | `new_notification`, `heartbeat` | S6 任意时点 | 5s | P-01 红点 / P-12 列表 |
| `GET /api/v1/exports/{id}/status/stream` | `export_status`, `heartbeat` | S10 导出中 | 5s | P-10 列表 |

**SSE 通用约定**：
- `Content-Type: text/event-stream`
- `Cache-Control: no-cache`
- `Connection: keep-alive`
- 重连：客户端用 `Last-Event-ID` header，服务端从断点续推
- 心跳超时：客户端 5s 未收到 `heartbeat` → 自动重连（**不**用 setInterval 轮询）

**SSE 消息格式**：
```
event: <type>
id: <event_id>     // 客户端断点续传用
data: <json_payload>

```
（每条消息以 `\n\n` 结尾）

---

## 7. 前后端联调接入顺序

> 来自 [frontend_backend_boundary_spec-v1.0.md §6](../../06_系统架构设计/frontend_backend_boundary_spec-v1.0.md) + 04 §5 + 03 §3.2；本节是**给 11_联调**的"握手剧本"。

### 7.1 联调阶段划分（5 阶段）

```
Stage 1: 基础握手（auth + 1 个最简单的 GET）       → 1-2 天
Stage 2: 上传 + 解析（5 端点）                    → 2-3 天
Stage 3: 审核 Issue 列表 + 5 动作（6 端点）        → 3-4 天
Stage 4: 终签 + 导出 + 审计（5 端点）              → 2-3 天
Stage 5: 异常分支（30 错误码 + 3 SSE）              → 2-3 天
                                                 总计 10-15 天
```

### 7.2 推荐的前后端握手顺序

> **前 1 天**：双方对齐 schema；本文件 + 07 data_model_spec 是基线。
> **前 0.5 天**：用 [OpenAPI Generator](https://openapi-generator.tech/) 把 §3 endpoint 列表生成 TS 类型 + Python Pydantic 模型（**强烈建议**，避免手写类型不匹配）。

| 阶段 | 顺序 | 前端动作 | 后端配合 | 验收 |
|---|---|---|---|---|
| **Stage 1** | 1.1 | 调 `POST /api/v1/auth/login` 拿 JWT | 提供 mock 用户（任意 persona） | JWT 格式正确 |
| | 1.2 | 调 `GET /api/v1/reviewers/me` 显示头像 | 验证 JWT 解析 | 头像显示 |
| | 1.3 | 调 `GET /api/v1/documents?page=1&page_size=5` 拉首页列表 | 返回 mock 5 条 | 列表渲染 |
| **Stage 2** | 2.1 | 调 `POST /api/v1/documents` 上传 1 份测试 docx | S1 + S2 + S3 全链路 | document_id 返回 + status=pending |
| | 2.2 | SSE 订阅 `GET /api/v1/documents/{id}/parse-status` | 4 步 stepper 推送 | 状态从 pending→parsed |
| | 2.3 | 调 `GET /api/v1/documents/{id}/clauses?is_current=true` | 解析后 clause 列表 | clauses 渲染 |
| | 2.4 | 测 2 异常：`E_PARSE_OCR_UNREADABLE`（扫描件故意模糊）+ `E_FILE_TOO_LARGE`（> 50MB） | 错误码返回正确 | 模态框 + toast |
| **Stage 3** | 3.1 | 调 `GET /api/v1/reviews/{id}` | 返回 awaiting_human | P-07 顶部 |
| | 3.2 | 调 `GET /api/v1/risk-items?review_id={rid}` 拉列表 | 排序按 severity 降序 | IssueCard 渲染 |
| | 3.3 | 调 `GET /api/v1/risk-items/{id}/rule-logic` 懒加载 | R-1 引用 + 推理路径 | M-05 面板 |
| | 3.4 | 调 `POST /api/v1/risk-items/{id}/view` 标 viewed | 状态 open→viewed | R-4 前置 |
| | 3.5 | **核心**：调 `POST /api/v1/risk-items/{id}/review-actions` 4 次（accept/edit/reject/comment 各 1） | 后端校验 signature + disclaimer_ack | 4 种状态变更成功 |
| | 3.6 | 测 5 异常：`E_HITL_REQUIRED`（severity=high 直接 accept）/ `E_DISCLAIMER_REQUIRED` / `E_SIGNATURE_REQUIRED` / `E_STATE_NOT_VIEWED` / `E_ALREADY_ACCEPTED` | 错误码全对齐 | 异常 UI 触发 |
| | 3.7 | Reclassify：`POST /api/v1/risk-items/{id}/reclassify`（独立 endpoint） | reason ≥ 10 字校验 | M-08 modal |
| **Stage 4** | 4.1 | 调 `GET /api/v1/reviews/{id}/audit-summary` 终签前 | Review 摘要 | P-08 块 1 |
| | 4.2 | 调 `POST /api/v1/reviews/{id}/sign`（R-6 必填 disclaimer_ack=true） | 校验 hash + 全 RiskItem closed | SignatureRecord 落库 |
| | 4.3 | 调 `GET /api/v1/exports` 拉导出列表 | status 从 queued→succeeded | 下载链接 |
| | 4.4 | 调 `GET /api/v1/reviews/{id}/trace` 拉 trace 树 | 5 agent_step + LangSmith 映射 | P-07 底部 ⓘ |
| **Stage 5** | 5.1 | 测 30 错误码（用 mock 数据触发每一种） | 后端确认 | 全部错误码对齐 |
| | 5.2 | 测 SSE 重连（关网 5s → 开网） | Last-Event-ID 续推 | 断点续传 |
| | 5.3 | 测并发（批量上传 100 份 + 同时 5 个终签） | 队列处理 | 无丢失 / 顺序保留 |
| | 5.4 | 测 R-3 不可变：尝试 `PUT /api/v1/risk-items/{id}`（无 endpoint） | 404 | 前端不暴露此 API |
| | 5.5 | 测跨租户：X-Tenant-Id 改值 | 401 E_PERM_TENANT_MISMATCH | 立刻登出 |

### 7.3 联调 Checklist（11 项硬要求）

- [ ] 1. **JWT 格式**：sub / tenant_id / persona / exp 4 字段齐全
- [ ] 2. **X-Tenant-Id 一致性**：header 与 JWT.tenant_id 必须一致
- [ ] 3. **ID 类型**：所有 id 字段**字符串**序列化（不丢失精度）
- [ ] 4. **时间格式**：统一 ISO 8601 UTC（`Z` 后缀）
- [ ] 5. **错误响应结构**：`{ error: { code, message, request_id } }` 三件套
- [ ] 6. **HTTP 状态码冗余**：`error.http_status` 字段必须与真实 HTTP 状态码一致
- [ ] 7. **分页响应**：`pagination: { page, page_size, total, total_pages, has_next }` 5 字段
- [ ] 8. **SSE 心跳**：5s 一次 `event: heartbeat` 数据
- [ ] 9. **CORS**：开发环境 `Access-Control-Allow-Origin: *`（仅开发）
- [ ] 10. **多租户**：每个 SQL 必带 `tenant_id` 过滤
- [ ] 11. **错误码白名单**：30 种业务码 + 5 种系统码，前端**永不**展示未在白名单的错误

### 7.4 联调异常处理（4 个常见陷阱）

| 陷阱 | 原因 | 解决 |
|---|---|---|
| 1. ID 精度丢失 | JS Number 最大安全整数 2^53，BIGINT 超出 | API 层**字符串**序列化 |
| 2. 时区错位 | 浏览器 / 服务端时区不一致 | 统一 UTC ISO 8601 |
| 3. SSE 断连丢消息 | 网络抖动 / 浏览器后台休眠 | Last-Event-ID 续传 + 5s 心跳 |
| 4. 多租户泄露 | JOIN 时漏 `tenant_id` 过滤 | 后端 Repository 层强制 WHERE tenant_id |

---

## 8. 兼容性与版本

| 维度 | 策略 |
|---|---|
| URL 版本 | `/api/v1/` 前缀（与 v2 不兼容时升级 v2）|
| Header 版本 | `Accept: application/vnd.doc-audit.v1+json`（次要）|
| 字段废弃 | 字段标 `@deprecated` + 6 个月内保留；删字段前发 CHANGELOG |
| API 废弃 | 端点标 `@deprecated` → 12 个月后下线；下线前 3 个月通知 |
| 兼容性窗口 | 同一 major version 内**向后兼容** |

---

## 9. 联调检查清单（11 项硬要求 + 4 项陷阱 + 5 阶段）

> 详见 §7。本节汇总：

- [ ] 5 阶段按顺序联调（每阶段独立可暂停）
- [ ] 每个端点都有 mock 数据
- [ ] 30 错误码全部 mock 触发
- [ ] 4 个 SSE 端点全部重连测试
- [ ] 跨租户拦截测试（10/11 必过）
- [ ] R-3 不可变审计层测试（UPDATE / DELETE 必须物理拒绝）
- [ ] R-7 Injection 测试（mock 含 prompt injection 的文本，验证 E_PROMPT_INJECTION_DETECTED）
- [ ] 文档 hash 校验测试（上传时 A hash，签章时传 B hash，验证 E_HASH_MISMATCH）
- [ ] 性能：30 页 NDA ≤ 5 min（UC-1 验收）
- [ ] 性能：100 份批量 ≤ 30 min（UC-2 验收）
- [ ] 终签响应 ≤ 3s（不含第三方 CA 回调）

---

## 10. 收口声明

- 本文件**不写代码**——只定 endpoint 契约（路径 / 方法 / request / response / 错误码 / 状态机约束）
- 本文件**不绑技术栈**——具体 HTTP 框架（FastAPI / Spring / Gin / 等）+ ORM 选型 + 鉴权实现由 10_后端实现计划 决定
- 本文件**不写 OpenAPI YAML**——09 阶段会基于本文件生成 OpenAPI yaml
- 本文件**不写测试用例**——11_联调 拿本文件的 §7 Checklist 写测试
- 本文件对应 [CLAUDE.md](../../CLAUDE.md) 13 分层中的 **`08_API规范` 层 — Lead 收口**
- 下游 09 / 10 / 11 拿本文件即可开工

---

## 11. 引用上游

| 上游 | 章节 | 落地 |
|---|---|---|
| [03 业务问题建模/problem-statement-20260610.md](../../03_业务问题建模/problem-statement-20260610.md) | §4 状态机 + §6 R 规则 + §7 数据升级 + §3 UC | 端点状态机约束 + 30 错误码 + 6 UC 对应端点 |
| [04 核心交互链路/interaction_summary.md](../../04_核心交互链路设计/interaction_summary.md) | §3 跨链路状态机 + §5 R 落地点 + §6 微服务 + §6.3 错误码 | 端点状态机校验 + 5 段链路映射 + 错误码完整清单 |
| [04 核心交互链路/langchain_hitl_arch-v1.0.md](../../04_核心交互链路设计/langchain_hitl_arch-v1.0.md) | §6 8 条前端硬约束 C-1~C-8 | S7-4 一次 review-actions 调用 / S7-5 Reclassify 独立 / S9-1 终签强制 disclaimer_ack |
| [06 架构/architecture-overview-v1.0.md](../../06_系统架构设计/architecture-overview-v1.0.md) | §2.1 12 微服务 + §3.3 安全 + §3.4 扩展性 + §4.1 部署 | 端点按 12 服务分组 + 限流 + Base URL |
| [06 架构/adr-0001-langchain-hitl-workflow-v1.0.md](../../06_系统架构设计/adr-0001-langchain-hitl-workflow-v1.0.md) | §4.3 thread_id 映射 + §4.5 LangSmith trace | S4-1 review.thread_id + S5-1 langsmith_root_run_id |
| [06 架构/frontend_backend_boundary_spec-v1.0.md](../../06_系统架构设计/frontend_backend_boundary_spec-v1.0.md) | §1 P 原则 + §5 数据流 + §6 操作流 + §7 错误码 + §8 共享枚举 | 端点数据流 + 操作流 + 错误码 + 共享枚举 |
| [06 架构/frontend_design_spec-v1.0.md](../../06_系统架构设计/frontend_design_spec-v1.0.md) | §1 12 页面 + §4 12 核心交互 | 端点 ↔ 页面 ↔ 交互映射 |
| [07 数据模型/data_model_spec-v1.0.md](../../06_系统架构设计/data_model_spec-v1.0.md) | §2 22 表 + §4 26 枚举 + §5 DDL | endpoint schema 字段名 / 必填 / 枚举字面值 |
