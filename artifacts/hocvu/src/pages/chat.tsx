import { useCallback, useEffect, useRef, useState } from 'react';
import { useLocation, useSearch } from 'wouter';
import { AnimatePresence, motion } from 'framer-motion';
import {
  AlertTriangle, Download, FileCode2, FileText, History, Loader2,
  PanelLeftOpen, PanelRightClose, PanelRightOpen,
  Printer, Radio, RotateCw, Square, Trash2,
} from 'lucide-react';
import { useSidebar } from '@/components/app-shell';
import { Sheet, SheetContent, SheetDescription, SheetTitle } from '@/components/ui/sheet';
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from '@/components/ui/dropdown-menu';
import { AnswerCard } from '@/components/chat/answer-card';
import { Composer } from '@/components/chat/composer';
import { ConversationList } from '@/components/chat/conversation-list';
import { LiveVoiceDock, VoiceStageModal } from '@/components/chat/live-voice-dock';
import { Welcome } from '@/components/chat/welcome';
import { ConfirmDialog } from '@/components/confirm-dialog';
import { NoticeBar } from '@/components/states';
import { answerSpeech, exportMarkdown, exportTranscript, useChat, useConversations } from '@/hooks/use-chat';
import { useHealth } from '@/hooks/use-public';
import { useLiveVoice, useSpeaker } from '@/hooks/use-voice';
import { useToast } from '@/hooks/use-toast';
import { usePrefs } from '@/lib/prefs';
import { getLocalQwenSuspension } from '@/lib/llm';
import { downloadBlob, todayISO } from '@/lib/format';
import { cn } from '@/lib/utils';

const DISCLAIMER = 'Trích dẫn từ kho văn bản chính thức Trường Đại học Hải Phòng. Hãy đối chiếu bản gốc có dấu đỏ trước khi quyết định.';

const CONVERSATIONS_STORAGE_KEY = 'hv_conversations_open';

function loadConversationsOpen(): boolean {
  try {
    return localStorage.getItem(CONVERSATIONS_STORAGE_KEY) !== 'false';
  } catch {
    return true;
  }
}

