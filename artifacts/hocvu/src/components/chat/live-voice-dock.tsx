import { useEffect } from 'react';
import { ArrowUp, Maximize2, Mic, MicOff, Minimize2, Pause, Play, Radio, Square, Volume2, X } from 'lucide-react';
import { useMicLevel, type LiveVoiceHandle, type LiveVoicePhase, type SpeakerHandle } from '@/hooks/use-voice';
import { citeLabel, type Answer } from '@/hooks/use-chat';
import { RATES, VOICES, type SttMode } from '@/lib/prefs';
import { formatLatency } from '@/lib/format';
import { cn } from '@/lib/utils';

const PHASE_META: Record<Exclude<LiveVoicePhase, 'off'>, { label: string; badge: string; tone: string }> = {
  listening: { label: 'Đang lắng nghe', badge: 'STT · vi-VN', tone: 'text-seal' },
  processing: { label: 'Đang truy xuất quy chế', badge: 'RAG Pipeline', tone: 'text-primary' },
  speaking: { label: 'Đang đọc câu trả lời', badge: 'TTS · Tiếng Việt', tone: 'text-jade' },
  cooldown: { label: 'Chống vọng âm loa', badge: 'Echo Guard', tone: 'text-ochre' },
  paused: { label: 'Đang tạm dừng', badge: 'Tạm nghỉ', tone: 'text-muted-foreground' },
};

function Equalizer({ active, level }: { active: boolean; level: number }) {
  const weights = [0.45, 0.8, 1, 0.72, 0.5];
  return (
    <span className="inline-flex items-center gap-[3px] h-4" aria-hidden="true">
      {weights.map((w, idx) => {
        const dynamicScale = active && level > 0.02 ? Math.max(0.25, Math.min(1, 0.25 + level * w * 1.1)) : undefined;
        return (
          <i
            key={idx}
            style={dynamicScale !== undefined ? { transform: `scaleY(${dynamicScale})` } : undefined}
            className={cn(
              'block w-[3px] h-full rounded-full bg-seal origin-center transition-transform duration-75',
              active && dynamicScale === undefined && 'animate-[wave_1s_ease-in-out_infinite]',
              !active && 'scale-y-[.28] opacity-45',
            )}
          />
        );
      })}
    </span>
  );
}

interface DockProps {
  live: LiveVoiceHandle;
  speaker: SpeakerHandle;
  voice: string;
  rate: string;
  sttMode?: SttMode;
  serverSttAvailable?: boolean;
  stageOpen?: boolean;
  onVoice: (v: string) => void;
  onRate: (r: string) => void;
  onSttMode?: (m: SttMode) => void;
  onExpand: () => void;
  onStopProcessing?: () => void;
}

