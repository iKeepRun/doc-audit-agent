/**
 * API 类型定义（来自 api_spec-v1.0.md §3）
 * ID 字段全部用 string（api_spec §1.4 — 避免 JS 精度丢失）
 */

import type {
  DocumentStatus, ReviewStatus, RiskItemStatus, Severity,
  NotificationType, PlaybookStatus, ExportStatus, Persona,
} from './enums';

// ===== 通用响应 =====
export interface ApiResponse<T> {
  data: T;
  request_id?: string;
  ts?: string;
}
export interface PaginatedResponse<T> extends ApiResponse<T[]> {
  pagination: {
    page: number;
    page_size: number;
    total: number;
    total_pages: number;
    has_next: boolean;
  };
}
export interface ApiErrorResponse {
  detail: { code: string; message: string; [k: string]: any };
  // 兼容契约 {error: {...}} 形式
  error?: { code: string; message: string; [k: string]: any };
}

// ===== AUTH =====
export interface LoginResponse {
  access_token: string;
  expires_in: number;
  token_type: 'Bearer';
}
export interface ReviewerMe {
  id: string;
  persona_role: Persona;
  display_name: string;
  email: string;
  role: string;
  status: 'active' | 'suspended' | 'offboarded';
  tenant_id: string;
}

// ===== S1 · Document =====
export interface DocumentCreateRequest {
  original_filename: string;
  mime_type: string;
  byte_size: number;
  sha256: string; // 64 hex
  object_key: string;
  playbook_version_id?: string;
  language?: string;
  opt_in_train?: boolean;
  opt_in_train_approver_id?: string;
}
export interface DocumentCreatedResponse {
  document_id: string;
  status: DocumentStatus;
  upload_id: string;
  created_at: string;
}
export interface Document {
  id: string;
  status: DocumentStatus;
  sha256: string;
  original_filename: string;
  mime_type: string;
  byte_size: number;
  page_count?: number;
  uploaded_by: string;
  playbook_version_id?: string;
  confidence_avg?: string;
  language?: string;
  opt_in_train: boolean;
  created_at: string;
  updated_at: string;
}

// ===== S3 · Parse =====
export interface ParseAttempt {
  parse_attempt_id: string;
  attempt_no: number;
}
export interface Clause {
  id: string;
  clause_index: number;
  page_num: number;
  offset_start: number;
  offset_end: number;
  text_excerpt: string;
  confidence: string;
  clause_type: 'heading' | 'body' | 'table_cell' | 'signature_block';
  risk_item_count: number;
  latest_risk_item_id: string;
}

// ===== S4 · Review =====
export interface ReviewCreateRequest {
  document_id: string;
  playbook_version_id: string;
  sla_hours: number;
}
export interface Review {
  id: string;
  document_id: string;
  playbook_version_id: string;
  playbook_version_label: string;
  status: ReviewStatus;
  current_reviewer_id: string;
  thread_id: string;
  sla_expires_at: string;
  sla_remaining_hours: number;
  abort_reason?: string;
  completed_at?: string;
  created_at: string;
}
export interface ReviewListItem {
  id: string;
  document_id: string;
  document_filename: string;
  status: ReviewStatus;
  issue_count: { high: number; medium: number; low: number };
  sla_remaining_hours: number;
}

// ===== S6 · Notification =====
export interface Notification {
  id: string;
  type: NotificationType;
  recipient_id: string;
  ref_type: 'document' | 'review_queue' | 'batch';
  ref_id: string;
  payload: Record<string, any>;
  read_at: string | null;
  status: 'pending' | 'sent' | 'read' | 'expired';
  created_at: string;
}

// ===== S7 · Risk Item =====
export interface RiskItem {
  id: string;
  review_id: string;
  clause_id: string;
  clause_index: number;
  rule_id: string;
  rule_title: string;
  risk_type_id: string;
  risk_type_label: string;
  severity: Severity;
  status: RiskItemStatus;
  summary: string;
  suggestion: string;
  agent_confidence: string;
  viewed_at: string | null;
  resolved_at: string | null;
  citation_count: number;
  signature?: string;
  disclaimer_ack?: string;
}
export interface ReviewActionRequest {
  type: 'accept' | 'edit' | 'reject' | 'comment';
  signature: string;
  disclaimer_ack: boolean;
  rule_logic_snapshot_hash?: string;
  edited_text?: string;
  annotation?: string;
  diff_hash?: string;
  reason?: string;
  text?: string;
}
export interface ReviewActionResponse {
  review_action_id: string;
  risk_item_id: string;
  type: string;
  reviewer_id: string;
  created_at: string;
  undo_window_expires_at: string;
}
export interface ReclassifyRequest {
  from_severity: Severity;
  to_severity: Severity;
  reason: string; // ≥ 10 字
}
export interface ReclassifyResponse {
  risk_item_id: string;
  old_severity: Severity;
  new_severity: Severity;
  reclassify_at: string;
}

// ===== S8 · Rule Logic =====
export interface RuleLogicCitation {
  ref_type: 'law' | 'playbook';
  ref_label: string;
  ref_url?: string;
  snippet: string;
}
export interface RuleLogicReasoningStep {
  step_no: number;
  step_type: 'clause_extract' | 'rule_compare' | 'severity_assign';
  input: string;
  output: string;
  conclusion: string;
}
export interface RuleLogic {
  rule_id: string;
  citations: RuleLogicCitation[];
  playbook_entry_ref: string;
  reasoning_path: RuleLogicReasoningStep[];
  law_references: { law_code: string; article: string; url: string }[];
  template_version: string;
  confidence_explanation: string;
}

// ===== S9 · Sign =====
export interface SignRequest {
  method: 'platform_digital' | 'third_party_ca';
  signature_blob: string;
  hash_of_document: string; // 64 hex
  disclaimer_ack: boolean;
  co_signers?: { reviewer_id: string; method: string }[];
}
export interface SignResponse {
  signature_id: string;
  review_id: string;
  method: string;
  hash_of_document: string;
  signed_at: string;
  disclaimer_ack: boolean;
  triggered_exports: string[];
}

// ===== S10 · Export =====
export interface ExportCreateRequest {
  document_id: string;
  formats: ('pdf' | 'word' | 'excel' | 'json')[];
}
export interface ExportCreateResponse {
  export_task_ids: string[];
  status: 'queued';
}
export interface ExportTask {
  id: string;
  document_id: string;
  format: 'pdf' | 'word' | 'excel' | 'json';
  status: ExportStatus;
  file_url: string | null;
  file_size: number | null;
  file_hash_sha256: string | null;
  expires_at: string | null;
  started_at: string;
  completed_at: string | null;
  error_code: string | null;
}

// ===== S11 · Playbook =====
export interface Playbook {
  id: string;
  name: string;
  description: string;
  status: PlaybookStatus;
  current_version_id: string;
  current_version_no: number;
  hit_count: number;
  last_hit_at: string | null;
}

// ===== SSE Events =====
export interface ParseStatusEvent {
  document_id: string;
  status: DocumentStatus;
  confidence_avg?: string;
  error_code?: string;
}
export interface AgentStepEvent {
  step_type: string;
  status: 'running' | 'success' | 'failed';
  latency_ms: number;
  token_count: number;
  model_version: string;
  ts: string;
}
