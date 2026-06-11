/**
 * 共享枚举（来自 boundary §8.1~§8.7）
 */

// Document status (10 态)
export const DocumentStatus = {
  PENDING: 'pending',
  PARSING: 'parsing',
  PARSED: 'parsed',
  REVIEWING: 'reviewing',
  COMPLETED: 'completed',
  REJECTED: 'rejected',
  INJECTION_DETECTED: 'injection_detected',
  QUARANTINED: 'quarantined',
  PARSING_FAILED: 'parsing_failed',
  CANCELLED: 'cancelled',
} as const;
export type DocumentStatus = typeof DocumentStatus[keyof typeof DocumentStatus];

// Review status (6 态)
export const ReviewStatus = {
  CREATED: 'created',
  IN_PROGRESS: 'in_progress',
  AWAITING_HUMAN: 'awaiting_human',
  COMPLETED: 'completed',
  ABORTED: 'aborted',
  REVOKED: 'revoked',
} as const;
export type ReviewStatus = typeof ReviewStatus[keyof typeof ReviewStatus];

// RiskItem status (7 态)
export const RiskItemStatus = {
  OPEN: 'open',
  VIEWED: 'viewed',
  ACCEPTED: 'accepted',
  REJECTED: 'rejected',
  EDITED: 'edited',
  RECLASSIFIED: 'reclassified',
  COMMENTED: 'commented',
} as const;
export type RiskItemStatus = typeof RiskItemStatus[keyof typeof RiskItemStatus];

// Severity (3 态)
export const Severity = {
  LOW: 'low',
  MEDIUM: 'medium',
  HIGH: 'high',
} as const;
export type Severity = typeof Severity[keyof typeof Severity];

// Review action (5 + undo)
export const ReviewActionType = {
  ACCEPT: 'accept',
  EDIT: 'edit',
  REJECT: 'reject',
  COMMENT: 'comment',
  RECLASSIFY: 'reclassify',
  UNDO: 'undo',
} as const;
export type ReviewActionType = typeof ReviewActionType[keyof typeof ReviewActionType];

// Persona (4 个角色)
export const Persona = {
  P_A: 'p_a', // 法务总监
  P_B: 'p_b', // 一线法务
  P_C: 'p_c', // 业务 owner
  P_D: 'p_d', // 合规 / 审计
} as const;
export type Persona = typeof Persona[keyof typeof Persona];

// Notification type
export const NotificationType = {
  HITL_TRIGGERED: 'hitl_triggered',
  PARSE_COMPLETED: 'parse_completed',
  PARSE_FAILED: 'parse_failed',
  SIGN_COMPLETED: 'sign_completed',
  SLA_WARNING: 'sla_warning',
} as const;
export type NotificationType = typeof NotificationType[keyof typeof NotificationType];

// Playbook status
export const PlaybookStatus = {
  DRAFT: 'draft',
  PUBLISHED: 'published',
  DEPRECATED: 'deprecated',
} as const;
export type PlaybookStatus = typeof PlaybookStatus[keyof typeof PlaybookStatus];

// Export format
export const ExportFormat = {
  PDF: 'pdf',
  WORD: 'word',
  EXCEL: 'excel',
  JSON: 'json',
} as const;
export type ExportFormat = typeof ExportFormat[keyof typeof ExportFormat];

// Export status
export const ExportStatus = {
  QUEUED: 'queued',
  RUNNING: 'running',
  SUCCEEDED: 'succeeded',
  FAILED: 'failed',
  EXPIRED: 'expired',
} as const;
export type ExportStatus = typeof ExportStatus[keyof typeof ExportStatus];
