/* ============================================================
   Doc Audit Agent — UI 原型 v1.0
   app.js — Router + 12 Pages + 6 Modals + Mock API + SSE Mock
   严格基于 docs/08_API规范/api_spec-v1.0.md 的 50 端点
   ============================================================ */

'use strict';

/* =============================================================
   §0. CONSTANTS — 共享枚举（来自 boundary §8）
   ============================================================= */
const DocumentStatus = ['pending','parsing','parsed','reviewing','completed','rejected','injection_detected','quarantined','parsing_failed','cancelled'];
const ReviewStatus   = ['created','in_progress','awaiting_human','completed','aborted','revoked'];
const RiskItemStatus = ['open','viewed','accepted','rejected','edited','commented','reclassified'];
const PlaybookStatus = ['draft','published','deprecated'];
const Severity       = ['low','medium','high'];
const ReviewAction   = ['accept','reject','edit','comment','reclassify','undo'];
const SignatureMethod= ['platform_digital','third_party_ca'];
const ExportFormat   = ['pdf','word','excel','json'];

// 端点状态（来自 frontend_arch-spec-v1.0.md §5）
const EndpointStatus = {
  OK:     '✅',
  RED:    '🔴',  // 严格未开发
  YELLOW: '🟡',  // 降级 / 待补
  Q:      '❓',  // R 派生
};

/* =============================================================
   §1. MOCK DATA — 真实形状（按 api_spec-v1.0.md §3 各端点）
   ============================================================= */
const MOCK = {
  // S1-2 GET /documents/{id}
  documents: {
    '12345': {
      id: '12345', status: 'parsed', sha256: '8f3a2b9c4d5e6f7a',
      original_filename: 'MSA_v3.docx',
      mime_type: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
      byte_size: 2457600, page_count: 30,
      uploaded_by: 'reviewer_xyz', playbook_version_id: '42',
      confidence_avg: '0.920', language: 'zh-CN', opt_in_train: false,
      created_at: '2026-06-10T14:32:11.000Z',
      updated_at: '2026-06-10T14:35:22.000Z',
    },
  },
  // S4-2 GET /reviews/{id}
  reviews: {
    '33333': {
      id: '33333', document_id: '12345', playbook_version_id: '42',
      playbook_version_label: 'MSA v3.2',
      status: 'awaiting_human', current_reviewer_id: 'reviewer_xyz',
      thread_id: 'review-33333', sla_expires_at: '2026-06-11T14:32:11.000Z',
      sla_remaining_hours: 22, abort_reason: null, completed_at: null,
      created_at: '2026-06-10T14:32:11.000Z',
    },
    '33334': {
      id: '33334', document_id: '12346', playbook_version_id: '42',
      playbook_version_label: 'MSA v3.2', status: 'completed',
      thread_id: 'review-33334', sla_expires_at: '2026-06-11T14:32:11.000Z',
      sla_remaining_hours: 22, completed_at: '2026-06-10T15:00:00.000Z',
      created_at: '2026-06-10T14:32:11.000Z',
    },
  },
  // S7-1 GET /risk-items
  riskItems: [
    { id: '999', review_id: '33333', clause_id: '111', clause_index: 7,
      rule_id: '42', rule_title: '赔偿上限规则',
      risk_type_id: '1', risk_type_label: 'COMPENSATION_CAP',
      severity: 'high', status: 'viewed',
      summary: '赔偿责任上限为 100 万元 (建议 ≤ 50 万元)',
      suggestion: '建议改为: 赔偿责任上限不超过 50 万元',
      agent_confidence: '0.920',
      viewed_at: '2026-06-10T14:35:00.000Z',
      resolved_at: null, citation_count: 1 },
    { id: '998', review_id: '33333', clause_id: '112', clause_index: 12,
      rule_id: '43', rule_title: '保密期限',
      risk_type_id: '2', risk_type_label: 'CONFIDENTIALITY_TERM',
      severity: 'medium', status: 'open',
      summary: '保密期限 5 年，建议 ≤ 3 年',
      suggestion: '建议改为: 保密期限不超过 3 年',
      agent_confidence: '0.850',
      viewed_at: null, resolved_at: null, citation_count: 1 },
    { id: '997', review_id: '33333', clause_id: '113', clause_index: 18,
      rule_id: '44', rule_title: '违约金比例',
      risk_type_id: '3', risk_type_label: 'LIQUIDATED_DAMAGES',
      severity: 'high', status: 'open',
      summary: '违约金比例为合同总额 30%，建议 ≤ 20%',
      suggestion: '建议改为: 违约金比例为合同总额 20%',
      agent_confidence: '0.910',
      viewed_at: null, resolved_at: null, citation_count: 1 },
    { id: '996', review_id: '33333', clause_id: '114', clause_index: 22,
      rule_id: '45', rule_title: '争议解决地',
      risk_type_id: '4', risk_type_label: 'DISPUTE_RESOLUTION',
      severity: 'low', status: 'accepted',
      summary: '争议解决地为我方所在地 ✓',
      suggestion: '无需修改',
      agent_confidence: '0.960',
      viewed_at: '2026-06-10T14:30:00.000Z',
      resolved_at: '2026-06-10T14:32:00.000Z', citation_count: 1 },
    { id: '995', review_id: '33333', clause_id: '115', clause_index: 25,
      rule_id: '46', rule_title: '不可抗力范围',
      risk_type_id: '5', risk_type_label: 'FORCE_MAJEURE',
      severity: 'medium', status: 'viewed',
      summary: '不可抗力范围未明确包含疫情等',
      suggestion: '建议增加: 包括但不限于疫情、自然灾害等',
      agent_confidence: '0.820',
      viewed_at: '2026-06-10T14:36:00.000Z',
      resolved_at: null, citation_count: 1 },
    { id: '994', review_id: '33333', clause_id: '116', clause_index: 28,
      rule_id: '47', rule_title: '知识产权归属',
      risk_type_id: '6', risk_type_label: 'IP_OWNERSHIP',
      severity: 'low', status: 'open',
      summary: '知识产权归属清晰 ✓',
      suggestion: '无需修改',
      agent_confidence: '0.940',
      viewed_at: null, resolved_at: null, citation_count: 1 },
  ],
  // S3-4 GET /documents/{id}/clauses
  clauses: [
    { id: '111', clause_index: 7, page_num: 4, offset_start: 234, offset_end: 567,
      text_excerpt: '7.3 赔偿  任何一方违约给对方造成损失的，应当承担赔偿责任。赔偿责任上限为 100 万元。',
      confidence: '0.970', clause_type: 'body', risk_item_count: 1, latest_risk_item_id: '999' },
    { id: '112', clause_index: 12, page_num: 7, offset_start: 120, offset_end: 380,
      text_excerpt: '12.1 保密  双方对在合作过程中知悉的对方商业秘密负有保密义务，保密期限为 5 年。',
      confidence: '0.950', clause_type: 'body', risk_item_count: 1, latest_risk_item_id: '998' },
    { id: '113', clause_index: 18, page_num: 10, offset_start: 100, offset_end: 250,
      text_excerpt: '18.1 违约金  任何一方违约，应支付合同总额 30% 的违约金。',
      confidence: '0.960', clause_type: 'body', risk_item_count: 1, latest_risk_item_id: '997' },
  ],
  // S8-1 GET /risk-items/{id}/rule-logic
  ruleLogic: {
    '999': {
      rule_id: '42', citations: [
        { ref_type: 'law', ref_label: '民法典 §584', ref_url: 'https://flk.npc.gov.cn/...',
          snippet: '当事人可以约定一方违约时应当根据违约情况向对方支付一定数额的违约金...' },
        { ref_type: 'playbook', ref_label: 'P-12 赔偿上限规则',
          snippet: '赔偿责任上限不超过 50 万元' },
      ],
      playbook_entry_ref: 'P-12 赔偿上限',
      reasoning_path: [
        { step_no: 1, step_type: 'clause_extract', input: '§7.3 赔偿',
          output: '赔偿责任上限为 100 万元', conclusion: '提取出 100 万' },
        { step_no: 2, step_type: 'rule_compare', input: '100 万 vs 50 万',
          output: '偏离 2x', conclusion: '触发 High' },
        { step_no: 3, step_type: 'severity_assign', input: 'P-12 规则',
          output: 'high', conclusion: '标记为 High' },
      ],
      law_references: [{ law_code: 'CIVIL_CODE_584', article: '584', url: 'https://flk.npc.gov.cn/...' }],
      template_version: 'rule-logic-tpl-v2.4',
      confidence_explanation: '规则匹配置信度 0.92，主要由 100 万 vs 50 万的偏离度驱动。',
    },
  },
  // S11-1 GET /playbooks
  playbooks: [
    { id: '42', name: '本公司 MSA Playbook', description: '主服务协议标准审核规则集',
      status: 'published', current_version_id: '42', current_version_no: 3,
      hit_count: 1280, last_hit_at: '2026-06-10T14:32:11.000Z' },
    { id: '43', name: '本公司 NDA Playbook', description: '保密协议标准审核规则集',
      status: 'published', current_version_id: '43', current_version_no: 2,
      hit_count: 856, last_hit_at: '2026-06-09T10:00:00.000Z' },
    { id: '44', name: '本公司 SOW Playbook', description: '工作说明书标准审核规则集',
      status: 'draft', current_version_id: '44', current_version_no: 1,
      hit_count: 0, last_hit_at: null },
  ],
  // S6-1 GET /notifications
  notifications: [
    { id: '111', type: 'hitl_triggered', recipient_id: 'reviewer_xyz',
      ref_type: 'document', ref_id: '12345',
      payload: { document_id: '12345', filename: 'MSA_v3.docx', high_count: 3, sla_deadline: '2026-06-11T14:32:11.000Z' },
      read_at: null, status: 'sent', created_at: '2026-06-10T14:32:11.000Z' },
    { id: '112', type: 'parse_complete', recipient_id: 'reviewer_xyz',
      ref_type: 'document', ref_id: '12346',
      payload: { document_id: '12346', filename: 'NDA_YY.docx', issue_count: 2 },
      read_at: null, status: 'sent', created_at: '2026-06-10T13:00:00.000Z' },
    { id: '113', type: 'review_failed', recipient_id: 'reviewer_xyz',
      ref_type: 'document', ref_id: '12347',
      payload: { document_id: '12347', filename: '服务合同.pdf', error_code: 'E_LLM_TIMEOUT' },
      read_at: '2026-06-10T11:00:00.000Z', status: 'read', created_at: '2026-06-10T10:30:00.000Z' },
    { id: '114', type: 'sign_complete', recipient_id: 'reviewer_xyz',
      ref_type: 'document', ref_id: '12348',
      payload: { document_id: '12348', filename: 'NDA_XX.docx', signer: 'P-A 张总监' },
      read_at: null, status: 'sent', created_at: '2026-06-10T09:00:00.000Z' },
    { id: '115', type: 'sla_warning', recipient_id: 'reviewer_xyz',
      ref_type: 'review', ref_id: '33333',
      payload: { review_id: '33333', remaining_hours: 22, sla_expires_at: '2026-06-11T14:32:11.000Z' },
      read_at: null, status: 'sent', created_at: '2026-06-10T08:00:00.000Z' },
  ],
  // S5-1 GET /reviews/{id}/trace
  trace: {
    '33333': {
      trace_id: 'trace_abc123', review_id: '33333', type: 'review',
      status: 'completed', span_count: 5, langsmith_root_run_id: 'ls_run_xyz',
      started_at: '2026-06-10T14:32:11.000Z', ended_at: '2026-06-10T14:35:22.000Z',
      agents: [
        { step_id: 'step_1', step_type: 'parse_ocr', status: 'success',
          model_version: 'claude-sonnet-4.5', latency_ms: 1230, token_count: 2450,
          started_at: '2026-06-10T14:32:11.000Z', ended_at: '2026-06-10T14:32:13.000Z' },
        { step_id: 'step_2', step_type: 'review_rule_match', status: 'success',
          model_version: 'claude-sonnet-4.5', latency_ms: 2340, token_count: 1820,
          started_at: '2026-06-10T14:32:13.000Z', ended_at: '2026-06-10T14:32:35.000Z' },
        { step_id: 'step_3', step_type: 'review_risk_score', status: 'success',
          model_version: 'claude-sonnet-4.5', latency_ms: 1560, token_count: 980,
          started_at: '2026-06-10T14:32:35.000Z', ended_at: '2026-06-10T14:32:51.000Z' },
        { step_id: 'step_4', step_type: 'redline', status: 'success',
          model_version: 'claude-sonnet-4.5', latency_ms: 3120, token_count: 4200,
          started_at: '2026-06-10T14:32:51.000Z', ended_at: '2026-06-10T14:33:15.000Z' },
        { step_id: 'step_5', step_type: 'cite', status: 'success',
          model_version: 'claude-sonnet-4.5', latency_ms: 890, token_count: 1100,
          started_at: '2026-06-10T14:33:15.000Z', ended_at: '2026-06-10T14:33:24.000Z' },
      ],
    },
  },
  // S5-4 GET /reviews/{id}/audit-summary
  auditSummary: {
    '33333': {
      review_id: '33333', issue_total: 12,
      by_status: { open: 0, viewed: 12, accepted: 8, rejected: 2, edited: 1, reclassified: 1, commented: 0 },
      by_severity: { high: 3, medium: 8, low: 5 },
      agent_steps_count: 5, diff_summary: '3 处 Edit，对方已确认 3/3',
    },
  },
  // S10-3 GET /exports
  exports: [
    { id: '111', document_id: '12348', format: 'pdf', status: 'succeeded',
      file_url: '#/export/download/111', file_size: 245760, file_hash_sha256: 'a1b2c3d4...',
      expires_at: '2026-06-12T10:00:00.000Z',
      started_at: '2026-06-10T09:00:00.000Z', completed_at: '2026-06-10T09:01:30.000Z', error_code: null },
    { id: '112', document_id: '12348', format: 'json', status: 'succeeded',
      file_url: '#/export/download/112', file_size: 12480, file_hash_sha256: 'b2c3d4e5...',
      expires_at: '2026-06-12T10:00:00.000Z',
      started_at: '2026-06-10T09:00:00.000Z', completed_at: '2026-06-10T09:00:08.000Z', error_code: null },
    { id: '113', document_id: '12345', format: 'pdf', status: 'running',
      file_url: null, file_size: null, file_hash_sha256: null, expires_at: null,
      started_at: '2026-06-10T15:00:00.000Z', completed_at: null, error_code: null },
  ],
  // S12-2 GET /batches/{id}
  batches: {
    '555': {
      id: '555', batch_name: 'Q3 续约批次', owner_id: 'reviewer_xyz',
      total: 5, completed: 3, partial: 1, failed: 1, status: 'active',
      sla_deadline: '2026-06-10T20:00:00.000Z',
      started_at: '2026-06-10T14:00:00.000Z', finished_at: null,
    },
  },
  // 批量 documents for P-04
  batchDocs: [
    { id: '12350', original_filename: 'MSA_001.docx', status: 'parsed', page_count: 25, byte_size: 2100000, ocr_confidence: 0.96, progress: 100, duration: '2:18' },
    { id: '12351', original_filename: 'MSA_002.docx', status: 'parsed', page_count: 30, byte_size: 2450000, ocr_confidence: 0.94, progress: 100, duration: '2:45' },
    { id: '12352', original_filename: 'MSA_003.docx', status: 'parsed', page_count: 28, byte_size: 2300000, ocr_confidence: 0.92, progress: 100, duration: '2:31' },
    { id: '12353', original_filename: 'MSA_004.docx', status: 'parsing', page_count: 35, byte_size: 2800000, ocr_confidence: 0.88, progress: 67, duration: '1:42' },
    { id: '12354', original_filename: 'MSA_005.pdf',  status: 'parsing_failed', page_count: 0,  byte_size: 0, ocr_confidence: 0, progress: 0, duration: '0:08',
      error_code: 'E_PARSE_OCR_UNREADABLE', error_msg: '扫描件模糊，无法识别' },
  ],
};

