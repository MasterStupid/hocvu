import type { ReactNode } from 'react';
import { Cloud, Cpu, Loader2, Monitor, Moon, RotateCw, Sparkles, Square, Sun, Volume2 } from 'lucide-react';
import { Switch } from '@/components/ui/switch';
import { PageHeader } from '@/components/app-shell';
import { ErrorPanel, SkeletonLines } from '@/components/states';
import { useHealth } from '@/hooks/use-public';
import { useSpeaker } from '@/hooks/use-voice';
import { describeError, type LlmMode } from '@/lib/api';
import { getLocalQwenSuspension } from '@/lib/llm';
import { retrievalLabel } from '@/lib/format';
import { RATES, VOICES, usePrefs, type SttMode, type ThemePref } from '@/lib/prefs';
import { cn } from '@/lib/utils';

function Row({ title, hint, children }: { title: string; hint?: string; children: ReactNode }) {
  return (
    <div className="grid sm:grid-cols-[1fr_auto] gap-3 sm:gap-8 items-center py-5 border-b border-border last:border-0">
      <div><p className="font-medium">{title}</p>{hint && <p className="text-sm text-muted-foreground mt-0.5">{hint}</p>}</div>
      <div>{children}</div>
    </div>
  );
}

function Segmented<T extends string>({ value, options, onChange, label }: { value: T; options: { id: T; label: string; icon?: ReactNode }[]; onChange: (v: T) => void; label: string }) {
  return (
    <div role="radiogroup" aria-label={label} className="inline-flex p-1 rounded-md bg-muted border border-border">
      {options.map((o) => (
        <button key={o.id} type="button" role="radio" aria-checked={value === o.id} onClick={() => onChange(o.id)}
          className={cn('flex items-center gap-1.5 px-3 h-8 rounded text-sm transition-colors', value === o.id ? 'bg-paper shadow-sm text-foreground' : 'text-muted-foreground hover:text-foreground')}
          data-testid={`radio-${label}-${o.id}`}>{o.icon}{o.label}</button>
      ))}
    </div>
  );
}

