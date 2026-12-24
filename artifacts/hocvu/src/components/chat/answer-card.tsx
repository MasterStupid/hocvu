import { useMemo, useRef, useState } from 'react';
import { motion } from 'framer-motion';
import {
  Activity, AlertTriangle, BookMarked, CalendarClock, Check, ChevronDown, Copy, ExternalLink,
  FileText, Loader2, Repeat2, ScanSearch, ShieldCheck, Sparkles, Square, Volume2, Wand2,
} from 'lucide-react';
import { RichText } from '@/components/chat/rich-text';
import { answerMarkdown, citeLabel, type Answer } from '@/hooks/use-chat';
import type { Grounding } from '@/lib/api';
import { cn } from '@/lib/utils';
import { formatDate, formatLatency, refusalLabel, retrievalLabel, safeHttpUrl } from '@/lib/format';

const NOTE_ICON = { calendar: CalendarClock, document: FileText, scope: ScanSearch, replace: Repeat2 } as const;

const HIGHLIGHT_STOP = new Set([
  'là', 'và', 'của', 'các', 'có', 'được', 'cho', 'trong', 'để', 'với', 'một', 'những',
  'này', 'khi', 'tại', 'sẽ', 'đó', 'không', 'về', 'như', 'theo', 'từ', 'nếu', 'đã',
  'thì', 'đến', 'hoặc', 'cũng', 'hay', 'phải', 'đang', 'nên', 'nào', 'mà', 'còn',
  'bao', 'nhiêu', 'mấy', 'gì', 'sao', 'thế', 'sinh', 'viên', 'quy', 'định', 'học',
]);

