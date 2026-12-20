import { useState } from 'react';
import { motion, useReducedMotion } from 'framer-motion';
import { AudioLines, BookMarked, ChevronRight, Keyboard, Mic, MicOff, Radio, ScanSearch, Volume2 } from 'lucide-react';
import { useSuggestions } from '@/hooks/use-public';
import { describeError } from '@/lib/api';
import { cn } from '@/lib/utils';
import { UniversityLogo } from '@/components/brand';

const FLOW = [
  { icon: Mic, title: 'Nói', tech: 'Speech-to-Text', body: 'Trình duyệt chuyển lời nói tiếng Việt thành văn bản. Bạn sửa bản ghi trước khi gửi.' },
  { icon: ScanSearch, title: 'Truy xuất', tech: 'Retrieval', body: 'Máy chủ tìm các điều, khoản liên quan trong kho văn bản quy chế.' },
  { icon: BookMarked, title: 'Trả lời có dẫn nguồn', tech: 'Generation', body: 'Câu trả lời chỉ dựa trên đoạn đã truy xuất, kèm số hiệu nguồn để mở ra đối chiếu.' },
  { icon: Volume2, title: 'Nghe', tech: 'Text-to-Speech', body: 'Bấm Nghe hoặc bật tự đọc để nghe câu trả lời bằng giọng Việt.' },
];

interface Props { onAsk: (q: string) => void; disabled: boolean; onVoice: () => void; onLive?: () => void; micSupported: boolean }

