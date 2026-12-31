// Typed same-origin client for the existing HocVu FastAPI backend.
const BASE = (import.meta.env.BASE_URL || '/').replace(/\/$/, '');

export function apiUrl(path: string): string {
  if (/^https?:\/\//i.test(path)) return path;
  return `${BASE}${path.startsWith('/') ? path : `/${path}`}`;
}

/* ---------- Types (mirrors app/core/models.py + app/server/app.py) ---------- */
export interface Reference {
  rid: string;
  reg_title: string;
  aid: string;
  art_heading: string;
  clause_ids: string[];
  excerpt: string;
  version?: string;
  confidence_tier?: string;
  verified_date?: string;
  review_deadline?: string;
  valid_from?: string;
  valid_until?: string;
  source_url?: string;
  source_urls?: string[];
  is_mock?: boolean;
  grounding_layer?: string;
}
export interface VerdictSegment { text: string; cites?: number[] }
export interface Grounding { level: number; label: string; source_count: number }
export interface CardNote { icon?: string; text: string }
export interface SampleReference {
  question_id: string;
  question: string;
  category: string;
  provenance?: string;
  answer_origin: string;
  confidence_tier: string;
  sample_answer: string;
  office_contact?: string;
  source_urls?: string[];
  needed_document?: string;
  disclaimer?: string;
}
export interface OpenAiExplanation {
  text: string;
  provider?: string;
  mode?: string;
  based_on_sample_id?: string | null;
  disclaimer?: string;
}
export interface AnswerCard {
  verdict_segments?: VerdictSegment[];
  grounding?: Grounding;
  notes?: CardNote[];
  suggestions?: string[];
  follow_ups?: string[];
  sample_reference?: SampleReference | null;
  open_ai_explanation?: OpenAiExplanation | null;
  grounding_layer?: string;
  confidence_tier?: string;
  verified_date?: string;
  review_deadline?: string;
  valid_until?: string;
  source_url?: string;
  source_urls?: string[];
  is_mock?: boolean;
  [key: string]: unknown;
}
export interface TopHit {
  rid: string;
  aid: string;
  art_heading: string;
  clause_ids: string[];
  score: number;
  bm25: number;
  vec: number;
}
export interface AskMetadata {
  grounded?: boolean;
  grounding_layer?: string;
  confidence_tier?: string | null;
  verified_date?: string | null;
  review_deadline?: string | null;
  valid_until?: string | null;
  source_url?: string | null;
  source_urls?: string[] | null;
  is_mock?: boolean;
  tier_c_blocked?: boolean;
  sample_reference?: SampleReference | null;
  open_ai_explanation?: OpenAiExplanation | null;
  ai_mode?: string;
  lexical_coverage?: number;
  retrieval_provider?: string;
  ref_date?: string;
  context_used?: boolean;
  chunks_searched?: number;
  candidates_considered?: number;
  top_hits?: TopHit[];
  [key: string]: unknown;
}
export interface AskResponse {
  query: string;
  answer: string;
  references: Reference[];
  confidence: number;
  refused: boolean;
  refusal_reason: string;
  intent: string;
  audio_url: string | null;
  providers: Record<string, string>;
  timing: Record<string, number>;
  session_id: string;
  metadata: AskMetadata;
  card: AnswerCard;
}
export type LlmMode = 'off' | 'api' | 'local_qwen';

export interface LlmRecommendedModel {
  id: string;
  engine: string;
  ram_gb: string;
  note: string;
}

export interface LlmModesStatus {
  default_mode: LlmMode;
  configured: boolean;
  active_label: string;
  cloud_mode?: boolean;
  modes: {
    api: {
      label: string;
      configured: boolean;
      ready: boolean;
      provider: string | null;
      model: string;
    };
    local_qwen: {
      label: string;
      configured: boolean;
      ready: boolean;
      suspended?: boolean;
      suspension_reason?: string;
      engine: string;
      model: string;
      ollama_running: boolean;
      transformers_installed: boolean;
      weights_cached: boolean;
      recommended_models?: LlmRecommendedModel[];
    };
  };
}

export interface AskRequest {
  question: string;
  session_id: string;
  ref_date: string | null;
  use_ai: boolean;
  llm_mode?: LlmMode;
  allow_open_ai?: boolean;
  with_audio: false;
}
/** One saved turn: question AND answer live in the same row. */
export interface HistoryRow {
  id?: number;
  session_id?: string;
  question: string;
  answer: string;
  intent?: string;
  refused: boolean | null;
  refusal_reason?: string;
  references: Reference[] | null;
  card: AnswerCard | null;
  article_id?: string;
  rid?: string;
  created_at?: string;
  [key: string]: unknown;
}
export interface Conversation { session_id: string; title: string; turn_count: number; updated_at: string | null }
export interface SttResult {
  status: string;
  text: string;
  provider?: string;
  model?: string;
  latency_ms?: number;
}

export interface HistoryStatus { session_id: string; closed: boolean }
export interface Health {
  status: string;
  documents: number;
  chunks?: number;
  sample_qa_count?: number;
  voice?: string;
  stt_available?: boolean;
  stt_provider?: string | null;
  retrieval?: string;
  semantic_error?: string | null;
  llm_backend?: string;
  llm_configured?: boolean;
  llm_modes?: LlmModesStatus | null;
  api_framework?: string;
  api_version?: string;
}
export interface CatalogOverviewDoc {
  rid: string;
  title: string;
  version: string;
  category: string;
  valid_from: string;
  valid_until: string | null;
  active: boolean;
  kind: 'demo' | 'uploaded';
  is_mock?: boolean;
  article_count: number;
  chunk_count: number;
}
export interface CategoryStat {
  category: string;
  documents: number;
  articles: number;
  chunks: number;
}
export interface SystemOverview {
  corpus: {
    total_documents: number;
    active_documents: number;
    expired_documents: number;
    total_articles: number;
    total_chunks: number;
    categories: CategoryStat[];
    documents: CatalogOverviewDoc[];
  };
  pipeline: {
    retrieval_provider: string;
    semantic_enabled: boolean;
    semantic_active: boolean;
    semantic_error: string | null;
    embedding_model: string;
    llm_backend: string;
    llm_configured: boolean;
    llm_modes?: LlmModesStatus | null;
    top_k: number;
    lexical_coverage_floor: number;
    semantic_floor: number;
    max_chunk_chars: number;
    overlap_sents: number;
    max_history: number;
    tts_engine: string;
    stt_engine: string;
  };
}
export interface EvaluationSummary {
  total: number;
  in_scope_total: number;
  out_of_scope_total: number;
  grounded_retrieval_accuracy: number;
  article_grounded_retrieval_accuracy: number;
  article_grounded_retrieval_total: number;
  out_of_scope_refusal_accuracy: number;
  avg_latency_ms: number;
  median_latency_ms: number;
  retrieval_provider: string;
  ref_date: string;
  by_category: { category: string; total: number; correct: number; accuracy: number }[];
  notes: string[];
}
export interface CatalogItem { rid: string; title: string; version: string; is_mock?: boolean }
export interface SuggestionTopic { topic: string; questions: string[] }
export interface DocumentItem {
  rid: string;
  title: string;
  version?: string;
  valid_from?: string;
  valid_until?: string | null;
  kind: 'official' | 'demo' | 'uploaded' | string;
  is_mock?: boolean;
  chunk_count?: number;
  id?: string;
  filename?: string;
  size?: number;
  format?: string;
  status?: string;
  ocr?: boolean;
  uploaded_at?: string;
  order?: string;
  decision_number?: string;
  article_clause?: string;
  document_date?: string;
}
export interface DocumentText { title: string; text: string; chunk_count?: number }
export interface UploadMetadata { ocr: boolean; order: string; decision_number: string; article_clause: string; document_date: string }
export interface UploadBatchResult { items: DocumentItem[]; [key: string]: unknown }
export interface DeleteBatchResult { deleted: string[]; cleanup_pending?: string[] }
export interface ReindexResult { documents: number; chunks: number }
export interface StorageStatus { backend?: string; persistent: boolean; document_revision?: unknown; [key: string]: unknown }
export interface BackupResult { filename: string; documents?: number; turns?: number; persistent_copy: boolean; download_url?: string; path?: string }
export interface AuthoringQueueItem {
  question_id: string;
  category: string;
  question: string;
  provenance: 'dhhp_real' | 'runtime_live' | 'other_university_real' | 'synthetic' | string;
  frequency: number;
  runtime_hits: number;
  status: 'chua_co_du_lieu' | 'qua_han_ra_soat' | 'unverified_tier_c' | 'grounded_tier_a_mock' | string;
  needed_document: string;
  source_links_count?: number;
  last_asked_at?: string | null;
}
export interface AuthoringQueueResponse {
  ref_date: string;
  total_queue_items: number;
  dhhp_real_ungrounded_questions: number;
  dhhp_real_ungrounded_posts: number;
  dhhp_real_mock_only_questions: number;
  dhhp_real_mock_only_posts: number;
  runtime_live_questions: number;
  items: AuthoringQueueItem[];
}
export interface KnowledgeProvenanceBucket {
  provenance: string;
  questions_total: number;
  hpu_real_posts_total: number;
  grounded_tier_b_real_questions: number;
  grounded_tier_b_real_posts: number;
  grounded_tier_a_mock_only_questions: number;
  grounded_tier_a_mock_only_posts: number;
  total_answered_two_tier_questions: number;
  total_answered_two_tier_posts: number;
  chua_co_du_lieu_questions: number;
  chua_co_du_lieu_posts: number;
  tier_b_real_question_rate: number;
  tier_b_real_post_rate: number | null;
  two_tier_question_rate: number;
  two_tier_post_rate: number | null;
}
export interface KnowledgeStats {
  ref_date: string;
  measurement_note: string;
  total_canonical_questions: number;
  tier_b_entries_total: number;
  tier_a_regulations_total: number;
  headline_dhhp_real: KnowledgeProvenanceBucket;
  by_provenance: Record<string, KnowledgeProvenanceBucket>;
}

export interface SampleQaItem {
  question_id: string;
  category: string;
  provenance: 'dhhp_real' | 'other_university_real' | 'synthetic' | string;
  frequency: number;
  question: string;
  answer_origin: 'verified_tier_b' | 'tier_a_official' | 'tier_a_mock' | 'sample_draft' | 'expired_or_unverified' | string;
  confidence_tier: string;
  is_sample_draft: boolean;
  sample_answer: string;
  office_contact: string;
  source_title: string;
  source_urls: string[];
  verified_date: string;
  valid_until: string;
  citations: { rid: string; aid: string; clause_ids?: string[] }[];
  needed_document: string;
}

export interface SampleQaLibraryResponse {
  library_name: string;
  description: string;
  grounding_policy: string;
  summary: {
    total_questions: number;
    by_origin: Record<string, number>;
    by_provenance: Record<string, number>;
    by_category: { category: string; count: number }[];
  };
  page: number;
  page_size: number;
  total_filtered: number;
  total_pages: number;
  items: SampleQaItem[];
}

export interface SampleQaQuery {
  q?: string;
  category?: string;
  provenance?: string;
  origin?: string;
  page?: number;
  page_size?: number;
}

/* ---------- Errors ---------- */
export class ApiError extends Error {
  status: number;
  code: string;
  sessionId: string;
  retryAfter: number | null;
  constructor(message: string, status: number, code = '', sessionId = '', retryAfter: number | null = null) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
    this.sessionId = sessionId;
    this.retryAfter = retryAfter;
  }
  /** status 0 = the request never got a definite answer from the server. */
  get unconfirmed() { return this.status === 0; }
}

