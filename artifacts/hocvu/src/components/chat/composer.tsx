import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from 'react';
import { AlertTriangle, ArrowUp, CalendarDays, Cloud, Cpu, Mic, MicOff, Radio, Sparkles, Square, Volume2, VolumeX, Wand2, X } from 'lucide-react';
import { useDictation } from '@/hooks/use-voice';
import type { LlmMode, LlmModesStatus } from '@/lib/api';
import { getLocalQwenSuspension } from '@/lib/llm';
import type { SttMode } from '@/lib/prefs';
import { normalizeSpeechTranscript } from '@/lib/format';
import { cn } from '@/lib/utils';

interface Props {
  value: string;
  onChange: (v: string) => void;
  onSubmit: () => void;
  sending?: boolean;
  onStop?: () => void;
  canSend: boolean;
  blockedReason: string | null;
  refDate: string;
  onRefDate: (v: string) => void;
  useAi: boolean;
  onUseAi: (v: boolean) => void;
  llmMode?: LlmMode;
  onLlmMode?: (m: LlmMode) => void;
  llmModes?: LlmModesStatus | null;
  openAiExplain?: boolean;
  onOpenAiExplain?: (v: boolean) => void;
  autoSpeak?: boolean;
  onToggleAutoSpeak?: () => void;
  onVoiceStart?: () => void;
  /** Increment to request starting dictation (e.g. welcome CTA). */
  voiceRequest?: number;
  sttPostProcess?: boolean;
  serverSttAvailable?: boolean;
  sttMode?: SttMode;
  liveActive?: boolean;
  onToggleLive?: () => void;
  llmConfigured?: boolean;
  onLocalLlmSuspendedClick?: (reason: string) => void;
}

type MicPhase = 'idle' | 'starting' | 'listening' | 'stopping';
const MAX = 4000;
const PHASE_TEXT: Record<MicPhase, string> = {
  idle: '', starting: 'Đang mở micro…', listening: 'Đang nghe — nói câu hỏi của bạn', stopping: 'Đang chốt bản ghi…',
};

