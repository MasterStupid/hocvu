import { act, fireEvent, render, renderHook, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { isLikelySpeakerEcho, normalizeSpeechTranscript, speechText } from '@/lib/format';
import { dedupeSpeechParts, resolveSttEngine, useLiveVoice, type SpeakerHandle } from '@/hooks/use-voice';
import { api } from '@/lib/api';
import { AnswerCard } from '@/components/chat/answer-card';
import type { Answer } from '@/hooks/use-chat';

type ResultEvent = {
  resultIndex: number;
  results: { isFinal: boolean; 0: { transcript: string } }[];
};

class MockRecognition {
  static instances: MockRecognition[] = [];
  lang = '';
  interimResults = false;
  continuous = true;
  onstart: (() => void) | null = null;
  onend: (() => void) | null = null;
  onerror: ((event: { error: string }) => void) | null = null;
  onresult: ((event: ResultEvent) => void) | null = null;
  start = vi.fn();
  stop = vi.fn();
  abort = vi.fn();
  constructor() { MockRecognition.instances.push(this); }
}

const latest = () => MockRecognition.instances[MockRecognition.instances.length - 1];
const resultEvent = (transcript: string, isFinal: boolean): ResultEvent => ({
  resultIndex: 0,
  results: [{ isFinal, 0: { transcript } }],
});

function createMockSpeaker() {
  let onDoneCb: ((ok: boolean) => void) | undefined;
  const lastSpokenRef = { current: '' };
  const speaker: SpeakerHandle = {
    activeKey: null,
    phase: 'idle',
    source: 'server',
    progress: 0,
    duration: 0,
    error: null,
    lastSpokenRef,
    clearError: vi.fn(),
    stop: vi.fn(() => { onDoneCb = undefined; }),
    speak: vi.fn(async (_key, text, opts) => {
      lastSpokenRef.current = speechText(text);
      onDoneCb = opts?.onDone;
    }),
  };
  return {
    speaker,
    finishSpeaking: (ok = true) => { const cb = onDoneCb; onDoneCb = undefined; cb?.(ok); },
  };
}

describe('Vietnamese academic STT & TTS text processing', () => {
  it('corrects common Vietnamese browser STT academic misrecognitions', () => {
    expect(normalizeSpeechTranscript('điểm tô ích tối thiểu và gờ pê a để nhận học bỗng')).toBe(
      'điểm TOEIC tối thiểu và GPA để nhận học bổng',
    );
    expect(normalizeSpeechTranscript('cần bao nhiêu tín chị để bảo lu và đê rờ lờ')).toBe(
      'cần bao nhiêu tín chỉ để bảo lưu và ĐRL',
    );
    expect(normalizeSpeechTranscript('chứng chỉ ai eo 5.5 tại đại học hải phòng')).toBe(
      'chứng chỉ IELTS 5.5 tại Đại học Hải Phòng',
    );
  });

  it('formats Vietnamese academic abbreviations and numbers naturally for TTS', () => {
    const out = speechText('HPU quy định GPA >= 3.6 và ĐRL >= 90 cho HBKKHT [1].');
    expect(out).toContain('Đại học Hải Phòng');
    expect(out).toContain('điểm trung bình tích lũy');
    expect(out).toContain('từ 3 phẩy 6 trở lên');
    expect(out).toContain('điểm rèn luyện');
    expect(out).toContain('học bổng khuyến khích học tập');
    expect(out).not.toContain('[1]');
  });

  it('detects speaker echo while allowing real follow-up questions', () => {
    const spoken = 'Thời gian bảo lưu tối đa là 4 học kỳ chính tại Đại học Hải Phòng.';
    expect(isLikelySpeakerEcho('Thời gian bảo lưu tối đa là 4 học kỳ chính', spoken)).toBe(true);
    expect(isLikelySpeakerEcho('Điều kiện đi thực tập hệ kỹ sư là gì', spoken)).toBe(false);
    expect(isLikelySpeakerEcho('bảo lưu', spoken)).toBe(false);
  });
});

describe('Hands-free Live Voice conversation loop', () => {
  beforeEach(() => {
    MockRecognition.instances = [];
    vi.stubGlobal('SpeechRecognition', MockRecognition);
    vi.useFakeTimers();
  });
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.useRealTimers();
  });

  it('completes a full STT -> RAG -> TTS -> cooldown -> next listening loop', async () => {
    const { speaker, finishSpeaking } = createMockSpeaker();
    const onTurn = vi.fn(async () => ({ ok: true as const, speech: 'Thời gian bảo lưu tối đa là 4 học kỳ chính.' }));
    const { result } = renderHook(() => useLiveVoice({
      canSend: true, sttPostProcess: true, echoGuard: true, speaker, onTurn,
    }));

    act(() => result.current.startLive());
    expect(result.current.phase).toBe('listening');
    expect(MockRecognition.instances).toHaveLength(1);
    expect(latest().lang).toBe('vi-VN');

    await act(async () => {
      latest().onstart?.();
      latest().onresult?.(resultEvent('được bảo lu tối đa mấy kỳ', true));
    });

    expect(onTurn).toHaveBeenCalledWith('được bảo lưu tối đa mấy kỳ');
    expect(speaker.speak).toHaveBeenCalledOnce();
    expect(result.current.phase).toBe('speaking');
    expect(result.current.turnsCount).toBe(1);

    act(() => finishSpeaking(true));
    expect(result.current.phase).toBe('cooldown');

    act(() => vi.advanceTimersByTime(800));
    expect(result.current.phase).toBe('listening');
    expect(MockRecognition.instances).toHaveLength(2);
  });

  it('ignores speaker echo right after TTS finishes and re-listens without submitting', async () => {
    const { speaker, finishSpeaking } = createMockSpeaker();
    const onTurn = vi.fn(async () => ({ ok: true as const, speech: 'Thời gian bảo lưu tối đa là 4 học kỳ chính tại trường.' }));
    const { result } = renderHook(() => useLiveVoice({
      canSend: true, sttPostProcess: true, echoGuard: true, speaker, onTurn,
    }));

    act(() => result.current.startLive());
    await act(async () => {
      latest().onresult?.(resultEvent('bảo lưu tối đa bao lâu', true));
    });
    act(() => finishSpeaking(true));
    act(() => vi.advanceTimersByTime(800));
    expect(MockRecognition.instances).toHaveLength(2);

    await act(async () => {
      latest().onresult?.(resultEvent('Thời gian bảo lưu tối đa là 4 học kỳ chính', true));
    });
    expect(onTurn).toHaveBeenCalledTimes(1);
    expect(result.current.statusNote).toContain('âm vọng');
  });

  it('supports immediate barge-in during speaking and clean stopLive', async () => {
    const { speaker } = createMockSpeaker();
    const onTurn = vi.fn(async () => ({ ok: true as const, speech: 'Một câu trả lời dài.' }));
    const { result } = renderHook(() => useLiveVoice({
      canSend: true, sttPostProcess: true, echoGuard: true, speaker, onTurn,
    }));

    act(() => result.current.startLive());
    await act(async () => { latest().onresult?.(resultEvent('điều kiện tốt nghiệp', true)); });
    expect(result.current.phase).toBe('speaking');

    act(() => result.current.bargeIn());
    expect(speaker.stop).toHaveBeenCalled();
    expect(result.current.phase).toBe('listening');
    expect(MockRecognition.instances).toHaveLength(2);

    act(() => result.current.stopLive());
    expect(result.current.phase).toBe('off');
    expect(result.current.active).toBe(false);
  });

  it('auto-commits interim speech after 850ms silence without waiting for browser isFinal', async () => {
    const { speaker } = createMockSpeaker();
    const onTurn = vi.fn(async () => ({ ok: true as const, speech: 'Mức điểm tối thiểu là 2,5.' }));
    const { result } = renderHook(() => useLiveVoice({
      canSend: true, sttPostProcess: true, echoGuard: true, speaker, onTurn,
    }));

    act(() => result.current.startLive());
    act(() => { latest().onresult?.(resultEvent('điều kiện học bổng', false)); });
    expect(onTurn).not.toHaveBeenCalled();

    // Still speaking at 600ms resets the silence timer.
    act(() => { vi.advanceTimersByTime(600); });
    act(() => { latest().onresult?.(resultEvent('điều kiện học bổng khuyến khích', false)); });
    expect(onTurn).not.toHaveBeenCalled();

    await act(async () => {
      vi.advanceTimersByTime(850);
      await Promise.resolve();
    });
    expect(onTurn).toHaveBeenCalledWith('điều kiện học bổng khuyến khích');
    expect(speaker.speak).toHaveBeenCalledWith(
      expect.any(String),
      'Mức điểm tối thiểu là 2,5.',
      expect.objectContaining({ fastTimeoutMs: 2200 }),
    );
  });

  it('supports immediate submitNow on interim transcript', async () => {
    const { speaker } = createMockSpeaker();
    const onTurn = vi.fn(async () => ({ ok: true as const, speech: 'Đã nhận câu hỏi.' }));
    const { result } = renderHook(() => useLiveVoice({
      canSend: true, sttPostProcess: true, echoGuard: true, speaker, onTurn,
    }));

    act(() => result.current.startLive());
    act(() => { latest().onresult?.(resultEvent('học phí kỳ này', false)); });
    await act(async () => { result.current.submitNow(); });
    expect(onTurn).toHaveBeenCalledWith('học phí kỳ này');
  });
});

