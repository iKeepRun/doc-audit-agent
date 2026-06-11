/**
 * API 错误类（30 错误码 + HTTP 状态映射）
 * 来自 api_spec-v1.0.md §4
 */

export class ApiError extends Error {
  constructor(
    public code: string,
    message: string,
    public httpStatus: number,
    public data?: any
  ) {
    super(message);
    this.name = 'ApiError';
  }
}

// 30 错误码 + HTTP 状态映射（from api_spec §4 + boundary §7.1）
export const ErrorCodes: Record<string, { http: number; category: 'input' | 'permission' | 'state' | 'notfound' | 'biz_recover' | 'biz_fatal' | 'server' }> = {
  E_FILE_TOO_LARGE:                 { http: 413, category: 'input' },
  E_FORMAT_UNSUPPORTED:             { http: 415, category: 'input' },
  E_UPLOAD_INTERRUPTED:             { http: 408, category: 'input' },
  E_OCR_CONFIDENCE_TOO_LOW:         { http: 422, category: 'input' },
  E_DUPLICATE_SHA256:               { http: 409, category: 'input' },
  E_BATCH_PARTIAL_FAILURE:          { http: 207, category: 'input' },
  E_VALIDATION_REQUIRED:            { http: 422, category: 'input' },
  E_VALIDATION_INCOMPLETE:          { http: 422, category: 'input' },
  E_RECLASSIFY_REASON_TOO_SHORT:    { http: 422, category: 'input' },
  E_PERM_TENANT_MISMATCH:           { http: 401, category: 'permission' },
  E_PERM_PLAYBOOK_LOCKED:           { http: 422, category: 'permission' },
  E_PERM_ROLE_INSUFFICIENT:         { http: 403, category: 'permission' },
  E_STATE_HITL_REQUIRED:            { http: 409, category: 'state' },
  E_STATE_NOT_VIEWED:               { http: 409, category: 'state' },
  E_STATE_PARSE_NOT_FAILED:          { http: 409, category: 'state' },
  E_ALREADY_ACCEPTED:               { http: 409, category: 'state' },
  E_SIGN_ALREADY_EXISTS:            { http: 409, category: 'state' },
  E_REVIEW_NOT_AWAITING_HUMAN:      { http: 409, category: 'state' },
  E_NOT_FOUND_DOCUMENT:             { http: 404, category: 'notfound' },
  E_NOT_FOUND_REVIEW:               { http: 404, category: 'notfound' },
  E_NOT_FOUND_RISK_ITEM:            { http: 404, category: 'notfound' },
  E_NOT_FOUND_PLAYBOOK:             { http: 404, category: 'notfound' },
  E_NOT_FOUND_USER:                 { http: 404, category: 'notfound' },
  E_LLM_TIMEOUT:                    { http: 500, category: 'biz_recover' },
  E_TOOL_FAILED:                     { http: 500, category: 'biz_recover' },
  E_PARSE_AGENT_SECONDARY_FAILED:   { http: 500, category: 'biz_recover' },
  E_PARSE_OCR_UNREADABLE:           { http: 500, category: 'biz_recover' },
  E_PARSE_TABLE_CORRUPTED:          { http: 500, category: 'biz_recover' },
  E_PARSE_TIMEOUT:                  { http: 500, category: 'biz_recover' },
  E_NETWORK_3RD_PARTY:              { http: 502, category: 'biz_recover' },
  E_DATA_INCONSISTENT:              { http: 409, category: 'biz_recover' },
  E_QUOTA_EXHAUSTED:                { http: 429, category: 'biz_recover' },
  E_USER_CANCELLED:                 { http: 499, category: 'biz_recover' },
  E_LAWYER_HITL_TIMEOUT:            { http: 503, category: 'biz_recover' },
  E_PROMPT_INJECTION_DETECTED:      { http: 422, category: 'biz_fatal' },
  E_VIRUS_DETECTED:                 { http: 422, category: 'biz_fatal' },
  E_CITATION_REQUIRED:              { http: 422, category: 'biz_fatal' },
  E_DISCLAIMER_REQUIRED:            { http: 422, category: 'biz_fatal' },
  E_SIGNATURE_REQUIRED:             { http: 422, category: 'biz_fatal' },
  E_HASH_MISMATCH:                  { http: 422, category: 'biz_fatal' },
  E_INCOMPLETE_RISK_ITEMS:          { http: 409, category: 'state' },
  E_FINAL_SIGN_DISAGREEMENT:        { http: 409, category: 'state' },
  E_RECLASSIFY_INVALID:             { http: 409, category: 'state' },
  E_UNDO_WINDOW_EXPIRED:            { http: 409, category: 'state' },
  E_INTERNAL_TRACE_WRITE_FAILED:    { http: 500, category: 'server' },
  E_INTERNAL_DB_ERROR:              { http: 500, category: 'server' },
  E_INTERNAL_UPSTREAM_ERROR:        { http: 502, category: 'server' },
  E_HITL_REQUIRED:                  { http: 422, category: 'state' },
  E_NOT_IMPLEMENTED:                { http: 501, category: 'state' },
};

export function describeError(code: string): string {
  const map: Record<string, string> = {
    E_PERM_TENANT_MISMATCH: '跨租户访问被拦截（X-Tenant-Id 与 JWT 不一致）',
    E_NOT_FOUND_DOCUMENT:   '文档不存在',
    E_NOT_FOUND_REVIEW:     '审核任务不存在',
    E_NOT_FOUND_RISK_ITEM:  '风险条款不存在',
    E_NOT_FOUND_PLAYBOOK:   'Playbook 不存在',
    E_NOT_IMPLEMENTED:      '🔴 后端未实现（08 阶段未开发）',
    E_HITL_REQUIRED:        '严重度 ≥ medium 必须先经过人工复核（R-9 不可绕过）',
    E_SIGNATURE_REQUIRED:   '缺签名（accept/edit/reject 必填）',
    E_DISCLAIMER_REQUIRED:  'disclaimer_ack 必为 true（R-6 签章红线）',
    E_RECLASSIFY_REASON_TOO_SHORT: 'Reclassify 理由至少 10 字',
    E_UNDO_WINDOW_EXPIRED:  '撤销窗已过（>30s）',
    E_REVIEW_NOT_AWAITING_HUMAN: '终签必须在 awaiting_human 状态',
    E_HASH_MISMATCH:        '文档 hash 与上传时不一致（EX-9 防御）',
  };
  return map[code] || code;
}

export const UNIMPLEMENTED_ENDPOINTS = [
  'POST /auth/sso-callback',
  'POST /word-addin/upload',
  'POST /security/scan-email',
  'GET  /reviewers',
] as const;
