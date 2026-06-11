/**
 * Mock 客户端（从 prototype 移植）
 * 当 VITE_BACKEND_URL 为空时启用
 */

import { ApiError } from '@/lib/errors';
import { Severity } from './enums';

class MockError extends Error {
  constructor(public code: string, message: string, public httpStatus: number) {
    super(message);
  }
}

// Mock 数据
const MOCK = {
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
  reviews: {
    '33333': {
      id: '33333', document_id: '12345', playbook_version_id: '42',
      playbook_version_label: 'MSA v3.2',
      status: 'awaiting_human', current_reviewer_id: 'reviewer_xyz',
      thread_id: 'review-33333', sla_expires_at: '2026-06-11T14:32:11.000Z',
      sla_remaining_hours: 22, abort_reason: null, completed_at: null,
      created_at: '2026-06-10T14:32:11.000Z',
    },
  },
  riskItems: [
    { id: '999', review_id: '33333', clause_id: '111', clause_index: 7,
      rule_id: '42', rule_title: '赔偿上限规则',
      risk_type_id: '1', risk_type_label: 'COMPENSATION_CAP',
      severity: Severity.HIGH, status: 'viewed',
      summary: '赔偿责任上限为 100 万元 (建议 ≤ 50 万元)',
      suggestion: '建议改为: 赔偿责任上限不超过 50 万元',
      agent_confidence: '0.920',
      viewed_at: '2026-06-10T14:35:00.000Z',
      resolved_at: null, citation_count: 1 },
    { id: '998', review_id: '33333', clause_id: '112', clause_index: 12,
      rule_id: '43', rule_title: '保密期限',
      risk_type_id: '2', risk_type_label: 'CONFIDENTIALITY_TERM',
      severity: Severity.MEDIUM, status: 'open',
      summary: '保密期限 5 年，建议 ≤ 3 年',
      suggestion: '建议改为: 保密期限不超过 3 年',
      agent_confidence: '0.850',
      viewed_at: null, resolved_at: null, citation_count: 1 },
    { id: '997', review_id: '33333', clause_id: '113', clause_index: 18,
      rule_id: '44', rule_title: '违约金比例',
      risk_type_id: '3', risk_type_label: 'LIQUIDATED_DAMAGES',
      severity: Severity.HIGH, status: 'open',
      summary: '违约金比例为合同总额 30%，建议 ≤ 20%',
      suggestion: '建议改为: 违约金比例为合同总额 20%',
      agent_confidence: '0.910',
      viewed_at: null, resolved_at: null, citation_count: 1 },
    { id: '996', review_id: '33333', clause_id: '114', clause_index: 22,
      rule_id: '45', rule_title: '争议解决地',
      risk_type_id: '4', risk_type_label: 'DISPUTE_RESOLUTION',
      severity: Severity.LOW, status: 'accepted',
      summary: '争议解决地为我方所在地 ✓',
      suggestion: '无需修改',
      agent_confidence: '0.960',
      viewed_at: '2026-06-10T14:30:00.000Z',
      resolved_at: '2026-06-10T14:32:00.000Z', citation_count: 1 },
    { id: '995', review_id: '33333', clause_id: '115', clause_index: 25,
      rule_id: '46', rule_title: '不可抗力范围',
      risk_type_id: '5', risk_type_label: 'FORCE_MAJEURE',
      severity: Severity.MEDIUM, status: 'viewed',
      summary: '不可抗力范围未明确包含疫情等',
      suggestion: '建议增加: 包括但不限于疫情、自然灾害等',
      agent_confidence: '0.820',
      viewed_at: '2026-06-10T14:36:00.000Z',
      resolved_at: null, citation_count: 1 },
  ],
  clauses: [
    { id: '111', clause_index: 7, page_num: 4, offset_start: 234, offset_end: 567,
      text_excerpt: '7.3 赔偿  任何一方违约给对方造成损失的，应当承担赔偿责任。赔偿责任上限为 100 万元。',
      confidence: '0.970', clause_type: 'body', risk_item_count: 1, latest_risk_item_id: '999' },
  ],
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
  playbooks: [
    { id: '42', name: '本公司 MSA Playbook', description: '主服务协议标准审核规则集',
      status: 'published', current_version_id: '42', current_version_no: 3,
      hit_count: 1280, last_hit_at: '2026-06-10T14:32:11.000Z' },
  ],
  notifications: [
    { id: '111', type: 'hitl_triggered', recipient_id: 'reviewer_xyz',
      ref_type: 'document', ref_id: '12345',
      payload: { document_id: '12345', filename: 'MSA_v3.docx', high_count: 3, sla_deadline: '2026-06-11T14:32:11.000Z' },
      read_at: null, status: 'sent', created_at: '2026-06-10T14:32:11.000Z' },
    { id: '112', type: 'parse_completed', recipient_id: 'reviewer_xyz',
      ref_type: 'document', ref_id: '12346',
      payload: { document_id: '12346', filename: 'NDA_YY.docx', issue_count: 2 },
      read_at: null, status: 'sent', created_at: '2026-06-10T13:00:00.000Z' },
    { id: '113', type: 'review_failed', recipient_id: 'reviewer_xyz',
      ref_type: 'document', ref_id: '12347',
      payload: { document_id: '12347', filename: '服务合同.pdf', error_code: 'E_LLM_TIMEOUT' },
      read_at: '2026-06-10T11:00:00.000Z', status: 'read', created_at: '2026-06-10T10:30:00.000Z' },
    { id: '114', type: 'sign_completed', recipient_id: 'reviewer_xyz',
      ref_type: 'document', ref_id: '12348',
      payload: { document_id: '12348', filename: 'NDA_XX.docx', signer: 'P-A 张总监' },
      read_at: null, status: 'sent', created_at: '2026-06-10T09:00:00.000Z' },
    { id: '115', type: 'sla_warning', recipient_id: 'reviewer_xyz',
      ref_type: 'review', ref_id: '33333',
      payload: { review_id: '33333', remaining_hours: 22, sla_expires_at: '2026-06-11T14:32:11.000Z' },
      read_at: null, status: 'sent', created_at: '2026-06-10T08:00:00.000Z' },
  ],
  exports: [
    { id: '111', document_id: '12348', format: 'pdf', status: 'succeeded',
      file_url: '#/export/download/111', file_size: 245760, file_hash_sha256: 'a1b2c3d4...',
      expires_at: '2026-06-12T10:00:00.000Z',
      started_at: '2026-06-10T09:00:00.000Z', completed_at: '2026-06-10T09:01:30.000Z', error_code: null },
  ],
};