/* =============================================================
   §2. MOCK API — 50 端点（38 ✅ + 4 🔴 + 1 🟡 + 3 ❓）
   ============================================================= */
const mockApi = {
  // helper
  _log(method, path, status, data) { logMockCall(method, path, status, data); },

  // ----- S1 · Upload Service -----
  'POST /documents':              () => ({ data: { document_id: '12345', status: 'pending', upload_id: '98765432109876543', created_at: new Date().toISOString() } }),
  'GET  /documents/{id}':         (id) => MOCK.documents[id] || null,
  'GET  /documents':              () => ({ data: Object.values(MOCK.documents), pagination: { page: 1, page_size: 20, total: 1, total_pages: 1, has_next: false } }),
  'POST /documents/batch':        () => ({ data: { batch_id: '555', document_ids: ['12350','12351','12352','12353','12354'], status: 'active' } }),

  // ----- S2 · Security Gate -----
  'POST /security/scan':          () => ({ data: { result: 'clean', threat_category: null, threat_hash: null, scanner_version: 'r7-scanner-v2.4.1' } }),
  'GET  /security/scan-reports/{id}': (id) => ({ data: { document_id: id, r7_result: 'clean', virus_result: 'clean', threat_category: null, scanner_version: 'r7-scanner-v2.4.1', scan_latency_ms: 234, scanned_at: new Date().toISOString() } }),

  // ----- S3 · Parse Agent -----
  'GET  /documents/{id}/parse-status (SSE)': () => null, // SSE
  'POST /documents/{id}/parse-retry': () => ({ data: { parse_attempt_id: '77777', attempt_no: 2 } }),
  'POST /documents/{id}/parse-cancel': () => ({}),
  'GET  /documents/{id}/clauses':  (id) => ({ data: MOCK.clauses, pagination: { page: 1, page_size: 20, total: 3, total_pages: 1, has_next: false } }),

  // ----- S4 · Review Agent -----
  'POST /reviews':                () => ({ data: { id: '33333', thread_id: 'review-33333', status: 'in_progress', sla_expires_at: '2026-06-11T14:32:11.000Z', created_at: new Date().toISOString() } }),
  'GET  /reviews/{id}':           (id) => MOCK.reviews[id] || null,
  'GET  /reviews':                () => ({ data: Object.values(MOCK.reviews), pagination: { page: 1, page_size: 20, total: 2, total_pages: 1, has_next: false } }),
  'POST /reviews/{id}/retry':     () => ({ data: { review_id: '33333', status: 'in_progress' } }),

  // ----- S5 · Trace Logger / AuditTrace -----
  'GET  /reviews/{id}/trace':     (id) => MOCK.trace[id] || null,
  'GET  /reviews/{id}/trace/sse': () => null, // SSE
  'GET  /agent-steps/{step_id}':  (id) => ({ data: { step_id: id, payload: { input: '...', output: '...' } } }),
  'GET  /reviews/{id}/audit-summary': (id) => MOCK.auditSummary[id] || null,

  // ----- S6 · Notification -----
  'GET  /notifications':          () => ({ data: MOCK.notifications, pagination: { page: 1, page_size: 20, total: 5, total_pages: 1, has_next: false } }),
  'POST /notifications/{id}/read': (id) => ({}),
  'POST /notifications/read-all': () => ({ data: { updated_count: 4 } }),
  'GET  /notifications/stream':   () => null, // SSE

  // ----- S7 · Issue Service -----
  'GET  /risk-items':             (q) => {
    const reviewId = q?.review_id;
    const items = reviewId ? MOCK.riskItems.filter(r => r.review_id === reviewId) : MOCK.riskItems;
    return { data: items, pagination: { page: 1, page_size: 20, total: items.length, total_pages: 1, has_next: false } };
  },
  'GET  /risk-items/{id}':        (id) => MOCK.riskItems.find(r => r.id === id) || null,
  'POST /risk-items/{id}/view':   (id) => { const r = MOCK.riskItems.find(x => x.id === id); if (r) r.status = 'viewed'; return {}; },
  'POST /risk-items/{id}/review-actions': (id, body) => {
    const r = MOCK.riskItems.find(x => x.id === id);
    if (r) r.status = body.type === 'comment' ? 'commented' : body.type;
    return { data: { review_action_id: '444', risk_item_id: id, type: body.type, reviewer_id: 'reviewer_xyz', created_at: new Date().toISOString(), undo_window_expires_at: new Date(Date.now() + 30000).toISOString() } };
  },
  'POST /risk-items/{id}/reclassify': (id, body) => {
    const r = MOCK.riskItems.find(x => x.id === id);
    if (r) { r.severity = body.to_severity; r.status = 'reclassified'; }
    return { data: { risk_item_id: id, old_severity: body.from_severity, new_severity: body.to_severity, reclassify_at: new Date().toISOString() } };
  },
  'POST /risk-items/{id}/undo':   () => ({}),

  // ----- S8 · Rule Logic -----
  'GET  /risk-items/{id}/rule-logic': (id) => MOCK.ruleLogic[id] || null,
  'GET  /rule-logics/{rule_id}':  (id) => MOCK.ruleLogic['999'],

  // ----- S9 · Sign Service -----
  'POST /reviews/{id}/sign':      (id) => ({ data: { signature_id: '666', review_id: id, method: 'platform_digital', hash_of_document: '8f3a2b9c...', signed_at: new Date().toISOString(), disclaimer_ack: true, triggered_exports: ['113'] } }),
  'POST /reviews/{id}/signatures':(id) => ({ data: { signature_id: '667', review_id: id } }),

  // ----- S10 · Export Service -----
  'POST /exports':                () => ({ data: { export_task_ids: ['113'], status: 'queued' } }),
  'GET  /exports/{id}':           (id) => MOCK.exports.find(e => e.id === id) || MOCK.exports[0],
  'GET  /exports':                () => ({ data: MOCK.exports, pagination: { page: 1, page_size: 20, total: 3, total_pages: 1, has_next: false } }),

  // ----- S11 · Playbook Service -----
  'GET  /playbooks':              () => ({ data: MOCK.playbooks.filter(p => p.status === 'published'), pagination: { page: 1, page_size: 20, total: 2, total_pages: 1, has_next: false } }),
  'POST /playbooks':              () => null, // P-A only
  'GET  /playbooks/{id}':         (id) => MOCK.playbooks.find(p => p.id === id) || null,
  'POST /playbooks/{id}/versions':() => null, // P-A only
  'POST /playbook-versions/{id}/publish': () => null, // P-A only
  'POST /playbook-versions/{id}/deprecate': () => null, // P-A only
  'GET  /playbook-versions/{id}/rules': () => null, // P-A only
  'GET  /risk-types':             () => null, // P-A only

  // ----- S12 · Batch / Portfolio -----
  'POST /batches':                () => ({ data: { batch_id: '555' } }),
  'GET  /batches/{id}':           (id) => MOCK.batches[id] || null,
  'POST /batches/{id}/pause':     () => ({}),
  'POST /batches/{id}/abort':     () => ({}),

  // ----- 共享 · Reviewer + Auth -----
  'POST /auth/login':             () => ({ data: { access_token: 'eyJ...', expires_in: 3600, token_type: 'Bearer' } }),

  // ----- 🔴 4 个严格未开发端点（来自 frontend_arch-spec-v1.0.md §5.2） -----
  'POST /auth/sso-callback':      () => { throw new MockError('E_NOT_IMPLEMENTED', '🔴 严格未开发：SSO 回调未实现。需 IT 配置 SSO + OIDC 集成。', 501); },
  'POST /word-addin/upload':      () => { throw new MockError('E_NOT_IMPLEMENTED', '🔴 严格未开发：Word 插件上传未实现。', 501); },
  'POST /security/scan-email':    () => { throw new MockError('E_NOT_IMPLEMENTED', '🔴 严格未开发：邮件导入预检未实现。', 501); },
  'GET  /reviewers':              () => { throw new MockError('E_NOT_IMPLEMENTED', '🔴 严格未开发：审核员列表（仅 P-A）未实现。', 501); },

  // ----- 🟡 1 个降级（来自 §5.3） -----
  'GET  /security/scan-reports/{id}/batch': () => { throw new MockError('E_DEGRADED', '🟡 降级：08 §S2-2 未列 `?batch_id=` query。前端 fallback 用 S1-2 + S12-2 拼装。', 422); },

  // ----- ❓ 3 个 R 派生（来自 §5.4） -----
  'GET  /documents?batch_id':     () => { throw new MockError('E_R_DERIVED', '❓ R 派生：08 §S1-3 未列 `?batch_id=` query。T1 P-04 用 S12-2 兜底。', 422); },
  'GET  /reviews?yesterday=true': () => ({ data: MOCK.reviews['33333'], note: '❓ R 派生：08 §S4-3 未列 `?yesterday=true`，返回兜底数据' }),
  'POST /reviews/{id}/cancel':    () => { throw new MockError('E_R_DERIVED', '❓ R 派生：取消按钮端点未在 08 列出。需 08 阶段补 S4-5。', 422); },
};

class MockError extends Error {
  constructor(code, message, httpStatus) {
    super(message); this.code = code; this.httpStatus = httpStatus;
  }
}