describe('AnswerCard RAG trace, keyword highlights and grounded follow-ups', () => {
  const sampleAnswer: Answer = {
    text: 'Thời gian bảo lưu tối đa là 4 học kỳ chính.',
    references: [{
      rid: 'QD-DTDC-HPU-2026',
      reg_title: 'Quy định Đào tạo Đại cương',
      aid: 'Điều 5',
      art_heading: 'Bảo lưu kết quả học tập',
      clause_ids: ['1'],
      excerpt: 'Thời gian bảo lưu tối đa là 4 học kỳ chính.',
      version: '2026',
    }],
    card: {
      verdict_segments: [{ text: 'Thời gian bảo lưu tối đa là 4 học kỳ chính.', cites: [1] }],
      grounding: { level: 4, label: 'mạnh', source_count: 1 },
      follow_ups: ['Tân sinh viên chưa học xong kỳ 1 có được bảo lưu không?'],
    },
    intent: 'academic_rules',
    refused: false,
    refusalReason: '',
    presentation: 'answer',
    restored: false,
    providers: { retrieval: 'bm25', llm: 'off' },
    confidence: 0.92,
    timing: { total_ms: 48.2, retrieval_ms: 31.0, generation_ms: 17.2, llm_ms: 0 },
    metadata: {
      grounded: true,
      lexical_coverage: 0.92,
      chunks_searched: 57,
      context_used: true,
      top_hits: [{
        rid: 'QD-DTDC-HPU-2026', aid: 'Điều 5', art_heading: 'Bảo lưu kết quả học tập',
        clause_ids: ['1'], score: 24.5, bm25: 24.5, vec: 0,
      }],
    },
  };

  it('displays RAG telemetry panel, highlights matched terms in sources, and fires grounded follow-ups', () => {
    const onFollowUp = vi.fn();
    render(
      <AnswerCard
        answer={sampleAnswer}
        question="Bảo lưu tối đa bao nhiêu học kỳ?"
        index={1}
        turnKey="t1"
        onFollowUp={onFollowUp}
        followUpDisabled={false}
        speaker={{ activeKey: null, phase: 'idle', speak: vi.fn(), stop: vi.fn() }}
        speechText={sampleAnswer.text}
        onCopied={vi.fn()}
      />,
    );

    fireEvent.click(screen.getByTestId('button-rag-trace-t1'));
    expect(screen.getByTestId('panel-rag-trace')).toHaveTextContent('57 đoạn');
    expect(screen.getByTestId('panel-rag-trace')).toHaveTextContent('Đa lượt');

    fireEvent.click(screen.getByTestId('button-sources-t1'));
    const marks = document.querySelectorAll('mark.rag-highlight');
    expect(marks.length).toBeGreaterThan(0);

    fireEvent.click(screen.getByTestId('button-grounded-followup-t1-0'));
    expect(onFollowUp).toHaveBeenCalledWith('Tân sinh viên chưa học xong kỳ 1 có được bảo lưu không?');
  });
});