export const isAbort = (e: unknown) =>
  (e instanceof DOMException || e instanceof Error) && e.name === 'AbortError';

const str = (v: unknown) => (typeof v === 'string' && v.trim() ? v.trim() : '');
const FIELD_LABELS: Record<string, string> = {
  question: 'Câu hỏi', file: 'Tệp tải lên', files: 'Tệp tải lên', ref_date: 'Ngày tra cứu', text: 'Nội dung',
  session_id: 'Mã phiên hội thoại', document_date: 'Ngày áp dụng', ids: 'Danh sách tài liệu', metadata: 'Thông tin tệp',
};

function validationMessage(item: unknown): string {
  if (typeof item === 'string') return str(item);
  if (!item || typeof item !== 'object') return '';
  const it = item as { msg?: unknown; loc?: unknown; type?: unknown; ctx?: { max_length?: unknown } };
  const msg = str(it.msg);
  if (!msg) return '';
  const loc = Array.isArray(it.loc) ? String(it.loc[it.loc.length - 1]) : '';
  const label = FIELD_LABELS[loc] || 'Dữ liệu';
  if (it.type === 'string_too_long' && typeof it.ctx?.max_length === 'number') return `${label} không được vượt quá ${it.ctx.max_length} ký tự.`;
  if (it.type === 'missing') return `${label} là bắt buộc.`;
  if (it.type === 'json_invalid') return 'Dữ liệu gửi lên không phải JSON hợp lệ.';
  return msg;
}

