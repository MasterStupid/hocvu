import { useMemo, useState } from 'react';
import { Link } from 'wouter';
import { motion } from 'framer-motion';
import {
  ArrowUpRight, BookOpenText, CalendarDays, ChevronDown, ChevronLeft, ChevronRight,
  ChevronUp, ExternalLink, Library, MessageSquareText, Search, ShieldCheck,
} from 'lucide-react';
import { PageHeader } from '@/components/app-shell';
import { EmptyPanel, ErrorPanel, SkeletonLines } from '@/components/states';
import { useCatalog, useHealth, useSampleQaLibrary, useSystemOverview } from '@/hooks/use-public';
import { describeError, type CatalogOverviewDoc, type SampleQaItem } from '@/lib/api';
import { formatDate, retrievalLabel, safeHttpUrl } from '@/lib/format';
import { cn } from '@/lib/utils';

const fold = (s: string) => s.toLocaleLowerCase('vi-VN').normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/đ/g, 'd');

type LibraryTab = 'regulations' | 'sample_qa';

const ORIGIN_META: Record<string, { label: string; badgeClass: string }> = {
  verified_tier_b: { label: 'Chính thức Tầng B', badgeClass: 'bg-jade/12 text-jade' },
  tier_a_official: { label: 'Văn bản chính thức Tầng A', badgeClass: 'bg-jade/12 text-jade' },
  tier_a_mock: { label: 'Quy chế [MOCK] Tầng A', badgeClass: 'bg-ochre/15 text-ochre' },
  sample_draft: { label: 'Câu trả lời mẫu · Chờ xác minh', badgeClass: 'bg-primary/10 text-primary' },
  expired_or_unverified: { label: 'Hết hạn / Chờ cập nhật', badgeClass: 'bg-seal/12 text-seal' },
};

const PROVENANCE_LABELS: Record<string, string> = {
  dhhp_real: 'SV ĐHHP thực tế',
  other_university_real: 'FAQ trường khác',
  synthetic: 'Câu tổng hợp',
};