describe('Mobile Live Voice & Hybrid Server STT (Combo 1 + 2)', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it('deduplicates repeated Android Chrome incremental speech segments', () => {
    expect(dedupeSpeechParts(['học phí', 'học phí học kỳ 1', 'học phí học kỳ 1 năm 2026'])).toBe('học phí học kỳ 1 năm 2026');
    expect(dedupeSpeechParts(['xin chào', 'xin chào', 'cho em hỏi BHYT'])).toBe('xin chào cho em hỏi BHYT');
  });

  it('automatically selects Server STT when Web Speech API is missing (iOS/Firefox/Zalo)', () => {
    vi.stubGlobal('SpeechRecognition', undefined);
    vi.stubGlobal('webkitSpeechRecognition', undefined);
    vi.stubGlobal('MediaRecorder', class FakeMR {});
    Object.defineProperty(navigator, 'mediaDevices', {
      configurable: true,
      value: { getUserMedia: vi.fn() },
    });
    expect(resolveSttEngine('auto', true)).toBe('server');
    expect(resolveSttEngine('auto', false)).toBe('none');
  });

  it('records via MediaRecorder, calls /api/stt, unlocks mobile speaker, and completes Live turn', async () => {
    vi.stubGlobal('SpeechRecognition', undefined);
    vi.stubGlobal('webkitSpeechRecognition', undefined);
    const stopTrack = vi.fn();
    Object.defineProperty(navigator, 'mediaDevices', {
      configurable: true,
      value: {
        getUserMedia: vi.fn(async () => ({ getTracks: () => [{ stop: stopTrack }] })),
      },
    });
    let latestMR: { state: string; ondataavailable: ((e: { data: Blob }) => void) | null; onstop: (() => void) | null; stop: () => void } | null = null;
    class FakeMediaRecorder {
      static isTypeSupported = () => true;
      state = 'inactive';
      mimeType = 'audio/mp4';
      ondataavailable: ((e: { data: Blob }) => void) | null = null;
      onstop: (() => void) | null = null;
      onerror: (() => void) | null = null;
      start() {
        this.state = 'recording';
        latestMR = this;
      }
      stop() {
        this.state = 'inactive';
        this.ondataavailable?.({ data: new Blob([new Uint8Array(512)], { type: 'audio/mp4' }) });
        this.onstop?.();
      }
    }
    vi.stubGlobal('MediaRecorder', FakeMediaRecorder);
    const sttSpy = vi.spyOn(api, 'stt').mockResolvedValue({
      status: 'ok',
      text: 'Chuẩn đầu ra IELTS theo QĐ 2079 bao nhiêu?',
      provider: 'gemini',
      model: 'gemini-3.1-flash-lite',
    });
    const unlock = vi.fn();
    const { speaker } = createMockSpeaker();
    speaker.unlock = unlock;
    const onTurn = vi.fn(async () => ({ ok: true as const, speech: 'Theo QĐ 2079, tiếng Anh bậc 3 tương đương IELTS 4.0 đến 4.5.' }));

    const { result } = renderHook(() => useLiveVoice({
      canSend: true,
      sttPostProcess: true,
      echoGuard: true,
      speaker,
      serverSttAvailable: true,
      sttMode: 'server',
      onTurn,
    }));

    expect(result.current.supported).toBe(true);
    expect(result.current.activeEngine).toBe('server');

    await act(async () => {
      result.current.startLive();
      await Promise.resolve();
      await Promise.resolve();
    });
    expect(unlock).toHaveBeenCalledOnce();
    expect(latestMR).not.toBeNull();

    await act(async () => {
      result.current.submitNow();
      await Promise.resolve();
      await Promise.resolve();
      await Promise.resolve();
    });

    expect(stopTrack).toHaveBeenCalled();
    expect(sttSpy).toHaveBeenCalledOnce();
    expect(onTurn).toHaveBeenCalledWith('Chuẩn đầu ra IELTS theo QĐ 2079 bao nhiêu?');
    expect(speaker.speak).toHaveBeenCalledOnce();
    expect(result.current.turnsCount).toBe(1);
  });
});