function HighlightedExcerpt({ excerpt, query }: { excerpt: string; query?: string }) {
  const terms = useMemo(() => {
    if (!query) return [];
    const words: string[] = query.toLocaleLowerCase('vi-VN').match(/[\p{L}\p{N}]+/gu) ?? [];
    return [...new Set(words.filter((w) => w.length >= 2 && !HIGHLIGHT_STOP.has(w)))].slice(0, 12);
  }, [query]);

  const highlightText = (segment: string, keyPrefix: string) => {
    if (!terms.length) return <span key={keyPrefix}>{segment}</span>;
    const escaped = terms.map((t) => t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).sort((a, b) => b.length - a.length);
    const regex = new RegExp(`(${escaped.join('|')})`, 'giu');
    const parts = segment.split(regex);
    return (
      <span key={keyPrefix}>
        {parts.map((part, idx) =>
          idx % 2 === 1 ? <mark key={idx} className="rag-highlight">{part}</mark> : <span key={idx}>{part}</span>,
        )}
      </span>
    );
  };

  const urlChunks = excerpt.split(/(https?:\/\/[^\s<>()]+)/g);
  return (
    <>
      {urlChunks.map((chunk, i) => {
        if (/^https?:\/\//i.test(chunk)) {
          let url = chunk;
          let trailing = '';
          while (url.length > 0 && /[.,;:!?'"”’)\]]$/.test(url)) {
            trailing = url.slice(-1) + trailing;
            url = url.slice(0, -1);
          }
          const href = safeHttpUrl(url);
          if (href) {
            return (
              <span key={`u-${i}`}>
                <a href={href} target="_blank" rel="noopener noreferrer" className="text-seal underline underline-offset-2 break-all hover:opacity-80">
                  {url}
                </a>
                {trailing}
              </span>
            );
          }
        }
        return highlightText(chunk, `t-${i}`);
      })}
    </>
  );
}

function GroundingMeter({ g }: { g?: Grounding }) {
  const level = g?.level ?? 0;
  const strong = level >= 4; const weak = level <= 2;
  return (
    <div className="flex items-center gap-2" aria-label={`Mức căn cứ ${level} trên 5, ${g?.label || 'yếu'}, ${g?.source_count ?? 0} nguồn`}>
      <span className="flex gap-[3px] items-end h-4" aria-hidden="true">
        {[1, 2, 3, 4, 5].map((s) => (
          <motion.i key={s} initial={{ scaleY: 0 }} animate={{ scaleY: 1 }} transition={{ delay: 0.08 * s, duration: 0.3 }}
            style={{ height: `${6 + s * 2}px`, transformOrigin: 'bottom' }}
            className={cn('block w-[5px] rounded-[1px]', s <= level ? (strong ? 'bg-jade' : weak ? 'bg-ochre' : 'bg-primary') : 'bg-border')} />
        ))}
      </span>
      <span className="text-xs text-muted-foreground whitespace-nowrap">Căn cứ <b className="font-semibold text-foreground">{g?.label || 'yếu'}</b> · {g?.source_count ?? 0} nguồn</span>
    </div>
  );
}

function ModeLabel({ answer }: { answer: Answer }) {
  const llm = answer.providers?.llm;
  let text: string; let tone = 'text-muted-foreground/80';
  if (llm === 'on') text = 'AI diễn đạt theo nguồn';
  else if (llm === 'fallback') { text = 'Bản trích xuất (AI dự phòng)'; tone = 'text-ochre'; }
  else if (llm === 'off') text = 'Trích xuất trực tiếp';
  else text = answer.restored ? 'Đã lưu' : '';
  if (!text) return null;
  return <span className={cn('ml-auto pr-2 text-[.7rem]', tone)} data-testid="text-answer-mode">{text}</span>;
}

function RagTracePanel({ answer }: { answer: Answer }) {
  const meta = answer.metadata;
  const timing = answer.timing;
  const provider = answer.providers?.retrieval || meta?.retrieval_provider;
  const topHits = meta?.top_hits || [];
  const coverage = typeof meta?.lexical_coverage === 'number' ? Math.round(meta.lexical_coverage * 100) : null;
  const conf = typeof answer.confidence === 'number' ? Math.round(answer.confidence * 100) : null;
  const maxScore = Math.max(...topHits.map((h) => h.score), 0.001);

  return (
    <motion.div
      initial={{ opacity: 0, y: -4 }}
      animate={{ opacity: 1, y: 0 }}
      className="px-5 py-3.5 border-t border-border bg-muted/30 space-y-3 text-xs"
      data-testid="panel-rag-trace"
    >
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
        <div className="rounded-md border border-border bg-paper px-3 py-2">
          <p className="kicker text-[.6rem]">Phương thức</p>
          <p className="font-medium mt-0.5 truncate">{retrievalLabel(provider)}</p>
        </div>
        <div className="rounded-md border border-border bg-paper px-3 py-2">
          <p className="kicker text-[.6rem]">Thời gian RAG</p>
          <p className="font-mono font-medium mt-0.5">{formatLatency(timing?.total_ms)}</p>
        </div>
        <div className="rounded-md border border-border bg-paper px-3 py-2">
          <p className="kicker text-[.6rem]">Độ phủ / Tin cậy</p>
          <p className="font-mono font-medium mt-0.5">
            {coverage !== null ? `${coverage}%` : '—'}
            {conf !== null && conf !== coverage ? ` · ${conf}%` : ''}
          </p>
        </div>
        <div className="rounded-md border border-border bg-paper px-3 py-2">
          <p className="kicker text-[.6rem]">Kho quét</p>
          <p className="font-mono font-medium mt-0.5">
            {meta?.chunks_searched ?? '—'} đoạn
            {meta?.context_used ? ' · Đa lượt' : ''}
          </p>
        </div>
      </div>

      <div className="flex flex-wrap gap-x-4 gap-y-1 text-[.72rem] text-muted-foreground font-mono">
        {timing?.retrieval_ms !== undefined && <span>Truy xuất: {formatLatency(timing.retrieval_ms)}</span>}
        {timing?.generation_ms !== undefined && <span>Tạo phản hồi: {formatLatency(timing.generation_ms)}</span>}
        {timing?.llm_ms !== undefined && timing.llm_ms > 0 && <span>AI diễn đạt: {formatLatency(timing.llm_ms)}</span>}
        {meta?.ref_date && <span>Ngày hiệu lực: {formatDate(meta.ref_date)}</span>}
        {meta?.context_used && <span className="text-jade font-semibold">✓ Đã nối ngữ cảnh hội thoại</span>}
      </div>

      {topHits.length > 0 && (
        <div className="space-y-1.5">
          <p className="kicker text-[.62rem]">Top đoạn ứng viên được xếp hạng</p>
          <ol className="space-y-1.5">
            {topHits.map((hit, i) => {
              const pct = Math.max(8, Math.min(100, Math.round((hit.score / maxScore) * 100)));
              return (
                <li key={`${hit.rid}-${hit.aid}-${i}`} className="rounded border border-border/80 bg-paper px-3 py-2">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-medium truncate">
                      {i + 1}. {hit.aid}{hit.art_heading ? ` — ${hit.art_heading}` : ''}
                    </span>
                    <span className="font-mono text-[.68rem] text-muted-foreground shrink-0">
                      {hit.rid} · BM25 {hit.bm25.toFixed(1)}{hit.vec > 0 ? ` · Vec ${hit.vec.toFixed(2)}` : ''}
                    </span>
                  </div>
                  <div className="mt-1.5 h-1 rounded-full bg-muted overflow-hidden">
                    <div className="h-full bg-seal/70 rounded-full" style={{ width: `${pct}%` }} />
                  </div>
                </li>
              );
            })}
          </ol>
        </div>
      )}
    </motion.div>
  );
}

interface Props {
  answer: Answer;
  question?: string;
  index: number;
  turnKey: string;
  onFollowUp: (q: string) => void;
  followUpDisabled: boolean;
  speaker: {
    activeKey: string | null;
    phase: 'idle' | 'loading' | 'playing';
    progress?: number;
    speak: (k: string, t: string) => void;
    stop: () => void;
  };
  speechText: string;
  onCopied: (ok: boolean) => void;
}

export function AnswerCard({ answer, question, index, turnKey, onFollowUp, followUpDisabled, speaker, speechText, onCopied }: Props) {
  const [sourcesOpen, setSourcesOpen] = useState(false);
  const [traceOpen, setTraceOpen] = useState(false);
  const [flash, setFlash] = useState<number | null>(null);
  const [copied, setCopied] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const refs = answer.references;
  const mine = speaker.activeKey === turnKey;
  const hasTrace = Boolean(answer.timing?.total_ms !== undefined || answer.metadata?.top_hits?.length);

  const copy = async () => {
    const openAi = answer.card.open_ai_explanation || answer.metadata?.open_ai_explanation;
    const sampleRef = answer.card.sample_reference || answer.metadata?.sample_reference;
    const text = answer.presentation === 'answer'
      ? answerMarkdown(answer)
      : openAi?.text
        ? `${openAi.text}\n\n[Miễn trừ trách nhiệm] ${openAi.disclaimer || 'Nội dung do AI diễn giải tham khảo, không thay thế quy chế chính thức của Trường ĐH Hải Phòng.'}`
        : sampleRef
          ? `${answer.text}\n\n${sampleRef.sample_answer}${sampleRef.office_contact ? `\nĐầu mối liên hệ: ${sampleRef.office_contact}` : ''}`
          : answer.text;
    try { await navigator.clipboard.writeText(text); setCopied(true); onCopied(true); setTimeout(() => setCopied(false), 1600); }
    catch { onCopied(false); }
  };

  const showSource = (n: number) => {
    setSourcesOpen(true);
    setFlash(n);
    requestAnimationFrame(() => root.current?.querySelector(`[data-source="${n}"]`)?.scrollIntoView({ behavior: 'smooth', block: 'nearest' }));
    setTimeout(() => setFlash((f) => (f === n ? null : f)), 1800);
  };

  const listen = (
    <button type="button" className="btn btn-ghost btn-sm" onClick={() => (mine ? speaker.stop() : speaker.speak(turnKey, speechText))}
      aria-label={mine ? 'Dừng đọc' : 'Nghe câu trả lời'} data-testid={`button-listen-${turnKey}`}>
      {mine && speaker.phase === 'loading' ? <Loader2 className="animate-spin" /> : mine ? <Square /> : <Volume2 />}
      {mine ? (speaker.phase === 'loading' ? 'Đang tạo…' : 'Dừng') : 'Nghe'}
    </button>
  );
  const copyBtn = (
    <button type="button" className="btn btn-ghost btn-sm" onClick={copy} data-testid={`button-copy-${turnKey}`}>
      {copied ? <Check className="text-jade" /> : <Copy />}{copied ? 'Đã chép' : answer.presentation === 'answer' ? 'Chép kèm nguồn' : 'Sao chép'}
    </button>
  );
  const traceBtn = hasTrace ? (
    <button
      type="button"
      className={cn('btn btn-ghost btn-sm', traceOpen && 'bg-foreground/5 text-seal')}
      onClick={() => setTraceOpen((v) => !v)}
      aria-expanded={traceOpen}
      data-testid={`button-rag-trace-${turnKey}`}
    >
      <Activity className="w-3.5 h-3.5" />
      <span>RAG</span>
      {answer.timing?.total_ms !== undefined && (
        <span className="font-mono text-[.7rem] text-muted-foreground">{formatLatency(answer.timing.total_ms)}</span>
      )}
    </button>
  ) : null;

  if (answer.presentation === 'greeting' || answer.presentation === 'legacy') {
    return (
      <div className="paper px-5 py-4 shadow-sm">
        <div className="text-[.97rem] leading-[1.72]"><RichText text={answer.text} /></div>
        {answer.presentation === 'legacy' && <p className="text-[.7rem] text-muted-foreground mt-2">Lượt đã lưu</p>}
        <div className="flex gap-1 mt-2 -ml-2">{copyBtn}{listen}</div>
      </div>
    );
  }

  if (answer.presentation === 'refusal') {
    const expiredReview = answer.refusalReason === 'Expired review deadline' || answer.refusalReason === 'Expired notice validity';
    const openAi = answer.card.open_ai_explanation || answer.metadata?.open_ai_explanation || null;
    const sampleRef = answer.card.sample_reference || answer.metadata?.sample_reference || null;
    const sampleBody = sampleRef
      ? sampleRef.sample_answer.replace(/^\[CÂU TRẢ LỜI MẪU THAM KHẢO[^\]]*\]\s*/i, '').trim()
      : '';
    const sampleLinks = (sampleRef?.source_urls || []).map((u) => safeHttpUrl(u)).filter(Boolean) as string[];

    if (openAi?.text) {
      return (
        <div className="paper border-l-[3px] border-l-ochre overflow-hidden shadow-sm" data-testid="panel-open-ai-explanation">
          <div className="px-6 py-5">
            <div className="flex flex-wrap items-center justify-between gap-2 pb-3 mb-3.5 border-b border-border/60">
              <div className="flex items-center gap-2">
                <span className="inline-flex items-center gap-1.5 rounded-full bg-ochre/12 px-2.5 py-0.5 text-xs font-semibold text-ochre">
                  <Wand2 className="w-3.5 h-3.5" aria-hidden="true" />
                  AI diễn giải mở · Tham khảo
                </span>
              </div>
              {answer.timing?.total_ms !== undefined && (
                <span className="font-mono text-[.7rem] text-muted-foreground">{formatLatency(answer.timing.total_ms)}</span>
              )}
            </div>

            <div className="text-[.98rem] leading-[1.75] text-foreground"><RichText text={openAi.text} /></div>

            <div
              className="mt-4 flex items-start gap-2 rounded-lg border border-ochre/30 bg-ochre/[0.06] px-3.5 py-2.5 text-xs leading-relaxed text-muted-foreground"
              role="note"
              data-testid="note-open-ai-disclaimer"
            >
              <AlertTriangle className="w-3.5 h-3.5 text-ochre shrink-0 mt-0.5" aria-hidden="true" />
              <div className="space-y-1">
                <p>
                  <strong className="font-semibold text-foreground">Miễn trừ trách nhiệm:</strong>{' '}
                  {openAi.disclaimer || 'Nội dung do AI diễn giải tham khảo, chưa xác minh bằng văn bản quy chế gốc và không thay thế thông báo chính thức của Trường ĐH Hải Phòng.'}
                </p>
                {sampleRef?.office_contact && (
                  <p>
                    <strong className="font-medium text-foreground">Đầu mối xác nhận:</strong> {sampleRef.office_contact}
                    {sampleLinks[0] && (
                      <>
                        {' · '}
                        <a href={sampleLinks[0]} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 text-seal hover:underline">
                          Cổng thông tin <ExternalLink className="w-3 h-3" />
                        </a>
                      </>
                    )}
                  </p>
                )}
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-1 mt-3 pt-2 border-t border-border/50 -ml-2">
              {copyBtn}{listen}{traceBtn}
              {openAi.provider && <span className="ml-auto pr-2 font-mono text-[.68rem] text-muted-foreground/75 hidden sm:inline">{openAi.provider}</span>}
            </div>
          </div>
          {traceOpen && hasTrace && <RagTracePanel answer={answer} />}
        </div>
      );
    }

    return (
      <div className="paper border-l-[3px] border-l-ochre overflow-hidden shadow-sm">
        <div className="px-6 py-5">
          <div className="flex items-center justify-between gap-2 pb-3 mb-3 border-b border-border/60">
            <span className="inline-flex items-center gap-1.5 rounded-full bg-ochre/12 px-2.5 py-0.5 text-xs font-semibold text-ochre">
              {expiredReview
                ? 'Quá hạn rà soát'
                : sampleRef
                  ? 'Chưa có quy chế gốc · Mẫu tham khảo'
                  : 'Chưa có căn cứ quy chế'}
            </span>
            {answer.timing?.total_ms !== undefined && (
              <span className="font-mono text-[.7rem] text-muted-foreground">{formatLatency(answer.timing.total_ms)}</span>
            )}
          </div>
          {!sampleRef && (expiredReview || (typeof answer.card.title === 'string' && answer.card.title)) && (
            <p className="text-[1.02rem] font-semibold text-foreground mb-1.5">
              {typeof answer.card.title === 'string' && answer.card.title
                ? answer.card.title
                : 'Thông tin đã quá hạn rà soát định kỳ'}
            </p>
          )}
          <div className="text-[.96rem] leading-[1.7] text-foreground"><RichText text={answer.text} /></div>
          {answer.refusalReason && !sampleRef && (
            <p className="text-xs text-muted-foreground mt-1.5">{refusalLabel(answer.refusalReason)}</p>
          )}

          {sampleRef && sampleBody && (
            <div
              className="mt-4 rounded-lg border border-primary/20 bg-muted/35 p-4"
              data-testid="panel-sample-reference"
            >
              <div className="flex flex-wrap items-center justify-between gap-2 pb-2 border-b border-border/60">
                <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-primary">
                  <BookMarked className="w-3.5 h-3.5" aria-hidden="true" />
                  Gợi ý tham khảo từ Thư viện 500 câu mẫu (chờ xác minh)
                </span>
                <div className="flex flex-wrap items-center gap-1.5 text-[.68rem]">
                  <span className="font-mono rounded bg-paper px-1.5 py-0.5 text-muted-foreground border border-border/60">{sampleRef.question_id}</span>
                  {sampleRef.category && (
                    <span className="rounded bg-primary/10 px-1.5 py-0.5 font-medium text-primary">{sampleRef.category}</span>
                  )}
                </div>
              </div>
              <div className="mt-3 text-[.95rem] leading-[1.72] text-foreground whitespace-pre-line">
                <RichText text={sampleBody} />
              </div>
              <div className="mt-3 pt-2.5 border-t border-border/50 space-y-1 text-xs text-muted-foreground">
                {sampleRef.office_contact && (
                  <p>
                    <strong className="font-medium text-foreground">Đầu mối xác nhận:</strong> {sampleRef.office_contact}
                    {sampleLinks[0] && (
                      <>
                        {' · '}
                        <a href={sampleLinks[0]} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 font-medium text-seal hover:underline">
                          Cổng thông tin <ExternalLink className="w-3 h-3" />
                        </a>
                      </>
                    )}
                  </p>
                )}
                {sampleRef.needed_document && (
                  <p><strong className="font-medium text-foreground">Văn bản cần đối chiếu:</strong> {sampleRef.needed_document}</p>
                )}
              </div>
            </div>
          )}

          <div className="flex flex-wrap items-center gap-1 mt-3 pt-2 border-t border-border/50 -ml-2">{copyBtn}{listen}{traceBtn}</div>
        </div>
        {traceOpen && hasTrace && <RagTracePanel answer={answer} />}
      </div>
    );
  }

  const segments = answer.card.verdict_segments?.length ? answer.card.verdict_segments : [{ text: answer.text, cites: [] }];
  const followUps = answer.card.follow_ups || [];
  const primaryRef = refs[0];
  const confTier = String(answer.card.confidence_tier || answer.metadata?.confidence_tier || primaryRef?.confidence_tier || '');
  const isMock = Boolean(
    answer.card.is_mock ?? answer.metadata?.is_mock ?? (refs.length > 0 && refs.some((r) => r.is_mock)),
  );
  const verifiedDate = String(answer.card.verified_date || answer.metadata?.verified_date || primaryRef?.verified_date || '');
  const reviewDeadline = String(answer.card.review_deadline || answer.metadata?.review_deadline || primaryRef?.review_deadline || '');

  return (
    <div ref={root} className="paper border-l-[3px] border-l-jade overflow-hidden shadow-sm">
      <header className="flex flex-wrap items-center justify-between gap-2 px-6 py-3 border-b border-border/70">
        <div className="flex items-center gap-2 flex-wrap">
          <span className="text-xs font-semibold text-foreground">HocVu AI</span>
          {isMock || confTier === 'MOCK' ? (
            <span
              className="inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[.66rem] font-medium bg-ochre/12 text-ochre"
              data-testid="badge-confidence-tier"
            >
              [MOCK] Quy chế mô phỏng
            </span>
          ) : confTier === 'A' ? (
            <span
              className="inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[.66rem] font-medium bg-jade/12 text-jade"
              data-testid="badge-confidence-tier"
            >
              <ShieldCheck className="w-3 h-3" aria-hidden="true" />
              Tin cậy A · Văn bản Điều/Khoản
            </span>
          ) : confTier === 'B' ? (
            <span
              className="inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[.66rem] font-medium bg-seal/10 text-seal"
              data-testid="badge-confidence-tier"
            >
              <ShieldCheck className="w-3 h-3" aria-hidden="true" />
              Tin cậy B · Thông báo chính thức
            </span>
          ) : null}
          {verifiedDate && (
            <span
              className="inline-flex items-center gap-1 text-[.68rem] text-muted-foreground"
              data-testid="badge-verified-date"
            >
              · Kiểm chứng {formatDate(verifiedDate)}
              {reviewDeadline ? ` (rà soát ${formatDate(reviewDeadline)})` : ''}
            </span>
          )}
        </div>
        <GroundingMeter g={answer.card.grounding} />
      </header>

      {mine && speaker.phase === 'playing' && typeof speaker.progress === 'number' && speaker.progress > 0 && (
        <div className="h-[3px] w-full bg-border/60" aria-hidden="true">
          <div className="h-full bg-seal transition-[width] duration-150" style={{ width: `${Math.round(speaker.progress * 100)}%` }} />
        </div>
      )}

      <div className="px-6 py-5 space-y-3 text-[.98rem] leading-[1.75] text-foreground">
        {segments.map((s, i) => (
          <RichText key={i} text={s.text} tail={(s.cites || []).map((c) => (
            <button key={c} type="button" className="cite" data-active={flash === c} onClick={() => showSource(c)} aria-label={`Xem nguồn ${c}`} data-testid={`button-cite-${turnKey}-${c}`}>{c}</button>
          ))} />
        ))}
      </div>

      {!!answer.card.notes?.length && (
        <section className="mx-5 mb-4 rounded-md bg-ochre/8 border border-ochre/25 px-4 py-3">
          <h4 className="kicker text-ochre mb-1.5">Lưu ý</h4>
          <ul className="space-y-1.5 text-sm">
            {answer.card.notes.map((n, i) => {
              const Icon = NOTE_ICON[(n.icon || '') as keyof typeof NOTE_ICON] || FileText;
              return <li key={i} className="flex gap-2"><Icon className="w-4 h-4 mt-0.5 text-ochre shrink-0" aria-hidden="true" /><span>{n.text}</span></li>;
            })}
          </ul>
        </section>
      )}

      {refs.length > 0 && (
        <section className="border-t border-border">
          <button type="button" onClick={() => setSourcesOpen((v) => !v)} aria-expanded={sourcesOpen}
            className="w-full flex items-center gap-2 px-5 py-3 text-sm hover:bg-muted/40 transition-colors" data-testid={`button-sources-${turnKey}`}>
            <BookMarked className="w-4 h-4 text-seal" aria-hidden="true" />
            <span className="font-medium">Nguồn tham khảo</span>
            <span className="font-mono text-xs px-1.5 rounded bg-seal/10 text-seal">{refs.length}</span>
            <ChevronDown className={cn('w-4 h-4 ml-auto transition-transform', sourcesOpen && 'rotate-180')} aria-hidden="true" />
          </button>
          {sourcesOpen && (
            <motion.ol initial={{ opacity: 0, y: -4 }} animate={{ opacity: 1, y: 0 }} className="px-5 pb-4 grid gap-2.5">
              {refs.map((r, i) => (
                <li key={i} data-source={i + 1} tabIndex={-1}
                  className={cn('relative rounded-md border border-border bg-background/60 pl-12 pr-4 py-3', flash === i + 1 && 'source-flash')}>
                  <span className="absolute left-3 top-3 w-6 h-6 grid place-items-center rounded-sm bg-seal text-paper font-mono text-xs">{i + 1}</span>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="text-sm font-semibold">{citeLabel(r)}</p>
                    <div className="flex flex-wrap items-center gap-1.5">
                      {r.is_mock || r.confidence_tier === 'MOCK' ? (
                        <span className="rounded bg-ochre/15 px-1.5 py-0.5 text-[.62rem] font-mono uppercase text-ochre font-semibold">
                          [MOCK]
                        </span>
                      ) : r.confidence_tier ? (
                        <span className="rounded bg-jade/12 px-1.5 py-0.5 text-[.62rem] font-mono text-jade font-semibold">
                          Mức tin cậy {r.confidence_tier}
                        </span>
                      ) : null}
                      {(() => {
                        const validUrls = (r.source_urls?.length ? r.source_urls : r.source_url ? [r.source_url] : [])
                          .map((u) => safeHttpUrl(u))
                          .filter((u): u is string => Boolean(u));
                        return validUrls.map((u, uIdx) => (
                          <a
                            key={`${u}-${uIdx}`}
                            href={u}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex items-center gap-1 text-xs font-medium text-seal hover:underline"
                            data-testid={uIdx === 0 ? `link-source-url-${turnKey}-${i + 1}` : `link-source-url-${turnKey}-${i + 1}-${uIdx + 1}`}
                          >
                            {validUrls.length > 1 ? `Nguồn ${uIdx + 1}` : 'Nguồn gốc'} <ExternalLink className="w-3 h-3" aria-hidden="true" />
                          </a>
                        ));
                      })()}
                    </div>
                  </div>
                  <p className="text-xs text-muted-foreground">{r.reg_title}{r.version ? ` · Bản ${r.version}` : ''}</p>
                  {r.verified_date && (
                    <p className="text-[.7rem] font-mono text-muted-foreground mt-0.5">
                      Ngày kiểm chứng: {formatDate(r.verified_date)}
                      {r.valid_until ? ` · Hiệu lực đến: ${formatDate(r.valid_until)}` : ''}
                      {r.review_deadline ? ` · Hạn rà soát: ${formatDate(r.review_deadline)}` : ''}
                    </p>
                  )}
                  {r.art_heading && <p className="text-xs mt-1 italic font-serif">{r.art_heading}</p>}
                  <blockquote className="mt-2 text-[.85rem] leading-relaxed border-l-2 border-seal/40 pl-3 text-foreground/85 whitespace-pre-line">
                    <HighlightedExcerpt excerpt={r.excerpt} query={question} />
                  </blockquote>
                </li>
              ))}
            </motion.ol>
          )}
        </section>
      )}

      {followUps.length > 0 && (
        <div className="px-6 pb-3 flex flex-wrap items-center gap-1.5">
          {followUps.slice(0, 2).map((q, i) => (
            <button
              key={i}
              type="button"
              className="text-xs text-muted-foreground hover:text-foreground border border-border/80 hover:border-foreground/30 rounded-full px-2.5 py-1 transition-colors"
              disabled={followUpDisabled}
              onClick={() => onFollowUp(q)}
              data-testid={`button-grounded-followup-${turnKey}-${i}`}
            >
              {q}
            </button>
          ))}
        </div>
      )}

      {traceOpen && hasTrace && <RagTracePanel answer={answer} />}

      <footer className="flex flex-wrap items-center gap-1 px-3 py-2 border-t border-border">
        {copyBtn}{listen}{traceBtn}
        <ModeLabel answer={answer} />
      </footer>
    </div>
  );
}
