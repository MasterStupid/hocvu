export const formatSize = (bytes: number) =>
  bytes < 1024 * 1024 ? `${Math.max(1, Math.ceil(bytes / 1024))} KB` : `${(bytes / 1024 / 1024).toFixed(1).replace('.', ',')} MB`;

/** Keep internal refusal codes out of student-facing answers. */
export function refusalLabel(reason?: string): string {
  const labels: Record<string, string> = {
    'Insufficient grounded context': 'Nguồn hiện có chưa đủ rõ để kết luận cho câu hỏi này.',
    'Empty question': 'Bạn chưa nhập nội dung câu hỏi.',
    'Unsafe request': 'Câu hỏi không phù hợp với phạm vi tư vấn quy chế đào tạo.',
    'Expired review deadline': 'Câu trả lời biên soạn đã quá hạn rà soát định kỳ, cần cập nhật lại nguồn chính thức.',
    'Expired notice validity': 'Thông báo/hướng dẫn của đợt này đã hết thời hạn áp dụng, hệ thống tự động hạ nhãn chờ cập nhật thông báo đợt mới.',
    'Unverified community source (Tier C blocked)': 'Chỉ có thông tin cộng đồng chưa kiểm chứng (Mức C), hệ thống không dùng để trả lời trực tiếp.',
    'Invalid reference date': 'Ngày tham chiếu không hợp lệ (định dạng chuẩn YYYY-MM-DD).',
    'Unsupported language (Vietnamese only)': 'HocVu AI hiện chỉ hỗ trợ tra cứu bằng tiếng Việt (có dấu hoặc không dấu).',
  };
  return reason ? labels[reason] || 'Chưa thể xác minh câu trả lời từ nguồn quy chế hiện có.' : '';
}

/** Allow only http:// or https:// external links without embedded credentials (blocks javascript:/data: XSS). */
export function safeHttpUrl(raw?: string | null): string | null {
  const value = typeof raw === 'string' ? raw.trim() : '';
  if (!value) return null;
  try {
    const parsed = new URL(value);
    if ((parsed.protocol !== 'http:' && parsed.protocol !== 'https:') || parsed.username || parsed.password) {
      return null;
    }
    return parsed.toString();
  } catch {
    return null;
  }
}

export const todayISO = () => {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
};

export function historyGroup(value: string | null | undefined): string {
  if (!value) return 'Bản lưu cũ';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return 'Bản lưu cũ';
  const start = new Date(); start.setHours(0, 0, 0, 0);
  const days = (start.getTime() - new Date(date.getFullYear(), date.getMonth(), date.getDate()).getTime()) / 86400000;
  return days <= 0 ? 'Hôm nay' : days <= 1 ? 'Hôm qua' : days <= 7 ? '7 ngày qua' : 'Cũ hơn';
}

export function historyTime(value: string | null | undefined): string {
  const date = value ? new Date(value) : null;
  if (!date || Number.isNaN(date.getTime())) return 'Bản lưu cũ';
  return historyGroup(value) === 'Hôm nay'
    ? date.toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' })
    : date.toLocaleDateString('vi-VN', { day: '2-digit', month: '2-digit', year: 'numeric' });
}

export function formatDate(value: string | null | undefined): string {
  if (!value) return '';
  const d = new Date(value.length === 10 ? `${value}T00:00:00` : value);
  return Number.isNaN(d.getTime()) ? value : d.toLocaleDateString('vi-VN', { day: '2-digit', month: '2-digit', year: 'numeric' });
}