// 4 个 🔴 严格未开发端点
const unimplemented = (endpoint: string) => () => {
  throw new MockError('E_NOT_IMPLEMENTED', `🔴 严格未开发：${endpoint} 未实现`, 501);
};

const mockApi: Record<string, (params: any, body: any, query?: any) => any> = {
  // AUTH
  'POST /auth/login': () => ({ data: { access_token: 'eyJ.mock.' + Date.now(), expires_in: 3600, token_type: 'Bearer' } }),
  'GET  /reviewers/me': () => ({ data: { id: '1002', persona_role: 'p_b', display_name: '张律师 (Mock)', email: 'zhang@corp.com', role: 'senior_counsel', status: 'active', tenant_id: 't_demo' } }),
  // S1
  'POST /documents': () => ({ data: { document_id: '12345', status: 'pending', upload_id: '0', created_at: new Date().toISOString() } }),
  'GET  /documents/{id}': (p: any) => (MOCK.documents as any)[p.id] || null,
  'GET  /documents': () => ({ data: Object.values(MOCK.documents), pagination: { page: 1, page_size: 20, total: 1, total_pages: 1, has_next: false } }),
  // S4
  'POST /reviews': () => ({ data: { id: '33333', thread_id: 'review-33333-mock', status: 'in_progress', sla_expires_at: '2026-06-11T14:32:11.000Z', created_at: new Date().toISOString() } }),
  'GET  /reviews/{id}': (p: any) => (MOCK.reviews as any)[p.id] || null,
  // S6
  'GET  /notifications': () => ({ data: MOCK.notifications, pagination: { page: 1, page_size: 20, total: 5, total_pages: 1, has_next: false } }),
  'POST /notifications/read-all': () => ({ data: { updated_count: 4 } }),
  // S7
  'GET  /risk-items': (p: any, body: any, q: any) => {
    const reviewId = q?.review_id;
    const items = reviewId ? MOCK.riskItems.filter(r => r.review_id === reviewId) : MOCK.riskItems;
    return { data: items, pagination: { page: 1, page_size: 20, total: items.length, total_pages: 1, has_next: false } };
  },
  'GET  /risk-items/{id}': (p: any) => MOCK.riskItems.find(r => r.id === p.id) || null,
  'POST /risk-items/{id}/view': (p: any) => { const r = MOCK.riskItems.find(x => x.id === p.id); if (r) (r as any).status = 'viewed'; return {}; },
  'POST /risk-items/{id}/review-actions': (p: any, body: any) => {
    const r = MOCK.riskItems.find(x => x.id === p.id);
    if (r) (r as any).status = body.type === 'comment' ? 'commented' : body.type;
    return { data: { review_action_id: '444', risk_item_id: p.id, type: body.type, reviewer_id: '1002', created_at: new Date().toISOString(), undo_window_expires_at: new Date(Date.now() + 30000).toISOString() } };
  },
  'POST /risk-items/{id}/reclassify': (p: any, body: any) => {
    const r = MOCK.riskItems.find(x => x.id === p.id);
    if (r) { (r as any).severity = body.to_severity; (r as any).status = 'reclassified'; }
    return { data: { risk_item_id: p.id, old_severity: body.from_severity, new_severity: body.to_severity, reclassify_at: new Date().toISOString() } };
  },
  // S8
  'GET  /risk-items/{id}/rule-logic': (p: any) => (MOCK.ruleLogic as any)[p.id] || null,
  // S9
  'POST /reviews/{id}/sign': (p: any, body: any) => ({ data: { signature_id: '666', review_id: p.id, method: body.method, hash_of_document: body.hash_of_document, signed_at: new Date().toISOString(), disclaimer_ack: body.disclaimer_ack, triggered_exports: ['113'] } }),
  // S10
  'POST /exports': () => ({ data: { export_task_ids: ['111'], status: 'queued' } }),
  'GET  /exports': () => ({ data: MOCK.exports, pagination: { page: 1, page_size: 20, total: 1, total_pages: 1, has_next: false } }),
  // S11
  'GET  /playbooks': () => ({ data: MOCK.playbooks, pagination: { page: 1, page_size: 20, total: 1, total_pages: 1, has_next: false } }),
  // 4 个 🔴 严格未开发
  'POST /auth/sso-callback': unimplemented('POST /auth/sso-callback'),
  'POST /word-addin/upload': unimplemented('POST /word-addin/upload'),
  'POST /security/scan-email': unimplemented('POST /security/scan-email'),
  'GET  /reviewers': unimplemented('GET /reviewers'),
};