// =============================================================
// §2.5 真实后端调用（联调模式）
// =============================================================
// 通过 URL query 切换：
//   index.html                       → 用 Mock（默认）
//   index.html?backend=http://x:p    → 用真实后端
// 保留 Mock 作为离线 fallback，方便原型独立演示。

const _urlParams = new URLSearchParams(location.search);
const BACKEND_URL = (_urlParams.get('backend') || '').replace(/\/+$/, '');
const USE_MOCK = !BACKEND_URL;
const DEMO_TENANT = 't_demo';
const DEMO_LOGIN = { username: 'demo', password: 'demo' };

if (!USE_MOCK) console.log(`[integration] backend = ${BACKEND_URL}`);

async function _callReal(methodPath, params = {}, body = null, query = null) {
  const [method, ...pathParts] = methodPath.split(' ');
  let path = pathParts.join(' ');
  for (const [k, v] of Object.entries(params)) {
    path = path.replace(`{${k}}`, v);
  }
  let qs = '';
  if (query) {
    qs = '?' + Object.entries(query).filter(([_, v]) => v != null)
      .map(([k, v]) => `${encodeURIComponent(k)}=${encodeURIComponent(v)}`).join('&');
  }
  const url = `${BACKEND_URL}/api/v1${path}${qs}`;

  const headers = { 'Content-Type': 'application/json', 'X-Tenant-Id': DEMO_TENANT };
  const token = sessionStorage.getItem('jwt');
  if (token) headers['Authorization'] = `Bearer ${token}`;

  const fetchOpts = { method, headers };
  if (body && method !== 'GET') fetchOpts.body = JSON.stringify(body);

  const res = await fetch(url, fetchOpts);
  let data = null;
  if (res.status !== 204) {
    const text = await res.text();
    try { data = text ? JSON.parse(text) : null; } catch { data = { raw: text }; }
  }
  logMockCall(method, path, res.status, data);

  if (!res.ok) {
    const code = data?.detail?.code || data?.error?.code || data?.code || `HTTP_${res.status}`;
    const msg = data?.detail?.message || data?.error?.message || data?.message || `HTTP ${res.status}`;
    const err = new Error(msg);
    err.code = code; err.httpStatus = res.status; err.data = data;
    throw err;
  }
  return data;
}

// 统一调用入口
function callApi(methodPath, params = {}, body = null) {
  if (!USE_MOCK) {
    return _callReal(methodPath, params, body).catch(err => {
      console.error(`[callApi] real backend failed: ${methodPath}`, err);
      throw err;
    });
  }
  // ---------- Mock 模式（保留）----------
  const [method, ...pathParts] = methodPath.split(' ');
  const pathTemplate = pathParts.join(' ');
  let path = pathTemplate;
  for (const [k, v] of Object.entries(params)) {
    path = path.replace(`{${k}}`, v);
  }
  // 匹配 handler
  const key = Object.keys(mockApi).find(k => {
    const [m, p] = k.split(' ');
    if (m !== method) return false;
    if (p.includes('{')) {
      const re = new RegExp('^' + p.replace(/\{[^}]+\}/g, '[^/]+').replace(/\?/g, '\\?') + '$');
      return re.test(path);
    }
    if (p.includes('?')) {
      const [base, query] = p.split('?');
      return path.startsWith(base) || path === base;
    }
    return p === path;
  });
  if (!key) {
    logMockCall(method, path, 404, { error: 'E_NOT_FOUND_ENDPOINT' });
    return null;
  }
  try {
    const result = mockApi[key](params.id || Object.values(params)[0], body);
    logMockCall(method, path, 200, result);
    return result;
  } catch (e) {
    if (e instanceof MockError) {
      logMockCall(method, path, e.httpStatus, { error: { code: e.code, message: e.message } });
      throw e;
    }
    throw e;
  }
}

// =============================================================
// §2.6 真实 SSE 客户端（fetch + ReadableStream）
// =============================================================
async function _realSse(path, handlers, onError) {
  const url = `${BACKEND_URL}/api/v1${path}`;
  const headers = { 'X-Tenant-Id': DEMO_TENANT, Accept: 'text/event-stream' };
  const token = sessionStorage.getItem('jwt');
  if (token) headers['Authorization'] = `Bearer ${token}`;
  const res = await fetch(url, { headers });
  if (!res.ok || !res.body) {
    onError?.(new Error(`SSE failed: HTTP ${res.status}`));
    return;
  }
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buf = '';
  let lastEvent = 'message';
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buf += decoder.decode(value, { stream: true });
    const lines = buf.split('\n');
    buf = lines.pop();
    for (const line of lines) {
      if (line.startsWith('event:')) lastEvent = line.slice(6).trim();
      else if (line.startsWith('data:')) {
        const data = line.slice(5).trim();
        if (!data) continue;
        try { handlers[lastEvent]?.(JSON.parse(data)); }
        catch { handlers[lastEvent]?.(data); }
      } else if (line === '') lastEvent = 'message';
    }
  }
}

/* =============================================================
   §3. SSE MOCK — 心跳 5s 一次（来自 04 §5.2 + 08 §6）
   ============================================================= */
class SSEMock {
  constructor(name, onEvent) {
    this.name = name;
    this.onEvent = onEvent;
    this.timer = null;
    this.heartbeat = null;
  }
  start(events = []) {
    let i = 0;
    this.timer = setInterval(() => {
      if (i < events.length) {
        this.onEvent(events[i]);
        i++;
      }
    }, 1500);
    this.heartbeat = setInterval(() => {
      this.onEvent({ event: 'heartbeat', data: { ts: new Date().toISOString() } });
    }, 5000);
  }
  stop() {
    if (this.timer) clearInterval(this.timer);
    if (this.heartbeat) clearInterval(this.heartbeat);
  }
}

/* =============================================================
   §4. STATE
   ============================================================= */
const state = {
  currentRoute: null,
  currentUser: { id: 'reviewer_xyz', name: '张律师', persona: 'p_b', tenant: 't_abc123' },
  selectedPlaybook: '42',
  selectedRiskItem: null,
  reviewActionResult: null,  // for undo banner
  lastUndoExpireAt: null,
  undoCountdown: null,
  sseInstances: [],
  reviewsCache: {},
  historyFilter: 'all',
};

/* =============================================================
   §5. DEBUG PANEL
   ============================================================= */
const debugLog = [];
function logMockCall(method, path, status, data) {
  const entry = { ts: new Date().toISOString(), method, path, status, data };
  debugLog.unshift(entry);
  if (debugLog.length > 50) debugLog.pop();
  renderDebugPanel();
}
function renderDebugPanel() {
  const el = document.getElementById('debug-body');
  if (!el) return;
  if (debugLog.length === 0) {
    el.innerHTML = '<p class="debug-empty">路由变更时，Mock API 调用会记录在这里。</p>';
    return;
  }
  el.innerHTML = debugLog.map(e => {
    const statusClass = e.status === 200 ? '200' : e.status === 404 ? '404' : 'dev';
    const isSse = e.path.includes('(SSE)');
    const dataStr = JSON.stringify(e.data, null, 2).slice(0, 200);
    return `
      <div class="debug-entry">
        <div class="debug-entry__head">
          <span class="debug-entry__method debug-entry__method--${e.method.toLowerCase()}${isSse ? '--sse' : ''}">${e.method}</span>
          <span class="debug-entry__path">${e.path}</span>
          <span class="debug-entry__status debug-entry__status--${statusClass}">${e.status}</span>
        </div>
        <div class="debug-entry__data">${escapeHtml(dataStr)}</div>
      </div>
    `;
  }).join('');
}

/* =============================================================
   §6. ROUTER
   ============================================================= */
const ROUTES = [
  { path: '/',                                            page: 'home' },
  { path: '/upload',                                      page: 'upload' },
  { path: '/upload/progress/:docId',                      page: 'parseProgress' },
  { path: '/upload/batch/:batchId/progress',             page: 'batchProgress' },
  { path: '/review/:reviewId/progress',                  page: 'reviewProgress' },
  { path: '/review/:reviewId/issues',                    page: 'issues' },
  { path: '/review/:reviewId/sign',                      page: 'sign' },
  { path: '/history',                                     page: 'history' },
  { path: '/notifications',                               page: 'notifications' },
  { path: '/export',                                      page: 'export' },
  { path: '/playbook',                                    page: 'playbook' },  // 未开发
];

function parseRoute() {
  const hash = window.location.hash.slice(1) || '/';
  for (const route of ROUTES) {
    const pattern = '^' + route.path.replace(/:([\w]+)/g, '(?<$1>[^/]+)') + '$';
    const m = hash.match(pattern);
    if (m) return { page: route.page, params: m.groups || {}, hash };
  }
  return { page: 'notFound', params: {}, hash };
}

function navigate(hash) {
  window.location.hash = '#' + hash;
}

function render() {
  // 关闭所有 SSE
  state.sseInstances.forEach(s => s.stop());
  state.sseInstances = [];
  if (state.undoCountdown) { clearInterval(state.undoCountdown); state.undoCountdown = null; }

  const { page, params, hash } = parseRoute();
  state.currentRoute = { page, params, hash };

  // 更新导航高亮
  document.querySelectorAll('[data-nav]').forEach(a => a.classList.remove('active'));
  const navMap = { '/': 'home', '/upload': 'upload', '/history': 'history', '/export': 'export', '/notifications': 'notifications' };
  const activeNav = navMap[hash] || Object.entries(navMap).find(([k]) => hash.startsWith(k.split('/')[0] + '/'))?.[1];
  if (activeNav) {
    const el = document.querySelector(`[data-nav="${activeNav}"]`);
    if (el) el.classList.add('active');
  }

  // Header / Footer 显隐
  const isHome = hash === '/' || hash === '';
  const isModal = false;
  document.getElementById('app-header').hidden = isHome || isModal;
  document.getElementById('app-footer').hidden = isHome || isModal;

  // 渲染页面
  const body = document.getElementById('page-body');
  switch (page) {
    case 'home':            body.innerHTML = renderHome(); break;
    case 'upload':          body.innerHTML = renderUpload(); break;
    case 'parseProgress':   body.innerHTML = renderParseProgress(params); break;
    case 'batchProgress':   body.innerHTML = renderBatchProgress(params); break;
    case 'reviewProgress':  body.innerHTML = renderReviewProgress(params); startReviewSSE(params); break;
    case 'issues':          body.innerHTML = renderIssues(params); break;
    case 'sign':            body.innerHTML = renderSign(params); break;
    case 'history':         body.innerHTML = renderHistory(); break;
    case 'notifications':   body.innerHTML = renderNotifications(); break;
    case 'export':          body.innerHTML = renderExport(); break;
    case 'playbook':        body.innerHTML = renderPlaybook(); break;
    default:                body.innerHTML = renderNotFound();
  }

  // 撤销窗（如有）
  if (state.reviewActionResult) {
    startUndoCountdown();
  }
}

/* =============================================================
   §7. PAGE RENDERERS
   ============================================================= */

// ===== P-01 Home =====
function renderHome() {
  return `
    <h1 class="page-title">你好，张律师 👋</h1>
    <p class="page-subtitle">P-B 一线法务 · 今日待办概览</p>

    <!-- C-8 跨会话恢复横幅 -->
    <div class="card mb-4" style="border-left: 4px solid var(--color-info); background: #eff4ff;">
      <div class="card__body flex items-center gap-3">
        <span style="font-size: 24px;">📬</span>
        <div class="flex-1">
          <div class="text-bold">昨日 3 份合同完成审核（2 已 Accept，1 终签完成）</div>
          <div class="text-sm text-muted">04 hitl_arch §6 C-8 跨会话恢复 · 由后端持久化 thread_id 状态 · 前端不缓存</div>
        </div>
        <a href="#/history" class="btn btn--secondary btn--sm">查看详情</a>
      </div>
    </div>

    <div class="stat-grid">
      <a href="#/review/33333/issues" class="stat-card stat-card--high">
        <div class="stat-card__label">HIGH 待审</div>
        <div class="stat-card__value">2</div>
      </a>
      <a href="#/review/33333/issues" class="stat-card stat-card--medium">
        <div class="stat-card__label">MEDIUM 待审</div>
        <div class="stat-card__value">2</div>
      </a>
      <a href="#/review/33333/issues" class="stat-card stat-card--low">
        <div class="stat-card__label">LOW 待审</div>
        <div class="stat-card__value">1</div>
      </a>
      <a href="#/notifications" class="stat-card stat-card--info">
        <div class="stat-card__label">未读通知</div>
        <div class="stat-card__value">3</div>
      </a>
    </div>

    <div class="quick-actions">
      <a href="#/upload" class="btn btn--primary">+ 新建审核</a>
      <button class="btn btn--secondary" disabled data-disabled-reason="🔴 P-09 未派发：Playbook 管理页未实现">管理 Playbook</button>
      <a href="#/export" class="btn btn--secondary">审计导出</a>
    </div>

    <div class="card">
      <div class="card__head">
        <h3 class="card__title">最近活动</h3>
        <a href="#/history" class="link-btn">查看全部 →</a>
      </div>
      <div class="card__body" style="padding: 0;">
        <table class="table">
          <tbody>
            <tr>
              <td><span class="text-bold">MSA_v3.docx</span></td>
              <td><span class="sev sev--high"><span class="sev__dot"></span>HIGH 3</span></td>
              <td>P-B</td>
              <td class="text-muted text-sm">10 分钟前</td>
              <td><a href="#/review/33333/issues" class="link-btn">查看</a></td>
            </tr>
            <tr>
              <td><span class="text-bold">NDA_YY.docx</span></td>
              <td><span class="badge badge--success">终签完成</span></td>
              <td>P-A</td>
              <td class="text-muted text-sm">2 小时前</td>
              <td><a href="#/export" class="link-btn">导出</a></td>
            </tr>
            <tr>
              <td><span class="text-bold">服务合同.pdf</span></td>
              <td><span class="badge badge--danger">解析失败</span></td>
              <td>—</td>
              <td class="text-muted text-sm">5 小时前</td>
              <td><a href="#/upload" class="link-btn">重试</a></td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  `;
}

