import { describe, expect, it, vi } from 'vitest';
import { act, render, renderHook, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { AnswerCard } from '@/components/chat/answer-card';
import { Composer } from '@/components/chat/composer';
import LibraryPage from '@/pages/library';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { useChat, type Answer } from '@/hooks/use-chat';
import { click, json, mockHttp, mountAdmin } from './admin-harness';

const dummySpeaker = {
  activeKey: null,
  phase: 'idle' as const,
  progress: 0,
  speak: vi.fn(),
  stop: vi.fn(),
};

describe('Demand-driven knowledge UI (Confidence Tier, Verified Date, MOCK badge & Authoring Queue)', () => {
  it('displays Tier B official source badge, verified date, review deadline, and official URL link', async () => {
    const user = userEvent.setup();
    const answer: Answer = {
      text: 'Theo Thông báo số 3650/TB-ĐHHP ngày 26/08/2026: nhận hồ sơ từ 27/08/2026 đến 15/09/2026.',
      presentation: 'answer',
      restored: false,
      intent: 'academic_rules',
      refused: false,
      refusalReason: '',
      confidence: 1.0,
      providers: { retrieval: 'tier_b_verified', llm: 'off' },
      metadata: {
        grounding_layer: 'tier_b',
        confidence_tier: 'B',
        verified_date: '2026-12-16',
        review_deadline: '2027-08-31',
        source_url: 'https://dhhp.edu.vn/post/p-75949.html',
        is_mock: false,
      },
      card: {
        verdict_segments: [{ text: 'Theo Thông báo số 3650/TB-ĐHHP ngày 26/08/2026: nhận hồ sơ từ 27/08/2026 đến 15/09/2026.', cites: [1] }],
        grounding: { level: 3, label: 'trung bình', source_count: 1 },
        confidence_tier: 'B',
        verified_date: '2026-12-16',
        review_deadline: '2027-08-31',
        source_url: 'https://dhhp.edu.vn/post/p-75949.html',
        is_mock: false,
      },
      references: [
        {
          rid: 'TB-HPU-004',
          reg_title: 'Thông báo số 3650/TB-ĐHHP ngày 26/08/2026 — Trường Đại học Hải Phòng',
          aid: 'Thông báo chính thức (Mức B)',
          art_heading: 'Mức tin cậy B · Kiểm chứng 16/12/2026 · Hạn rà soát 31/08/2027',
          clause_ids: [],
          excerpt: 'Nhận hồ sơ từ 27/08/2026 đến 15/09/2026 tại Nhà C2.',
          confidence_tier: 'B',
          verified_date: '2026-12-16',
          review_deadline: '2027-08-31',
          source_url: 'https://dhhp.edu.vn/post/p-75949.html',
          is_mock: false,
          grounding_layer: 'tier_b',
        },
      ],
    };

    render(
      <AnswerCard
        answer={answer}
        question="Đợt xét tuyển bổ sung khi nào?"
        index={1}
        turnKey="tb1"
        onFollowUp={vi.fn()}
        followUpDisabled={false}
        speaker={dummySpeaker}
        speechText={answer.text}
        onCopied={vi.fn()}
      />,
    );

    expect(screen.getByTestId('badge-confidence-tier')).toHaveTextContent('Tin cậy B · Thông báo chính thức');
    expect(screen.getByTestId('badge-verified-date')).toHaveTextContent('16/12/2026');
    expect(screen.getByTestId('badge-verified-date')).toHaveTextContent('31/08/2027');

    await user.click(screen.getByTestId('button-sources-tb1'));
    const link = screen.getByTestId('link-source-url-tb1-1');
    expect(link).toHaveAttribute('href', 'https://dhhp.edu.vn/post/p-75949.html');
  });

  it('labels Tier A [MOCK] regulation answers explicitly with [MOCK] badge', () => {
    const answer: Answer = {
      text: 'Thời gian bảo lưu tối đa là 4 học kỳ chính.',
      presentation: 'answer',
      restored: false,
      intent: 'academic_rules',
      refused: false,
      refusalReason: '',
      confidence: 0.9,
      metadata: { grounding_layer: 'tier_a', confidence_tier: 'MOCK', is_mock: true },
      card: {
        verdict_segments: [{ text: 'Thời gian bảo lưu tối đa là 4 học kỳ chính.', cites: [1] }],
        grounding: { level: 3, label: 'trung bình', source_count: 1 },
        confidence_tier: 'MOCK',
        is_mock: true,
      },
      references: [
        {
          rid: 'QD-DTDC-HPU-2026',
          reg_title: 'Quy định Đào tạo Đại cương',
          aid: 'Điều 5',
          art_heading: 'Bảo lưu kết quả học tập',
          clause_ids: ['1'],
          excerpt: 'Thời gian bảo lưu tối đa là 4 học kỳ chính.',
          confidence_tier: 'MOCK',
          is_mock: true,
          grounding_layer: 'tier_a',
        },
      ],
    };

    render(
      <AnswerCard
        answer={answer}
        question="Bảo lưu tối đa mấy học kỳ?"
        index={2}
        turnKey="mock1"
        onFollowUp={vi.fn()}
        followUpDisabled={false}
        speaker={dummySpeaker}
        speechText={answer.text}
        onCopied={vi.fn()}
      />,
    );

    expect(screen.getByTestId('badge-confidence-tier')).toHaveTextContent('[MOCK] Quy chế mô phỏng');
  });

  it('displays expired review deadline status clearly when an entry is downgraded to qua_han_ra_soat', () => {
    const expired: Answer = {
      text: 'Câu trả lời đã biên soạn đã quá hạn rà soát định kỳ.',
      presentation: 'refusal',
      restored: false,
      intent: 'academic_rules',
      refused: true,
      refusalReason: 'Expired review deadline',
      card: {},
      references: [],
    };

    render(
      <AnswerCard
        answer={expired}
        question="Điểm chuẩn Logistics năm trước?"
        index={3}
        turnKey="exp1"
        onFollowUp={vi.fn()}
        followUpDisabled={false}
        speaker={dummySpeaker}
        speechText={expired.text}
        onCopied={vi.fn()}
      />,
    );

    expect(screen.getByText('Thông tin đã quá hạn rà soát định kỳ')).toBeInTheDocument();
    expect(screen.getByText(/quá hạn rà soát định kỳ, cần cập nhật lại nguồn chính thức/)).toBeInTheDocument();
  });

  it('renders the Admin Authoring Queue sorted by frequency descending and separates provenance strictly', async () => {
    mockHttp((path) => {
      if (path.startsWith('/api/admin/authoring-queue')) {
        return json({
          ref_date: '2026-12-16',
          total_queue_items: 3,
          dhhp_real_ungrounded_questions: 2,
          dhhp_real_ungrounded_posts: 66,
          dhhp_real_mock_only_questions: 0,
          dhhp_real_mock_only_posts: 0,
          runtime_live_questions: 0,
          items: [
            {
              question_id: 'Q0290',
              category: 'Học lại, nợ môn & cải thiện điểm',
              question: 'Muốn mở lớp học lại theo nhu cầu cần bao nhiêu người?',
              provenance: 'dhhp_real',
              frequency: 35,
              runtime_hits: 0,
              status: 'chua_co_du_lieu',
              needed_document: 'Văn bản hợp nhất số 5205/VBHN-ĐHHP',
            },
            {
              question_id: 'Q0002',
              category: 'Tuyển sinh & nhập học',
              question: 'Giấy báo trúng tuyển khi nào nhận được?',
              provenance: 'dhhp_real',
              frequency: 31,
              runtime_hits: 0,
              status: 'chua_co_du_lieu',
              needed_document: 'Hướng dẫn nhập học Khóa 27 (bài đăng 75926)',
            },
            {
              question_id: 'Q0102',
              category: 'Tuyển sinh & nhập học',
              question: 'Câu hỏi từ FAQ trường khác không tính tần suất ĐHHP',
              provenance: 'other_university_real',
              frequency: 0,
              runtime_hits: 0,
              status: 'chua_co_du_lieu',
              needed_document: 'Đề án tuyển sinh ĐHHP',
            },
          ],
        });
      }
      return undefined;
    });

    const { user, login } = mountAdmin();
    await login();

    expect(await screen.findByTestId('text-queue-dhhp-ungrounded')).toHaveTextContent('2 câu · 66 bài hỏi');
    const list = screen.getByTestId('list-authoring-queue');
    expect(list).toHaveTextContent('Q0290');
    expect(list).toHaveTextContent('35 bài hỏi ĐHHP');
    expect(list).toHaveTextContent('Q0002');
    expect(list).toHaveTextContent('31 bài hỏi ĐHHP');
    // Non-HPU provenance is strictly filtered out of the default dhhp_real view
    expect(list).not.toHaveTextContent('Q0102');

    await click(user, 'button-queue-filter-other_university_real');
    expect(screen.getByTestId('queue-freq-Q0102')).toHaveTextContent('0 bài ĐHHP (không tính nhu cầu)');
  });

  it('switches between Regulations and the parallel 500-question Sample QA Library on /library', async () => {
    mockHttp((path) => {
      if (path === '/api/health') return json({ status: 'ok', documents: 7, chunks: 73, sample_qa_count: 500, retrieval: 'bm25' });
      if (path === '/api/catalog') return json([{ rid: 'QD-DTDC-HPU-2026', title: 'Quy định Đào tạo Đại cương', version: '2026', is_mock: true }]);
      if (path === '/api/system-overview') {
        return json({
          corpus: { total_documents: 7, active_documents: 6, expired_documents: 1, total_articles: 41, total_chunks: 73, categories: [], documents: [] },
          pipeline: { retrieval_provider: 'bm25', semantic_enabled: false, semantic_active: false, semantic_error: null, embedding_model: '', llm_backend: 'local', llm_configured: false, top_k: 5, lexical_coverage_floor: 0.5, semantic_floor: 0.2, max_chunk_chars: 800, overlap_sents: 1, max_history: 8, tts_engine: '', stt_engine: '' },
        });
      }
      if (path.startsWith('/api/knowledge/qa-library')) {
        return json({
          library_name: 'Thư viện 500 câu hỏi & câu trả lời mẫu',
          description: '',
          grounding_policy: '',
          summary: {
            total_questions: 500,
            by_origin: { verified_tier_b: 39, tier_a_mock: 28, sample_draft: 430, expired_or_unverified: 3 },
            by_provenance: { dhhp_real: 314, other_university_real: 71, synthetic: 115 },
            by_category: [{ category: 'Tuyển sinh & nhập học', count: 146 }],
          },
          page: 1,
          page_size: 20,
          total_filtered: 2,
          total_pages: 1,
          items: [
            {
              question_id: 'Q0002',
              category: 'Tuyển sinh & nhập học',
              provenance: 'dhhp_real',
              frequency: 31,
              question: 'Giấy báo trúng tuyển khi nào nhận được?',
              answer_origin: 'sample_draft',
              confidence_tier: 'SAMPLE',
              is_sample_draft: true,
              sample_answer: '[CÂU TRẢ LỜI MẪU THAM KHẢO — CHỜ XÁC MINH]\nTra cứu trên tuyensinh.dhhp.edu.vn.',
              office_contact: 'Hội đồng Tuyển sinh ĐHHP',
              source_title: '',
              source_urls: ['https://tuyensinh.dhhp.edu.vn/'],
              verified_date: '',
              valid_until: '',
              citations: [],
              needed_document: 'Hướng dẫn nhập học ĐHCQ',
            },
          ],
        });
      }
      return undefined;
    });

    const user = userEvent.setup();
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(<QueryClientProvider client={qc}><LibraryPage /></QueryClientProvider>);

    expect(await screen.findByTestId('tab-library-sample-qa')).toHaveTextContent('500');
    await user.click(screen.getByTestId('tab-library-sample-qa'));
    expect(await screen.findByTestId('card-sample-qa-Q0002')).toHaveTextContent('Giấy báo trúng tuyển khi nào nhận được?');
    expect(screen.getByTestId('card-sample-qa-Q0002')).toHaveTextContent('Câu trả lời mẫu · Chờ xác minh');
  });

  it('allows selecting Mode 1 (API) and Mode 2 (Local Qwen) directly in Composer', async () => {
    const user = userEvent.setup();
    const onLlmMode = vi.fn();
    render(
      <Composer
        value=""
        onChange={vi.fn()}
        onSubmit={vi.fn()}
        canSend
        blockedReason={null}
        refDate=""
        onRefDate={vi.fn()}
        useAi={false}
        onUseAi={vi.fn()}
        llmMode="off"
        onLlmMode={onLlmMode}
      />,
    );

    await user.click(screen.getByTestId('button-llm-mode-api'));
    expect(onLlmMode).toHaveBeenCalledWith('api');
    await user.click(screen.getByTestId('button-llm-mode-local_qwen'));
    expect(onLlmMode).toHaveBeenCalledWith('local_qwen');
  });

  it('renders sample_reference guidance panel with clear disclaimer on refused sample questions', () => {
    const refusalWithSample: Answer = {
      text: 'Tôi chưa tìm được căn cứ đủ rõ trong cơ sở tri thức hiện có để trả lời chính xác.',
      references: [],
      card: {
        sample_reference: {
          question_id: 'Q0394',
          question: 'Tân sinh viên hạn đóng học phí nhập học trực tuyến khi nào?',
          category: 'Học phí',
          answer_origin: 'sample_draft',
          confidence_tier: 'SAMPLE',
          sample_answer: '[CÂU TRẢ LỜI MẪU THAM KHẢO — CHỜ XÁC MINH]\n• Kiểm tra hạn đóng học phí trên tuyensinh.dhhp.edu.vn.',
          office_contact: 'Phòng Kế hoạch – Tài chính & Ban Tuyển sinh ĐHHP',
          source_urls: ['https://tuyensinh.dhhp.edu.vn/'],
          needed_document: 'Thông báo mức thu học phí ĐHHP',
        },
      },
      intent: 'academic_rules',
      refused: true,
      refusalReason: 'Insufficient grounded context',
      presentation: 'refusal',
      restored: false,
      timing: { total_ms: 42 },
    };
    render(
      <AnswerCard
        answer={refusalWithSample}
        question={refusalWithSample.card.sample_reference?.question}
        index={1}
        turnKey="t-sample"
        onFollowUp={vi.fn()}
        followUpDisabled={false}
        speaker={{ activeKey: null, phase: 'idle', speak: vi.fn(), stop: vi.fn() }}
        speechText={refusalWithSample.text}
        onCopied={vi.fn()}
      />,
    );

    const panel = screen.getByTestId('panel-sample-reference');
    expect(panel).toHaveTextContent('Gợi ý tham khảo từ Thư viện 500 câu mẫu (chờ xác minh)');
    expect(panel).toHaveTextContent('Q0394');
    expect(panel).toHaveTextContent('Kiểm tra hạn đóng học phí trên tuyensinh.dhhp.edu.vn');
    expect(panel).toHaveTextContent('Phòng Kế hoạch – Tài chính');
  });

  it('toggles open AI custom explanation with mandatory disclaimer banner and renders open AI answer card', async () => {
    const user = userEvent.setup();
    const onOpenAiExplain = vi.fn();
    const { rerender } = render(
      <Composer
        value=""
        onChange={vi.fn()}
        onSubmit={vi.fn()}
        canSend
        blockedReason={null}
        refDate=""
        onRefDate={vi.fn()}
        useAi={false}
        onUseAi={vi.fn()}
        llmMode="api"
        onLlmMode={vi.fn()}
        openAiExplain={false}
        onOpenAiExplain={onOpenAiExplain}
      />,
    );

    expect(screen.queryByTestId('banner-open-ai-disclaimer')).not.toBeInTheDocument();
    await user.click(screen.getByTestId('button-toggle-open-ai'));
    expect(onOpenAiExplain).toHaveBeenCalledWith(true);

    rerender(
      <Composer
        value=""
        onChange={vi.fn()}
        onSubmit={vi.fn()}
        canSend
        blockedReason={null}
        refDate=""
        onRefDate={vi.fn()}
        useAi
        onUseAi={vi.fn()}
        llmMode="api"
        onLlmMode={vi.fn()}
        openAiExplain
        onOpenAiExplain={onOpenAiExplain}
      />,
    );
    expect(screen.getByTestId('banner-open-ai-disclaimer')).toHaveTextContent('Miễn trừ trách nhiệm');

    const openAiAnswer: Answer = {
      text: 'Chưa đủ căn cứ.',
      references: [],
      card: {
        open_ai_explanation: {
          text: 'Xin chào bạn! Mình là HocVu AI, luôn sẵn sàng giải đáp.',
          provider: 'api:gemini:gemini-3.1-flash-lite',
          mode: 'api',
          disclaimer: 'Nội dung do AI diễn giải mở để tham khảo, không thay thế quy chế chính thức.',
        },
      },
      intent: 'academic_rules',
      refused: true,
      refusalReason: 'Insufficient grounded context',
      presentation: 'refusal',
      restored: false,
      timing: { total_ms: 950 },
    };
    render(
      <AnswerCard
        answer={openAiAnswer}
        question="bạn chào lại tôi đi"
        index={1}
        turnKey="t-open-ai"
        onFollowUp={vi.fn()}
        followUpDisabled={false}
        speaker={{ activeKey: null, phase: 'idle', speak: vi.fn(), stop: vi.fn() }}
        speechText={openAiAnswer.text}
        onCopied={vi.fn()}
      />,
    );
    expect(screen.getByTestId('panel-open-ai-explanation')).toHaveTextContent('Xin chào bạn! Mình là HocVu AI');
    expect(screen.getByTestId('note-open-ai-disclaimer')).toHaveTextContent('Miễn trừ trách nhiệm');

    await user.click(screen.getByTestId('button-toggle-ai'));
    expect(onOpenAiExplain).toHaveBeenCalledWith(false);
  });

  it('shows Stop generating button while sending and cancels via click or Escape', async () => {
    const user = userEvent.setup();
    const onStop = vi.fn();

    render(
      <Composer
        value=""
        onChange={vi.fn()}
        onSubmit={vi.fn()}
        sending
        onStop={onStop}
        canSend={false}
        blockedReason={null}
        refDate=""
        onRefDate={vi.fn()}
        useAi
        onUseAi={vi.fn()}
        llmMode="api"
        onLlmMode={vi.fn()}
      />,
    );

    expect(screen.queryByTestId('button-send')).not.toBeInTheDocument();
    const stopBtn = screen.getByTestId('button-stop-generating');
    expect(stopBtn).toHaveTextContent('Dừng');

    await user.click(stopBtn);
    expect(onStop).toHaveBeenCalledTimes(1);

    await user.keyboard('{Escape}');
    expect(onStop).toHaveBeenCalledTimes(2);
  });

  it('aborts an in-flight /api/ask request via stopAsk and marks the pending turn cancelled', async () => {
    let capturedSignal: AbortSignal | undefined;
    const fetchSpy = vi.spyOn(globalThis, 'fetch').mockImplementation((_url, init) => {
      capturedSignal = init?.signal ?? undefined;
      return new Promise((_resolve, reject) => {
        capturedSignal?.addEventListener('abort', () => {
          const err = new Error('The operation was aborted.');
          err.name = 'AbortError';
          reject(err);
        });
      });
    });

    try {
      const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
      const wrapper = ({ children }: { children: React.ReactNode }) => (
        <QueryClientProvider client={qc}>{children}</QueryClientProvider>
      );
      const { result } = renderHook(() => useChat(), { wrapper });

      let askPromise: Promise<unknown> | null = null;
      act(() => {
        askPromise = result.current.ask('Học phí nhập học trực tuyến khi nào?', {
          refDate: '',
          useAi: true,
          llmMode: 'api',
          allowOpenAi: true,
        });
      });

      expect(result.current.sending).toBe(true);
      expect(result.current.turns).toHaveLength(1);
      expect(result.current.turns[0].status).toBe('pending');
      expect(capturedSignal?.aborted).toBe(false);

      act(() => {
        result.current.stopAsk();
      });

      expect(capturedSignal?.aborted).toBe(true);
      expect(result.current.sending).toBe(false);
      expect(result.current.canSend).toBe(true);
      expect(result.current.turns[0].status).toBe('cancelled');

      const askRes = await askPromise;
      expect(askRes).toEqual({ ok: false });
      expect(result.current.turns[0].status).toBe('cancelled');
    } finally {
      fetchSpy.mockRestore();
    }
  });
});