export function formatDateTime(value: string | null | undefined): string {
  if (!value) return '';
  const d = new Date(value);
  return Number.isNaN(d.getTime()) ? value : d.toLocaleString('vi-VN', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' });
}

export const retrievalLabel = (p?: string) => {
  const key = String(p || '').toLowerCase();
  if (key === 'tier_b_verified') return 'Tầng B (Nguồn chính thức đã kiểm chứng)';
  if (key === 'bm25+multilingual-e5' || key === 'hybrid') return 'Lai (BM25 + Multilingual-E5)';
  return ({ bm25: 'BM25 (từ khóa)', semantic: 'Ngữ nghĩa' } as Record<string, string>)[key] || p || 'Chưa rõ';
};

export function formatLatency(ms?: number | null): string {
  if (typeof ms !== 'number' || !Number.isFinite(ms) || ms < 0) return '—';
  return ms < 1000 ? `${Math.round(ms)} ms` : `${(ms / 1000).toFixed(2).replace('.', ',')} s`;
}

export function downloadBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url; a.download = filename;
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

const viWord = (pattern: string, flags = 'giu') =>
  new RegExp(`(?<![\\p{L}\\p{N}])(?:${pattern})(?![\\p{L}\\p{N}])`, flags);

/** Expands abbreviations and academic notation so Vietnamese TTS reads naturally. */
export function speechText(text: string): string {
  const replacements: [RegExp, string][] = [
    [/\[\d+\]/g, ''],
    [viWord('CCCD'), 'căn cước công dân'],
    [viWord('HEMIS'), 'hệ thống hê mít'],
    [viWord('CITADT'), 'Trung tâm Ứng dụng Công nghệ thông tin và Chuyển đổi số'],
    [viWord('CT\\s*-\\s*CTSV'), 'Công tác sinh viên'],
    [viWord('QLĐT'), 'Quản lý đào tạo'],
    [viWord('ĐHHP|HPU'), 'Đại học Hải Phòng'],
    [viWord('BHYT'), 'bảo hiểm y tế'],
    [viWord('KTX'), 'ký túc xá'],
    [viWord('CĐR'), 'chuẩn đầu ra'],
    [viWord('HBKKHT'), 'học bổng khuyến khích học tập'],
    [viWord('ĐRL'), 'điểm rèn luyện'],
    [viWord('GPA'), 'điểm trung bình tích lũy'],
    [viWord('TOEIC'), 'tô ích'],
    [viWord('IELTS'), 'ai eo'],
    [viWord('VSTEP'), 'vi ét tép'],
    [viWord('MOS'), 'mốt'],
    [viWord('VNeID'), 'vi en e ai đi'],
    [viWord('VNĐ|VND'), 'đồng'],
    [viWord('QĐ'), 'quyết định'],
    [viWord('STT'), 'số thứ tự'],
    [viWord('RAG', 'gu'), 'rờ a gờ'],
    [viWord('OCR'), 'nhận dạng ký tự quang học'],
    [viWord('PDF'), 'tệp pi đi ép'],
    [viWord('DOCX'), 'tệp Word'],
    [viWord('AI', 'gu'), 'trí tuệ nhân tạo'],
    [/\s*->\s*|\s*→\s*/g, ', sau đó '],
    [/>=\s*(\d+(?:[.,]\d+)?)/g, 'từ $1 trở lên'],
    [/<=\s*(\d+(?:[.,]\d+)?)/g, 'tối đa $1'],
    [/(\d+)\.(\d+)/g, '$1 phẩy $2'],
    [/\*\*/g, ''],
  ];
  let out = String(text || '');
  for (const [p, s] of replacements) out = out.replace(p, s);
  return out
    .replace(/(?<![\p{L}\p{N}])[A-ZĐ]{2,}(?![\p{L}\p{N}])/gu, (code) => code.split('').join('. ') + '.')
    .replace(/\s+/g, ' ')
    .trim();
}

/**
 * Corrects frequent browser Web Speech API (vi-VN) misrecognitions of Vietnamese
 * academic regulation terms before sending or displaying to the student.
 */
export function normalizeSpeechTranscript(text: string): string {
  const corrections: [RegExp, string][] = [
    [viWord('tô ích|to ích|to ic|tôi ích|tô ít'), 'TOEIC'],
    [viWord('ai eo ét|ai eo|i eo ét|i eo'), 'IELTS'],
    [viWord('vê ét tép|vi ét tép|vê sờ tép|vi sờ tép|vê tép'), 'VSTEP'],
    [viWord('chứng chỉ mốt'), 'chứng chỉ MOS'],
    [viWord('thi mốt'), 'thi MOS'],
    [viWord('em ô ét|mờ ô ét'), 'MOS'],
    [viWord('vê en e ai đi|vi en e ai đi|vê nờ e ai đi|vi en ai đi'), 'VNeID'],
    [viWord('gờ pê a|gờ bê a|gi pi ây|di pi ây'), 'GPA'],
    [viWord('đê rờ lờ|đê lờ rờ'), 'ĐRL'],
    [viWord('tín chị|tính chỉ'), 'tín chỉ'],
    [viWord('học phàn|học phầnn'), 'học phần'],
    [viWord('rèn luyên|rèn luyệnn'), 'rèn luyện'],
    [viWord('bảo lu|bảo lưuu'), 'bảo lưu'],
    [viWord('học bỗng'), 'học bổng'],
    [viWord('đại học hải phòng'), 'Đại học Hải Phòng'],
    [viWord('cảnh báo học vũ'), 'cảnh báo học vụ'],
  ];
  let out = String(text || '').trim();
  for (const [pattern, replacement] of corrections) {
    out = out.replace(pattern, replacement);
  }
  return out.replace(/\s+/g, ' ').trim();
}

export const normalizeVoiceTranscript = normalizeSpeechTranscript;

function normalizedSpeechWords(value: string): string[] {
  return speechText(value)
    .toLocaleLowerCase('vi-VN')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .match(/[a-zđ0-9]+/g) || [];
}

/** Detect when the microphone picked up HocVu's own TTS playback from speakers. */
export function isLikelySpeakerEcho(heard: string, lastAssistantSpeech: string): boolean {
  const heardWords = normalizedSpeechWords(heard);
  const spokenWords = normalizedSpeechWords(lastAssistantSpeech);
  if (heardWords.length < 4 || !spokenWords.length) return false;
  const spokenSet = new Set(spokenWords);
  const uniqueHeard = new Set(heardWords);
  let shared = 0;
  uniqueHeard.forEach((word) => { if (spokenSet.has(word)) shared += 1; });
  return shared / uniqueHeard.size >= 0.75;
}