// ===== P-02 Upload =====
function renderUpload() {
  const playbooks = callApi('GET /playbooks')?.data || [];
  return `
    <h1 class="page-title">新建审核</h1>
    <p class="page-subtitle">P-02 上传页 · UC-1 单份 / UC-2 批量</p>

    <div class="stepper-breadcrumb mb-4">
      <div class="stepper-breadcrumb__item stepper-breadcrumb__item--active">
        <span class="stepper-breadcrumb__num">1</span> 新建
      </div>
      <span class="stepper-breadcrumb__sep">→</span>
      <div class="stepper-breadcrumb__item">
        <span class="stepper-breadcrumb__num">2</span> 上传
      </div>
      <span class="stepper-breadcrumb__sep">→</span>
      <div class="stepper-breadcrumb__item">
        <span class="stepper-breadcrumb__num">3</span> 解析
      </div>
      <span class="stepper-breadcrumb__sep">→</span>
      <div class="stepper-breadcrumb__item">
        <span class="stepper-breadcrumb__num">4</span> 审核
      </div>
      <span class="stepper-breadcrumb__sep">→</span>
      <div class="stepper-breadcrumb__item">
        <span class="stepper-breadcrumb__num">5</span> 完成
      </div>
    </div>

    <div class="tabs">
      <div class="tabs__item tabs__item--active">单文件</div>
      <div class="tabs__item" onclick="alert('批量上传切换 — 由 T1 teammate1 §3.2 实现')">批量 (≤ 100 份)</div>
    </div>

    <div class="upload-grid">
      <div>
        <div class="dropzone" onclick="handleUpload()">
          <div class="dropzone__icon">📁</div>
          <div class="dropzone__title">拖拽文件到此处，或点击选择</div>
          <div class="dropzone__hint">支持 PDF / DOCX / DOC / TXT · 单文件 ≤ 50 MB</div>
        </div>

        <h3 class="mt-4 mb-2 text-bold">更多入口</h3>
        <div class="upload-entries">
          <button class="upload-entry" onclick="handleUpload()">
            <span class="upload-entry__icon">🖱️</span>
            <div>
              <div class="upload-entry__label">点击选择</div>
              <div class="upload-entry__sub">本地文件</div>
            </div>
          </button>
          <button class="upload-entry upload-entry--disabled" disabled
                  data-disabled-reason="🔴 严格未开发：POST /security/scan-email 未实现（08 §S2-?）">
            <span class="upload-entry__icon">📧</span>
            <div>
              <div class="upload-entry__label">邮件导入 <span class="tag-missing">未开发</span></div>
              <div class="upload-entry__sub">从邮箱拉取</div>
            </div>
          </button>
          <button class="upload-entry" onclick="handleUpload()">
            <span class="upload-entry__icon">🔌</span>
            <div>
              <div class="upload-entry__label">API 上传</div>
              <div class="upload-entry__sub">外部系统</div>
            </div>
          </button>
          <button class="upload-entry upload-entry--disabled" disabled
                  data-disabled-reason="🔴 严格未开发：POST /word-addin/upload 未实现（08 §S1-?）">
            <span class="upload-entry__icon">📝</span>
            <div>
              <div class="upload-entry__label">Word 插件 <span class="tag-missing">未开发</span></div>
              <div class="upload-entry__sub">从 Word 内联上传</div>
            </div>
          </button>
        </div>

        <h3 class="mt-4 mb-2 text-bold">R-5 训练 opt-in</h3>
        <label class="checkbox">
          <input type="checkbox" id="opt-in-train">
          <span>同意将本合同用于 AI 训练（需法务总监审批）</span>
        </label>
        <div class="form-hint">默认关闭。R-5' 派生：opt-in=true 时后端必带 approver 字段。</div>
      </div>

      <div>
        <h3 class="mb-2 text-bold">选择 Playbook <span class="text-warn">*</span></h3>
        <div class="playbook-list">
          <label class="playbook-list__item playbook-list__item--selected">
            <input type="radio" name="pb" value="" checked> 不选（仅解析不审核）
          </label>
          ${playbooks.map(p => `
            <label class="playbook-list__item">
              <input type="radio" name="pb" value="${p.id}">
              <div class="flex-1">
                <div class="text-bold">${p.name}</div>
                <div class="text-sm text-muted">${p.description}</div>
                <div class="text-mono-sm">v${p.current_version_no} · 命中 ${p.hit_count} 次</div>
              </div>
              <span class="badge badge--locked">🔒</span>
            </label>
          `).join('')}
        </div>

        <h3 class="mt-4 mb-2 text-bold">历史合同（sha256 去重）</h3>
        <div class="card">
          <div class="card__body" style="padding: var(--sp-2);">
            <table class="table">
              <tbody>
                <tr>
                  <td><span class="text-mono-sm">MSA_XX.docx</span></td>
                  <td class="text-sm text-muted">2 天前</td>
                  <td><button class="btn btn--ghost btn--sm" onclick="alert('复用：跳 P-02 并预填 Playbook')">复用</button></td>
                </tr>
                <tr>
                  <td><span class="text-mono-sm">NDA_YY.docx</span></td>
                  <td class="text-sm text-muted">5 天前</td>
                  <td><button class="btn btn--ghost btn--sm" onclick="alert('复用')">复用</button></td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>

        <button class="btn btn--primary btn--block btn--lg mt-4" onclick="handleUpload()">开始解析 →</button>
      </div>
    </div>
  `;
}
function handleUpload() {
  try {
    const res = callApi('POST /documents', {}, { original_filename: 'MSA_v3.docx', mime_type: 'application/...', byte_size: 2457600, sha256: '8f3a2b9c...', object_key: 'uploads/...', playbook_version_id: '42' });
    if (res?.data?.document_id) {
      navigate(`/upload/progress/${res.data.document_id}`);
    }
  } catch (e) { alert(e.message); }
}

// ===== P-03 Parse Progress (Single) =====
function renderParseProgress(params) {
  const doc = callApi('GET /documents/{id}', { id: params.docId });
  if (!doc) return renderNotFound();
  return `
    <h1 class="page-title">解析进度</h1>
    <p class="page-subtitle">${doc.original_filename} · ${doc.byte_size.toLocaleString()} bytes · ${doc.page_count} 页</p>

    <div class="card mb-4">
      <div class="card__body">
        <div class="flex items-center gap-3 mb-2">
          <strong>${doc.original_filename}</strong>
          <span class="badge badge--info">${doc.status}</span>
          <span class="text-muted text-sm">Playbook MSA v3.2 (🔒)</span>
        </div>
        <div class="text-mono-sm">sha256: ${doc.sha256}…</div>
      </div>
    </div>

    <div class="parse-stepper" id="parse-stepper">
      <div class="parse-stepper__step parse-stepper__step--done">
        <div class="parse-stepper__icon">✅</div>
        <div class="parse-stepper__name">1. 安全检查</div>
        <div class="parse-stepper__status">R-7 扫描完成 · clean</div>
      </div>
      <div class="parse-stepper__step parse-stepper__step--done">
        <div class="parse-stepper__icon">✅</div>
        <div class="parse-stepper__name">2. OCR 与版面</div>
        <div class="parse-stepper__status">30/30 页 · 1.2s</div>
      </div>
      <div class="parse-stepper__step parse-stepper__step--running">
        <div class="parse-stepper__icon">⏳</div>
        <div class="parse-stepper__name">3. 段落切分</div>
        <div class="parse-stepper__status">进行中 · 60%</div>
      </div>
      <div class="parse-stepper__step">
        <div class="parse-stepper__icon">⏸️</div>
        <div class="parse-stepper__name">4. 表格 + 元数据</div>
        <div class="parse-stepper__status">排队</div>
      </div>
    </div>

    <div class="card mb-3">
      <div class="card__head">
        <h3 class="card__title">整体进度</h3>
        <div class="heartbeat">
          <span class="heartbeat__pulse"></span>
          SSE 心跳 5s
        </div>
      </div>
      <div class="card__body">
        <div class="progress-bar"><div class="progress-bar__fill" style="width: 60%;"></div></div>
        <div class="flex items-center justify-between text-sm text-muted">
          <span>已用 1 分 24 秒</span>
          <span>剩余约 1 分钟</span>
        </div>
      </div>
    </div>

    <div class="card mb-3">
      <div class="card__head">
        <h3 class="card__title">实时日志（LangSmith 风格）</h3>
        <span class="text-muted text-sm">SSE: GET /documents/{id}/parse-status</span>
      </div>
      <div class="card__body" style="padding: var(--sp-2);">
        <div class="log-stream" id="log-stream">
          <div class="log-stream__line"><span class="log-stream__ts">14:32:11</span><span class="log-stream__level--info">[INFO]</span> Parse attempt 1 started</div>
          <div class="log-stream__line"><span class="log-stream__ts">14:32:12</span><span class="log-stream__level--info">[INFO]</span> Step 1: security_scan (R-7) — clean</div>
          <div class="log-stream__line"><span class="log-stream__ts">14:32:13</span><span class="log-stream__level--info">[INFO]</span> Step 2: parse_ocr — 30/30 pages, confidence 0.96</div>
          <div class="log-stream__line"><span class="log-stream__ts">14:33:35</span><span class="log-stream__level--info">[INFO]</span> Step 3: parse_segment — 60% (running)</div>
        </div>
      </div>
    </div>

    <div class="flex gap-2">
      <button class="btn btn--secondary" onclick="alert('取消: POST /documents/{id}/parse-cancel')">⏸ 取消</button>
      <button class="btn btn--secondary" onclick="alert('查看完整 trace — P-05 状态树')">ⓘ Trace</button>
    </div>
  `;
}