export function LiveVoiceDock({
  live, speaker, voice, rate, sttMode = 'auto', serverSttAvailable = false, stageOpen = false,
  onVoice, onRate, onSttMode, onExpand, onStopProcessing,
}: DockProps) {
  const desktopMicLevel = useMicLevel(!stageOpen && live.active && live.activeEngine === 'browser' && live.phase !== 'paused');
  const micLevel = live.activeEngine === 'server' ? live.micLevel : desktopMicLevel;
  if (!live.active || live.phase === 'off') return null;
  const meta = PHASE_META[live.phase];
  const sttBadge = live.activeEngine === 'server' ? 'Server AI · Mọi máy' : meta.badge;

  return (
    <div
      className="live-dock mb-2.5 paper border-seal/40 bg-paper/95 shadow-md overflow-hidden"
      role="region"
      aria-label="Hội thoại giọng nói rảnh tay"
      data-testid="panel-live-dock"
    >
      <div className="flex flex-wrap items-center gap-2.5 px-3.5 py-2.5 border-b border-border/70 bg-seal/[0.04]">
        <span className="inline-flex items-center gap-1.5 rounded-full bg-seal/12 text-seal px-2.5 py-0.5 text-[.7rem] font-semibold">
          <Radio className="w-3 h-3 animate-pulse" aria-hidden="true" />
          LIVE
        </span>
        <Equalizer active={live.phase === 'listening' || live.phase === 'speaking'} level={live.phase === 'listening' ? micLevel : 0} />
        <div className="flex-1 min-w-[10rem]">
          <p className={cn('text-xs font-semibold leading-tight', meta.tone)} data-testid="text-live-phase">
            {meta.label}
            <span className="ml-2 font-mono text-[.65rem] font-normal text-muted-foreground">{sttBadge}</span>
          </p>
          <p className="text-[.72rem] text-muted-foreground truncate mt-0.5" data-testid="text-live-status">
            {live.interimText ? `“${live.interimText}”` : live.statusNote}
          </p>
        </div>

        <div className="flex items-center gap-1">
          {live.phase === 'listening' && (live.interimText || live.activeEngine === 'server') && (
            <button type="button" className="btn btn-primary btn-sm !min-h-7 !px-2.5 text-xs" onClick={live.submitNow} data-testid="button-live-send-now">
              <ArrowUp className="w-3.5 h-3.5" /> Gửi ngay
            </button>
          )}
          {live.phase === 'processing' && onStopProcessing && (
            <button type="button" className="btn btn-outline btn-sm !min-h-7 !px-2.5 text-xs text-seal border-seal/40" onClick={onStopProcessing} data-testid="button-live-stop-processing">
              <Square className="w-3 h-3 fill-current" /> Dừng diễn giải
            </button>
          )}
          {live.phase === 'speaking' && (
            <button type="button" className="btn btn-outline btn-sm !min-h-7 !px-2.5 text-xs" onClick={live.bargeIn} data-testid="button-live-barge-in">
              <Mic className="w-3.5 h-3.5 text-seal" /> Ngắt lời
            </button>
          )}
          <button
            type="button"
            className="btn btn-outline btn-sm !min-h-7 !px-2.5 text-xs"
            onClick={live.togglePause}
            data-testid="button-live-pause"
          >
            {live.phase === 'paused' ? <><Play className="w-3.5 h-3.5 text-jade" /> Tiếp tục</> : <><Pause className="w-3.5 h-3.5" /> Tạm dừng</>}
          </button>
          <button
            type="button"
            className="btn btn-ghost btn-sm !min-h-7 !px-2 text-xs"
            onClick={onExpand}
            title="Mở sân khấu hội thoại giọng nói toàn màn hình"
            data-testid="button-live-expand"
          >
            <Maximize2 className="w-3.5 h-3.5" /> <span className="hidden sm:inline">Sân khấu</span>
          </button>
          <button
            type="button"
            className="btn btn-danger-ghost btn-sm !min-h-7 !px-2 text-xs"
            onClick={live.stopLive}
            data-testid="button-live-stop"
          >
            <Square className="w-3.5 h-3.5" /> Tắt
          </button>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5 px-3.5 py-2 text-[.72rem] text-muted-foreground">
        <span className="font-mono">Lượt thoại: {live.turnsCount}</span>
        <span className="hidden sm:inline">·</span>
        <label className="inline-flex items-center gap-1.5">
          <Volume2 className="w-3.5 h-3.5 text-seal" aria-hidden="true" />
          <select
            aria-label="Chọn giọng đọc Live"
            value={voice}
            onChange={(e) => onVoice(e.target.value)}
            className="bg-transparent text-foreground font-medium outline-none cursor-pointer"
          >
            {VOICES.map((v) => <option key={v.id} value={v.id}>{v.label}</option>)}
          </select>
        </label>
        <label className="inline-flex items-center gap-1">
          <span>Tốc độ</span>
          <select
            aria-label="Chọn tốc độ đọc Live"
            value={rate}
            onChange={(e) => onRate(e.target.value)}
            className="bg-transparent text-foreground font-medium outline-none cursor-pointer"
          >
            {RATES.map((r) => <option key={r.id} value={r.id}>{r.label}</option>)}
          </select>
        </label>
        {onSttMode && serverSttAvailable && (
          <label className="inline-flex items-center gap-1">
            <span>Nghe:</span>
            <select
              aria-label="Chọn bộ nhận dạng giọng nói"
              value={sttMode}
              onChange={(e) => onSttMode(e.target.value as SttMode)}
              className="bg-transparent text-foreground font-medium outline-none cursor-pointer"
              data-testid="select-live-stt-mode"
            >
              <option value="auto">Tự động</option>
              <option value="server">Server AI (Mọi máy / iOS)</option>
              <option value="browser">Trình duyệt</option>
            </select>
          </label>
        )}
        {speaker.phase === 'playing' && speaker.progress > 0 && (
          <div className="ml-auto flex items-center gap-2 min-w-[7rem]">
            <div className="h-1.5 flex-1 rounded-full bg-border overflow-hidden">
              <div className="h-full bg-seal transition-[width] duration-150" style={{ width: `${Math.round(speaker.progress * 100)}%` }} />
            </div>
            <span className="font-mono text-[.66rem]">{Math.round(speaker.progress * 100)}%</span>
          </div>
        )}
      </div>
    </div>
  );
}

interface StageModalProps {
  open: boolean;
  onClose: () => void;
  live: LiveVoiceHandle;
  speaker: SpeakerHandle;
  latestQuestion?: string;
  latestAnswer?: Answer;
  voice: string;
  rate: string;
  sttMode?: SttMode;
  serverSttAvailable?: boolean;
  onVoice: (v: string) => void;
  onRate: (r: string) => void;
  onSttMode?: (m: SttMode) => void;
  onStopProcessing?: () => void;
}