export default function ChatPage() {
  const chat = useChat();
  const health = useHealth();
  const prefs = usePrefs();
  const sidebar = useSidebar();
  const { toast } = useToast();
  const speaker = useSpeaker(prefs.voice, prefs.rate);
  const conversations = useConversations();
  const [draft, setDraft] = useState('');
  const [refDate, setRefDate] = useState('');
  const [listOpen, setListOpen] = useState(false);
  const [rightOpen, setRightOpen] = useState<boolean>(loadConversationsOpen);
  const [stageOpen, setStageOpen] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);

  const toggleRightPanel = useCallback(() => {
    setRightOpen((prev) => {
      const next = !prev;
      try { localStorage.setItem(CONVERSATIONS_STORAGE_KEY, String(next)); } catch { /* ignore */ }
      return next;
    });
  }, []);
  const bottom = useRef<HTMLDivElement>(null);
  const search = useSearch();
  const [, navigate] = useLocation();

  // Prefill from /?q=... (used by the Library page), then clean the URL.
  useEffect(() => {
    const q = new URLSearchParams(search).get('q');
    if (q) { setDraft(q.slice(0, 4000)); navigate('/', { replace: true }); }
  }, [search, navigate]);

  useEffect(() => { bottom.current?.scrollIntoView({ behavior: 'smooth', block: 'end' }); }, [chat.turns.length, chat.sending]);

  // The composer stays on screen, so anything scrolled into view must stop
  // above it instead of underneath (new answers, cited sources).
  const composerDock = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const dock = composerDock.current;
    const root = document.documentElement;
    if (!dock) return;
    const apply = () => { root.style.scrollPaddingBottom = `${Math.ceil(dock.getBoundingClientRect().height) + 12}px`; };
    apply();
    const observer = typeof ResizeObserver === 'undefined' ? null : new ResizeObserver(apply);
    observer?.observe(dock);
    return () => { observer?.disconnect(); root.style.scrollPaddingBottom = ''; };
  }, []);

  const refDateRef = useRef(refDate);
  refDateRef.current = refDate;
  const aiRef = useRef(prefs.aiEnabled);
  aiRef.current = prefs.aiEnabled;
  const llmModeRef = useRef(prefs.llmMode);
  llmModeRef.current = prefs.llmMode;
  const openAiRef = useRef(prefs.openAiExplain);
  openAiRef.current = prefs.openAiExplain;
  const chatAskRef = useRef(chat.ask);
  chatAskRef.current = chat.ask;

  const handleLiveTurn = useCallback(async (text: string) => {
    const res = await chatAskRef.current(text, {
      refDate: refDateRef.current,
      useAi: aiRef.current,
      llmMode: llmModeRef.current,
      allowOpenAi: openAiRef.current,
    });
    if (!res.ok) return { ok: false as const };
    return { ok: true as const, speech: answerSpeech(res.answer) };
  }, []);

  const serverSttAvailable = Boolean(health.data?.stt_available);
  const live = useLiveVoice({
    canSend: chat.canSend,
    sttPostProcess: prefs.sttPostProcess,
    echoGuard: prefs.echoGuard,
    speaker,
    serverSttAvailable,
    sttMode: prefs.sttMode,
    onTurn: handleLiveTurn,
  });

  // Stop audio and live voice when switching conversation.
  const stopAudioRef = useRef(speaker.stop);
  stopAudioRef.current = speaker.stop;
  const stopLiveRef = useRef(live.stopLive);
  stopLiveRef.current = live.stopLive;
  useEffect(() => { stopLiveRef.current(); stopAudioRef.current(); }, [chat.sessionId]);

  const speakerError = speaker.error;
  const clearSpeakerError = speaker.clearError;
  useEffect(() => {
    if (speakerError) { toast({ title: 'Không phát được giọng đọc', description: speakerError }); clearSpeakerError(); }
  }, [speakerError, clearSpeakerError, toast]);

  const liveError = live.error;
  const clearLiveError = live.clearError;
  useEffect(() => {
    if (liveError) { toast({ title: 'Hội thoại giọng nói', description: liveError }); clearLiveError(); }
  }, [liveError, clearLiveError, toast]);

  // Read prefs at resolve time, not at send time, so disabling auto-read mid-flight is honored.
  const autoRef = useRef(prefs.autoSpeak);
  autoRef.current = prefs.autoSpeak;
  const [voiceRequest, setVoiceRequest] = useState(0);
  const micSupported = live.supported;
  const toggleAuto = () => {
    const next = !prefs.autoSpeak;
    if (next) speaker.unlock?.();
    if (!next) speaker.stop();
    prefs.set('autoSpeak', next);
  };

  const stopGenerating = useCallback(() => {
    chat.stopAsk();
    speaker.stop();
  }, [chat, speaker]);

  const toggleLive = () => {
    if (live.active) {
      chat.stopAsk();
      live.stopLive();
      setStageOpen(false);
    } else {
      speaker.unlock?.();
      live.startLive();
      if (live.isMobile) setStageOpen(true);
    }
  };

  const startLiveStage = () => {
    if (!live.active) live.startLive();
    setStageOpen(true);
  };

  const localQwenState = getLocalQwenSuspension(health.data?.llm_modes);
  useEffect(() => {
    if (localQwenState.suspended && prefs.llmMode === 'local_qwen') {
      const apiReady = health.data?.llm_modes?.modes?.api?.ready;
      prefs.set('llmMode', apiReady ? 'api' : 'off');
      toast({
        title: 'Tạm ngưng LLM Local trên bản Cloud',
        description: apiReady
          ? 'Đã tự động chuyển sang chế độ API (Cloud). Bạn cũng có thể chọn chế độ Trích xuất.'
          : localQwenState.reason,
      });
    }
  }, [localQwenState.suspended, localQwenState.reason, prefs.llmMode, health.data?.llm_modes?.modes?.api?.ready]);

  const toggleOpenAi = (next: boolean) => {
    prefs.set('openAiExplain', next);
    if (next) {
      if (prefs.llmMode === 'off') {
        const apiReady = health.data?.llm_modes?.modes?.api?.ready;
        const qwenReady = health.data?.llm_modes?.modes?.local_qwen?.ready && !localQwenState.suspended;
        if (apiReady) prefs.set('llmMode', 'api');
        else if (qwenReady) prefs.set('llmMode', 'local_qwen');
      }
      toast({
        title: 'Miễn trừ trách nhiệm · Đã bật AI diễn giải mở',
        description: 'Với câu hỏi tùy biến ngoài quy chế, AI sẽ tự diễn giải tham khảo và không thay thế quy định chính thức của Trường ĐH Hải Phòng.',
      });
    }
  };

  const send = async (text: string) => {
    if (!chat.canSend || !text.trim()) return;
    if (live.active) live.stopLive();
    speaker.stop();
    setDraft('');
    const res = await chat.ask(text, {
      refDate,
      useAi: prefs.aiEnabled,
      llmMode: prefs.llmMode,
      allowOpenAi: prefs.openAiExplain,
    });
    if (!res.ok && res.restoreText) setDraft(res.restoreText);
    if (res.ok && autoRef.current) speaker.speak(`auto-${Date.now()}`, answerSpeech(res.answer));
  };

  const current = conversations.data?.find((c) => c.session_id === chat.sessionId);
  const doneTurns = chat.turns.filter((t) => t.status === 'done');
  const latestDone = doneTurns[doneTurns.length - 1];
  const blockedReason = chat.restore.state === 'loading' ? 'Đang khôi phục hội thoại, vui lòng chờ…'
    : chat.restore.state === 'failed' ? 'Chưa khôi phục được hội thoại nên tạm khóa gửi câu hỏi.'
    : chat.deleting ? 'Đang xóa lịch sử…' : null;

  const exportChatTxt = () => {
    if (!doneTurns.length) return;
    downloadBlob(new Blob([exportTranscript(chat.turns)], { type: 'text/plain;charset=utf-8' }), `hocvu-ai-${todayISO()}.txt`);
    toast({ title: 'Đã tải tệp hội thoại (.txt)', description: 'Tệp văn bản gồm câu hỏi, kết luận và nguồn trích dẫn.' });
  };
  const exportChatMd = () => {
    if (!doneTurns.length) return;
    downloadBlob(new Blob([exportMarkdown(chat.turns)], { type: 'text/markdown;charset=utf-8' }), `hocvu-ai-${todayISO()}.md`);
    toast({ title: 'Đã tải biên bản Markdown (.md)', description: 'Có thể mở trực tiếp trong báo cáo hoặc trình xem Markdown.' });
  };
  const printChat = () => {
    if (!doneTurns.length) return;
    window.print();
  };

  const openConversation = (id: string) => {
    setListOpen(false);
    if (id === chat.sessionId && chat.restore.state !== 'failed') return;
    setDraft('');
    void chat.open(id);
  };
  const newChat = () => { setListOpen(false); setDraft(''); chat.newChat(); };

  const list = <ConversationList currentId={chat.sessionId} onOpen={openConversation} onNew={newChat} disabled={chat.deleting} />;
  let answerIndex = 0;

  return (
    <div className={cn('min-h-[calc(100dvh-3.5rem)] md:min-h-[100dvh]', rightOpen ? 'lg:grid lg:grid-cols-[1fr_256px]' : 'lg:grid lg:grid-cols-[1fr]')}>
      <section className="flex flex-col min-h-[calc(100dvh-3.5rem)] md:min-h-[100dvh] min-w-0">
        <div className="sticky top-14 md:top-0 z-20 flex items-center gap-2 px-4 sm:px-8 h-14 border-b border-border bg-background/90 backdrop-blur print:hidden">
          {sidebar.collapsed && (
            <button
              type="button"
              className="hidden md:inline-flex btn btn-ghost btn-icon btn-sm -ml-2"
              onClick={() => sidebar.setCollapsed(false)}
              aria-label="Hiện thanh điều hướng"
              title="Hiện thanh điều hướng (Ctrl+B)"
              data-testid="button-expand-sidebar"
            >
              <PanelLeftOpen className="w-4 h-4" />
            </button>
          )}
          <h1 className="flex-1 min-w-0 truncate font-serif text-lg" data-testid="text-conversation-title">
            {current?.title || (chat.restore.state === 'loading' ? 'Đang mở hội thoại…' : 'Phiên tra cứu mới')}
          </h1>
          {micSupported && (
            <button
              type="button"
              onClick={live.active ? () => setStageOpen(true) : startLiveStage}
              disabled={!live.active && !chat.canSend}
              className={cn(
                'btn btn-sm rounded-full',
                live.active ? 'btn-seal' : 'btn-outline',
              )}
              data-testid="button-header-live"
            >
              <Radio className={cn('w-3.5 h-3.5', live.active && 'animate-pulse')} />
              <span className="hidden sm:inline">{live.active ? 'Sân khấu Live' : 'Hội thoại Live'}</span>
            </button>
          )}
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <button type="button" className="btn btn-ghost btn-sm" disabled={!doneTurns.length || chat.deleting} data-testid="button-export">
                <Download /> <span className="hidden sm:inline">Xuất</span>
              </button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end">
              <DropdownMenuItem onClick={exportChatTxt}><FileText className="w-4 h-4 mr-2" /> Tải văn bản (.txt)</DropdownMenuItem>
              <DropdownMenuItem onClick={exportChatMd}><FileCode2 className="w-4 h-4 mr-2" /> Tải Markdown (.md)</DropdownMenuItem>
              <DropdownMenuItem onClick={printChat}><Printer className="w-4 h-4 mr-2" /> In / Lưu PDF</DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
          <button type="button" className="btn btn-danger-ghost btn-sm" onClick={() => setConfirmDelete(true)}
            disabled={chat.sending || chat.deleting || chat.restore.state === 'loading'} data-testid="button-delete-history">
            <Trash2 /> <span className="hidden sm:inline">Xóa lịch sử</span>
          </button>
          <button
            type="button"
            className="btn btn-ghost btn-sm lg:hidden -mr-2"
            onClick={() => setListOpen(true)}
            aria-label="Mở hội thoại đã lưu"
            data-testid="button-open-conversations"
          >
            <History /> <span className="hidden sm:inline">Hội thoại</span>
          </button>
          <button
            type="button"
            className={cn(
              'hidden lg:inline-flex btn btn-sm -mr-2',
              rightOpen ? 'btn-ghost text-foreground' : 'btn-outline',
            )}
            onClick={toggleRightPanel}
            aria-pressed={rightOpen}
            aria-label={rightOpen ? 'Ẩn hội thoại đã lưu' : 'Hiện hội thoại đã lưu'}
            title={rightOpen ? 'Ẩn hộp thoại đã lưu' : 'Hiện hộp thoại đã lưu'}
            data-testid="button-toggle-conversations"
          >
            {rightOpen ? <PanelRightClose className="w-4 h-4" /> : <PanelRightOpen className="w-4 h-4" />}
            <span className="hidden xl:inline">Hội thoại</span>
          </button>
        </div>

        <div className="flex-1 px-4 sm:px-8">
          <div className="max-w-[48rem] mx-auto py-6 pb-10 space-y-6" aria-live="polite">
            {chat.notice && <NoticeBar tone={chat.notice.tone} onClose={() => chat.setNotice(null)}>{chat.notice.text}</NoticeBar>}

            {chat.restore.state === 'loading' && (
              <div className="space-y-5 pt-4" aria-label="Đang khôi phục hội thoại">
                {[0, 1].map((i) => (
                  <div key={i} className="space-y-3">
                    <div className="ml-auto h-10 w-2/3 rounded-md bg-muted animate-pulse" />
                    <div className="h-40 rounded-md bg-muted/70 animate-pulse" />
                  </div>
                ))}
              </div>
            )}

            {chat.restore.state === 'failed' && (
              <div role="alert" className="paper margin-line pl-5 pr-4 py-4">
                <div className="flex gap-3">
                  <AlertTriangle className="w-5 h-5 text-seal shrink-0 mt-0.5" aria-hidden="true" />
                  <div className="flex-1">
                    <p className="font-medium">Chưa khôi phục được hội thoại</p>
                    <p className="text-sm text-muted-foreground mt-0.5">{chat.restore.error} Để tránh trả lời thiếu ngữ cảnh, việc gửi câu hỏi đang tạm khóa.</p>
                    <div className="flex flex-wrap gap-2 mt-3">
                      <button type="button" className="btn btn-outline btn-sm" onClick={chat.retryRestore} data-testid="button-retry-restore"><RotateCw /> Thử lại</button>
                      <button type="button" className="btn btn-ghost btn-sm" onClick={newChat} data-testid="button-restore-new">Mở hội thoại mới</button>
                    </div>
                  </div>
                </div>
              </div>
            )}

            {chat.restore.state !== 'loading' && chat.turns.length === 0 && (
              <Welcome
                onAsk={send}
                disabled={!chat.canSend}
                onVoice={() => setVoiceRequest((n) => n + 1)}
                onLive={startLiveStage}
                micSupported={micSupported}
              />
            )}

            <AnimatePresence initial={false}>
              {chat.turns.map((t) => {
                if (t.status === 'done') answerIndex += 1;
                const idx = answerIndex;
                return (
                  <motion.article key={t.key} layout="position" initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} transition={{ duration: 0.28 }} className="space-y-3">
                    <div className="flex justify-end">
                      <div className="max-w-[82%] rounded-2xl rounded-br-sm bg-primary shadow-sm text-primary-foreground px-4 py-3 whitespace-pre-wrap break-words text-[.95rem] leading-relaxed">
                        {t.question}
                      </div>
                    </div>
                    {t.status === 'pending' && (
                      <div className="paper border-l-[3px] border-l-primary/50 px-5 py-4 flex items-center justify-between gap-3 text-sm text-muted-foreground shadow-sm" role="status" data-testid={`status-pending-${t.key}`}>
                        <div className="flex items-center gap-3 min-w-0">
                          <span className="dots flex gap-1 shrink-0" aria-hidden="true"><span /><span /><span /></span>
                          <span className="truncate">
                            {prefs.openAiExplain || prefs.llmMode !== 'off'
                              ? 'Đang truy xuất và diễn giải câu trả lời…'
                              : 'Đang truy xuất điều khoản và soạn câu trả lời…'}
                          </span>
                        </div>
                        <button
                          type="button"
                          onClick={stopGenerating}
                          className="btn btn-outline btn-sm shrink-0 !min-h-8 text-seal border-seal/35 hover:bg-seal/10"
                          aria-label="Dừng diễn giải"
                          data-testid={`button-stop-${t.key}`}
                        >
                          <Square className="w-3 h-3 fill-current" aria-hidden="true" />
                          <span>Dừng</span>
                        </button>
                      </div>
                    )}
                    {t.status === 'cancelled' && (
                      <div role="status" className="paper border-l-[3px] border-l-border px-5 py-3.5 text-sm shadow-sm" data-testid={`status-cancelled-${t.key}`}>
                        <p className="font-medium text-foreground">Đã dừng diễn giải</p>
                        <p className="text-muted-foreground text-xs mt-0.5">Yêu cầu đã được dừng theo lựa chọn của bạn.</p>
                        <div className="flex flex-wrap gap-2 mt-2.5">
                          <button type="button" className="btn btn-outline btn-sm" disabled={!chat.canSend}
                            onClick={() => { chat.dismissTurn(t.key); void send(t.question); }} data-testid={`button-retry-cancelled-${t.key}`}><RotateCw /> Gửi lại</button>
                          <button type="button" className="btn btn-ghost btn-sm"
                            onClick={() => { chat.dismissTurn(t.key); setDraft(t.question); document.getElementById('composer')?.focus(); }} data-testid={`button-edit-cancelled-${t.key}`}>Sửa câu hỏi</button>
                          <button type="button" className="btn btn-ghost btn-sm" onClick={() => chat.dismissTurn(t.key)} data-testid={`button-dismiss-cancelled-${t.key}`}>Bỏ qua</button>
                        </div>
                      </div>
                    )}
                    {t.status === 'error' && (
                      <div role="alert" className="paper border-destructive/40 px-5 py-3.5 text-sm">
                        <p className="font-medium text-destructive">Chưa nhận được câu trả lời</p>
                        <p className="text-muted-foreground mt-0.5">{t.error}</p>
                        <div className="flex gap-2 mt-2.5">
                          <button type="button" className="btn btn-outline btn-sm" disabled={!chat.canSend}
                            onClick={() => { chat.dismissTurn(t.key); void send(t.question); }} data-testid={`button-retry-${t.key}`}><RotateCw /> Gửi lại</button>
                          <button type="button" className="btn btn-ghost btn-sm" onClick={() => chat.dismissTurn(t.key)} data-testid={`button-dismiss-${t.key}`}>Bỏ qua</button>
                        </div>
                      </div>
                    )}
                    {t.status === 'done' && t.answer && (
                      <AnswerCard
                        answer={t.answer} question={t.question} index={idx} turnKey={t.key} onFollowUp={send} followUpDisabled={!chat.canSend}
                        speaker={speaker} speechText={answerSpeech(t.answer)}
                        onCopied={(ok) => toast(ok ? { title: 'Đã sao chép', description: 'Nội dung đã nằm trong bộ nhớ tạm.' } : { title: 'Không sao chép được', description: 'Trình duyệt chặn quyền truy cập bộ nhớ tạm.' })}
                      />
                    )}
                  </motion.article>
                );
              })}
            </AnimatePresence>
            <div ref={bottom} />
          </div>
        </div>

        <div ref={composerDock} className={cn('bottom-0 z-10 px-4 sm:px-8 pb-2.5 sm:pb-3 pt-3 bg-gradient-to-t from-background via-background/95 to-background/0 print:hidden',
          chat.turns.length > 0 ? 'sticky' : 'relative sm:sticky')}>
          <div className="max-w-[48rem] mx-auto">
            <LiveVoiceDock
              live={live}
              speaker={speaker}
              voice={prefs.voice}
              rate={prefs.rate}
              sttMode={prefs.sttMode}
              serverSttAvailable={serverSttAvailable}
              stageOpen={stageOpen}
              onVoice={(v) => prefs.set('voice', v)}
              onRate={(r) => prefs.set('rate', r)}
              onSttMode={(m) => prefs.set('sttMode', m)}
              onExpand={() => setStageOpen(true)}
              onStopProcessing={stopGenerating}
            />
            {!live.active && speaker.phase !== 'idle' && (
              <div className="voice-bar mb-2 flex items-center gap-3 rounded-full border border-seal/30 bg-paper px-3 py-1.5 text-xs shadow-sm" role="status" data-testid="status-playback">
                {speaker.phase === 'loading' ? <Loader2 className="w-3.5 h-3.5 animate-spin text-seal" aria-hidden="true" /> : <span className="wave" data-phase="listening" aria-hidden="true"><i /><i /><i /><i /><i /></span>}
                <span className="flex-1 truncate">
                  {speaker.phase === 'loading'
                    ? 'Đang tạo giọng đọc Edge-TTS…'
                    : speaker.source === 'browser'
                      ? 'Đang đọc bằng giọng của trình duyệt (máy chủ tạm thời không phản hồi)'
                      : 'Đang đọc bằng giọng Edge-TTS Neural'}
                </span>
                {speaker.phase === 'playing' && speaker.progress > 0 && (
                  <span className="hidden sm:inline-block w-16 h-1.5 rounded-full bg-border overflow-hidden" aria-hidden="true">
                    <span className="block h-full bg-seal transition-[width] duration-150" style={{ width: `${Math.round(speaker.progress * 100)}%` }} />
                  </span>
                )}
                <button type="button" className="btn btn-ghost btn-sm !min-h-7" onClick={speaker.stop} data-testid="button-stop-playback"><Square /> Dừng đọc</button>
              </div>
            )}
            <Composer
              key={chat.sessionId}
              onVoiceStart={() => { speaker.unlock?.(); if (live.active) live.stopLive(); speaker.stop(); }}
              voiceRequest={voiceRequest}
              value={draft} onChange={setDraft} onSubmit={() => void send(draft)}
              sending={chat.sending} onStop={stopGenerating}
              canSend={chat.canSend}
              blockedReason={blockedReason} refDate={refDate} onRefDate={setRefDate}
              useAi={prefs.aiEnabled} onUseAi={(v) => prefs.set('aiEnabled', v)}
              llmMode={prefs.llmMode} onLlmMode={(m) => prefs.set('llmMode', m)}
              llmModes={health.data?.llm_modes}
              onLocalLlmSuspendedClick={(reason) => toast({
                title: 'Tạm ngưng LLM Local (Cloud)',
                description: reason,
              })}
              openAiExplain={prefs.openAiExplain}
              onOpenAiExplain={toggleOpenAi}
              autoSpeak={prefs.autoSpeak}
              onToggleAutoSpeak={toggleAuto}
              sttPostProcess={prefs.sttPostProcess}
              serverSttAvailable={serverSttAvailable}
              sttMode={prefs.sttMode}
              liveActive={live.active}
              onToggleLive={toggleLive}
              llmConfigured={health.data?.llm_configured}
            />
            <p className="hidden sm:block text-[.68rem] text-muted-foreground/75 text-center mt-1.5 px-2">{DISCLAIMER}</p>
          </div>
        </div>
        {/* On phones the notice follows the transcript instead of staying on
            screen, so the fixed composer leaves more room for the answer. */}
        <p className="sm:hidden px-6 pb-4 text-[.7rem] text-muted-foreground text-center print:hidden" data-testid="text-disclaimer-mobile">{DISCLAIMER}</p>
      </section>

      {rightOpen && (
        <aside className="hidden lg:flex flex-col sticky top-0 h-[100dvh] border-l border-border bg-muted/30 print:hidden" aria-label="Hội thoại đã lưu" data-testid="aside-conversations">
          <div className="flex items-center justify-between px-4 pt-4">
            <span className="kicker">Hội thoại đã lưu</span>
            <button
              type="button"
              className="btn btn-ghost btn-icon btn-sm -mr-1.5 text-muted-foreground hover:text-foreground"
              onClick={toggleRightPanel}
              aria-label="Ẩn hội thoại đã lưu"
              title="Ẩn hộp thoại đã lưu"
              data-testid="button-collapse-conversations"
            >
              <PanelRightClose className="w-4 h-4" />
            </button>
          </div>
          {list}
        </aside>
      )}
      <Sheet open={listOpen} onOpenChange={setListOpen}>
        <SheetContent side="right" className="w-[300px] p-0 bg-background flex flex-col">
          <SheetTitle className="px-4 pt-5 font-serif text-xl">Hội thoại đã lưu</SheetTitle>
          <SheetDescription className="sr-only">Chọn hội thoại để mở lại</SheetDescription>
          {list}
        </SheetContent>
      </Sheet>

      <VoiceStageModal
        open={stageOpen}
        onClose={() => setStageOpen(false)}
        live={live}
        speaker={speaker}
        latestQuestion={latestDone?.question}
        latestAnswer={latestDone?.answer}
        voice={prefs.voice}
        rate={prefs.rate}
        sttMode={prefs.sttMode}
        serverSttAvailable={serverSttAvailable}
        onVoice={(v) => prefs.set('voice', v)}
        onRate={(r) => prefs.set('rate', r)}
        onSttMode={(m) => prefs.set('sttMode', m)}
        onStopProcessing={stopGenerating}
      />

      <ConfirmDialog
        open={confirmDelete} onOpenChange={setConfirmDelete} busy={chat.deleting}
        title="Xóa vĩnh viễn hội thoại này?" confirmLabel="Xóa vĩnh viễn"
        onConfirm={async () => { live.stopLive(); const ok = await chat.deleteCurrent(); if (ok) { setConfirmDelete(false); setDraft(''); } else setConfirmDelete(false); }}
      >
        <p>Toàn bộ lượt hỏi đáp đã lưu của hội thoại đang mở sẽ bị xóa khỏi máy chủ và không thể khôi phục.</p>
        <p>Các hội thoại khác không bị ảnh hưởng.</p>
      </ConfirmDialog>
    </div>
  );
}