// ===== P-04 Batch Progress =====
function renderBatchProgress(params) {
  const batch = callApi('GET /batches/{id}', { id: params.batchId });
  if (!batch) return renderNotFound();
  return `
    <h1 class="page-title">批量解析进度</h1>
    <p class="page-subtitle">${batch.batch_name} · ${batch.completed + batch.partial + batch.failed}/${batch.total}</p>

    <div class="card mb-4">
      <div class="card__body flex items-center gap-4">
        <div class="flex-1">
          <div class="text-sm text-muted">整体进度</div>
          <div class="progress-bar mt-1"><div class="progress-bar__fill" style="width: ${(batch.completed + batch.partial) * 100 / batch.total}%;"></div></div>
        </div>
        <div class="text-right">
          <div><span class="badge badge--success">✓ ${batch.completed} 完成</span></div>
          <div class="mt-1"><span class="badge badge--warn">● ${batch.partial} 进行中</span></div>
          <div class="mt-1"><span class="badge badge--danger">✕ ${batch.failed} 失败</span></div>
        </div>
      </div>
    </div>

    <div class="card">
      <div class="card__head">
        <h3 class="card__title">Portfolio 矩阵</h3>
        <div class="flex gap-2">
          <button class="btn btn--secondary btn--sm">⏸ 全部暂停</button>
          <button class="btn btn--secondary btn--sm">✕ 取消全部</button>
        </div>
      </div>
      <div class="card__body" style="padding: 0;">
        <table class="batch-matrix">
          <thead>
            <tr>
              <th>文件名</th>
              <th>大小</th>
              <th>状态</th>
              <th>OCR 置信度</th>
              <th>进度</th>
              <th>耗时</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            ${MOCK.batchDocs.map(d => {
              const statusBadge = d.status === 'parsed' ? '<span class="badge badge--success">已解析</span>'
                : d.status === 'parsing' ? '<span class="badge badge--info">解析中</span>'
                : '<span class="badge badge--danger">失败</span>';
              const rowClass = d.status === 'parsing_failed' ? 'row-failed' : '';
              return `
                <tr class="${rowClass}">
                  <td><span class="text-mono-sm">${d.original_filename}</span></td>
                  <td>${(d.byte_size/1024).toFixed(0)} KB</td>
                  <td>${statusBadge}</td>
                  <td>${d.ocr_confidence ? d.ocr_confidence.toFixed(2) : '—'}</td>
                  <td>
                    <span class="progress-mini"><span class="progress-mini__fill" style="width: ${d.progress}%;"></span></span>
                    ${d.progress}%
                  </td>
                  <td>${d.duration}</td>
                  <td>
                    ${d.status === 'parsing_failed'
                      ? `<button class="btn btn--secondary btn--sm" onclick="alert('重试: POST /documents/{id}/parse-retry')">重试</button>`
                      : d.status === 'parsed'
                        ? `<a href="#/review/33333/issues" class="btn btn--primary btn--sm">查看</a>`
                        : `<button class="btn btn--ghost btn--sm" disabled>查看</button>`}
                  </td>
                </tr>
              `;
            }).join('')}
          </tbody>
        </table>
      </div>
    </div>

    ${batch.failed > 0 ? `
      <div class="card mt-3" style="border-left: 4px solid var(--color-danger);">
        <div class="card__body">
          <div class="flex items-center gap-2">
            <span style="font-size: 24px;">⚠️</span>
            <div class="flex-1">
              <div class="text-bold">${batch.failed} 份解析失败</div>
              <div class="text-sm text-muted">失败行可点击 [重试] / [跳过] / [改人工接管]</div>
            </div>
            <a href="#/review/batch/${batch.id}/failures" class="btn btn--secondary btn--sm">进入 P-06 失败聚合 →</a>
          </div>
        </div>
      </div>
    ` : ''}
  `;
}

// ===== P-05 Review Progress =====
function renderReviewProgress(params) {
  const review = callApi('GET /reviews/{id}', { id: params.reviewId });
  if (!review) return renderNotFound();
  return `
    <h1 class="page-title">审核中</h1>
    <p class="page-subtitle">${review.playbook_version_label} · 锁版本 v3.2 · SLA 剩余 ${review.sla_remaining_hours}h</p>

    <div class="card mb-4">
      <div class="card__head">
        <h3 class="card__title">审核任务摘要</h3>
        <div class="heartbeat"><span class="heartbeat__pulse"></span> SSE 心跳 5s</div>
      </div>
      <div class="card__body">
        <div class="text-sm text-muted">Review ID: <code>${review.id}</code> · Thread: <code>${review.thread_id}</code></div>
        <div class="progress-bar mt-2"><div class="progress-bar__fill" id="review-progress" style="width: 65%;"></div></div>
        <div class="flex items-center justify-between text-sm text-muted mt-1">
          <span>已识别 <span id="risk-count">3</span> 个 issue · 红 <span id="risk-high">2</span> · 黄 <span id="risk-med">1</span> · 绿 <span id="risk-low">0</span></span>
          <span>剩余约 1 分钟</span>
        </div>
      </div>
    </div>

    <div class="card mb-4">
      <div class="card__head">
        <h3 class="card__title">Agent 步骤树（LangSmith 风格）</h3>
        <span class="text-muted text-sm">SSE: GET /reviews/{id}/trace/sse</span>
      </div>
      <div class="card__body" style="padding: var(--sp-2);">
        <div class="agent-tree" id="agent-tree">
          <div class="agent-tree__node agent-tree__node--root">
            <span class="agent-tree__icon">▶</span>
            <span class="agent-tree__name">review_root</span>
            <span class="agent-tree__meta">claude-sonnet-4.5 · 0.0 ms</span>
          </div>
          <div class="agent-tree__node">
            <span class="agent-tree__icon agent-tree__icon--success">✓</span>
            <span class="agent-tree__name">parse_ocr</span>
            <span class="agent-tree__meta">1230 ms · 2450 tokens</span>
          </div>
          <div class="agent-tree__node">
            <span class="agent-tree__icon agent-tree__icon--success">✓</span>
            <span class="agent-tree__name">review_rule_match</span>
            <span class="agent-tree__meta">2340 ms · 1820 tokens</span>
          </div>
          <div class="agent-tree__node">
            <span class="agent-tree__icon agent-tree__icon--running">↻</span>
            <span class="agent-tree__name">review_risk_score</span>
            <span class="agent-tree__meta">1560 ms · 980 tokens</span>
          </div>
          <div class="agent-tree__node" style="opacity: .5;">
            <span class="agent-tree__icon">○</span>
            <span class="agent-tree__name">redline</span>
            <span class="agent-tree__meta">queued</span>
          </div>
          <div class="agent-tree__node" style="opacity: .5;">
            <span class="agent-tree__icon">○</span>
            <span class="agent-tree__name">cite</span>
            <span class="agent-tree__meta">queued</span>
          </div>
        </div>
      </div>
    </div>

    <div class="flex gap-2">
      <a href="#/review/${review.id}/issues" class="btn btn--primary">→ 进入 Issue 列表</a>
      <button class="btn btn--secondary" disabled
              data-disabled-reason="❓ R 派生：POST /reviews/{id}/cancel 端点未在 08 列出。需 08 阶段补 S4-5。">取消审核</button>
    </div>
  `;
}
function startReviewSSE(params) {
  const sse = new SSEMock('review', (event) => {
    if (event.event === 'heartbeat') {
      // heartbeat — keep alive
    } else {
      // 模拟 agent_step
      console.log('SSE event:', event);
    }
  });
  sse.start();
  state.sseInstances.push(sse);
}

// ===== P-07 Issue List =====
function renderIssues(params) {
  const review = callApi('GET /reviews/{id}', { id: params.reviewId });
  if (!review) return renderNotFound();
  const items = callApi('GET /risk-items', { review_id: params.reviewId })?.data || [];
  // 排序：severity 降序（来自 08 §S7-1）
  const sevOrder = { high: 0, medium: 1, low: 2 };
  items.sort((a, b) => sevOrder[a.severity] - sevOrder[b.severity] || a.clause_index - b.clause_index);
  const openCount = items.filter(i => i.status === 'open').length;
  const medCount = items.filter(i => i.severity === 'medium').length;
  const lowCount = items.filter(i => i.severity === 'low').length;
  const closedCount = items.filter(i => ['accepted','rejected','edited','commented','reclassified'].includes(i.status)).length;

  return `
    <h1 class="page-title">${review.playbook_version_label} · Issue 列表</h1>
    <p class="page-subtitle">${items.length} 个 issue · ${review.sla_remaining_hours}h 后 SLA 到期</p>

    <div class="issues-layout">
      <aside class="issues-side">
        <div class="issues-side__item issues-side__item--active">📋 我的待办</div>
        <div class="issues-side__item">📦 共享给我</div>
        <div class="issues-side__item" onclick="alert('P-09 Playbook 管理页未派发 — 09 阶段未实现')">⚙️ Playbook 管理</div>
        <div style="border-top: 1px solid var(--color-border); margin: var(--sp-2) 0;"></div>
        <div class="text-sm text-muted" style="padding: 0 var(--sp-3);">SLA</div>
        <div class="text-bold" style="padding: 0 var(--sp-3);">⏱ ${review.sla_remaining_hours}h 后到期</div>
        <div class="text-sm text-muted mt-2" style="padding: 0 var(--sp-3);">R-9: 24h→48h aborted</div>
      </aside>

      <div class="issues-list">
        <div class="issues-list__head">
          <span class="filter-pill filter-pill--active">全部 (${items.length})</span>
          <span class="filter-pill" onclick="filterIssues('high')">HIGH (${items.filter(i => i.severity === 'high').length})</span>
          <span class="filter-pill" onclick="filterIssues('medium')">MED (${medCount})</span>
          <span class="filter-pill" onclick="filterIssues('low')">LOW (${lowCount})</span>
          <span class="filter-pill" onclick="filterIssues('closed')">关闭 (${closedCount})</span>
          <div class="flex-1"></div>
          <span class="text-sm text-muted">排序: severity ↓, clause ↑</span>
        </div>
        <div class="issues-list__body" id="issues-body">
          ${items.map(i => issueCardHtml(i, i.id === state.selectedRiskItem)).join('')}
        </div>
      </div>

      <div class="issues-detail" id="issues-detail">
        ${state.selectedRiskItem ? issueDetailHtml(state.selectedRiskItem) : '<div class="empty-state"><div class="empty-state__icon">👈</div><div>选择左侧 Issue 加载详情</div></div>'}
      </div>
    </div>
  `;
}
function issueCardHtml(i, active) {
  const statusClass = i.status !== 'open' && i.status !== 'viewed' ? `issue-card__status--${i.status}` : '';
  return `
    <div class="issue-card ${active ? 'issue-card--active' : ''}" onclick="selectRiskItem('${i.id}')">
      <div class="issue-card__head">
        <span class="sev sev--${i.severity}"><span class="sev__dot"></span>${i.severity.toUpperCase()}</span>
        <span class="issue-card__title">${i.rule_title}</span>
        <span class="issue-card__meta">§${i.clause_index}</span>
      </div>
      <div class="issue-card__summary">${i.summary}</div>
      <div class="issue-card__footer">
        <span class="issue-card__status ${statusClass}">${i.status}</span>
        <span>·</span>
        <span>置信度 ${i.agent_confidence}</span>
        <span>·</span>
        <span>引用 ×${i.citation_count}</span>
        <div class="flex-1"></div>
        <span class="text-muted">${i.risk_type_label}</span>
      </div>
    </div>
  `;
}
function issueDetailHtml(riId) {
  const ri = MOCK.riskItems.find(x => x.id === riId);
  if (!ri) return '<div class="empty-state">Issue 不存在</div>';
  const rl = callApi('GET /risk-items/{id}/rule-logic', { id: riId });
  const clause = MOCK.clauses.find(c => c.id === ri.clause_id);
  return `
    <div class="issues-detail__head">
      <div class="flex items-center gap-2">
        <span class="sev sev--${ri.severity}"><span class="sev__dot"></span>${ri.severity.toUpperCase()}</span>
        <h3>${ri.rule_title}</h3>
      </div>
      <div class="text-sm text-muted mt-1">${ri.summary}</div>
    </div>
    <div class="issues-detail__body">
      <!-- R-1 强制引用 + 懒加载 (M-05) -->
      <div class="rule-logic">
        <div class="rule-logic__head">
          <span>📋 RULE LOGIC (R-1 强制 · 不可关闭)</span>
          <span class="badge badge--info">${rl?.template_version || 'rule-logic-tpl-v2.4'}</span>
        </div>
        <div class="rule-logic__body">
          <h4 class="text-bold text-sm mb-2">引用法规</h4>
          ${(rl?.citations || []).map(c => `
            <div class="citation">
              <span class="citation__type">${c.ref_type}</span>
              <div class="citation__label">${c.ref_label}</div>
              <div class="citation__snippet">${c.snippet}</div>
            </div>
          `).join('')}

          <h4 class="text-bold text-sm mb-2 mt-3">推理路径</h4>
          <ol class="reasoning-path">
            ${(rl?.reasoning_path || []).map(s => `
              <li class="reasoning-path__item">
                <span class="reasoning-path__num">${s.step_no}</span>
                <div>
                  <span class="reasoning-path__step">${s.step_type}</span>
                  <span class="reasoning-path__io">in: ${s.input} → out: ${s.output}</span>
                  <div class="reasoning-path__conclusion">✓ ${s.conclusion}</div>
                </div>
              </li>
            `).join('')}
          </ol>

          <h4 class="text-bold text-sm mb-2 mt-3">建议改写</h4>
          <div class="citation">
            <div class="citation__label">${ri.suggestion}</div>
          </div>
        </div>
      </div>

      <!-- 原文带 citation 高亮 -->
      <h4 class="text-bold text-sm mb-2">📄 原文（带 citation 高亮）</h4>
      <div class="clause-text">
        ${clause ? clause.text_excerpt.replace(/(赔偿责任上限为 \d+ 万元)/g, '<span class="clause-cite clause-cite--active" title="命中 Issue #999">$1</span>') : '原文加载中...'}
      </div>
    </div>

    <div class="action-bar">
      <button class="btn btn--primary" onclick="openModal('m06_accept', { riskItemId: '${riId}' })">✅ Accept</button>
      <button class="btn btn--secondary" onclick="openModal('m07_edit', { riskItemId: '${riId}' })">✏️ Edit</button>
      <button class="btn btn--secondary" onclick="handleAction('reject', '${riId}')">❌ Reject</button>
      <button class="btn btn--secondary" onclick="openModal('m08_reclassify', { riskItemId: '${riId}' })">🔄 Reclassify</button>
      <button class="btn btn--ghost" onclick="openModal('m_comment', { riskItemId: '${riId}' })">💬 Comment</button>
      <div class="flex-1"></div>
      <button class="btn btn--ghost btn--sm" disabled
              data-disabled-reason="🔴 P-09 未派发：Playbook 管理页未实现。问问 AI 走 UC-5 域，本原型未实现。">💬 问问 AI</button>
    </div>
  `;
}
window.selectRiskItem = function(id) {
  state.selectedRiskItem = id;
  callApi('POST /risk-items/{id}/view', { id });
  render();
};
window.filterIssues = function(sev) {
  alert(`过滤: ${sev} — T2 teammate2 §2.4 实现`);
};