export default function LibraryPage() {
  const catalog = useCatalog();
  const health = useHealth();
  const overview = useSystemOverview();
  const [tab, setTab] = useState<LibraryTab>('regulations');

  // Tab 1 (Văn bản quy định) filters
  const [q, setQ] = useState('');
  const [selectedCat, setSelectedCat] = useState<string>('ALL');

  // Tab 2 (Thư viện song song 500 câu hỏi & câu trả lời mẫu) filters
  const [qaQuery, setQaQuery] = useState('');
  const [qaCat, setQaCat] = useState<string>('ALL');
  const [qaOrigin, setQaOrigin] = useState<string>('ALL');
  const [qaProv, setQaProv] = useState<string>('ALL');
  const [qaPage, setQaPage] = useState<number>(1);
  const [expandedIds, setExpandedIds] = useState<Set<string>>(() => new Set());

  const sampleQa = useSampleQaLibrary(
    {
      q: qaQuery.trim(),
      category: qaCat,
      origin: qaOrigin,
      provenance: qaProv,
      page: qaPage,
      page_size: 20,
    },
    true,
  );

  const metaByRid = useMemo(() => {
    const map = new Map<string, CatalogOverviewDoc>();
    for (const d of overview.data?.corpus.documents || []) map.set(d.rid, d);
    return map;
  }, [overview.data]);

  const categories = useMemo(() => {
    const cats = new Set<string>();
    for (const d of overview.data?.corpus.documents || []) if (d.category) cats.add(d.category);
    return [...cats].sort();
  }, [overview.data]);

  const items = useMemo(() => {
    const all = catalog.data || [];
    const f = fold(q.trim());
    return all.filter((d) => {
      const meta = metaByRid.get(d.rid);
      if (selectedCat !== 'ALL' && meta?.category !== selectedCat) return false;
      if (!f) return true;
      return fold(`${d.title} ${d.rid} ${d.version} ${meta?.category || ''}`).includes(f);
    });
  }, [catalog.data, metaByRid, q, selectedCat]);

  const toggleExpand = (qid: string) => {
    setExpandedIds((prev) => {
      const next = new Set(prev);
      if (next.has(qid)) next.delete(qid);
      else next.add(qid);
      return next;
    });
  };

  const qaTotal = sampleQa.data?.summary.total_questions ?? health.data?.sample_qa_count ?? 500;
  const qaOrigins = sampleQa.data?.summary.by_origin || {};

  return (
    <div className="px-4 sm:px-8 lg:px-12 py-8 sm:py-12 max-w-5xl">
      <PageHeader kicker="Thư viện kiến thức công khai · 2 phần song song" title="Thư viện kiến thức">
        Tra cứu song song giữa <strong>Văn bản quy định chính thức ĐHHP</strong> đang lập chỉ mục và <strong>Thư viện 500 câu hỏi &amp; câu trả lời mẫu</strong> (phân biệt rõ nguồn chính thức đã xác minh và câu trả lời mẫu tham khảo).
      </PageHeader>

      {/* Top stats bar */}
      <div className="grid sm:grid-cols-4 gap-px bg-border border border-border rounded-lg overflow-hidden mt-8">
        {[
          {
            k: 'Văn bản lập chỉ mục',
            v: health.isSuccess ? String(health.data.documents) : health.isError ? 'Không rõ' : '…',
            hint: overview.data ? `${overview.data.corpus.total_articles} điều · ${overview.data.corpus.total_chunks} đoạn` : undefined,
          },
          {
            k: 'Thư viện câu hỏi mẫu',
            v: String(qaTotal),
            hint: sampleQa.data
              ? `${(qaOrigins.verified_tier_b ?? 0) + (qaOrigins.tier_a_official ?? 0)} chính thức · ${(qaOrigins.sample_draft ?? 0) + (qaOrigins.expired_or_unverified ?? 0)} mẫu`
              : '12 chủ đề học vụ',
          },
          { k: 'Phương thức truy xuất', v: health.isSuccess ? retrievalLabel(health.data.retrieval) : '…' },
          {
            k: 'Kết quả đang hiển thị',
            v: tab === 'regulations'
              ? (catalog.isSuccess ? String(items.length) : '…')
              : (sampleQa.isSuccess ? String(sampleQa.data.total_filtered) : '…'),
          },
        ].map((s) => (
          <div key={s.k} className="bg-paper px-5 py-4">
            <p className="kicker">{s.k}</p>
            <p className="font-semibold text-2xl sm:text-3xl mt-1" data-testid={`text-stat-${fold(s.k).replace(/\s+/g, '-')}`}>{s.v}</p>
            {s.hint && <p className="text-xs text-muted-foreground mt-0.5 font-mono">{s.hint}</p>}
          </div>
        ))}
      </div>

      {/* Parallel section switcher */}
      <div
        role="tablist"
        aria-label="Phân khu thư viện kiến thức"
        className="mt-8 grid sm:grid-cols-2 gap-3"
      >
        <button
          type="button"
          role="tab"
          aria-selected={tab === 'regulations'}
          onClick={() => setTab('regulations')}
          data-testid="tab-library-regulations"
          className={cn(
            'flex items-start gap-3 rounded-lg border p-4 text-left transition-colors',
            tab === 'regulations'
              ? 'border-seal bg-paper shadow-sm'
              : 'border-border bg-muted/30 hover:bg-paper/70',
          )}
        >
          <div className={cn('w-9 h-9 rounded-md grid place-items-center shrink-0', tab === 'regulations' ? 'bg-seal/12 text-seal' : 'bg-muted text-muted-foreground')}>
            <BookOpenText className="w-4 h-4" />
          </div>
          <div className="min-w-0">
            <p className="font-semibold text-sm flex items-center gap-2">
              <span>1. Văn bản quy định</span>
              <span className="font-mono text-xs text-muted-foreground">({catalog.data?.length ?? health.data?.documents ?? 0})</span>
            </p>
            <p className="text-xs text-muted-foreground mt-0.5">
              Kho văn bản cắt theo Điều – Khoản phục vụ truy xuất trực tiếp có lọc thời hiệu.
            </p>
          </div>
        </button>

        <button
          type="button"
          role="tab"
          aria-selected={tab === 'sample_qa'}
          onClick={() => setTab('sample_qa')}
          data-testid="tab-library-sample-qa"
          className={cn(
            'flex items-start gap-3 rounded-lg border p-4 text-left transition-colors',
            tab === 'sample_qa'
              ? 'border-seal bg-paper shadow-sm'
              : 'border-border bg-muted/30 hover:bg-paper/70',
          )}
        >
          <div className={cn('w-9 h-9 rounded-md grid place-items-center shrink-0', tab === 'sample_qa' ? 'bg-seal/12 text-seal' : 'bg-muted text-muted-foreground')}>
            <MessageSquareText className="w-4 h-4" />
          </div>
          <div className="min-w-0">
            <p className="font-semibold text-sm flex items-center gap-2">
              <span>2. Thư viện 500 câu hỏi &amp; câu trả lời mẫu</span>
              <span className="font-mono text-xs text-muted-foreground">({qaTotal})</span>
            </p>
            <p className="text-xs text-muted-foreground mt-0.5">
              Bộ 500 câu hỏi sinh viên kèm câu trả lời chính thức (Tầng A &amp; Tầng B) và câu trả lời mẫu tham khảo.
            </p>
          </div>
        </button>
      </div>

      {/* TAB 1: VĂN BẢN QUY ĐỊNH */}
      {tab === 'regulations' && (
        <section role="tabpanel" aria-label="Văn bản quy định">
          <div className="mt-6 space-y-3">
            <div className="relative">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground" aria-hidden="true" />
              <input type="search" className="field pl-9" placeholder="Tìm theo tên, mã văn bản, lĩnh vực hoặc phiên bản…" value={q} onChange={(e) => setQ(e.target.value)}
                aria-label="Tìm văn bản" data-testid="input-search-library" />
            </div>

            {categories.length > 0 && (
              <div className="flex flex-wrap gap-1.5" role="group" aria-label="Lọc theo lĩnh vực">
                <button
                  type="button"
                  onClick={() => setSelectedCat('ALL')}
                  className={cn('chip !py-1 !px-3 !text-xs', selectedCat === 'ALL' && '!border-seal !bg-seal/10 !text-seal font-medium')}
                >
                  Tất cả ({catalog.data?.length ?? 0})
                </button>
                {categories.map((cat) => (
                  <button
                    key={cat}
                    type="button"
                    onClick={() => setSelectedCat(cat)}
                    className={cn('chip !py-1 !px-3 !text-xs', selectedCat === cat && '!border-seal !bg-seal/10 !text-seal font-medium')}
                  >
                    {cat}
                  </button>
                ))}
              </div>
            )}
          </div>

          <div className="mt-6">
            {catalog.isLoading && <SkeletonLines rows={5} />}
            {catalog.isError && <ErrorPanel message={describeError(catalog.error)} onRetry={() => catalog.refetch()} retrying={catalog.isFetching} />}
            {catalog.isSuccess && catalog.data.length === 0 && (
              <EmptyPanel title="Chưa có văn bản nào" icon={<Library className="w-5 h-5" />}>Quản trị viên cần tải lên hoặc lập chỉ mục văn bản trước khi tra cứu.</EmptyPanel>
            )}
            {catalog.isSuccess && catalog.data.length > 0 && items.length === 0 && (
              <EmptyPanel title="Không có văn bản khớp">Thử từ khóa hoặc lĩnh vực khác, ví dụ “học bổng” hoặc “đào tạo”.</EmptyPanel>
            )}
            <ol className="divide-y divide-border border-y border-border">
              {items.map((d, i) => {
                const meta = metaByRid.get(d.rid);
                return (
                  <motion.li key={d.rid} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: Math.min(i, 12) * 0.03 }}
                    className="group grid grid-cols-[2.5rem_1fr_auto] gap-3 items-center py-4">
                    <span className="font-mono text-xs text-muted-foreground">{String(i + 1).padStart(3, '0')}</span>
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <p className="font-semibold text-base sm:text-lg leading-snug">{d.title}</p>
                        {(d.is_mock ?? meta?.is_mock ?? (meta ? meta.kind === 'demo' : false)) ? (
                          <span className="inline-flex items-center rounded px-1.5 py-0.5 text-[.64rem] font-mono uppercase tracking-wider bg-ochre/15 text-ochre font-semibold">
                            [MOCK] Mô phỏng
                          </span>
                        ) : (
                          <span className="inline-flex items-center rounded px-1.5 py-0.5 text-[.64rem] font-mono uppercase tracking-wider bg-primary/10 text-primary font-semibold">
                            Chính thức ĐHHP
                          </span>
                        )}
                        {meta && (
                          <span className={cn(
                            'inline-flex items-center rounded px-1.5 py-0.5 text-[.64rem] font-mono uppercase tracking-wider',
                            meta.active ? 'bg-jade/12 text-jade' : 'bg-ochre/15 text-ochre',
                          )}>
                            {meta.active ? 'Đang hiệu lực' : 'Bản cũ'}
                          </span>
                        )}
                        {meta?.category && (
                          <span className="rounded bg-muted px-1.5 py-0.5 text-[.66rem] text-muted-foreground">{meta.category}</span>
                        )}
                      </div>
                      <p className="text-xs text-muted-foreground font-mono mt-1 flex flex-wrap items-center gap-x-2 gap-y-0.5">
                        <span>{d.rid}{d.version ? ` · Bản ${d.version}` : ''}</span>
                        {meta && <span>· {meta.article_count} điều · {meta.chunk_count} đoạn</span>}
                        {meta?.valid_from && (
                          <span className="inline-flex items-center gap-1">
                            <CalendarDays className="w-3 h-3" aria-hidden="true" />
                            Từ {formatDate(meta.valid_from)}{meta.valid_until ? ` đến ${formatDate(meta.valid_until)}` : ''}
                          </span>
                        )}
                      </p>
                    </div>
                    <Link href={`/?q=${encodeURIComponent(`Văn bản "${d.title}" (mã ${d.rid}) quy định những gì?`)}`}
                      className="btn btn-ghost btn-sm opacity-75 group-hover:opacity-100" data-testid={`link-ask-${d.rid}`}>
                      <span className="hidden sm:inline">Hỏi về văn bản</span> <ArrowUpRight />
                    </Link>
                  </motion.li>
                );
              })}
            </ol>
          </div>
        </section>
      )}

      {/* TAB 2: THƯ VIỆN SONG SONG 500 CÂU HỎI & CÂU TRẢ LỜI MẪU */}
      {tab === 'sample_qa' && (
        <section role="tabpanel" aria-label="Thư viện 500 câu hỏi và câu trả lời mẫu" data-testid="panel-sample-qa-library">
          <div className="mt-6 rounded-lg border border-border bg-muted/35 px-4 py-3 text-xs text-muted-foreground flex items-start gap-2.5">
            <ShieldCheck className="w-4 h-4 text-jade shrink-0 mt-0.5" aria-hidden="true" />
            <p>
              <strong className="text-foreground">Nguyên tắc minh bạch nguồn:</strong> Các mục gắn nhãn{' '}
              <span className="text-jade font-medium">Chính thức Tầng B</span> được đối chiếu trực tiếp từ thông báo của Trường ĐH Hải Phòng / Bộ GD&amp;ĐT;
              các mục <span className="text-primary font-medium">Câu trả lời mẫu · Chờ xác minh</span> là bản hướng dẫn tham khảo để sinh viên tra nhanh đầu mối phòng ban và giúp quản trị viên hoàn thiện văn bản gốc (không tự động dùng thay văn bản chính thức trong mục Hỏi đáp bảo thủ).
            </p>
          </div>

          <div className="mt-5 space-y-3">
            <div className="relative">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground" aria-hidden="true" />
              <input
                type="search"
                className="field pl-9"
                placeholder="Tìm trong 500 câu hỏi & câu trả lời mẫu (ví dụ: học phí, ký túc xá, TOEIC, mở lớp học lại)…"
                value={qaQuery}
                onChange={(e) => { setQaQuery(e.target.value); setQaPage(1); }}
                aria-label="Tìm trong thư viện 500 câu hỏi mẫu"
                data-testid="input-search-sample-qa"
              />
            </div>

            {/* Origin & provenance filters */}
            <div className="flex flex-wrap items-center gap-1.5" role="group" aria-label="Lọc theo loại câu trả lời">
              {[
                { id: 'ALL', label: `Tất cả (${qaTotal})` },
                { id: 'verified_tier_b', label: `Chính thức Tầng B (${qaOrigins.verified_tier_b ?? 0})` },
                ...((qaOrigins.tier_a_official ?? 0) > 0
                  ? [{ id: 'tier_a_official', label: `Văn bản Tầng A (${qaOrigins.tier_a_official ?? 0})` }]
                  : []),
                ...((qaOrigins.tier_a_mock ?? 0) > 0
                  ? [{ id: 'tier_a_mock', label: `Quy chế [MOCK] (${qaOrigins.tier_a_mock ?? 0})` }]
                  : []),
                { id: 'sample_draft', label: `Câu trả lời mẫu (${qaOrigins.sample_draft ?? 0})` },
                { id: 'expired_or_unverified', label: `Hết hạn / chờ cập nhật (${qaOrigins.expired_or_unverified ?? 0})` },
              ].map((opt) => (
                <button
                  key={opt.id}
                  type="button"
                  onClick={() => { setQaOrigin(opt.id); setQaPage(1); }}
                  data-testid={`filter-origin-${opt.id}`}
                  className={cn('chip !py-1 !px-3 !text-xs', qaOrigin === opt.id && '!border-seal !bg-seal/10 !text-seal font-medium')}
                >
                  {opt.label}
                </button>
              ))}
            </div>

            <div className="flex flex-wrap items-center gap-2 text-xs">
              <label className="flex items-center gap-1.5">
                <span className="text-muted-foreground">Chủ đề:</span>
                <select
                  className="field !h-8 !py-0 !px-2.5 !text-xs !w-auto"
                  value={qaCat}
                  onChange={(e) => { setQaCat(e.target.value); setQaPage(1); }}
                  aria-label="Lọc theo chủ đề"
                  data-testid="select-sample-qa-category"
                >
                  <option value="ALL">Tất cả 12 chủ đề</option>
                  {(sampleQa.data?.summary.by_category || []).map((c) => (
                    <option key={c.category} value={c.category}>{c.category} ({c.count})</option>
                  ))}
                </select>
              </label>

              <label className="flex items-center gap-1.5">
                <span className="text-muted-foreground">Nguồn gốc câu hỏi:</span>
                <select
                  className="field !h-8 !py-0 !px-2.5 !text-xs !w-auto"
                  value={qaProv}
                  onChange={(e) => { setQaProv(e.target.value); setQaPage(1); }}
                  aria-label="Lọc theo nguồn gốc câu hỏi"
                  data-testid="select-sample-qa-provenance"
                >
                  <option value="ALL">Tất cả nguồn gốc</option>
                  <option value="dhhp_real">SV ĐHHP thực tế (314)</option>
                  <option value="other_university_real">FAQ trường khác (71)</option>
                  <option value="synthetic">Câu tổng hợp (115)</option>
                </select>
              </label>
            </div>
          </div>

          <div className="mt-5">
            {sampleQa.isLoading && <SkeletonLines rows={6} />}
            {sampleQa.isError && <ErrorPanel message={describeError(sampleQa.error)} onRetry={() => sampleQa.refetch()} retrying={sampleQa.isFetching} />}
            {sampleQa.isSuccess && sampleQa.data.items.length === 0 && (
              <EmptyPanel title="Không tìm thấy câu hỏi phù hợp">Thử đổi từ khóa hoặc bỏ bớt bộ lọc chủ đề / nguồn câu trả lời.</EmptyPanel>
            )}

            {sampleQa.isSuccess && sampleQa.data.items.length > 0 && (
              <>
                <div className="space-y-3" data-testid="list-sample-qa">
                  {sampleQa.data.items.map((item: SampleQaItem) => {
                    const meta = ORIGIN_META[item.answer_origin] || ORIGIN_META.sample_draft;
                    const open = expandedIds.has(item.question_id);
                    const safeLinks = (item.source_urls || []).map((u) => safeHttpUrl(u)).filter(Boolean) as string[];
                    return (
                      <article
                        key={item.question_id}
                        className="rounded-lg border border-border bg-paper p-4 transition-colors hover:border-border/90"
                        data-testid={`card-sample-qa-${item.question_id}`}
                      >
                        <div className="flex flex-wrap items-start justify-between gap-2">
                          <div className="flex flex-wrap items-center gap-1.5 text-[.7rem]">
                            <span className="font-mono font-semibold text-muted-foreground">{item.question_id}</span>
                            <span className={cn('inline-flex items-center rounded px-1.5 py-0.5 font-medium', meta.badgeClass)}>
                              {meta.label}
                            </span>
                            <span className="rounded bg-muted px-1.5 py-0.5 text-muted-foreground">{item.category}</span>
                            <span className="rounded bg-muted/70 px-1.5 py-0.5 text-muted-foreground">
                              {PROVENANCE_LABELS[item.provenance] || item.provenance}
                            </span>
                            {item.frequency > 0 && (
                              <span className="font-mono text-seal font-medium">· {item.frequency} bài hỏi ĐHHP</span>
                            )}
                          </div>
                          <Link
                            href={`/?q=${encodeURIComponent(item.question)}`}
                            className="btn btn-ghost btn-sm !h-7 !px-2 text-xs shrink-0"
                          >
                            {item.is_sample_draft ? 'Hỏi kèm mẫu tham khảo' : 'Hỏi trên Trợ lý'} <ArrowUpRight className="w-3.5 h-3.5" />
                          </Link>
                        </div>

                        <h3 className="font-semibold text-[.98rem] leading-snug mt-2 text-foreground">
                          {item.question}
                        </h3>

                        <div className={cn('mt-2.5 text-sm leading-relaxed text-foreground/85 whitespace-pre-line', !open && 'line-clamp-3')}>
                          {item.sample_answer}
                        </div>

                        <div className="mt-3 pt-2.5 border-t border-border/60 flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground">
                          <div className="flex flex-wrap items-center gap-x-3 gap-y-1 min-w-0">
                            {item.office_contact && <span className="truncate">Đầu mối: <strong className="font-medium text-foreground/80">{item.office_contact}</strong></span>}
                            {safeLinks.slice(0, 2).map((href) => (
                              <a
                                key={href}
                                href={href}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="inline-flex items-center gap-1 text-seal hover:underline"
                              >
                                Nguồn tham chiếu <ExternalLink className="w-3 h-3" />
                              </a>
                            ))}
                          </div>
                          <button
                            type="button"
                            onClick={() => toggleExpand(item.question_id)}
                            className="inline-flex items-center gap-1 text-xs font-medium text-foreground hover:text-seal"
                          >
                            {open ? <>Thu gọn <ChevronUp className="w-3.5 h-3.5" /></> : <>Xem đầy đủ <ChevronDown className="w-3.5 h-3.5" /></>}
                          </button>
                        </div>
                      </article>
                    );
                  })}
                </div>

                {/* Pagination */}
                <div className="mt-6 flex items-center justify-between gap-3 text-xs text-muted-foreground">
                  <span>
                    Hiển thị trang <strong className="text-foreground">{sampleQa.data.page}</strong> / {sampleQa.data.total_pages} ({sampleQa.data.total_filtered} câu phù hợp)
                  </span>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      className="btn btn-outline btn-sm"
                      disabled={sampleQa.data.page <= 1}
                      onClick={() => setQaPage((p) => Math.max(1, p - 1))}
                    >
                      <ChevronLeft className="w-3.5 h-3.5" /> Trước
                    </button>
                    <button
                      type="button"
                      className="btn btn-outline btn-sm"
                      disabled={sampleQa.data.page >= sampleQa.data.total_pages}
                      onClick={() => setQaPage((p) => p + 1)}
                    >
                      Sau <ChevronRight className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>
              </>
            )}
          </div>
        </section>
      )}
    </div>
  );
}