const STATUS_TEXT: Record<number, string> = {
  401: 'Cần xác thực: mật khẩu hoặc khóa truy cập không hợp lệ.',
  403: 'Yêu cầu bị từ chối vì lý do bảo mật.',
  404: 'Không tìm thấy dữ liệu yêu cầu.',
  410: 'Hội thoại này đã bị đóng.',
  413: 'Dữ liệu tải lên vượt giới hạn cho phép.',
  429: 'Bạn gửi quá nhiều yêu cầu. Hãy chờ một lát rồi thử lại.',
  500: 'Máy chủ gặp lỗi khi xử lý yêu cầu.',
  502: 'Máy chủ tạm thời không phản hồi.',
  503: 'Dịch vụ lưu trữ tạm thời không khả dụng. Dữ liệu hiện có không bị thay đổi.',
};

export function errorMessage(data: unknown, status: number, fallback: string): string {
  if (data && typeof data === 'object') {
    const d = data as { error?: unknown; detail?: unknown; message?: unknown };
    // English middleware strings for 401/403/429 are replaced with Vietnamese guidance.
    const english = (s: string) => /^[\x00-\x7F]*$/.test(s);
    for (const candidate of [str(d.detail), str(d.error), str(d.message)]) {
      if (candidate && !(english(candidate) && STATUS_TEXT[status])) return candidate;
    }
    if (Array.isArray(d.detail)) {
      const msgs = [...new Set(d.detail.map(validationMessage).filter(Boolean))];
      if (msgs.length) return msgs.join(' ');
    }
  }
  return STATUS_TEXT[status] || fallback;
}