export function Welcome({ onAsk, disabled, onVoice, onLive, micSupported }: Props) {
  const s = useSuggestions();
  const reduce = useReducedMotion();
  const [flowOpen, setFlowOpen] = useState(false);
  const [showAllTopics, setShowAllTopics] = useState(false);
  const startTyping = () => {
    const input = document.getElementById('composer');
    input?.focus({ preventScroll: true });
    input?.scrollIntoView?.({ behavior: reduce ? 'auto' : 'smooth', block: 'center' });
  };
  const quickPrompts = (s.data || []).flatMap((t) => t.questions.slice(0, 2)).slice(0, 4);

  return (
    <motion.section initial={{ opacity: 0, y: reduce ? 0 : 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.35 }} className="py-2 sm:py-6 space-y-5">
      <div className="voice-stage relative overflow-hidden rounded-2xl px-6 sm:px-8 py-6 sm:py-9 text-sidebar-accent-foreground shadow-md">
        <div className="relative grid gap-6 sm:grid-cols-[1fr_auto] items-center">
          <div>
            <div className="flex items-center gap-2.5 mb-3">
              <UniversityLogo size={36} />
              <span className="text-[.72rem] font-semibold tracking-[.08em] text-sidebar-foreground/85 uppercase">
                Trường Đại học Hải Phòng · HocVu AI
              </span>
            </div>
            <h2 className="font-serif text-3xl sm:text-[2.35rem] leading-[1.12] font-semibold">
              Nói câu hỏi. <em className="not-italic text-[hsl(var(--sidebar-primary))]">Nghe điều khoản.</em>
            </h2>
            <p className="mt-3 max-w-md text-sidebar-foreground/80 text-sm leading-relaxed">
              Tra cứu quy chế đào tạo bằng giọng nói hoặc văn bản, dẫn nguồn điều khoản cụ thể và đọc to câu trả lời.
            </p>
            <div className="mt-4 flex flex-wrap gap-2">
              {onLive && (
                <button type="button" onClick={onLive} disabled={disabled || !micSupported}
                  className="inline-flex min-h-9 items-center gap-1.5 rounded-lg bg-[hsl(var(--sidebar-primary))] px-3.5 text-sm font-medium text-white shadow-sm hover:opacity-90 disabled:opacity-45"
                  data-testid="button-live-cta">
                  <Radio className="w-4 h-4" aria-hidden="true" /> Hội thoại Live
                </button>
              )}
              <button type="button" onClick={startTyping} className="inline-flex min-h-9 items-center gap-1.5 rounded-lg border border-white/25 px-3.5 text-sm text-white hover:bg-white/10"
                data-testid="button-type-cta" aria-controls="composer">
                <Keyboard className="w-4 h-4" aria-hidden="true" /> Nhập câu hỏi
              </button>
            </div>
          </div>
          <div className="flex sm:flex-col items-center gap-3 justify-self-center">
            <button type="button" onClick={onVoice} disabled={disabled || !micSupported}
              aria-label={micSupported ? 'Bắt đầu nói câu hỏi' : 'Trình duyệt chưa hỗ trợ nhận dạng giọng nói'}
              className="mic-orb !w-20 !h-20" data-testid="button-voice-cta">
              {micSupported ? <Mic className="w-8 h-8" aria-hidden="true" /> : <MicOff className="w-8 h-8" aria-hidden="true" />}
            </button>
            <span className="text-xs text-sidebar-foreground/75">{micSupported ? 'Bấm để nói' : 'Micro chưa hỗ trợ'}</span>
          </div>
        </div>
      </div>

      {quickPrompts.length > 0 && (
        <div className="space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-muted-foreground">Câu hỏi mẫu nhanh</span>
            {s.data && s.data.length > 1 && (
              <button
                type="button"
                onClick={() => setShowAllTopics((v) => !v)}
                className="text-xs text-muted-foreground hover:text-foreground transition-colors"
              >
                {showAllTopics ? 'Thu gọn' : 'Xem thêm chủ đề'}
              </button>
            )}
          </div>
          <div className="grid sm:grid-cols-2 gap-2">
            {(showAllTopics ? (s.data || []).flatMap((t) => t.questions.slice(0, 3)) : quickPrompts).map((q, j) => (
              <button
                key={j}
                type="button"
                className="text-left rounded-xl border border-border bg-paper px-3.5 py-2.5 text-xs sm:text-[.82rem] text-foreground/90 hover:border-primary/40 hover:shadow-xs transition-all disabled:opacity-50"
                disabled={disabled}
                onClick={() => onAsk(q)}
                data-testid={`button-suggestion-0-${j}`}
              >
                {q}
              </button>
            ))}
          </div>
        </div>
      )}

      {s.isError && (
        <p className="text-xs text-muted-foreground">
          Chưa tải được gợi ý: {describeError(s.error)}{' '}
          <button type="button" className="underline" onClick={() => s.refetch()} data-testid="button-retry-suggestions">Thử lại</button>
        </p>
      )}

      <div className="border-t border-border/70 pt-2">
        <button type="button" className="flex w-full items-center gap-2 py-2 text-left text-xs text-muted-foreground hover:text-foreground transition-colors"
          onClick={() => setFlowOpen(!flowOpen)} aria-expanded={flowOpen} aria-controls="voice-flow">
          <AudioLines className="w-3.5 h-3.5 text-seal" aria-hidden="true" />
          <span className="flex-1 font-medium">Cách một câu hỏi được xử lý</span>
          <ChevronRight className={cn('w-3.5 h-3.5 transition-transform', flowOpen && 'rotate-90')} aria-hidden="true" />
        </button>
        <ol id="voice-flow" className={cn('mt-2 gap-2 grid-cols-1 sm:grid-cols-2 lg:grid-cols-4', flowOpen ? 'grid' : 'hidden')}>
          {FLOW.map((f, i) => (
            <li key={f.title} className="rounded-lg border border-border bg-paper p-3">
              <div className="flex items-center gap-2">
                <span className="grid place-items-center w-7 h-7 rounded-full bg-seal/10 text-seal"><f.icon className="w-3.5 h-3.5" aria-hidden="true" /></span>
                <span className="font-mono text-[.62rem] text-muted-foreground">{String(i + 1).padStart(2, '0')} · {f.tech}</span>
              </div>
              <p className="text-sm font-semibold mt-2">{f.title}</p>
              <p className="text-xs text-muted-foreground mt-0.5 leading-relaxed">{f.body}</p>
            </li>
          ))}
        </ol>
      </div>
    </motion.section>
  );
}