export function Composer({
  value, onChange, onSubmit, sending = false, onStop, canSend, blockedReason, refDate, onRefDate,
  useAi, onUseAi, llmMode, onLlmMode, llmModes, openAiExplain = false, onOpenAiExplain,
  autoSpeak = false, onToggleAutoSpeak,
  onVoiceStart, voiceRequest = 0, sttPostProcess = false,
  serverSttAvailable = false, sttMode = 'auto',
  liveActive = false, onToggleLive, llmConfigured, onLocalLlmSuspendedClick,
}: Props) {
  const [dateOpen, setDateOpen] = useState(Boolean(refDate));
  const [localNoticeDismissed, setLocalNoticeDismissed] = useState(false);
  const effectiveMode: LlmMode = llmMode ?? (useAi ? 'api' : 'off');
  const setMode = (next: LlmMode) => {
    if (next === 'off' && openAiExplain) onOpenAiExplain?.(false);
    if (onLlmMode) onLlmMode(next);
    else onUseAi(next !== 'off');
  };
  const apiInfo = llmModes?.modes?.api;
  const qwenInfo = llmModes?.modes?.local_qwen;
  const localQwenState = getLocalQwenSuspension(llmModes);
  const showLocalSuspendedBanner = localQwenState.suspended && !localNoticeDismissed;
  const area = useRef<HTMLTextAreaElement>(null);
  const base = useRef('');
  const onChangeRef = useRef(onChange);
  onChangeRef.current = onChange;
  const postRef = useRef(sttPostProcess);
  postRef.current = sttPostProcess;
  const dict = useDictation((text, isFinal) => {
    const cleaned = isFinal && postRef.current ? normalizeSpeechTranscript(text) : text;
    const prefix = base.current.trim();
    onChangeRef.current(((prefix ? `${prefix} ` : '') + cleaned).slice(0, MAX));
  }, { serverSttAvailable, sttMode });
  const phase: MicPhase = dict.phase;
  const active = phase !== 'idle';

  // Abort dictation when sending gets blocked (restore, delete, in-flight).
  const abortRef = useRef(dict.abort);
  abortRef.current = dict.abort;
  useEffect(() => { if (!canSend) abortRef.current(); }, [canSend]);

  useEffect(() => {
    const el = area.current; if (!el) return;
    el.style.height = 'auto';
    el.style.height = `${Math.min(el.scrollHeight, 200)}px`;
  }, [value]);

  const onStopRef = useRef(onStop);
  onStopRef.current = onStop;
  useEffect(() => {
    const fn = (e: globalThis.KeyboardEvent) => {
      if (e.key === 'Escape' && sending && onStopRef.current && !document.querySelector('[role="dialog"]')) {
        e.preventDefault();
        onStopRef.current();
        return;
      }
      const t = e.target;
      if (
        e.key === '/'
        && !e.ctrlKey && !e.metaKey && !e.altKey
        && !(t instanceof HTMLElement && t.matches('input, textarea, select, [contenteditable="true"]'))
      ) {
        e.preventDefault(); area.current?.focus();
      }
    };
    document.addEventListener('keydown', fn);
    return () => document.removeEventListener('keydown', fn);
  }, [sending]);

  const toggleMic = () => {
    if (!dict.supported) return;
    if (active) { dict.stop(); return; }
    if (!canSend) return;
    base.current = value;
    onVoiceStart?.();
    dict.start();
  };

  const toggleRef = useRef(toggleMic);
  toggleRef.current = toggleMic;
  const seenRequest = useRef(voiceRequest);
  useEffect(() => {
    if (voiceRequest === seenRequest.current) return;
    seenRequest.current = voiceRequest;
    // Do not open a mobile keyboard while the student is trying to speak.
    area.current?.scrollIntoView?.({ behavior: 'smooth', block: 'center' });
    if (phase === 'idle') toggleRef.current();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [voiceRequest]);

  const submit = (e?: FormEvent) => {
    e?.preventDefault();
    if (!canSend || !value.trim()) return;
    if (active) dict.abort();
    onSubmit();
  };
  const onKey = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); submit(); }
  };

  const micLabel = !dict.supported ? 'Trình duyệt chưa hỗ trợ nhập giọng nói'
    : active ? 'Dừng nghe' : 'Bắt đầu nói câu hỏi';

  return (
    <form onSubmit={submit} className={cn('composer paper rounded-2xl shadow-md transition-colors', active && 'is-listening')}>
      {openAiExplain && (
        <div
          className="flex items-center gap-2 px-3.5 py-2 border-b border-ochre/30 bg-ochre/[0.08] text-xs leading-snug text-foreground rounded-t-[inherit]"
          role="status"
          data-testid="banner-open-ai-disclaimer"
        >
          <AlertTriangle className="w-3.5 h-3.5 text-ochre shrink-0" aria-hidden="true" />
          <p className="flex-1 min-w-0">
            <strong className="font-semibold text-ochre">Miễn trừ trách nhiệm:</strong>{' '}
            AI diễn giải mở chỉ mang tính tham khảo, không thay thế quy chế chính thức của Trường ĐH Hải Phòng.
          </p>
          {onOpenAiExplain && (
            <button
              type="button"
              onClick={() => onOpenAiExplain(false)}
              className="shrink-0 rounded px-2 py-0.5 text-[.7rem] font-medium border border-ochre/40 text-ochre hover:bg-ochre/15"
              data-testid="button-dismiss-open-ai"
            >
              Tắt
            </button>
          )}
        </div>
      )}
      {showLocalSuspendedBanner && (
        <div
          className={cn(
            'flex items-center gap-2 px-3.5 py-2 border-b border-ochre/25 bg-ochre/[0.06] text-xs leading-snug text-foreground',
            !openAiExplain && 'rounded-t-[inherit]',
          )}
          role="status"
          data-testid="banner-local-llm-suspended"
        >
          <Cpu className="w-3.5 h-3.5 text-ochre shrink-0" aria-hidden="true" />
          <p className="flex-1 min-w-0">
            <strong className="font-semibold text-ochre">Tạm ngưng LLM Local:</strong>{' '}
            {localQwenState.reason}
          </p>
          {effectiveMode !== 'api' && apiInfo?.ready && (
            <button
              type="button"
              onClick={() => setMode('api')}
              className="shrink-0 rounded px-2 py-0.5 text-[.7rem] font-medium border border-seal/40 text-seal hover:bg-seal/10"
              data-testid="button-switch-to-api-from-banner"
            >
              Dùng API
            </button>
          )}
          <button
            type="button"
            onClick={() => setLocalNoticeDismissed(true)}
            aria-label="Ẩn thông báo tạm ngưng LLM Local"
            className="shrink-0 p-0.5 text-muted-foreground hover:text-foreground"
            data-testid="button-dismiss-local-suspended"
          >
            <X className="w-3.5 h-3.5" />
          </button>
        </div>
      )}
      {active && (
        <div className="flex items-center gap-3 px-4 pt-2.5" role="status" aria-live="polite" data-testid="status-dictation">
          <span className="wave" aria-hidden="true" data-phase={phase}><i /><i /><i /><i /><i /></span>
          <span className="text-xs font-medium text-seal flex-1">{PHASE_TEXT[phase]}</span>
        </div>
      )}
      {(dict.error || blockedReason) && (
        <div className="flex items-center gap-2 px-4 pt-2 text-xs text-muted-foreground" role="status">
          <span className="w-1.5 h-1.5 rounded-full bg-ochre" aria-hidden="true" />
          <span className="flex-1">{dict.error || blockedReason}</span>
          {dict.error && <button type="button" onClick={dict.clearError} aria-label="Ẩn thông báo" className="p-0.5"><X className="w-3.5 h-3.5" /></button>}
        </div>
      )}
      <div className="flex items-end gap-2 px-3 pt-2.5 pb-1.5">
        <label htmlFor="composer" className="sr-only">Câu hỏi về quy chế (gõ hoặc nói)</label>
        <textarea
          id="composer" ref={area} rows={1} value={value} maxLength={MAX}
          onChange={(e) => { dict.abort(); onChange(e.target.value); }} onKeyDown={onKey}
          placeholder={active ? 'Lời bạn nói sẽ hiện ở đây…' : 'Nhập hoặc nói câu hỏi về quy chế đào tạo…'}
          className="block flex-1 resize-none bg-transparent px-1.5 py-1.5 text-[.96rem] leading-relaxed outline-none placeholder:text-muted-foreground/65"
          data-testid="input-question"
        />
        <div className="flex shrink-0 items-center gap-1.5 pb-0.5">
          {onToggleLive && (
            <button
              type="button"
              onClick={() => { if (active) dict.abort(); onToggleLive(); }}
              disabled={!dict.supported || (!liveActive && !canSend)}
              aria-pressed={liveActive}
              aria-label={liveActive ? 'Tắt hội thoại giọng nói rảnh tay' : 'Bật hội thoại giọng nói rảnh tay (Live)'}
              title={!dict.supported ? 'Trình duyệt chưa hỗ trợ nhận dạng giọng nói (thử Chrome hoặc Edge)' : 'Hội thoại giọng nói liên tục (Live)'}
              className={cn(
                'btn rounded-full gap-1 !min-h-9 h-9 px-3 text-xs',
                liveActive ? 'btn-seal pulse-ring' : 'btn-outline',
              )}
              data-testid="button-live-voice"
            >
              <Radio className={cn('w-3.5 h-3.5', liveActive && 'animate-pulse')} aria-hidden="true" />
              <span>{liveActive ? 'Live' : 'Live'}</span>
            </button>
          )}
          <button type="button" onClick={toggleMic} disabled={!dict.supported || liveActive || (!active && !canSend)}
            aria-label={micLabel} aria-pressed={active} title={!dict.supported ? 'Trình duyệt chưa hỗ trợ nhận dạng giọng nói (thử Chrome hoặc Edge)' : micLabel}
            className={cn('btn rounded-full !min-h-9 h-9', active ? 'btn-seal pulse-ring px-3 gap-1.5' : 'btn-outline !w-9 px-0')} data-testid="button-mic">
            {!dict.supported ? <MicOff className="w-4 h-4" /> : active ? <Square className="w-3.5 h-3.5" /> : <Mic className="w-4 h-4" />}
            {active && <span className="text-xs">Dừng</span>}
          </button>
          {sending && onStop ? (
            <button
              type="button"
              onClick={onStop}
              aria-label="Dừng diễn giải"
              title="Dừng diễn giải (Esc)"
              className="btn btn-seal rounded-full !min-h-9 h-9 px-3 gap-1.5 text-xs shadow-sm"
              data-testid="button-stop-generating"
            >
              <Square className="w-3.5 h-3.5 fill-current" aria-hidden="true" />
              <span>Dừng</span>
            </button>
          ) : (
            <button type="submit" disabled={!canSend || !value.trim()} aria-label="Gửi câu hỏi" className="btn btn-primary rounded-full !min-h-9 h-9 !w-9 px-0" data-testid="button-send">
              <ArrowUp className="w-4 h-4" />
            </button>
          )}
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-1.5 px-3 pb-2 pt-1 border-t border-border/50">
        <div className="inline-flex items-center rounded-lg border border-border/70 bg-muted/50 p-0.5" role="group" aria-label="Chọn chế độ LLM">
          <button
            type="button"
            onClick={() => setMode(effectiveMode === 'off' ? 'api' : 'off')}
            aria-pressed={effectiveMode === 'off'}
            className={cn(
              'flex items-center gap-1 h-6 px-2 rounded-md text-[.7rem] transition-colors',
              effectiveMode === 'off'
                ? 'bg-paper text-foreground shadow-xs font-medium'
                : 'text-muted-foreground hover:text-foreground',
            )}
            title="Chỉ trích xuất nguyên văn từ nguồn quy chế (tắt LLM)"
            data-testid="button-toggle-ai"
          >
            <Sparkles className="w-3 h-3" aria-hidden="true" />
            <span>Trích xuất</span>
          </button>
          <button
            type="button"
            onClick={() => setMode(effectiveMode === 'api' ? 'off' : 'api')}
            aria-pressed={effectiveMode === 'api'}
            className={cn(
              'flex items-center gap-1 h-6 px-2 rounded-md text-[.7rem] transition-colors',
              effectiveMode === 'api'
                ? 'bg-paper text-seal shadow-xs font-medium'
                : 'text-muted-foreground hover:text-foreground',
            )}
            title={
              apiInfo?.ready
                ? `Cách 1 · API (${apiInfo.provider}: ${apiInfo.model})`
                : (llmConfigured === false
                  ? 'Cách 1 · API chưa cấu hình khóa'
                  : 'Cách 1 · Diễn đạt qua API')
            }
            data-testid="button-llm-mode-api"
          >
            <Cloud className="w-3 h-3" aria-hidden="true" />
            <span>API</span>
          </button>
          <button
            type="button"
            onClick={() => {
              if (localQwenState.suspended) {
                setLocalNoticeDismissed(false);
                onLocalLlmSuspendedClick?.(localQwenState.reason);
                return;
              }
              setMode(effectiveMode === 'local_qwen' ? 'off' : 'local_qwen');
            }}
            aria-pressed={!localQwenState.suspended && effectiveMode === 'local_qwen'}
            aria-disabled={localQwenState.suspended || undefined}
            className={cn(
              'flex items-center gap-1 h-6 px-2 rounded-md text-[.7rem] transition-colors',
              localQwenState.suspended
                ? 'text-muted-foreground/65 hover:text-ochre'
                : effectiveMode === 'local_qwen'
                  ? 'bg-paper text-jade shadow-xs font-medium'
                  : 'text-muted-foreground hover:text-foreground',
            )}
            title={
              localQwenState.suspended
                ? localQwenState.reason
                : qwenInfo?.ready
                  ? `Cách 2 · Local Qwen sẵn sàng (${qwenInfo.engine}: ${qwenInfo.model})`
                  : `Cách 2 · Local Qwen (${qwenInfo?.model || 'Qwen/Qwen2.5-1.5B-Instruct'})`
            }
            data-testid="button-llm-mode-local_qwen"
          >
            <Cpu className="w-3 h-3" aria-hidden="true" />
            <span>Local Qwen</span>
            {localQwenState.suspended && (
              <span className="ml-0.5 rounded bg-ochre/15 px-1 py-px text-[.6rem] font-medium text-ochre">
                Tạm ngưng
              </span>
            )}
          </button>
        </div>
        {onOpenAiExplain && (
          <button
            type="button"
            role="switch"
            aria-checked={openAiExplain}
            onClick={() => onOpenAiExplain(!openAiExplain)}
            className={cn(
              'inline-flex items-center gap-1 h-7 px-2.5 rounded-lg border text-[.7rem] font-medium transition-colors',
              openAiExplain
                ? 'border-ochre/60 bg-ochre/12 text-ochre'
                : 'border-border/70 bg-transparent text-muted-foreground hover:text-foreground hover:bg-muted/50',
            )}
            title="Cho phép AI tự diễn giải câu hỏi tùy biến ngoài quy chế (có miễn trừ trách nhiệm)"
            data-testid="button-toggle-open-ai"
          >
            <Wand2 className="w-3 h-3" aria-hidden="true" />
            <span>Diễn giải mở{openAiExplain ? ': Bật' : ''}</span>
          </button>
        )}
        <span className="flex-1" />
        {value.length > 3500 && (
          <span className="text-[.7rem] text-muted-foreground font-mono" role="status">{value.length}/{MAX}</span>
        )}
        {onToggleAutoSpeak && (
          <button
            type="button"
            role="switch"
            aria-checked={autoSpeak}
            onClick={onToggleAutoSpeak}
            title={autoSpeak ? 'Tự đọc câu trả lời: đang bật' : 'Tự đọc câu trả lời: đang tắt'}
            className={cn(
              'inline-flex items-center gap-1 h-7 px-2 rounded-lg text-[.7rem] transition-colors',
              autoSpeak ? 'bg-seal/10 text-seal font-medium' : 'text-muted-foreground hover:text-foreground hover:bg-muted/50',
            )}
            data-testid="button-toggle-autospeak"
          >
            {autoSpeak ? <Volume2 className="w-3.5 h-3.5" aria-hidden="true" /> : <VolumeX className="w-3.5 h-3.5" aria-hidden="true" />}
            <span className="hidden sm:inline">Tự đọc</span>
          </button>
        )}
        {dateOpen || refDate ? (
          <label className="inline-flex items-center gap-1 h-7 px-2 rounded-lg border border-border/70 bg-muted/40 text-[.7rem] text-muted-foreground">
            <CalendarDays className="w-3.5 h-3.5 text-foreground/70" aria-hidden="true" />
            <input type="date" value={refDate} onChange={(e) => onRefDate(e.target.value)} aria-label="Ngày hiệu lực tra cứu"
              className="bg-transparent text-foreground text-[.7rem] outline-none w-[6.9rem]" data-testid="input-ref-date" />
            <button type="button" onClick={() => { onRefDate(''); setDateOpen(false); }} aria-label="Đóng ngày hiệu lực" className="p-0.5 hover:text-foreground">
              <X className="w-3 h-3" />
            </button>
          </label>
        ) : (
          <button
            type="button"
            onClick={() => setDateOpen(true)}
            title="Chọn ngày hiệu lực văn bản"
            aria-label="Chọn ngày hiệu lực tra cứu"
            className="inline-flex items-center justify-center h-7 w-7 rounded-lg text-muted-foreground hover:text-foreground hover:bg-muted/50 transition-colors"
            data-testid="button-open-ref-date"
          >
            <CalendarDays className="w-3.5 h-3.5" aria-hidden="true" />
          </button>
        )}
      </div>
    </form>
  );
}