window.handleAction = function(type, riId) {
  if (type === 'reject') {
    const reason = prompt('请输入拒绝理由 (R-4 必填):');
    if (!reason) return;
    doReviewAction(type, riId, { reason });
  }
};
function doReviewAction(type, riId, extra) {
  // C-1: Accept 三步 = 1 次调用（不在这里处理，在 M-06 弹窗内）
  // C-4: payload 必含 signature + disclaimer_ack
  const payload = {
    type,
    signature: state.currentUser.name + ' / ' + (extra.reason || type),
    disclaimer_ack: true,
    ...extra,
  };
  const res = callApi('POST /risk-items/{id}/review-actions', { id: riId }, payload);
  if (res) {
    state.reviewActionResult = { type, riId, expireAt: res.data?.undo_window_expires_at };
    state.lastUndoExpireAt = new Date(res.data?.undo_window_expires_at || Date.now() + 30000);
    alert(`✅ ${type} 成功！30 秒内可撤销（S7-6 / 04 EX-2）`);
    render();
  }
}

// ===== P-08 Sign =====
function renderSign(params) {
  const review = callApi('GET /reviews/{id}', { id: params.reviewId });
  if (!review) return renderNotFound();
  const summary = callApi('GET /reviews/{id}/audit-summary', { id: params.reviewId });
  return `
    <div class="sign-page">
      <h1 class="page-title">✓ 所有 RiskItem 已 closed</h1>
      <p class="page-subtitle">${review.playbook_version_label} · 终签前复核</p>

      <!-- 块 1: 终签前复核 -->
      <div class="sign-block">
        <h3 class="sign-block__title">📊 块 1 · 终签前复核</h3>
        <div class="card">
          <div class="card__body">
            <div class="stat-grid">
              <div><div class="text-sm text-muted">Issue 总数</div><div class="text-bold" style="font-size: 24px;">${summary?.issue_total || 12}</div></div>
              <div><div class="text-sm text-muted">HIGH / MED / LOW</div><div class="text-bold" style="font-size: 16px;">
                <span class="sev sev--high"><span class="sev__dot"></span>${summary?.by_severity?.high || 3}</span> ·
                <span class="sev sev--medium"><span class="sev__dot"></span>${summary?.by_severity?.medium || 8}</span> ·
                <span class="sev sev--low"><span class="sev__dot"></span>${summary?.by_severity?.low || 5}</span>
              </div></div>
              <div><div class="text-sm text-muted">Agent 步骤</div><div class="text-bold" style="font-size: 24px;">${summary?.agent_steps_count || 5}</div></div>
            </div>
            <div class="text-sm mt-3"><strong>改写 diff 摘要：</strong>${summary?.diff_summary || '—'}</div>
            <div class="mt-3 flex gap-2">
              <button class="btn btn--secondary btn--sm" onclick="showTrace()">ⓘ 查看完整 AuditTrace</button>
            </div>
          </div>
        </div>
      </div>

      <!-- 块 2: AI 责任豁免 + hash 校验 -->
      <div class="sign-block">
        <h3 class="sign-block__title">⚠️ 块 2 · AI 责任豁免声明 (R-6 强制 · 必勾)</h3>
        <div class="card" style="border: 2px solid var(--color-danger);">
          <div class="card__body">
            <div class="mb-3" style="font-size: 13px; line-height: 1.7; padding: var(--sp-3); background: var(--color-r6-bg); border-radius: var(--r-sm);">
              <strong>AI 责任豁免声明：</strong>本审核过程中 AI 提供的风险意见仅供参考，
              不构成法律意见或最终决策依据。审核人已独立审阅所有条款，对最终结论承担全部责任。
              <br><br>
              <strong>EX-9 防御：</strong>文档 hash 与上传时一致 ✓
            </div>
            <div class="sign-block__check">
              <input type="checkbox" id="ack-disclaimer" onchange="updateSignBtn()">
              <label for="ack-disclaimer"><strong>我已阅读并理解 AI 责任豁免声明</strong> (R-6 必勾)</label>
            </div>
            <div class="sign-block__check">
              <input type="checkbox" id="ack-hash" onchange="updateSignBtn()">
              <label for="ack-hash">
                <strong>我确认：文档 hash 与上传时一致</strong>
                <span class="hash-ok">✓ 8f3a2b9c…</span>
                <span class="text-sm text-muted">(EX-9 防御 · 后端会二次校验)</span>
              </label>
            </div>
          </div>
        </div>
      </div>

      <!-- 块 3: 签字 -->
      <div class="sign-block">
        <h3 class="sign-block__title">✍️ 块 3 · 签字</h3>
        <div class="card">
          <div class="card__body">
            <div class="form-row">
              <label class="form-label">签字方式</label>
              <div class="flex gap-3">
                <label class="checkbox"><input type="radio" name="method" value="platform_digital" checked> 平台数字签</label>
                <label class="checkbox"><input type="radio" name="method" value="third_party_ca"> 第三方 CA（法大大 / e签宝）</label>
              </div>
            </div>
            <div class="form-row">
              <label class="form-label form-required">签名值</label>
              <input type="text" class="form-input" id="signature-blob" placeholder="张律师 / 终签" value="张律师 / ${new Date().toISOString().slice(0,10)}">
            </div>
            <div class="form-row">
              <label class="form-label">会签人</label>
              <div class="flex items-center gap-2">
                <span class="persona-chip persona-chip--p_b">P-B</span>
                <span>张律师 · 已审</span>
                <button class="btn btn--ghost btn--sm">+ 添加</button>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- 块 4: 终签后操作 -->
      <div class="sign-block">
        <h3 class="sign-block__title">📦 块 4 · 终签后操作</h3>
        <div class="card">
          <div class="card__body">
            <div class="form-row">
              <label class="form-label">导出格式 (UC-6 · 必选 ≥1)</label>
              <div class="flex gap-3">
                <label class="checkbox"><input type="checkbox" checked> PDF</label>
                <label class="checkbox"><input type="checkbox" checked> Word</label>
                <label class="checkbox"><input type="checkbox"> Excel</label>
                <label class="checkbox"><input type="checkbox" checked> JSON</label>
              </div>
            </div>
            <div class="form-row">
              <label class="form-label">通知对象</label>
              <div class="flex gap-3">
                <label class="checkbox"><input type="checkbox" checked> 业务 owner</label>
                <label class="checkbox"><input type="checkbox"> 对方律师</label>
                <label class="checkbox"><input type="checkbox" checked> 合规 / 审计</label>
              </div>
            </div>
          </div>
        </div>
      </div>

      <div class="flex gap-2 justify-between">
        <button class="btn btn--secondary" onclick="navigate('/review/${review.id}/issues')">取消</button>
        <button class="btn btn--success btn--lg" id="sign-btn" disabled
                data-disabled-reason="必须勾选 2 个 checkbox 才能终签 (R-6 强制)"
                onclick="doSign('${review.id}')">✓ 终签</button>
      </div>
    </div>
  `;
}
window.updateSignBtn = function() {
  const ack1 = document.getElementById('ack-disclaimer')?.checked;
  const ack2 = document.getElementById('ack-hash')?.checked;
  const btn = document.getElementById('sign-btn');
  if (btn) {
    btn.disabled = !(ack1 && ack2);
    if (!btn.disabled) btn.removeAttribute('data-disabled-reason');
  }
};
window.doSign = function(reviewId) {
  try {
    const res = callApi('POST /reviews/{id}/sign', { id: reviewId }, {
      method: 'platform_digital',
      signature_blob: document.getElementById('signature-blob').value,
      hash_of_document: '8f3a2b9c...',
      disclaimer_ack: true,
    });
    alert(`✅ 终签成功！signature_id: ${res?.data?.signature_id}\n触发导出任务: ${res?.data?.triggered_exports?.join(', ')}`);
    navigate('/export');
  } catch (e) { alert(e.message); }
};
window.showTrace = function() {
  openModal('m_trace');
};

// ===== P-09 Playbook (未派发 / 未开发) =====
function renderPlaybook() {
  return `
    <h1 class="page-title">Playbook 管理 <span class="tag-warn">未派发</span></h1>
    <p class="page-subtitle">P-09 · UC-3 · 仅 P-A 法务总监可写</p>

    <div class="empty-state">
      <div class="empty-state__icon">⚙️</div>
      <h3 class="mb-2">P-09 Playbook 管理页在本次前端实现计划中未派发</h3>
      <p class="text-muted mb-3">
        原因：UC-3 Playbook 管理属 10_后端实现计划先行（Playbook 服务先实现）<br>
        前端 09 阶段仅在 P-02 上传页复用 &lt;PlaybookSelector&gt; 组件（由 T3 提供）
      </p>
      <a href="#/upload" class="btn btn--primary">← 返回上传页（使用 PlaybookSelector）</a>
    </div>
  `;
}

// ===== P-10 Export =====
function renderExport() {
  const list = callApi('GET /exports')?.data || [];
  return `
    <h1 class="page-title">审计导出</h1>
    <p class="page-subtitle">P-10 · UC-6 · 仅 P-A / P-D 可见</p>

    <div class="flex gap-2 mb-3">
      <button class="btn btn--primary" onclick="createExport()">+ 新建导出</button>
      <button class="btn btn--secondary">导出失败报告</button>
    </div>

    <div class="card">
      <div class="card__head">
        <h3 class="card__title">导出任务</h3>
        <span class="text-muted text-sm">SSE: GET /exports/{id}/status/stream</span>
      </div>
      <div class="card__body" style="padding: 0;">
        <table class="table">
          <thead>
            <tr><th>ID</th><th>文档</th><th>格式</th><th>状态</th><th>大小</th><th>开始</th><th>过期</th><th>操作</th></tr>
          </thead>
          <tbody>
            ${list.map(e => {
              const statusBadge = e.status === 'succeeded' ? '<span class="badge badge--success">完成</span>'
                : e.status === 'running' ? '<span class="badge badge--info">进行中</span>'
                : '<span class="badge badge--danger">失败</span>';
              return `
                <tr>
                  <td><code>${e.id}</code></td>
                  <td><code>${e.document_id}</code></td>
                  <td><span class="badge badge--outline">${e.format.toUpperCase()}</span></td>
                  <td>${statusBadge}</td>
                  <td>${e.file_size ? (e.file_size/1024).toFixed(1) + ' KB' : '—'}</td>
                  <td class="text-sm text-muted">${e.started_at?.slice(11, 19) || '—'}</td>
                  <td class="text-sm text-muted">${e.expires_at?.slice(11, 19) || '—'}</td>
                  <td>
                    ${e.status === 'succeeded'
                      ? `<a href="${e.file_url}" class="link-btn">下载</a>`
                      : e.status === 'running'
                        ? `<span class="heartbeat"><span class="heartbeat__pulse"></span> 监听中</span>`
                        : `<button class="btn btn--ghost btn--sm">重试</button>`}
                  </td>
                </tr>
              `;
            }).join('')}
          </tbody>
        </table>
      </div>
    </div>
  `;
}
window.createExport = function() {
  try {
    const res = callApi('POST /exports', {}, { document_id: '12345', formats: ['pdf', 'json'] });
    alert(`✅ 导出任务已创建: ${res?.data?.export_task_ids?.join(', ')}`);
    render();
  } catch (e) { alert(e.message); }
};