export function describeError(e: unknown, fallback = 'Đã xảy ra lỗi không xác định.'): string {
  if (e instanceof ApiError) {
    if (e.status === 429 && e.retryAfter) return `${e.message} (thử lại sau khoảng ${e.retryAfter} giây)`;
    return e.message;
  }
  if (e instanceof Error && e.message) return e.message;
  return fallback;
}

/* ---------- Transport ---------- */
interface RequestOptions {
  method?: 'GET' | 'POST' | 'PATCH' | 'DELETE';
  json?: unknown;
  form?: FormData;
  owner?: string;
  token?: string | null;
  signal?: AbortSignal;
  fallback?: string;
}

async function send(path: string, opts: RequestOptions): Promise<Response> {
  const headers: Record<string, string> = { Accept: 'application/json' };
  if (opts.json !== undefined) headers['Content-Type'] = 'application/json';
  if (opts.owner) headers['X-HocVu-Owner'] = opts.owner;
  if (opts.token) headers['X-HocVu-Token'] = opts.token;
  try {
    return await fetch(apiUrl(path), {
      method: opts.method || 'GET',
      headers,
      body: opts.form ?? (opts.json !== undefined ? JSON.stringify(opts.json) : undefined),
      credentials: 'same-origin',
      cache: 'no-store',
      signal: opts.signal,
    });
  } catch (e) {
    if (isAbort(e)) throw e;
    throw new ApiError('Không kết nối được máy chủ. Kiểm tra mạng rồi thử lại.', 0);
  }
}

async function failure(res: Response, fallback: string): Promise<ApiError> {
  let data: unknown = null;
  try { data = await res.json(); } catch { /* non-JSON error body */ }
  const d = (data && typeof data === 'object' ? data : {}) as { code?: unknown; session_id?: unknown };
  const ra = Number(res.headers.get('Retry-After'));
  return new ApiError(
    errorMessage(data, res.status, fallback), res.status,
    typeof d.code === 'string' ? d.code : '', typeof d.session_id === 'string' ? d.session_id : '',
    Number.isFinite(ra) && ra > 0 ? ra : null,
  );
}

export async function request<T>(path: string, opts: RequestOptions = {}): Promise<T> {
  const fallback = opts.fallback || 'Không thể hoàn tất yêu cầu.';
  const res = await send(path, opts);
  if (!res.ok) throw await failure(res, fallback);
  try {
    return (await res.json()) as T;
  } catch (e) {
    if (isAbort(e)) throw e;
    throw new ApiError('Máy chủ trả về dữ liệu không hợp lệ.', res.status);
  }
}

export async function requestBlob(path: string, opts: RequestOptions = {}): Promise<Blob> {
  const res = await send(path, { ...opts, json: undefined });
  if (!res.ok) throw await failure(res, 'Không tải được tệp.');
  return res.blob();
}

