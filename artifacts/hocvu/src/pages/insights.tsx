import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import {
  AudioLines, BookMarked, CheckCircle2, Cpu, Database, Gauge,
  Mic, RotateCw, ScanSearch, ShieldCheck, Sparkles, Volume2,
} from 'lucide-react';
import { PageHeader } from '@/components/app-shell';
import { ErrorPanel, SkeletonLines } from '@/components/states';
import { useEvaluation, useSystemOverview } from '@/hooks/use-public';
import { describeError } from '@/lib/api';
import { getLocalQwenSuspension } from '@/lib/llm';
import { formatLatency, retrievalLabel } from '@/lib/format';
import { cn } from '@/lib/utils';

const CAT_LABELS: Record<string, string> = {
  factual: 'Tra cứu trực tiếp',
  conditional: 'Điều kiện áp dụng',
  comparison: 'So sánh phiên bản',
  out_of_scope: 'Ngoài phạm vi (từ chối)',
};

const pct = (v: number) => `${(v * 100).toFixed(1).replace('.', ',')}%`;

export default function InsightsPage() {
  const overview = useSystemOverview();
  const evaluation = useEvaluation(true);
  const pipe = overview.data?.pipeline;
  const corpus = overview.data?.corpus;
  const ev = evaluation.data;
  const localQwenState = getLocalQwenSuspension(pipe?.llm_modes);

  const stages = [
    {
      step: '01',
      icon: Mic,
      title: 'Nhận dạng giọng nói (STT)',
      tech: 'Web Speech API + Gemini Audio (/api/stt)',
      status: 'Hoạt động trên máy tính & di động (iOS/Android)',
      active: true,
      detail: 'Chuyển giọng nói tiếng Việt theo thời gian thực trên máy tính và tự động dự phòng sang nhận dạng máy chủ (/api/stt) có VAD trên trình duyệt di động, hỗ trợ chuẩn hóa thuật ngữ học vụ (TOEIC, IELTS, GPA, ĐRL, BHYT, CĐR).',
    },
    {
      step: '02',
      icon: ShieldCheck,
      title: 'Phân loại ý định & Ngữ cảnh',
      tech: 'Intent Gate · Multi-turn',
      status: `Cửa sổ ${pipe?.max_history ?? 8} lượt`,
      active: true,
      detail: 'Tách lời chào, chặn nội dung không an toàn, chuẩn hóa từ đồng nghĩa học vụ và nối ngữ cảnh hội thoại đa lượt từ SQLite/PostgreSQL mà không mượn bằng chứng ngoài chủ đề.',
    },
    {
      step: '03',
      icon: ScanSearch,
      title: 'Truy xuất lai (Hybrid RAG)',
      tech: pipe ? retrievalLabel(pipe.retrieval_provider) : 'BM25 + Multilingual-E5',
      status: pipe?.semantic_active ? 'BM25 + E5 đang bật' : 'BM25 cục bộ (nhanh)',
      active: true,
      detail: `Quét ${corpus?.total_chunks ?? '…'} đoạn quy chế theo ngày hiệu lực, kết hợp điểm từ khóa có dấu BM25, phủ cụm từ và vector ngữ nghĩa ${pipe?.embedding_model ?? 'multilingual-e5-small'}.`,
    },
    {
      step: '04',
      icon: Gauge,
      title: 'Cổng kiểm chứng căn cứ',
      tech: 'Evidence & Abstention Gate',
      status: `Ngưỡng phủ ${Math.round((pipe?.lexical_coverage_floor ?? 0.5) * 100)}%`,
      active: true,
      detail: 'Kiểm tra khớp có dấu tiếng Việt, khớp loại câu hỏi (điều kiện, thời hạn, mức tiền, chủ thể) và điều kiện số học. Tự động từ chối trả lời khi không đủ căn cứ để chống bịa đặt.',
    },
    {
      step: '05',
      icon: Sparkles,
      title: 'Sinh câu trả lời kèm trích dẫn',
      tech: 'Extractive + Grounded LLM',
      status: pipe?.llm_modes
        ? (pipe.llm_modes.modes.api.ready || pipe.llm_modes.modes.local_qwen.ready
          ? `2 chế độ: API ${pipe.llm_modes.modes.api.ready ? '✓' : '—'} · Qwen ${localQwenState.suspended ? 'tạm ngưng (Cloud)' : pipe.llm_modes.modes.local_qwen.ready ? '✓' : '—'}`
          : localQwenState.suspended
            ? 'Trích xuất (LLM Local tạm ngưng trên Cloud)'
            : 'Trích xuất (API / Local Qwen sẵn sàng cấu hình)')
        : (pipe?.llm_configured ? `LLM ${pipe.llm_backend.toUpperCase()} sẵn sàng` : 'Trích xuất nguyên văn'),
      active: true,
      detail: 'Trả về phiếu kết luận gắn số nguồn [1], [2] đối chiếu thẳng tới Điều, Khoản và trích đoạn gốc; tùy chọn LLM chỉ diễn đạt lại trên đúng đoạn đã truy xuất.',
    },
    {
      step: '06',
      icon: Volume2,
      title: 'Tổng hợp giọng nói (TTS)',
      tech: 'Edge-TTS Neural + Browser',
      status: 'Hoài My / Nam Minh',
      active: true,
      detail: 'Đọc câu trả lời bằng giọng neural tiếng Việt (lưu cache MP3 theo nội dung & tốc độ), tự động dự phòng sang Web Speech API khi dịch vụ mạng gián đoạn.',
    },
  ];

  const evalCategoryData = (ev?.by_category || []).map((row) => ({
    name: CAT_LABELS[row.category] || row.category,
    accuracy: Math.round(row.accuracy * 1000) / 10,
    correct: row.correct,
    total: row.total,
  }));

  return (
    <div className="px-4 sm:px-8 lg:px-12 py-8 sm:py-12 max-w-6xl space-y-10">
      <PageHeader
        kicker="Minh bạch hệ thống · RAG & Voice Assistant"
        title="Kiến trúc & Đánh giá"
        actions={
          <button
            type="button"
            className="btn btn-outline"
            onClick={() => { void overview.refetch(); void evaluation.refetch(); }}
            disabled={overview.isFetching || evaluation.isFetching}
            data-testid="button-refresh-insights"
          >
            <RotateCw className={cn((overview.isFetching || evaluation.isFetching) && 'animate-spin')} />
            Cập nhật số liệu
          </button>
        }
      >
        Tổng quan kiến trúc đường ống RAG kết hợp Speech-to-Text / Text-to-Speech và kết quả đánh giá độ chính xác truy xuất lặp lại trực tiếp trên động cơ hiện tại.
      </PageHeader>

      {/* ── Live Evaluation Scorecard ── */}
      <section aria-labelledby="eval-heading">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
          <div className="flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 text-jade" aria-hidden="true" />
            <h2 id="eval-heading" className="kicker !text-foreground">Kiểm thử hồi quy nội bộ trên bộ câu chuẩn (không đại diện toàn bộ câu hỏi ngoài kho)</h2>
          </div>
          {ev && (
            <span className="font-mono text-xs text-muted-foreground">
              {ev.total} câu hồi quy · {retrievalLabel(ev.retrieval_provider)} · Ngày tham chiếu {ev.ref_date}
            </span>
          )}
        </div>

        {evaluation.isLoading && <SkeletonLines rows={3} />}
        {evaluation.isError && (
          <ErrorPanel
            title="Chưa chạy được đánh giá"
            message={describeError(evaluation.error)}
            onRetry={() => evaluation.refetch()}
            retrying={evaluation.isFetching}
          />
        )}
        {ev && (
          <div className="space-y-5">
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-px bg-border border border-border rounded-xl overflow-hidden shadow-xs">
              {[
                {
                  k: 'Đúng văn bản trích dẫn',
                  v: pct(ev.grounded_retrieval_accuracy),
                  sub: `${Math.round(ev.grounded_retrieval_accuracy * ev.in_scope_total)}/${ev.in_scope_total} câu trong phạm vi`,
                  tone: 'text-jade',
                  testId: 'metric-doc-accuracy',
                },
                {
                  k: 'Đúng điều khoản cụ thể',
                  v: pct(ev.article_grounded_retrieval_accuracy),
                  sub: `${Math.round(ev.article_grounded_retrieval_accuracy * ev.article_grounded_retrieval_total)}/${ev.article_grounded_retrieval_total} câu có nhãn Điều`,
                  tone: 'text-jade',
                  testId: 'metric-article-accuracy',
                },
                {
                  k: 'Từ chối đúng ngoài phạm vi',
                  v: pct(ev.out_of_scope_refusal_accuracy),
                  sub: `${Math.round(ev.out_of_scope_refusal_accuracy * ev.out_of_scope_total)}/${ev.out_of_scope_total} câu chống ảo giác`,
                  tone: 'text-primary',
                  testId: 'metric-refusal-accuracy',
                },
                {
                  k: 'Độ trễ truy xuất trung bình',
                  v: formatLatency(ev.avg_latency_ms),
                  sub: `Trung vị ${formatLatency(ev.median_latency_ms)} / lượt hỏi`,
                  tone: 'text-seal',
                  testId: 'metric-latency',
                },
              ].map((m) => (
                <div key={m.k} className="bg-paper px-5 py-4">
                  <p className="kicker">{m.k}</p>
                  <p className={cn('font-serif text-3xl sm:text-4xl font-medium mt-1.5', m.tone)} data-testid={m.testId}>{m.v}</p>
                  <p className="text-xs text-muted-foreground mt-1">{m.sub}</p>
                </div>
              ))}
            </div>

            {evalCategoryData.length > 0 && (
              <div className="grid lg:grid-cols-[1.25fr_1fr] gap-5">
                <div className="paper p-5">
                  <h3 className="font-serif text-lg font-medium mb-1">Độ chính xác theo nhóm câu hỏi (%)</h3>
                  <p className="text-xs text-muted-foreground mb-4">Đo trực tiếp trên động cơ RAG hiện đang chạy (không dùng số liệu tĩnh).</p>
                  <div className="h-56 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={evalCategoryData} layout="vertical" margin={{ top: 4, right: 20, left: 8, bottom: 4 }}>
                        <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" horizontal={false} />
                        <XAxis type="number" domain={[0, 100]} tick={{ fontSize: 11, fill: 'hsl(var(--muted-foreground))' }} unit="%" />
                        <YAxis type="category" dataKey="name" width={135} tick={{ fontSize: 11, fill: 'hsl(var(--foreground))' }} />
                        <Tooltip
                          formatter={(val: number, _name, item) => [`${val}% (${item.payload.correct}/${item.payload.total})`, 'Độ chính xác']}
                          contentStyle={{ background: 'hsl(var(--paper))', border: '1px solid hsl(var(--border))', borderRadius: 8, fontSize: 12 }}
                        />
                        <Bar dataKey="accuracy" fill="hsl(var(--jade))" radius={[0, 4, 4, 0]} barSize={20} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>

                <div className="paper p-5 flex flex-col justify-between">
                  <div>
                    <h3 className="font-serif text-lg font-medium mb-2">Ghi chú phương pháp đánh giá</h3>
                    <ul className="space-y-2.5 text-sm text-muted-foreground">
                      {ev.notes.map((note, idx) => (
                        <li key={idx} className="flex gap-2">
                          <span className="font-mono text-xs text-seal mt-0.5">{String(idx + 1).padStart(2, '0')}</span>
                          <span>{note}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                  <div className="mt-4 pt-3 border-t border-border text-xs text-muted-foreground space-y-1">
                    <p>
                      <strong className="text-foreground">Phạm vi con số:</strong> Bảng trên chỉ phản ánh bộ kiểm thử hồi quy nội bộ ({ev.total} câu có điều khoản mẫu); không đồng nghĩa tỷ lệ 100% trên câu hỏi tự nhiên, câu diễn đạt lại hoặc văn bản chưa có trong kho.
                    </p>
                    <p>
                      Kiểm định mở rộng (câu không dấu, viết tắt BHYT/KTX/CĐR, tra số hiệu văn bản, câu hỏi gộp và thực nghiệm 4 nhóm A–D) được tách riêng trong <code className="font-mono text-foreground">tests/test_qa_report_regressions.py</code> và <code className="font-mono text-foreground">python run_exp.py</code>.
                    </p>
                  </div>
                </div>
              </div>
            )}
          </div>
        )}
      </section>

      {/* ── End-to-End RAG + Voice Pipeline Architecture ── */}
      <section aria-labelledby="arch-heading">
        <div className="flex items-center gap-2 mb-4">
          <AudioLines className="w-4 h-4 text-seal" aria-hidden="true" />
          <h2 id="arch-heading" className="kicker !text-foreground">Kiến trúc 6 tầng: Hội thoại giọng nói kết hợp RAG</h2>
        </div>
        <ol className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {stages.map((stage) => (
            <li key={stage.step} className="paper p-5 flex flex-col gap-2.5">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="grid place-items-center w-8 h-8 rounded-full bg-seal/10 text-seal">
                    <stage.icon className="w-4 h-4" aria-hidden="true" />
                  </span>
                  <span className="font-mono text-xs text-muted-foreground">Bước {stage.step}</span>
                </div>
                <span className="inline-flex items-center gap-1 rounded-full bg-jade/12 text-jade px-2 py-0.5 text-[.66rem] font-medium">
                  {stage.status}
                </span>
              </div>
              <div>
                <h3 className="font-serif text-lg font-medium leading-snug">{stage.title}</h3>
                <p className="font-mono text-[.68rem] text-seal mt-0.5">{stage.tech}</p>
              </div>
              <p className="text-xs text-muted-foreground leading-relaxed">{stage.detail}</p>
            </li>
          ))}
        </ol>
      </section>

      {/* ── Corpus Coverage & Hyperparameters ── */}
      <section aria-labelledby="corpus-heading">
        <div className="flex items-center gap-2 mb-4">
          <Database className="w-4 h-4 text-primary" aria-hidden="true" />
          <h2 id="corpus-heading" className="kicker !text-foreground">Phân bố kho tri thức & Tham số RAG đang áp dụng</h2>
        </div>

        {overview.isLoading && <SkeletonLines rows={3} />}
        {overview.isError && (
          <ErrorPanel message={describeError(overview.error)} onRetry={() => overview.refetch()} retrying={overview.isFetching} />
        )}

        {corpus && pipe && (
          <div className="grid lg:grid-cols-[1.2fr_1fr] gap-5">
            <div className="paper p-5">
              <div className="flex items-center justify-between mb-3">
                <div>
                  <h3 className="font-serif text-lg font-medium">Cấu trúc văn bản Tầng A theo lĩnh vực</h3>
                  <p className="text-xs text-muted-foreground">
                    {corpus.total_documents} văn bản ({corpus.active_documents} hiệu lực, {corpus.expired_documents} bản cũ) · {corpus.total_articles} điều · {corpus.total_chunks} đoạn truy xuất
                    {corpus.documents.some((d) => d.is_mock === true) ? ' · Gắn nhãn [MOCK] cho văn bản mô phỏng' : ' · 100% văn bản chính thức ĐHHP'}
                  </p>
                </div>
                <BookMarked className="w-5 h-5 text-seal shrink-0" aria-hidden="true" />
              </div>
              <div className="h-56 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={corpus.categories} margin={{ top: 8, right: 12, left: -12, bottom: 4 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" vertical={false} />
                    <XAxis dataKey="category" tick={{ fontSize: 11, fill: 'hsl(var(--foreground))' }} />
                    <YAxis tick={{ fontSize: 11, fill: 'hsl(var(--muted-foreground))' }} allowDecimals={false} />
                    <Tooltip
                      contentStyle={{ background: 'hsl(var(--paper))', border: '1px solid hsl(var(--border))', borderRadius: 8, fontSize: 12 }}
                    />
                    <Bar dataKey="articles" name="Số Điều" fill="hsl(var(--primary))" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="chunks" name="Đoạn (Chunks)" fill="hsl(var(--seal))" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="paper p-5">
              <div className="flex items-center gap-2 mb-3">
                <Cpu className="w-4 h-4 text-seal" aria-hidden="true" />
                <h3 className="font-serif text-lg font-medium">Tham số cấu hình RAG</h3>
              </div>
              <dl className="grid grid-cols-2 gap-x-4 gap-y-3 text-xs">
                {[
                  ['Truy xuất (Top-K)', String(pipe.top_k)],
                  ['Ngưỡng phủ từ khóa', `${Math.round(pipe.lexical_coverage_floor * 100)}%`],
                  ['Ngưỡng ngữ nghĩa', `${Math.round(pipe.semantic_floor * 100)}%`],
                  ['Độ dài chunk tối đa', `${pipe.max_chunk_chars} ký tự`],
                  ['Câu gối đầu (overlap)', `${pipe.overlap_sents} câu`],
                  ['Bộ nhớ hội thoại', `${pipe.max_history} lượt`],
                  ['Mô hình vector', pipe.embedding_model],
                  ['Chế độ LLM', pipe.llm_modes
                    ? `Cách 1 API (${pipe.llm_modes.modes.api.ready ? pipe.llm_modes.modes.api.model : 'chưa key'}) | Cách 2 Local Qwen (${localQwenState.suspended ? 'tạm ngưng khi chạy Cloud' : pipe.llm_modes.modes.local_qwen.model})`
                    : (pipe.llm_configured ? `${pipe.llm_backend} (sẵn sàng)` : `${pipe.llm_backend} (trích xuất)`)],
                ].map(([label, val]) => (
                  <div key={label} className="border-b border-border/60 pb-2">
                    <dt className="text-muted-foreground">{label}</dt>
                    <dd className="font-mono font-medium mt-0.5 break-all">{val}</dd>
                  </div>
                ))}
              </dl>
            </div>
          </div>
        )}
      </section>
    </div>
  );
}