// ===== P-11 History =====
function renderHistory() {
  const docs = Object.values(MOCK.documents);
  return `
    <h1 class="page-title">历史合同</h1>
    <p class="page-subtitle">P-11 · R-10 单/批隔离：只显示单文件态</p>

    <div class="card mb-3">
      <div class="card__body">
        <div class="flex gap-2 items-center">
          <input type="text" class="form-input" placeholder="按文件名 / hash / 终签人搜索" style="max-width: 320px;">
          <select class="form-select" style="max-width: 160px;">
            <option>所有状态</option><option>parsed</option><option>completed</option>
          </select>
          <select class="form-select" style="max-width: 160px;">
            <option>所有时间</option><option>近 7 天</option><option>近 30 天</option>
          </select>
        </div>
      </div>
    </div>

    <div class="card">
      <div class="card__body" style="padding: 0;">
        <table class="table">
          <thead>
            <tr><th>文件名</th><th>sha256</th><th>大小</th><th>页数</th><th>Playbook</th><th>状态</th><th>时间</th><th>操作</th></tr>
          </thead>
          <tbody>
            ${docs.map(d => `
              <tr>
                <td><span class="text-mono-sm">${d.original_filename}</span></td>
                <td><code class="text-mono-sm">${d.sha256.slice(0, 16)}…</code></td>
                <td>${(d.byte_size/1024).toFixed(0)} KB</td>
                <td>${d.page_count}</td>
                <td><span class="badge badge--locked">🔒 v3.2</span></td>
                <td><span class="badge badge--success">${d.status}</span></td>
                <td class="text-sm text-muted">${d.created_at.slice(0, 19).replace('T', ' ')}</td>
                <td>
                  <button class="btn btn--ghost btn--sm" onclick="navigate('/upload')">复用</button>
                  <a href="#/review/33333/issues" class="btn btn--ghost btn--sm">查看</a>
                  <button class="btn btn--ghost btn--sm">下载</button>
                </td>
              </tr>
            `).join('')}
          </tbody>
        </table>
      </div>
    </div>
  `;
}

// ===== P-12 Notifications =====
function renderNotifications() {
  return `
    <h1 class="page-title">通知中心</h1>
    <p class="page-subtitle">P-12 · 5 种类型 · SSE 实时推送</p>

    <div class="flex items-center justify-between mb-3">
      <div class="flex gap-2">
        <span class="filter-pill filter-pill--active">全部 (5)</span>
        <span class="filter-pill">未读 (4)</span>
        <span class="filter-pill">HITL 触发</span>
        <span class="filter-pill">解析完成</span>
        <span class="filter-pill">终签完成</span>
      </div>
      <button class="btn btn--secondary btn--sm" onclick="markAllRead()">全部标已读</button>
    </div>

    <div class="notif-list">
      ${MOCK.notifications.map(n => {
        const icon = n.type === 'hitl_triggered' ? '🚨' : n.type === 'parse_complete' ? '✅' : n.type === 'review_failed' ? '❌' : n.type === 'sign_complete' ? '✓' : '⏱';
        const unread = !n.read_at;
        const link = n.type === 'hitl_triggered' || n.type === 'sla_warning' ? '#/review/33333/issues' : n.type === 'sign_complete' ? '#/export' : '#/history';
        return `
          <a href="${link}" class="notif-item ${unread ? 'notif-item--unread' : ''}">
            <span class="notif-item__icon">${icon}</span>
            <div class="notif-item__body">
              <div class="notif-item__title">${n.type} · ${n.payload?.filename || 'review ' + n.payload?.review_id || ''}</div>
              <div class="notif-item__summary">${JSON.stringify(n.payload)}</div>
              <div class="notif-item__time">${n.created_at.slice(0, 19).replace('T', ' ')}</div>
            </div>
            ${unread ? '<span class="badge badge--danger">NEW</span>' : ''}
          </a>
        `;
      }).join('')}
    </div>
  `;
}
window.markAllRead = function() {
  callApi('POST /notifications/read-all', {}, {});
  alert('✅ 全部已读');
  render();
};

// ===== 404 =====
function renderNotFound() {
  return `
    <div class="empty-state">
      <div class="empty-state__icon">🔍</div>
      <h3>404 · 页面未找到</h3>
      <p class="text-muted">当前路由: <code>${window.location.hash || '#/'}</code></p>
      <a href="#/" class="btn btn--primary mt-3">← 返回首页</a>
    </div>
  `;
}

/* =============================================================
   §8. MODALS
   ============================================================= */
const Modals = {
  // ===== M-06 Accept 三步弹窗（C-1: 1 次 API；C-2: Step 1 不可跳；C-3: 3s 计时） =====
  m06_accept: ({ riskItemId }) => {
    return `
      <div class="modal modal--lg">
        <div class="modal__head">
          <h3 class="modal__title">✅ Accept · 三步确认（C-1 硬约束：1 次 API 调用）</h3>
          <button class="modal__close" onclick="closeModal()">×</button>
        </div>
        <div class="three-step-progress">
          <span class="three-step-progress__step three-step-progress__step--active" id="m06-s1">1. 查看 Rule Logic</span>
          <span class="three-step-progress__sep">→</span>
          <span class="three-step-progress__step" id="m06-s2">2. 二次确认 + 签名</span>
          <span class="three-step-progress__sep">→</span>
          <span class="three-step-progress__step" id="m06-s3">3. 完成</span>
        </div>
        <div class="modal__body" id="m06-body">
          ${m06Step1(riskItemId)}
        </div>
        <div class="modal__foot" id="m06-foot">
          <button class="btn btn--secondary" onclick="closeModal()">取消</button>
          <button class="btn btn--primary" id="m06-next-btn" disabled
                  data-disabled-reason="🔒 C-2: 必须查看完 Rule Logic + 勾选 2 个 checkbox + 输入签名"
                  onclick="m06Next('${riskItemId}')">下一步 →</button>
        </div>
      </div>
    `;
  },

  // ===== M-07 Edit / Diff =====
  m07_edit: ({ riskItemId }) => {
    return `
      <div class="modal modal--lg">
        <div class="modal__head">
          <h3 class="modal__title">✏️ Edit · 改写 + Diff</h3>
          <button class="modal__close" onclick="closeModal()">×</button>
        </div>
        <div class="modal__body">
          <div class="form-row">
            <label class="form-label form-required">改写后文本</label>
            <textarea class="form-textarea" id="m07-edited" rows="3">赔偿责任上限不超过 50 万元</textarea>
          </div>
          <div class="form-row">
            <label class="form-label">Diff 预览（02 §4.2 避坑 7：全量显示）</label>
            <div class="diff-view">
              <div class="diff-side">
                <div class="diff-side__head">原文</div>
                <div class="diff-line diff-line--removed">赔偿责任上限为 100 万元</div>
              </div>
              <div class="diff-side diff-side--right">
                <div class="diff-side__head">改后</div>
                <div class="diff-line diff-line--added">赔偿责任上限不超过 50 万元</div>
              </div>
            </div>
          </div>
          <div class="form-row">
            <label class="form-label form-required">签名 (C-4 必填)</label>
            <input type="text" class="form-input" id="m07-sig" value="张律师 / 已修改">
          </div>
          <div class="form-row">
            <label class="checkbox">
              <input type="checkbox" id="m07-ack" checked>
              <span>我已查看 R-1 引用，AI 意见仅供参考，本决策由我独立做出 (R-6 + EX-9)</span>
            </label>
          </div>
        </div>
        <div class="modal__foot">
          <button class="btn btn--secondary" onclick="closeModal()">取消</button>
          <button class="btn btn--primary" onclick="m07Submit('${riskItemId}')">提交改写</button>
        </div>
      </div>
    `;
  },

  // ===== M-08 Reclassify =====
  m08_reclassify: ({ riskItemId }) => {
    const ri = MOCK.riskItems.find(x => x.id === riskItemId);
    return `
      <div class="modal">
        <div class="modal__head">
          <h3 class="modal__title">🔄 Reclassify · 严重度变更 (C-7 独立 endpoint)</h3>
          <button class="modal__close" onclick="closeModal()">×</button>
        </div>
        <div class="modal__body">
          <div class="alert mb-3" style="background: #fff8e6; border: 1px solid #fdb022; padding: var(--sp-2) var(--sp-3); border-radius: var(--r-sm); font-size: 12px;">
            ⚠️ High → Medium/Low 必填理由 ≥10 字 (03 EX-5)
          </div>
          <div class="form-row">
            <label class="form-label">当前严重度</label>
            <div><span class="sev sev--${ri?.severity}"><span class="sev__dot"></span>${ri?.severity.toUpperCase()}</span></div>
          </div>
          <div class="form-row">
            <label class="form-label form-required">变更为</label>
            <select class="form-select" id="m08-to">
              <option value="high">HIGH</option>
              <option value="medium" selected>MEDIUM</option>
              <option value="low">LOW</option>
            </select>
          </div>
          <div class="form-row">
            <label class="form-label form-required">理由 (≥ 10 字)</label>
            <textarea class="form-textarea" id="m08-reason" rows="3" placeholder="经与业务方确认，本公司此类合同历史偏离基线..."></textarea>
            <div class="form-hint"><span id="m08-charcount">0</span> / 10 字</div>
          </div>
        </div>
        <div class="modal__foot">
          <button class="btn btn--secondary" onclick="closeModal()">取消</button>
          <button class="btn btn--primary" id="m08-submit" onclick="m08Submit('${riskItemId}')">确认变更</button>
        </div>
      </div>
    `;
  },

  // ===== M-09 AI 责任豁免全屏 modal =====
  m09_disclaimer: () => {
    return `
      <div class="modal modal--full">
        <div class="modal__head">
          <h3 class="modal__title">⚠️ AI 责任豁免声明 · 必读</h3>
          <span class="text-sm" style="color: white;">M-09 全屏不可关 · R-6 必勾 2 checkbox</span>
        </div>
        <div class="modal__body">
          <div style="background: #fef3f2; border: 2px solid var(--color-danger); padding: var(--sp-4); border-radius: var(--r-md); line-height: 1.8;">
            <h3 class="text-bold mb-3">AI 责任豁免声明 (R-6)</h3>
            <p>1. 本审核过程中 AI 提供的风险意见仅供参考，<strong>不构成法律意见或最终决策依据</strong>。</p>
            <p>2. 审核人已独立审阅所有条款，对最终结论承担全部责任。</p>
            <p>3. 一旦终签，本签名将不可撤销；终签记录永久保留 (R-3 必留)。</p>
            <p>4. 文档 hash 与上传时一致后方可终签 (EX-9 防御)。</p>
          </div>
          <div class="mt-4" style="padding: var(--sp-3); border: 1px solid var(--color-border); border-radius: var(--r-md);">
            <label class="checkbox mb-2">
              <input type="checkbox" id="m09-ack1">
              <span><strong>我已阅读并理解 AI 责任豁免声明</strong></span>
            </label>
            <label class="checkbox">
              <input type="checkbox" id="m09-ack2">
              <span><strong>我确认：文档 hash 与上传时一致 (EX-9 防御)</strong></span>
            </label>
          </div>
        </div>
        <div class="modal__foot" style="background: var(--color-r3-bg); color: white;">
          <button class="btn btn--secondary" onclick="closeModal()">暂不终签</button>
          <button class="btn btn--success" id="m09-confirm" disabled
                  data-disabled-reason="必须勾选 2 个 checkbox"
                  onclick="closeModal()">确认 → 返回 P-08</button>
        </div>
      </div>
    `;
  },

  // ===== Comment (C-6: 不显示"已生效") =====
  m_comment: ({ riskItemId }) => {
    return `
      <div class="modal">
        <div class="modal__head">
          <h3 class="modal__title">💬 Comment · 留言</h3>
          <button class="modal__close" onclick="closeModal()">×</button>
        </div>
        <div class="modal__body">
          <div class="alert mb-3" style="background: #eff4ff; border: 1px solid var(--color-info); padding: var(--sp-2) var(--sp-3); border-radius: var(--r-sm); font-size: 12px;">
            ℹ️ Comment 在 LangChain 语义不构成决策 (C-6)。仅作为给后续律师的留言。
          </div>
          <div class="form-row">
            <label class="form-label form-required">留言内容</label>
            <textarea class="form-textarea" id="m-comment-text" rows="3" placeholder="我已读，业务方说没问题"></textarea>
          </div>
          <div class="form-row">
            <label class="form-label">签名 (Comment 不需要 disclaimer_ack)</label>
            <input type="text" class="form-input" value="n/a" disabled>
          </div>
        </div>
        <div class="modal__foot">
          <button class="btn btn--secondary" onclick="closeModal()">取消</button>
          <button class="btn btn--primary" onclick="mCommentSubmit('${riskItemId}')">提交留言</button>
        </div>
      </div>
    `;
  },

  // ===== Trace (P-07 底部 ⓘ Trace) =====
  m_trace: () => {
    const t = MOCK.trace['33333'];
    return `
      <div class="modal modal--lg">
        <div class="modal__head">
          <h3 class="modal__title">ⓘ 完整 AuditTrace (R-3 必留 · 不可删除)</h3>
          <button class="modal__close" onclick="closeModal()">×</button>
        </div>
        <div class="modal__body">
          <div class="text-sm text-muted mb-3">
            trace_id: <code>${t.trace_id}</code> · ${t.span_count} spans · ${t.started_at.slice(0,19)} → ${t.ended_at.slice(0,19)}
          </div>
          <div class="agent-tree">
            ${t.agents.map(a => `
              <div class="agent-tree__node">
                <span class="agent-tree__icon agent-tree__icon--${a.status}">${a.status === 'success' ? '✓' : a.status === 'running' ? '↻' : '✕'}</span>
                <span class="agent-tree__name">${a.step_type}</span>
                <span class="agent-tree__meta">${a.model_version} · ${a.latency_ms} ms · ${a.token_count} tokens</span>
                <div class="text-mono-sm" style="margin-left: 28px; color: var(--color-text-3);">langsmith_trace_id: ${a.langsmith_trace_id}</div>
              </div>
            `).join('')}
          </div>
        </div>
        <div class="modal__foot">
          <button class="btn btn--secondary" onclick="closeModal()">关闭</button>
        </div>
      </div>
    `;
  },
};