/* ---------- Endpoints ---------- */
const enc = encodeURIComponent;
export const api = {
  health: (signal?: AbortSignal) => request<Health>('/api/health', { signal }),
  catalog: (signal?: AbortSignal) => request<CatalogItem[]>('/api/catalog', { signal }),
  suggestions: (signal?: AbortSignal) => request<SuggestionTopic[]>('/api/suggestions', { signal }),
  systemOverview: (signal?: AbortSignal) => request<SystemOverview>('/api/system-overview', { signal }),
  evaluation: (signal?: AbortSignal) => request<EvaluationSummary>('/api/evaluation', { signal }),
  knowledgeStats: (signal?: AbortSignal) => request<KnowledgeStats>('/api/knowledge/stats', { signal }),
  sampleQaLibrary: (params: SampleQaQuery = {}, signal?: AbortSignal) => {
    const qs = new URLSearchParams();
    if (params.q) qs.set('q', params.q);
    if (params.category && params.category !== 'ALL') qs.set('category', params.category);
    if (params.provenance && params.provenance !== 'ALL') qs.set('provenance', params.provenance);
    if (params.origin && params.origin !== 'ALL') qs.set('origin', params.origin);
    if (params.page) qs.set('page', String(params.page));
    if (params.page_size) qs.set('page_size', String(params.page_size));
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return request<SampleQaLibraryResponse>(`/api/knowledge/qa-library${suffix}`, { signal });
  },

  ask: (owner: string, body: AskRequest, signal?: AbortSignal) =>
    request<AskResponse>('/api/ask', { method: 'POST', json: body, owner, signal, fallback: 'Không nhận được câu trả lời.' }),
  history: (owner: string, sessionId: string, signal?: AbortSignal) =>
    request<HistoryRow[]>(`/api/history?session_id=${enc(sessionId)}`, { owner, signal }),
  historyStatus: (owner: string, sessionId: string, signal?: AbortSignal) =>
    request<HistoryStatus>(`/api/history/status?session_id=${enc(sessionId)}`, { owner, signal }),
  deleteHistory: (owner: string, sessionId: string) =>
    request<{ status: string; session_id: string; deleted_turns: number }>(`/api/history?session_id=${enc(sessionId)}`, { method: 'DELETE', owner }),
  conversations: (owner: string, signal?: AbortSignal) => request<Conversation[]>('/api/conversations', { owner, signal }),
  tts: (text: string, voice: string, rate: string, signal?: AbortSignal) =>
    request<{ status: string; audio_url: string }>('/api/tts', { method: 'POST', json: { text, voice, rate }, signal, fallback: 'Không tạo được giọng đọc.' }),
  stt: (audio: Blob, filename = 'speech.webm', signal?: AbortSignal) => {
    const form = new FormData();
    form.append('audio', audio, filename);
    return request<SttResult>('/api/stt', { method: 'POST', form, signal, fallback: 'Không nhận dạng được giọng nói trên máy chủ.' });
  },

  documents: (token: string, signal?: AbortSignal) => request<DocumentItem[]>('/api/documents', { token, signal }),
  documentText: (token: string, id: string, signal?: AbortSignal) => request<DocumentText>(`/api/documents/${enc(id)}/text`, { token, signal }),
  uploadBatch: (token: string, files: File[], metadata: UploadMetadata[]) => {
    const form = new FormData();
    files.forEach((f) => form.append('files', f));
    form.append('metadata', JSON.stringify(metadata));
    return request<UploadBatchResult>('/api/documents/upload-batch', { method: 'POST', form, token });
  },
  deleteDocument: (token: string, id: string) => request<{ status: string }>(`/api/documents/${enc(id)}`, { method: 'DELETE', token }),
  deleteBatch: (token: string, ids: string[]) => request<DeleteBatchResult>('/api/documents/delete-batch', { method: 'POST', json: { ids }, token }),
  updateDate: (token: string, id: string, document_date: string) =>
    request<DocumentItem>(`/api/documents/${enc(id)}/date`, { method: 'PATCH', json: { document_date }, token }),
  reindex: (token: string) => request<ReindexResult>('/api/documents/reindex', { method: 'POST', json: {}, token }),
  storage: (token: string, signal?: AbortSignal) => request<StorageStatus>('/api/admin/storage', { token, signal }),
  authoringQueue: (token: string, signal?: AbortSignal) =>
    request<AuthoringQueueResponse>('/api/admin/authoring-queue', { token, signal }),
  backup: (token: string) => request<BackupResult>('/api/admin/storage/backup', { method: 'POST', token }),
  backupBlob: (token: string, path: string) => requestBlob(path, { token }),
};