export function VoiceStageModal({
  open, onClose, live, speaker, latestQuestion, latestAnswer, voice, rate,
  sttMode = 'auto', serverSttAvailable = false, onVoice, onRate, onSttMode, onStopProcessing,
}: StageModalProps) {
  const desktopMicLevel = useMicLevel(open && live.active && live.activeEngine === 'browser' && live.phase !== 'paused');
  const micLevel = live.activeEngine === 'server' ? live.micLevel : desktopMicLevel;

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') { e.preventDefault(); onClose(); }
      else if (e.code === 'Space' && !((e.target as HTMLElement)?.matches('button, select, input, textarea'))) {
        e.preventDefault();
        if (live.phase === 'speaking') live.bargeIn();
        else if (live.active) live.togglePause();
        else live.startLive();
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [live, onClose, open]);

  if (!open) return null;

  const meta = live.phase === 'off'
    ? { label: 'Sẵn sàng hội thoại giọng nói', badge: 'Nhấn micro để bắt đầu', tone: 'text-sidebar-foreground' }
    : PHASE_META[live.phase];

  const orbScale = live.phase === 'listening' ? 1 + micLevel * 0.22 : live.phase === 'speaking' ? 1.06 : 1;

  return (
    <div
      className="fixed inset-0 z-50 flex flex-col voice-stage text-sidebar-accent-foreground p-4 sm:p-8 overflow-y-auto"
      role="dialog"
      aria-modal="true"
      aria-label="Sân khấu trợ lý giọng nói HocVu AI"
      data-testid="modal-voice-stage"
    >
      <header className="flex items-center justify-between max-w-4xl w-full mx-auto">
        <div className="flex items-center gap-2.5">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-white/10 border border-white/15 px-3 py-1 text-xs font-mono uppercase tracking-wider">
            <Radio className={cn('w-3.5 h-3.5 text-[hsl(var(--sidebar-primary))]', live.active && 'animate-pulse')} aria-hidden="true" />
            HocVu Voice Stage
          </span>
          <span className="hidden sm:inline text-xs text-sidebar-foreground/65 font-mono">
            STT → RAG → Citation → TTS
          </span>
        </div>
        <div className="flex items-center gap-2">
          <button type="button" onClick={onClose} className="btn btn-sm bg-white/10 text-white hover:bg-white/20" data-testid="button-minimize-stage">
            <Minimize2 className="w-4 h-4" /> Thu gọn
          </button>
          <button type="button" onClick={() => { live.stopLive(); onClose(); }} className="btn btn-sm bg-white/10 text-white hover:bg-white/20" aria-label="Đóng và tắt Live">
            <X className="w-4 h-4" />
          </button>
        </div>
      </header>

      <div className="flex-1 flex flex-col items-center justify-center max-w-3xl w-full mx-auto py-8 gap-6 text-center">
        <div className="space-y-1">
          <p className="font-mono text-xs uppercase tracking-[.16em] text-sidebar-foreground/65">{meta.badge}</p>
          <h2 className="font-serif text-3xl sm:text-4xl font-medium">{meta.label}</h2>
        </div>

        <button
          type="button"
          onClick={() => {
            if (!live.active) live.startLive();
            else if (live.phase === 'speaking') live.bargeIn();
            else if (live.phase === 'listening' && (live.interimText || live.activeEngine === 'server')) live.submitNow();
            else live.togglePause();
          }}
          style={{ transform: `scale(${orbScale})` }}
          className={cn(
            'voice-modal-orb transition-transform duration-150',
            live.phase === 'listening' && 'is-listening',
            live.phase === 'speaking' && 'is-speaking',
            live.phase === 'processing' && 'is-processing',
          )}
          aria-label={
            live.phase === 'speaking'
              ? 'Ngắt lời và nói câu tiếp theo'
              : live.phase === 'listening' && live.activeEngine === 'server'
                ? 'Chạm để gửi câu hỏi ngay'
                : live.active
                  ? 'Tạm dừng hoặc tiếp tục nghe'
                  : 'Bắt đầu hội thoại Live'
          }
          data-testid="button-stage-orb"
        >
          {live.phase === 'paused' ? <MicOff className="w-11 h-11" /> : live.phase === 'speaking' ? <Volume2 className="w-11 h-11" /> : <Mic className="w-11 h-11" />}
        </button>

        <div className="min-h-[3.5rem] max-w-2xl px-4">
          {live.interimText ? (
            <p className="font-serif text-xl sm:text-2xl text-white leading-snug">“{live.interimText}”</p>
          ) : (
            <p className="text-sm text-sidebar-foreground/75">{live.statusNote || 'Bấm nút micro giữa màn hình để bắt đầu trò chuyện rảnh tay.'}</p>
          )}
          {live.error && <p className="mt-2 text-xs text-amber-300" role="alert">{live.error}</p>}
        </div>

        {latestAnswer && (
          <div className="w-full text-left rounded-xl bg-white/[0.07] border border-white/15 p-5 backdrop-blur-sm space-y-3">
            {latestQuestion && (
              <p className="text-xs text-sidebar-foreground/70">
                <span className="font-mono uppercase tracking-wider mr-2">Bạn hỏi:</span>
                {latestQuestion}
              </p>
            )}
            <p className="text-sm sm:text-[.96rem] leading-relaxed text-white/95 line-clamp-5 whitespace-pre-line">
              {latestAnswer.text}
            </p>
            <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-white/10 text-xs text-sidebar-foreground/75">
              {latestAnswer.references.slice(0, 2).map((ref, i) => (
                <span key={i} className="inline-flex items-center gap-1.5 rounded bg-white/10 px-2 py-0.5 font-mono text-[.7rem]">
                  [{i + 1}] {citeLabel(ref)} · {ref.rid}
                </span>
              ))}
              {latestAnswer.timing?.total_ms !== undefined && (
                <span className="ml-auto font-mono text-[.7rem] opacity-80">
                  RAG {formatLatency(latestAnswer.timing.total_ms)}
                </span>
              )}
            </div>
          </div>
        )}
      </div>

      <footer className="max-w-3xl w-full mx-auto flex flex-wrap items-center justify-between gap-3 border-t border-white/15 pt-4 text-xs text-sidebar-foreground/80">
        <div className="flex flex-wrap items-center gap-3">
          <label className="inline-flex items-center gap-1.5">
            <span>Giọng:</span>
            <select
              value={voice}
              onChange={(e) => onVoice(e.target.value)}
              className="rounded bg-white/10 border border-white/15 px-2 py-1 text-white outline-none"
            >
              {VOICES.map((v) => <option key={v.id} value={v.id} className="text-slate-900">{v.label}</option>)}
            </select>
          </label>
          <label className="inline-flex items-center gap-1.5">
            <span>Tốc độ:</span>
            <select
              value={rate}
              onChange={(e) => onRate(e.target.value)}
              className="rounded bg-white/10 border border-white/15 px-2 py-1 text-white outline-none"
            >
              {RATES.map((r) => <option key={r.id} value={r.id} className="text-slate-900">{r.label}</option>)}
            </select>
          </label>
          {onSttMode && serverSttAvailable && (
            <label className="inline-flex items-center gap-1.5">
              <span>Nhận dạng:</span>
              <select
                value={sttMode}
                onChange={(e) => onSttMode(e.target.value as SttMode)}
                className="rounded bg-white/10 border border-white/15 px-2 py-1 text-white outline-none"
                data-testid="select-stage-stt-mode"
              >
                <option value="auto" className="text-slate-900">Tự động</option>
                <option value="server" className="text-slate-900">Server AI (iOS/Mọi máy)</option>
                <option value="browser" className="text-slate-900">Trình duyệt</option>
              </select>
            </label>
          )}
          <span className="hidden sm:inline opacity-65">Phím tắt: Space ngắt/tạm dừng · Esc thu gọn</span>
        </div>
        <div className="flex items-center gap-2">
          {live.phase === 'listening' && (live.interimText || live.activeEngine === 'server') && (
            <button type="button" onClick={live.submitNow} className="btn btn-sm btn-seal" data-testid="button-stage-send-now">
              <ArrowUp className="w-3.5 h-3.5" /> Gửi ngay
            </button>
          )}
          {live.phase === 'processing' && onStopProcessing && (
            <button type="button" className="btn btn-sm btn-seal" onClick={onStopProcessing} data-testid="button-stage-stop-processing">
              <Square className="w-3.5 h-3.5 fill-current" /> Dừng diễn giải
            </button>
          )}
          {live.phase === 'speaking' && (
            <button type="button" onClick={live.bargeIn} className="btn btn-sm btn-seal">
              <Mic className="w-3.5 h-3.5" /> Ngắt lời để hỏi tiếp
            </button>
          )}
          {live.active ? (
            <button type="button" onClick={() => { live.stopLive(); onClose(); }} className="btn btn-sm bg-white/15 text-white hover:bg-white/25">
              <Square className="w-3.5 h-3.5" /> Kết thúc phiên thoại
            </button>
          ) : (
            <button type="button" onClick={live.startLive} className="btn btn-sm btn-seal">
              <Mic className="w-3.5 h-3.5" /> Bắt đầu nói
            </button>
          )}
        </div>
        {speaker.phase === 'playing' && speaker.source === 'browser' && (
          <p className="w-full text-[.7rem] text-amber-200/80">Đang phát bằng giọng tiếng Việt của trình duyệt (máy chủ Edge-TTS tạm thời không phản hồi).</p>
        )}
      </footer>
    </div>
  );
}