// M-06 三步内部状态
const m06State = { step: 1, signature: '', disclaimerAck: false, viewedRuleLogic: false, countdown: 3, countdownTimer: null };

function m06Step1(riId) {
  const rl = MOCK.ruleLogic[riId];
  return `
    <h4 class="text-bold mb-2">Step 1 · 查看 Rule Logic + 收集必填字段</h4>
    <p class="text-sm text-muted mb-3">C-2 硬约束：rule logic 加载完后才能勾选</p>

    <div class="rule-logic mb-3">
      <div class="rule-logic__head"><span>📋 RULE LOGIC (R-1 强制 · 不可关闭)</span></div>
      <div class="rule-logic__body">
        ${(rl?.citations || []).map(c => `
          <div class="citation">
            <span class="citation__type">${c.ref_type}</span>
            <div class="citation__label">${c.ref_label}</div>
            <div class="citation__snippet">${c.snippet}</div>
          </div>
        `).join('')}
        <h5 class="text-bold text-sm mt-3 mb-2">推理路径</h5>
        <ol class="reasoning-path">
          ${(rl?.reasoning_path || []).map(s => `
            <li class="reasoning-path__item">
              <span class="reasoning-path__num">${s.step_no}</span>
              <div>
                <span class="reasoning-path__step">${s.step_type}</span>
                <span class="reasoning-path__io">in: ${s.input} → out: ${s.output}</span>
                <div class="reasoning-path__conclusion">✓ ${s.conclusion}</div>
              </div>
            </li>
          `).join('')}
        </ol>
      </div>
    </div>

    <div class="form-row">
      <label class="form-label form-required">律师签名 (C-4: Step 1 就收，不后补)</label>
      <input type="text" class="form-input" id="m06-sig" value="张律师 / 我确认接受该风险" oninput="m06Update()">
    </div>
    <div class="form-row">
      <label class="checkbox">
        <input type="checkbox" id="m06-ack-rule" onchange="m06Update()">
        <span>我已查看并理解 rule logic (R-1 必勾)</span>
      </label>
    </div>
    <div class="form-row">
      <label class="checkbox">
        <input type="checkbox" id="m06-ack-disclaimer" onchange="m06Update()">
        <span>我确认：本决策由我独立做出，AI 意见仅作参考 (R-6 + EX-9)</span>
      </label>
    </div>
  `;
}

function m06Step2(riId) {
  m06State.countdown = 3;
  if (m06State.countdownTimer) clearInterval(m06State.countdownTimer);
  m06State.countdownTimer = setInterval(() => {
    m06State.countdown--;
    const el = document.getElementById('m06-countdown');
    if (el) el.textContent = m06State.countdown;
    if (m06State.countdown <= 0) {
      clearInterval(m06State.countdownTimer);
      const btn = document.getElementById('m06-confirm-accept');
      if (btn) btn.disabled = false;
    }
  }, 1000);

  return `
    <h4 class="text-bold mb-2">Step 2 · 二次确认 + 签名 (C-3 强制 3s 计时)</h4>
    <p class="text-sm text-muted mb-3">请在 <span class="countdown-circle" id="m06-countdown">3</span> 秒后点击确认</p>

    <div class="rule-logic mb-3">
      <div class="rule-logic__body">
        <h5 class="text-bold mb-2">已收集的 payload (C-4 验证)</h5>
        <pre class="text-mono-sm" style="background: var(--color-bg); padding: var(--sp-2); border-radius: var(--r-sm);">{
  "type": "accept",
  "signature": "${m06State.signature}",
  "disclaimer_ack": ${m06State.disclaimerAck}
}</pre>
        <div class="text-sm text-muted">↑ 这些字段将在 Step 3 一次性提交（**不**拆 3 次调用）</div>
      </div>
    </div>
  `;
}

function m06Step3(riId) {
  return `
    <h4 class="text-bold mb-2 text-success">✅ Step 3 · 完成</h4>
    <p class="text-muted">Accept 成功，30 秒内可撤销 (S7-6 / 04 EX-2)。</p>
  `;
}

window.m06Update = function() {
  const sig = document.getElementById('m06-sig')?.value || '';
  const ack1 = document.getElementById('m06-ack-rule')?.checked || false;
  const ack2 = document.getElementById('m06-ack-disclaimer')?.checked || false;
  m06State.signature = sig;
  m06State.viewedRuleLogic = ack1;
  m06State.disclaimerAck = ack2;
  const btn = document.getElementById('m06-next-btn');
  if (btn) btn.disabled = !(sig && ack1 && ack2);
};

window.m06Next = function(riId) {
  if (m06State.step === 1) {
    m06State.step = 2;
    document.getElementById('m06-s1').classList.remove('three-step-progress__step--active');
    document.getElementById('m06-s1').classList.add('three-step-progress__step--done');
    document.getElementById('m06-s2').classList.add('three-step-progress__step--active');
    document.getElementById('m06-body').innerHTML = m06Step2(riId);
    document.getElementById('m06-foot').innerHTML = `
      <button class="btn btn--secondary" onclick="m06Back()">← 返回 Step 1</button>
      <button class="btn btn--success" id="m06-confirm-accept" disabled
              data-disabled-reason="🔒 C-3: 必须等 3 秒计时走完"
              onclick="m06Confirm('${riId}')">✓ 确认 Accept (3s 后激活)</button>
    `;
  }
};

window.m06Back = function() {
  m06State.step = 1;
  document.getElementById('m06-s1').classList.add('three-step-progress__step--active');
  document.getElementById('m06-s1').classList.remove('three-step-progress__step--done');
  document.getElementById('m06-s2').classList.remove('three-step-progress__step--active');
  document.getElementById('m06-body').innerHTML = m06Step1(MOCK.riskItems.find(r => r.id)?.id);
  document.getElementById('m06-foot').innerHTML = `
    <button class="btn btn--secondary" onclick="closeModal()">取消</button>
    <button class="btn btn--primary" id="m06-next-btn" disabled
            data-disabled-reason="🔒 C-2: 必须查看完 Rule Logic + 勾选 2 个 checkbox + 输入签名"
            onclick="m06Next('${MOCK.riskItems.find(r => r.id)?.id}')">下一步 →</button>
  `;
  m06Update();
};

window.m06Confirm = function(riId) {
  // C-1: 1 次 API 调用
  doReviewAction('accept', riId, { rule_logic_snapshot_hash: '0xab12...' });
  m06State.step = 3;
  document.getElementById('m06-s2').classList.remove('three-step-progress__step--active');
  document.getElementById('m06-s2').classList.add('three-step-progress__step--done');
  document.getElementById('m06-s3').classList.add('three-step-progress__step--active');
  document.getElementById('m06-body').innerHTML = m06Step3(riId);
  document.getElementById('m06-foot').innerHTML = `<button class="btn btn--primary" onclick="closeModal()">关闭 (1.5s)</button>`;
  setTimeout(closeModal, 1500);
};

window.m07Submit = function(riId) {
  const edited = document.getElementById('m07-edited').value;
  const sig = document.getElementById('m07-sig').value;
  const ack = document.getElementById('m07-ack').checked;
  if (!edited || !sig || !ack) { alert('请填写完整'); return; }
  doReviewAction('edit', riId, { edited_text: edited, annotation: '已与业务方达成一致', diff_hash: '0xc4d3...' });
  closeModal();
};

window.m08Submit = function(riId) {
  const reason = document.getElementById('m08-reason').value;
  if (reason.length < 10) { alert(`理由至少 10 字 (当前 ${reason.length} 字)`); return; }
  const ri = MOCK.riskItems.find(x => x.id === riId);
  callApi('POST /risk-items/{id}/reclassify', { id: riId }, { from_severity: ri.severity, to_severity: document.getElementById('m08-to').value, reason });
  closeModal();
  render();
};

window.mCommentSubmit = function(riId) {
  const text = document.getElementById('m-comment-text').value;
  if (!text) { alert('请填写留言'); return; }
  // C-6: Comment 不显示"已生效"
  callApi('POST /risk-items/{id}/review-actions', { id: riId }, { type: 'comment', signature: 'n/a', disclaimer_ack: false, text });
  alert('💬 留言已记录（Comment 不构成最终决策 — C-6）');
  closeModal();
  render();
};

window.openModal = function(modalName, params = {}) {
  const html = Modals[modalName] ? Modals[modalName](params) : '<div class="modal"><div class="modal__body">未实现的弹窗</div></div>';
  document.getElementById('modal-root').innerHTML = `<div class="modal-overlay" onclick="if(event.target===this) closeModal()">${html}</div>`;
  // 监听 checkbox 联动（M-09）
  setTimeout(() => {
    ['m09-ack1', 'm09-ack2'].forEach(id => {
      const el = document.getElementById(id);
      if (el) el.addEventListener('change', () => {
        const ack1 = document.getElementById('m09-ack1')?.checked;
        const ack2 = document.getElementById('m09-ack2')?.checked;
        const btn = document.getElementById('m09-confirm');
        if (btn) btn.disabled = !(ack1 && ack2);
      });
    });
    // M-08 字数统计
    const reasonEl = document.getElementById('m08-reason');
    if (reasonEl) reasonEl.addEventListener('input', () => {
      document.getElementById('m08-charcount').textContent = reasonEl.value.length;
    });
  }, 50);
};

window.closeModal = function() {
  document.getElementById('modal-root').innerHTML = '';
};

/* =============================================================
   §9. UNDO BANNER（30 秒撤销）
   ============================================================= */
function startUndoCountdown() {
  if (!state.lastUndoExpireAt) return;
  if (state.undoCountdown) clearInterval(state.undoCountdown);
  state.undoCountdown = setInterval(() => {
    const remaining = Math.max(0, Math.floor((state.lastUndoExpireAt - Date.now()) / 1000));
    const el = document.getElementById('undo-countdown');
    if (el) el.textContent = remaining;
    if (remaining <= 0) {
      clearInterval(state.undoCountdown);
      state.reviewActionResult = null;
      const banner = document.getElementById('undo-banner');
      if (banner) banner.remove();
    }
  }, 1000);
}

/* =============================================================
   §10. UTILITIES
   ============================================================= */
function escapeHtml(s) {
  if (s == null) return '';
  return String(s).replace(/[<>&"']/g, c => ({ '<': '&lt;', '>': '&gt;', '&': '&amp;', '"': '&quot;', "'": '&#39;' }[c]));
}

// 暴露必要的全局
window.navigate = navigate;
window.callApi = callApi;
window.openModal = openModal;
window.closeModal = closeModal;

/* =============================================================
   §11. INIT
   ============================================================= */
window.addEventListener('hashchange', render);
window.addEventListener('DOMContentLoaded', () => {
  document.getElementById('debug-toggle').addEventListener('click', () => {
    document.getElementById('debug-panel').hidden = false;
  });
  document.getElementById('debug-close').addEventListener('click', () => {
    document.getElementById('debug-panel').hidden = true;
  });
  // 首次渲染
  if (!window.location.hash) window.location.hash = '#/';
  render();
});