export default function SettingsPage() {
  const p = usePrefs();
  const health = useHealth();
  const speaker = useSpeaker(p.voice, p.rate);
  const testing = speaker.activeKey === 'test';
  const localQwenState = getLocalQwenSuspension(health.data?.llm_modes);

  return (
    <div className="px-4 sm:px-8 lg:px-12 py-8 sm:py-12 max-w-4xl">
      <PageHeader kicker="Tùy chọn trên trình duyệt này" title="Cài đặt">
        Tùy chọn được lưu cục bộ trên thiết bị và không chứa dữ liệu nhạy cảm.
      </PageHeader>

      <section className="mt-10">
        <h2 className="kicker text-seal mb-1">Giao diện</h2>
        <Row title="Chủ đề màu" hint="Giấy sáng cho ban ngày, mực tối cho ban đêm.">
          <Segmented label="theme" value={p.theme} onChange={(v: ThemePref) => p.set('theme', v)} options={[
            { id: 'light', label: 'Sáng', icon: <Sun className="w-3.5 h-3.5" /> },
            { id: 'dark', label: 'Tối', icon: <Moon className="w-3.5 h-3.5" /> },
            { id: 'system', label: 'Theo máy', icon: <Monitor className="w-3.5 h-3.5" /> },
          ]} />
        </Row>
        <Row
          title="Chế độ AI diễn đạt theo nguồn (2 chế độ LLM)"
          hint="Chọn 1 trong 2 cách chạy LLM (Cách 1: API từ xa, Cách 2: Local Qwen cục bộ) hoặc tắt để giữ nguyên bản trích xuất. AI chỉ viết lại từ bằng chứng đã truy xuất."
        >
          <Segmented
            label="llm-mode"
            value={localQwenState.suspended && p.llmMode === 'local_qwen' ? (health.data?.llm_modes?.modes.api.ready ? 'api' : 'off') : p.llmMode}
            onChange={(v: LlmMode) => {
              if (v === 'local_qwen' && localQwenState.suspended) return;
              p.set('llmMode', v);
            }}
            options={[
              { id: 'off', label: 'Tắt (Trích xuất)', icon: <Sparkles className="w-3.5 h-3.5" /> },
              { id: 'api', label: '1. API', icon: <Cloud className="w-3.5 h-3.5" /> },
              { id: 'local_qwen', label: localQwenState.suspended ? '2. Local Qwen (Tạm ngưng)' : '2. Local Qwen', icon: <Cpu className="w-3.5 h-3.5" /> },
            ]}
          />
        </Row>
        {localQwenState.suspended && (
          <div
            className="mt-2 mb-3 flex items-start gap-2.5 rounded-md border border-ochre/35 bg-ochre/[0.08] px-3.5 py-2.5 text-xs text-foreground"
            role="status"
            data-testid="settings-banner-local-llm-suspended"
          >
            <Cpu className="w-4 h-4 text-ochre shrink-0 mt-0.5" aria-hidden="true" />
            <div>
              <p className="font-semibold text-ochre">LLM Local đang tạm ngưng khi chạy Cloud</p>
              <p className="text-muted-foreground mt-0.5">{localQwenState.reason}</p>
            </div>
          </div>
        )}
        <Row
          title="AI diễn giải mở cho câu hỏi tùy biến (kèm miễn trừ trách nhiệm)"
          hint="Khi bật, nếu câu hỏi của bạn chưa có trong văn bản quy chế gốc, AI (API hoặc Local Qwen) sẽ tự diễn giải tham khảo kèm thông báo miễn trừ trách nhiệm rõ ràng. Tắt mặc định để chỉ trả lời khi có trích dẫn chính thức."
        >
          <Switch
            checked={p.openAiExplain}
            onCheckedChange={(v) => p.set('openAiExplain', v)}
            aria-label="Bật AI diễn giải mở cho câu hỏi tùy biến"
            data-testid="switch-open-ai-explain"
          />
        </Row>
        {health.data?.llm_modes && (
          <div className="grid sm:grid-cols-2 gap-3 py-4 border-b border-border text-xs">
            <div className="rounded-md border border-border bg-paper p-3.5">
              <div className="flex items-center justify-between gap-2">
                <span className="font-medium text-foreground flex items-center gap-1.5">
                  <Cloud className="w-3.5 h-3.5 text-seal" /> Cách 1 · API (Cloud / Gateway)
                </span>
                <span className={cn('rounded px-1.5 py-0.5 font-mono text-[.66rem]', health.data.llm_modes.modes.api.ready ? 'bg-jade/12 text-jade' : 'bg-muted text-muted-foreground')}>
                  {health.data.llm_modes.modes.api.ready ? 'Sẵn sàng' : 'Chưa cấu hình key'}
                </span>
              </div>
              <p className="text-muted-foreground mt-1.5">
                {health.data.llm_modes.modes.api.ready
                  ? `Nhà cung cấp: ${health.data.llm_modes.modes.api.provider} · Model: ${health.data.llm_modes.modes.api.model}`
                  : 'Hỗ trợ Gemini (GEMINI_API_KEY), OpenAI (OPENAI_API_KEY) hoặc mọi API tương thích OpenAI (LLM_API_KEY + LLM_API_BASE_URL + LLM_API_MODEL) trong .env.'}
              </p>
            </div>
            <div className="rounded-md border border-border bg-paper p-3.5">
              <div className="flex items-center justify-between gap-2">
                <span className="font-medium text-foreground flex items-center gap-1.5">
                  <Cpu className="w-3.5 h-3.5 text-jade" /> Cách 2 · Local Qwen
                </span>
                <span
                  className={cn('rounded px-1.5 py-0.5 font-mono text-[.66rem]', health.data.llm_modes.modes.local_qwen.ready && !localQwenState.suspended ? 'bg-jade/12 text-jade' : 'bg-ochre/15 text-ochre')}
                  data-testid="badge-local-llm-status"
                >
                  {localQwenState.suspended
                    ? 'Tạm ngưng (Cloud)'
                    : health.data.llm_modes.modes.local_qwen.ready
                      ? 'Sẵn sàng cục bộ'
                      : 'Chưa tải trọng số'}
                </span>
              </div>
              <p className="text-muted-foreground mt-1.5">
                {localQwenState.suspended ? (
                  localQwenState.reason
                ) : (
                  <>
                    Động cơ: <span className="font-mono text-foreground">{health.data.llm_modes.modes.local_qwen.engine}</span> · Model: <span className="font-mono text-foreground">{health.data.llm_modes.modes.local_qwen.model}</span>.
                    {!health.data.llm_modes.modes.local_qwen.ready && ' Chạy python manage.py download-qwen hoặc bật Ollama (qwen2.5:3b).'}
                  </>
                )}
              </p>
            </div>
          </div>
        )}
      </section>

      <section className="mt-10">
        <h2 className="kicker text-seal mb-1">Giọng đọc</h2>
        <Row title="Giọng" hint="Dùng khi bấm Nghe trên phiếu trả lời.">
          <Segmented label="voice" value={p.voice} onChange={(v) => p.set('voice', v)} options={VOICES.map((v) => ({ id: v.id, label: v.label }))} />
        </Row>
        <Row title="Tốc độ">
          <Segmented label="rate" value={p.rate} onChange={(v) => p.set('rate', v)} options={RATES.map((r) => ({ id: r.id, label: r.label }))} />
        </Row>
        <Row title="Tự đọc câu trả lời mới" hint="Trình duyệt có thể chặn tự phát âm thanh cho đến khi bạn tương tác với trang.">
          <Switch checked={p.autoSpeak} onCheckedChange={(v) => p.set('autoSpeak', v)} aria-label="Tự đọc câu trả lời" data-testid="switch-autospeak" />
        </Row>
        <Row title="Bộ nhận dạng giọng nói (STT)" hint="Chế độ Tự động ưu tiên Server AI trên điện thoại (iOS/Android/Zalo) để không bị chặn micro và nhận chuẩn thuật ngữ ĐHHP.">
          <Segmented
            label="stt-mode"
            value={p.sttMode}
            onChange={(v) => p.set('sttMode', v as SttMode)}
            options={[
              { id: 'auto', label: 'Tự động' },
              { id: 'server', label: 'Server AI (iOS/Mọi máy)' },
              { id: 'browser', label: 'Trình duyệt' },
            ]}
          />
        </Row>
        <Row title="Chuẩn hóa thuật ngữ học vụ từ giọng nói (STT)" hint="Tự chỉnh các từ hay nhận nhầm khi nói tiếng Việt (TOEIC, IELTS, GPA, ĐRL, tín chỉ, bảo lưu).">
          <Switch checked={p.sttPostProcess} onCheckedChange={(v) => p.set('sttPostProcess', v)} aria-label="Chuẩn hóa thuật ngữ STT" data-testid="switch-stt-postprocess" />
        </Row>
        <Row title="Chống vọng âm loa trong Hội thoại Live" hint="Tự động bỏ qua âm thanh phát ra từ loa khi mở lại micro ngay sau khi trợ lý đọc xong.">
          <Switch checked={p.echoGuard} onCheckedChange={(v) => p.set('echoGuard', v)} aria-label="Chống vọng âm loa" data-testid="switch-echo-guard" />
        </Row>
        <Row title="Nghe thử" hint={speaker.error || undefined}>
          <button type="button" className="btn btn-outline" data-testid="button-test-voice"
            onClick={() => (testing ? speaker.stop() : speaker.speak('test', 'Xin chào, tôi là HocVu. Tôi tra cứu quy chế đào tạo và luôn dẫn nguồn điều khoản.'))}>
            {testing && speaker.phase === 'loading' ? <Loader2 className="animate-spin" /> : testing ? <Square /> : <Volume2 />}
            {testing ? (speaker.phase === 'loading' ? 'Đang tạo…' : 'Dừng') : 'Nghe thử'}
          </button>
        </Row>
      </section>

      <section className="mt-10">
        <div className="flex items-center justify-between mb-3">
          <h2 className="kicker text-seal">Trạng thái hệ thống</h2>
          <button type="button" className="btn btn-ghost btn-sm" onClick={() => health.refetch()} disabled={health.isFetching} data-testid="button-refresh-health">
            <RotateCw className={cn(health.isFetching && 'animate-spin')} /> Kiểm tra lại
          </button>
        </div>
        {health.isLoading && <SkeletonLines rows={2} />}
        {health.isError && <ErrorPanel title="Không kết nối được máy chủ" message={describeError(health.error)} onRetry={() => health.refetch()} retrying={health.isFetching} />}
        {health.data && (
          <dl className="grid grid-cols-2 md:grid-cols-3 gap-px bg-border border border-border rounded-lg overflow-hidden">
            {[
              ['Trạng thái', health.data.status === 'ok' ? 'Hoạt động' : health.data.status],
              ['Văn bản lập chỉ mục', `${health.data.documents}${health.data.chunks ? ` (${health.data.chunks} đoạn)` : ''}`],
              ['Truy xuất', retrievalLabel(health.data.retrieval)],
              ['AI diễn đạt', health.data.llm_modes
                ? `API: ${health.data.llm_modes.modes.api.ready ? health.data.llm_modes.modes.api.model : 'chưa có key'} · Local Qwen: ${localQwenState.suspended ? 'tạm ngưng (Cloud)' : health.data.llm_modes.modes.local_qwen.ready ? health.data.llm_modes.modes.local_qwen.model : 'chưa tải'}`
                : (health.data.llm_configured ? `${health.data.llm_backend || 'LLM'} · Sẵn sàng` : 'Trích xuất cục bộ (tắt LLM)')],
              ['Giọng đọc & STT', `${health.data.voice || 'edge-tts'} · STT Server: ${health.data.stt_available ? (health.data.stt_provider || 'sẵn sàng') : 'chưa cấu hình'}`],
              ['Nền tảng API', `${health.data.api_framework || 'FastAPI'}${health.data.api_version ? ` · ${health.data.api_version}` : ''}`],
            ].map(([k, v]) => (
              <div key={k} className="bg-paper px-4 py-3.5"><dt className="kicker">{k}</dt><dd className="mt-1 font-medium break-words" data-testid={`text-health-${k}`}>{v}</dd></div>
            ))}
          </dl>
        )}
        {health.data?.semantic_error && (
          <p className="text-sm text-ochre mt-3">
            Tìm kiếm ngữ nghĩa đang tắt ({health.data.semantic_error === 'disabled' ? 'đã tắt theo cấu hình máy chủ' : 'chưa nạp mô hình nhúng ngữ nghĩa'}). Hệ thống dùng tìm kiếm từ khóa BM25 thay thế.
          </p>
        )}
      </section>

      <section className="mt-10 paper px-5 py-4 text-sm text-muted-foreground">
        <p className="font-medium text-foreground">Về dữ liệu hội thoại</p>
        <p className="mt-1">Hội thoại được gắn với một khóa ngẫu nhiên lưu trong trình duyệt này. Xóa dữ liệu trang web sẽ khiến trình duyệt mất quyền mở lại các hội thoại cũ; máy chủ chỉ lưu dấu băm của khóa.</p>
      </section>
    </div>
  );
}