function findHandler(methodPath: string): ((p: any, b: any, q?: any) => any) | null {
  const [method, ...parts] = methodPath.split(' ');
  const tpl = parts.join(' ');
  for (const key of Object.keys(mockApi)) {
    const [m, p] = key.split(' ');
    if (m !== method) continue;
    if (p.includes('{')) {
      const re = new RegExp('^' + p.replace(/\{[^}]+\}/g, '([^/]+)') + '$');
      if (re.test(tpl)) return mockApi[key];
    } else if (p === tpl) {
      return mockApi[key];
    }
  }
  return null;
}

export async function mockCall<T = any>(
  methodPath: string,
  params: Record<string, any> = {},
  body: any = null,
  query: Record<string, any> | null = null
): Promise<T> {
  const handler = findHandler(methodPath);
  if (!handler) {
    throw new ApiError('E_NOT_FOUND_ENDPOINT', `Mock: 端点 ${methodPath} 未定义`, 404, null);
  }
  try {
    const result = handler(params, body, query);
    if (result && typeof result === 'object' && 'data' in result) return result as T;
    return result as T;
  } catch (e) {
    if (e instanceof MockError) {
      throw new ApiError(e.code, e.message, e.httpStatus, null);
    }
    throw e;
  }
}

export async function mockSSE<T = any>(
  path: string,
  handlers: Record<string, (data: T) => void>
): Promise<void> {
  await new Promise(r => setTimeout(r, 100));
  handlers['document_status']?.({ document_id: '12345', status: 'parsed' } as any);
  return new Promise(() => {
    setInterval(() => handlers['heartbeat']?.({ ts: new Date().toISOString() } as any), 5000);
  });
}
