"""Dependency-free hybrid retriever for Vietnamese regulation text."""
from __future__ import annotations

import json
import math
import re
from collections import Counter
from datetime import date, datetime
from pathlib import Path

from .models import Chunk, RankedChunk
from .index_storage import atomic_write, index_write_lock
from .index_version import index_fingerprint
from .nlp import (
    ACADEMIC_TOKEN_ALIASES,
    NORMALIZED_VI_STOPWORDS,
    accent_key,
    accented_content_tokens,
    content_tokens,
    fold_vi,
    fold_vi_tokens,
    has_diacritics,
    normalize,
    strip_accents,
)
from .retrieval_features import ChunkFeatures, _matched_reverse_aliases, chunk_features
from .question_focus import causal_consequence, causal_focus, facet_supported, question_focus, reward_amount, tuition_amount_supported
from .semantic import SemanticEncoder
from .settings import MODELS


INDEX_SCHEMA_VERSION = 2


class StaleIndexError(ValueError):
    """The saved chunks were built with outdated source or extraction rules."""


class HybridSearcher:
    def __init__(self, config):
        self.config = config
        self.chunks: list[Chunk] = []
        self._freqs: list[Counter] = []
        self._lengths: list[int] = []
        self._folded_freqs: list[Counter] = []
        self._folded_lengths: list[int] = []
        self._folded_heading_sets: list[frozenset[str]] = []
        self._features: list[ChunkFeatures] = []
        self._idf: dict[str, float] = {}
        self._folded_idf: dict[str, float] = {}
        self._avg_len = 0.0
        self._folded_avg_len = 0.0
        self.semantic: SemanticEncoder | None = None
        self.semantic_error = ""

    @staticmethod
    def _folded_index_tokens(text: str) -> list[str]:
        """Symmetric folded tokens built strictly from fold_vi/fold_vi_tokens + academic aliases."""
        raw = [tok for tok in fold_vi_tokens(text) if tok not in NORMALIZED_VI_STOPWORDS]
        expanded: list[str] = []
        for tok in raw:
            expanded.append(tok)
            alias = ACADEMIC_TOKEN_ALIASES.get(tok)
            if alias:
                expanded.extend(fold_vi(" ".join(alias)).split())
        rev = _matched_reverse_aliases(raw)
        if rev:
            expanded.extend(rev)
        return expanded

    @property
    def provider(self) -> str:
        return "bm25+multilingual-e5" if self.semantic and self.semantic.available else "bm25"

    def build(self, chunks: list[Chunk]) -> None:
        self.chunks = chunks
        # Backfill folded_text on every chunk so legacy/in-memory chunks always
        # participate identically in the symmetric fold_vi retrieval channel.
        for chunk in chunks:
            if not chunk.folded_text:
                chunk.folded_text = fold_vi(
                    f"{chunk.rid} {chunk.version} {chunk.reg_title} {chunk.art_heading} {self._clause_body(chunk)}"
                )
        # Symmetric folded BM25 channel (identical fold_vi for index & query).
        folded_token_lists = [self._folded_index_tokens(chunk.folded_text) for chunk in chunks]
        self._folded_freqs = [Counter(tokens) for tokens in folded_token_lists]
        self._folded_lengths = [len(tokens) for tokens in folded_token_lists]
        self._folded_avg_len = sum(self._folded_lengths) / max(1, len(self._folded_lengths))
        folded_df = Counter(token for freq in self._folded_freqs for token in freq)
        total = len(self.chunks)
        self._folded_idf = {
            token: math.log(1 + (total - count + 0.5) / (count + 0.5))
            for token, count in folded_df.items()
        }
        self._folded_heading_sets = [
            frozenset(self._folded_index_tokens(f"{chunk.version} {chunk.reg_title} {chunk.art_heading}"))
            for chunk in chunks
        ]
        # The splitter prepends the heading to every clause; index it once so
        # heading words are not counted twice on top of the heading boost.
        token_lists = [
            toks + _matched_reverse_aliases(toks)
            for chunk in chunks
            for toks in [accented_content_tokens(f"{chunk.rid} {chunk.version} {chunk.reg_title} {chunk.art_heading} {self._clause_body(chunk)}")]
        ]
        # Accent-sensitive index used as a tie-breaking / ranking bonus when
        # the student typed diacritics, so accented queries never regress.
        self._freqs = [Counter(self._index_forms(tokens)) for tokens in token_lists]
        self._lengths = [len(tokens) for tokens in token_lists]
        self._avg_len = sum(map(len, token_lists)) / max(1, len(token_lists))
        df = Counter(token for freq in self._freqs for token in freq)
        self._idf = {token: math.log(1 + (total - count + 0.5) / (count + 0.5)) for token, count in df.items()}
        # Build/load prepares every document once, even with semantics disabled.
        # Features live on chunks too, so Generator's classmethod calls reuse
        # the same evidence without depending on a particular searcher instance.
        self._features = [self._chunk_features(chunk) for chunk in chunks]
        if not self.config.semantic_enabled:
            self.semantic = None
            self.semantic_error = "Disabled by HV_SEMANTIC"
            return
        self.semantic = SemanticEncoder(self.config.embedding_model, MODELS)
        passages = [self._evidence_text(chunk) for chunk in chunks]
        if not self.semantic.build(passages, index_fingerprint=index_fingerprint(self.config)):
            self.semantic_error = self.semantic.error
        else:
            self.semantic_error = self.semantic.cache_error

    def save(self, path: str, article_version: str | None = None, index_fingerprint: str | None = None) -> None:
        destination = Path(path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        content = json.dumps({
            "schema_version": INDEX_SCHEMA_VERSION,
            "article_version": article_version,
            "index_fingerprint": index_fingerprint,
            "chunks": [chunk.to_dict() for chunk in self.chunks],
        }, ensure_ascii=False, indent=2).encode("utf-8")
        with index_write_lock(destination):
            try:
                previous = destination.read_bytes()
            except FileNotFoundError:
                previous = None
            if previous is not None:
                try:
                    data = json.loads(previous)
                    valid = (
                        isinstance(data, dict)
                        and data.get("schema_version", 1) in {1, INDEX_SCHEMA_VERSION}
                        and isinstance(data.get("chunks"), list)
                    )
                    if valid:
                        for chunk in data["chunks"]:
                            Chunk.from_dict(chunk)
                except (ValueError, TypeError, KeyError):
                    valid = False
                # A rebuild after corruption must not destroy a good backup.
                if valid:
                    atomic_write(destination.with_suffix(".json.bak"), previous)
            atomic_write(destination, content)

    @classmethod
    def load(cls, path: str, config, article_version: str | None = None, index_fingerprint: str | None = None):
        """Load a saved index.

        When an expected article version or fingerprint is given, a missing
        or mismatched value raises ``StaleIndexError`` before any embeddings
        are built, so the caller can rebuild instead.
        """
        def read_index(index_path: Path):
            try:
                return json.loads(index_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                raise ValueError("Index bị lỗi hoặc không đọc được. Hãy chạy lại 'python manage.py ingest'.") from exc

        index_path = Path(path)
        try:
            data = read_index(index_path)
        except ValueError:
            backup = index_path.with_suffix(".json.bak")
            if not backup.exists():
                raise
            data = read_index(backup)
        schema_version = data.get("schema_version", 1)
        if schema_version not in {1, INDEX_SCHEMA_VERSION}:
            raise ValueError(f"Index schema version {schema_version} không được hỗ trợ. Hãy chạy lại 'python manage.py ingest'.")
        if article_version is not None and data.get("article_version") != article_version:
            raise StaleIndexError(
                f"Index article version {data.get('article_version')!r} khác phiên bản hiện tại {article_version!r}."
            )
        if index_fingerprint is not None and data.get("index_fingerprint") != index_fingerprint:
            raise StaleIndexError("Indexed sources, uploaded documents or chunking settings have changed.")
        if not isinstance(data.get("chunks"), list):
            raise ValueError("Index không hợp lệ: thiếu danh sách chunks. Hãy chạy lại 'python manage.py ingest'.")
        try:
            chunks = [Chunk.from_dict(item) for item in data.get("chunks", [])]
        except (KeyError, TypeError) as exc:
            raise ValueError("Index không tương thích với phiên bản hiện tại. Hãy chạy lại 'python manage.py ingest'.") from exc
        searcher = cls(config)
        searcher.build(chunks)
        return searcher

    def search(self, query: str, top_k: int | None = None, ref_date: str | None = None, include_expired: bool = False) -> list[RankedChunk]:
        if not self.chunks:
            return []
        q_tokens = content_tokens(query)
        q_folded = fold_vi(query)
        q_folded_tokens = self._folded_index_tokens(q_folded)
        if not q_tokens and not q_folded_tokens:
            return []
        q_has_acc = has_diacritics(query)
        q_folded_freq = Counter(q_folded_tokens)
        q_freq = Counter(self._query_form(token) for token in accented_content_tokens(query))
        normalized_query = " ".join(q_tokens)
        doc_codes = self.extract_doc_codes(query)
        try:
            semantic_scores = self.semantic.similarities(query) if self.semantic and self.semantic.available else []
            if semantic_scores:
                self.semantic_error = ""
        except Exception as exc:
            # A runtime model/CPU error must degrade to BM25 instead of
            # dropping the user's request.
            self.semantic_error = f"Semantic query fallback: {type(exc).__name__}: {exc}"
            # Keep the initialized encoder: one transient query failure must
            # not disable semantic search for every subsequent request.
            semantic_scores = []
        lexical_scores: list[float] = []
        candidates = []
        k1, b = 1.5, 0.75
        folded_word_count = len(q_folded.split())
        for index, (chunk, freq) in enumerate(zip(self.chunks, self._freqs)):
            if not self._is_valid(chunk, ref_date, include_expired):
                continue
            # 1. Primary symmetric folded BM25 channel (same fold_vi on index & query)
            f_freq = self._folded_freqs[index]
            f_len = self._folded_lengths[index]
            folded_bm25 = 0.0
            for token, q_count in q_folded_freq.items():
                tf = f_freq.get(token, 0)
                if tf:
                    folded_bm25 += self._folded_idf.get(token, 0.0) * (
                        tf * (k1 + 1) / (tf + k1 * (1 - b + b * f_len / max(1, self._folded_avg_len))) * min(q_count, 2)
                    )
            folded_heading = self._folded_heading_sets[index]
            folded_bm25 += sum(self._folded_idf.get(token, 0.0) * 2.0 for token in q_folded_freq if token in folded_heading)
            if folded_word_count > 1 and q_folded in chunk.folded_text:
                folded_bm25 += 3.0

            # 2. Exact-accent ranking bonus when the student typed diacritics
            features = self._features[index]
            accent_bonus = 0.0
            if q_has_acc:
                length = self._lengths[index]
                accent_bm25 = 0.0
                for token, q_count in q_freq.items():
                    if not token.startswith("a:"):
                        continue
                    term_freq = freq.get(token, 0)
                    if term_freq:
                        accent_bm25 += self._idf.get(token, 0.0) * (
                            term_freq * (k1 + 1) / (term_freq + k1 * (1 - b + b * length / max(1, self._avg_len))) * min(q_count, 2)
                        )
                accent_bm25 += sum(
                    self._idf.get(token, 0.0) * 2.0
                    for token in q_freq
                    if token.startswith("a:") and token in features.heading_forms
                )
                if len(q_tokens) > 1 and normalized_query in features.normalized_text:
                    accent_bm25 += 1.0
                accent_bonus = 0.20 * accent_bm25

            bm25 = folded_bm25 + accent_bonus
            if doc_codes:
                id_folded = fold_vi(f"{chunk.rid} {chunk.version}")
                if any(re.search(rf"(?<!\d){re.escape(code)}(?!\d)", id_folded) for code in doc_codes):
                    bm25 += 8.0
                elif any(re.search(rf"(?<!\d){re.escape(code)}(?!\d)", chunk.folded_text) for code in doc_codes):
                    bm25 += 3.0
            candidates.append((index, chunk, bm25))
            lexical_scores.append(bm25)

        if not candidates:
            return []
        lexical_peak = max(lexical_scores) or 1.0
        results: list[RankedChunk] = []
        for index, chunk, bm25 in candidates:
            vec = semantic_scores[index] if semantic_scores else 0.0
            # Blend normalized lexical relevance with cosine semantic
            # relevance. BM25 remains the complete fallback when the local
            # model is unavailable, so existing deployments do not regress.
            score = (
                self.config.bm25_weight * (bm25 / lexical_peak)
                + (1 - self.config.bm25_weight) * max(0.0, vec)
            ) if semantic_scores else bm25
            results.append(RankedChunk(chunk=chunk, score=score, bm25=bm25, vec=vec))
        results.sort(key=lambda item: item.score, reverse=True)
        return results[: top_k or self.config.top_k]

    # Evidence checks compare words with their diacritics. Stripping accents
    # merges unrelated Vietnamese words ("bóng đá" vs "học bổng ... tối đa",
    # "hộ" vs "họ"), which must not count as support for an answer. A query
    # word typed without diacritics still matches on its unaccented form.

    @staticmethod
    def _term_forms(term: str) -> tuple[str, str]:
        """The accent-sensitive ("a:") and unaccented ("s:") forms of a word."""
        return f"a:{accent_key(term)}", f"s:{strip_accents(term)}"

    @staticmethod
    def _query_form(term: str) -> str:
        """Compare with diacritics only when the student typed them."""
        return f"a:{accent_key(term)}" if has_diacritics(term) else f"s:{term}"

    @classmethod
    def _index_forms(cls, tokens: list[str]) -> list[str]:
        return [form for token in tokens for form in cls._term_forms(token)]

    @classmethod
    def _phrase_index(cls, tokens: list[str]) -> set[tuple[str, str]]:
        return {
            (left, right)
            for first, second in zip(tokens, tokens[1:])
            for left in cls._term_forms(first)
            for right in cls._term_forms(second)
        }

    @staticmethod
    def _clause_body(chunk: Chunk) -> str:
        """Clause text without the article heading the splitter prepends."""
        text = chunk.text
        heading = (chunk.art_heading or "").strip()
        if heading and text.startswith(heading):
            return text[len(heading):].lstrip()
        return text

    @classmethod
    def _evidence_text(cls, chunk: Chunk) -> str:
        return f"{chunk.art_heading}\n{cls._clause_body(chunk)}"

    @staticmethod
    def _raw_words(text: str) -> list[str]:
        """Every lowercase word, stopwords included, for adjacency checks."""
        return re.findall(r"\w+", normalize(text).lower())

    @classmethod
    def _chunk_features(cls, chunk: Chunk) -> ChunkFeatures:
        return chunk_features(chunk, cls)

    @classmethod
    def _supported_terms(cls, query: str, chunk: Chunk) -> set[str]:
        """Query word forms that a clause (with its heading) states."""
        return cls._evidence_support(query, chunk)[0]

    @classmethod
    def _evidence_support(cls, query: str, chunk: Chunk) -> tuple[set[str], set[str]]:
        """Supported query word forms, and those that also anchor the topic.

        An abbreviation such as "ĐRL" stands for the whole phrase "điểm rèn
        luyện". It supports a query word only when the query uses at least
        two consecutive words of that phrase, so the syllable "điểm" of
        "điểm danh" is not credited to a clause that only mentions ĐRL.

        A supported word anchors the topic when its reading is unambiguous:
        it was typed with diacritics, or, typed without them, the clause also
        has it next to one of its neighbours in the question. A lone
        unaccented syllable is ambiguous ("bong" is both "bóng" and "bổng");
        the neighbour tells the readings apart ("giai bong da" never occurs
        in "học bổng ... tối đa"). Numbers never anchor a topic.
        """
        features = cls._chunk_features(chunk)
        return cls._support_from_features(query, features.evidence_words, features.evidence_pairs, features.alias_pairs)

    @classmethod
    def _support_from_features(cls, query, words, pairs, aliases):
        sequence = [cls._query_form(term) for term in accented_content_tokens(query)]
        supported = {form for form in sequence if form in words}
        in_phrase: set[str] = set()
        for left, right in zip(sequence, sequence[1:]):
            if (left, right) in aliases:
                supported.update((left, right))
                in_phrase.update((left, right))
        raw_sequence = [cls._query_form(word) for word in cls._raw_words(query)]
        if len(set(raw_sequence)) > 1:
            # Adjacency is checked both on content words (so a stopword
            # between them does not matter) and on the raw wording (so a
            # neighbour that is a stopword, e.g. "bao" in "bao luu", counts).
            for neighbours in (zip(sequence, sequence[1:]), zip(raw_sequence, raw_sequence[1:])):
                in_phrase.update(form for pair in neighbours if pair in pairs for form in pair)
        if len(set(raw_sequence)) == 1 or len(set(sequence)) == 1:
            # A single content word (e.g. "wifi", "OneGate là gì?", "IELTS là gì?")
            # has no content-word neighbour to disambiguate with. Anchor it only when
            # the clause literally contains that exact unaccented word (never via
            # accent-stripping collisions like "ngu"->"ngữ", "bong"->"bổng") or when
            # the query itself kept diacritics.
            for form in supported:
                if form.startswith("a:") or f"a:{form[2:]}" in words:
                    in_phrase.add(form)
        anchored = {
            form for form in supported
            if not form[2:].isdigit() and (form.startswith("a:") or form in in_phrase)
        }
        return supported, anchored

    @classmethod
    def _query_forms(cls, query: str) -> list[str]:
        return list(dict.fromkeys(cls._query_form(term) for term in accented_content_tokens(query)))

    _DOC_CODE_PREFIX_FOLDED_RE = re.compile(
        r"\b(?:qd|quyet\s+dinh|tb|thong\s+bao|kh|ke\s+hoach|vbhn|van\s+ban\s+hop\s+nhat|"
        r"quy\s+che(?:\s+dao\s+tao)?|tt|thong\s+tu|nd|nghi\s+dinh)\s+(?:so\s+)?(\d{2,5})\b"
    )
    _DOC_CODE_SLASH_RE = re.compile(r"(?i)(?<!\w)(\d{2,5})/(?:qđ|qd|tb|kh|vbhn|tt|nđ|nd)[-\w]*")
    _DOC_META_WORDS_ASCII = frozenset({
        "qd", "quyet", "dinh", "tb", "thong", "bao", "kh", "ke", "hoach",
        "vbhn", "van", "ban", "hop", "nhat", "tt", "tu", "nd", "nghi",
        "noi", "dung", "nhung", "ve", "trong", "cua", "gom", "co",
        "muc", "dieu", "khoan", "so", "hieu", "quy", "che", "dao", "tao",
        "tra", "cuu", "xem", "tim", "kiem", "toan", "goc", "chi", "tiet", "cai",
    })

    @classmethod
    def extract_doc_codes(cls, text: str) -> set[str]:
        norm = normalize(text or "")
        folded = fold_vi(norm)
        codes = {m.group(1) for m in cls._DOC_CODE_PREFIX_FOLDED_RE.finditer(folded)}
        codes.update(m.group(1) for m in cls._DOC_CODE_SLASH_RE.finditer(norm))
        return codes

    @classmethod
    def _doc_code_matches_chunk(
        cls,
        doc_codes: set[str],
        chunk: Chunk,
        *,
        id_only: bool = False,
        rid_only: bool = False,
    ) -> bool:
        if not doc_codes:
            return False
        if rid_only:
            hay = fold_vi(chunk.rid)
        elif id_only:
            hay = fold_vi(f"{chunk.rid} {chunk.version}")
        else:
            hay = chunk.folded_text or fold_vi(f"{chunk.rid} {chunk.version} {chunk.reg_title} {chunk.text}")
        return any(re.search(rf"(?<!\d){re.escape(code)}(?!\d)", hay) for code in doc_codes)

    @classmethod
    def _is_pure_doc_code_lookup(cls, query: str, doc_codes: set[str]) -> bool:
        if not doc_codes:
            return False
        rem = [
            term for term in fold_vi(query).split()
            if term not in NORMALIZED_VI_STOPWORDS
            and not cls._is_non_specific(term)
            and term not in cls._DOC_META_WORDS_ASCII
            and term not in doc_codes
        ]
        return len(rem) == 0

    @classmethod
    def lexical_coverage(cls, query: str, hit: RankedChunk | list[RankedChunk]) -> float:
        """Fraction of meaningful query terms directly supported by a hit.

        Raw BM25 values depend on corpus size and cannot be used as a global
        confidence scale. Coverage is stable and lets the engine abstain from
        a document that merely shares one generic word with a long query.
        """
        query_forms = cls._query_forms(query)
        if not query_forms:
            return 0.0
        doc_codes = cls.extract_doc_codes(query)
        pure_doc = cls._is_pure_doc_code_lookup(query, doc_codes)
        def coverage(item):
            if pure_doc and cls._doc_code_matches_chunk(doc_codes, item.chunk):
                return 1.0
            supported = cls._supported_terms(query, item.chunk)
            if doc_codes and cls._doc_code_matches_chunk(doc_codes, item.chunk):
                supported = set(supported) | {f"s:{c}" for c in doc_codes}
            return sum(form in supported for form in query_forms) / len(query_forms)
        return max(map(coverage, hit), default=0.0) if isinstance(hit, list) else coverage(hit)

    @classmethod
    def phrase_coverage(cls, query: str, hit: RankedChunk) -> float:
        """Measure adjacent query terms for reranking only, never refusal."""
        query_tokens = cls._query_forms(query)
        query_phrases = set(zip(query_tokens, query_tokens[1:]))
        if not query_phrases:
            return 0.0
        return len(query_phrases & cls._chunk_features(hit.chunk).ranking_pairs) / len(query_phrases)

    @classmethod
    def _credit_quantity_topic(cls, query: str) -> str:
        """Identify the topic of a credit-quantity lookup, not eligibility.

        Keep the student's accents for coverage checks. Conversational
        "sinh viên cần" and structural "số ... hệ" are not the requested
        credit category; in particular "cần" must not favour "chuyên cần".
        """
        words = cls._raw_words(query)
        forms = [strip_accents(word) for word in words]
        text = " ".join(forms)
        if "tin chi" not in text or not any(
            marker in text for marker in ("bao nhieu", "may tin chi", "so tin chi")
        ):
            return ""
        fillers = {"sinh", "vien", "can", "so", "he"}
        return " ".join(word for word, form in zip(words, forms) if form not in fillers)

    _ISSUE_DATE_PREFIX_RE = re.compile(
        r"(?i)(?:số\s+[\w/-]+|(?:/(?:tb|qđ|qd|kh|vbhn|tt|nđ|nd)[-\w]*)|ban\s+hành|ký)\s+ngày\s+\d{1,2}/\d{1,2}/20\d{2}"
    )
    _DMY_DATE_RE = re.compile(r"\b(\d{1,2})/(\d{1,2})/(20\d{2})\b")

    @classmethod
    def notice_schedule_dates(cls, text: str) -> list[date]:
        """Extract operational schedule/deadline dates (excluding document issue dates)."""
        scrubbed = cls._ISSUE_DATE_PREFIX_RE.sub(" ", text or "")
        out: list[date] = []
        for d_s, m_s, y_s in cls._DMY_DATE_RE.findall(scrubbed):
            try:
                out.append(date(int(y_s), int(m_s), int(d_s)))
            except ValueError:
                continue
        return out

    @classmethod
    def rerank_by_coverage(
        cls,
        query: str,
        hits: list[RankedChunk],
        *,
        ref_date: str | None = None,
    ) -> list[RankedChunk]:
        """Prefer the evidence that covers most of the student's question.

        BM25 remains the retrieval score; coverage is a transparent second
        stage that fixes a broad document winning over the exact clause.
        For focused questions, put individually supported clauses first:
        the engine's pool-level evidence gate must not let a weaker first
        hit borrow subject/predicate support from a later clause when the
        generator selects its primary passage. Other lookups retain their
        topic/quantity ranking (e.g. generic "điều kiện nhận" wording).
        """
        peak_score = max((hit.score for hit in hits), default=0.0) or 1.0
        peak_bm25 = max((hit.bm25 for hit in hits), default=0.0) or 1.0
        focus = question_focus(query)
        query_terms = set(content_tokens(query))
        asks_for_conditions = {"dieu", "kien"}.issubset(query_terms)
        # "Điều kiện nhận ..." describes the requested kind of rule, not
        # its subject. Matching those words must not outweigh the topic
        # (e.g. scholarship criteria vs foreign-language requirements).
        topic_query = " ".join(
            word for word in cls._raw_words(query)
            if strip_accents(word) not in {"dieu", "kien", "nhan"}
        ) if asks_for_conditions else query
        topic_query = focus.topic if focus.kind or "|" in query else topic_query
        topic_query = topic_query if cls._query_forms(topic_query) else query
        credit_topic = cls._credit_quantity_topic(query)
        credit_terms = set(content_tokens(credit_topic))
        graduation_total = {"tot", "nghiep"}.issubset(credit_terms) and not (
            credit_terms & {"an", "khoa", "luan", "thuc", "tap", "lai"}
        )
        has_focus = bool(cls._question_focus(query)) or bool(focus.kind) or bool(causal_focus(query))
        amounts = [
            reward_amount(cls._chunk_features(hit.chunk).body_ascii) for hit in hits
            if cls.has_specific_evidence(query, [hit])
        ] if focus.kind == "amount" and focus.maximum else []
        units = {amount[0] for amount in amounts if amount}
        reward_sources = {
            hit.chunk.rid for hit in hits
            if focus.kind == "amount" and focus.maximum and cls.has_specific_evidence(query, [hit])
        }
        comparable_amounts = focus.kind == "amount" and focus.maximum and len(units) == 1 and len(reward_sources) == 1
        doc_codes = cls.extract_doc_codes(query)
        q_ascii_norm = strip_accents(normalize(query)).lower()
        asks_grad = bool(re.search(r"\b(?:thac\s+si|tien\s+si|cao\s+hoc|sau\s+dai\s+hoc)\b", q_ascii_norm))
        asks_second_prog = bool(re.search(r"\b(?:thu\s+2|thu\s+hai|song\s+nganh|hai\s+chuong\s+trinh|van\s+bang\s+2|van\s+bang\s+thu\s+hai|vb2)\b", q_ascii_norm))
        asks_clc = bool(re.search(r"\b(?:chat\s+luong\s+cao|clc|thiet\s+ke\s+game|vi\s+mach|ban\s+dan|acca|logistic)\b", q_ascii_norm))
        asks_non_regular = bool(re.search(r"\b(?:vua\s+lam\s+vua\s+hoc|vlvh|tu\s+xa|dao\s+tao\s+thuong\s+xuyen|nuoc\s+ngoai)\b", q_ascii_norm))
        asks_definition = bool(re.search(r"\bla\s+gi\b", q_ascii_norm))
        asks_schedule_or_how = bool(re.search(
            r"\b(?:khi\s+nao|bao\s+gio|thoi\s+gian|lich|han|nhu\s+the\s+nao|the\s+nao|cach|o\s+dau|qua\s+dau|cong\s+nao|kenh\s+nao)\b",
            q_ascii_norm,
        ))
        # Temporal recency & active-term preference applies ONLY to period notices/plans
        # (TB/KH) so newer operational notices beat older semester notices without letting
        # newer procedural catalogs (e.g. OneGate) outrank permanent Decisions (QĐ).
        ref_dt: date | None = None
        if ref_date and not doc_codes and not re.search(r"\b(?:quy dinh cu|ban cu|phien ban cu|so sanh|khac nhau|nam 2024)\b", q_ascii_norm):
            try:
                ref_dt = date.fromisoformat(ref_date)
            except ValueError:
                ref_dt = None
        valid_from_ordinals: list[int] = []
        notice_rids: set[str] = set()
        if ref_dt is not None:
            for h in hits:
                if (
                    re.search(r"/(?:tb|kh)-", h.chunk.rid.lower())
                    and h.chunk.valid_from
                    and re.fullmatch(r"\d{4}-\d{2}-\d{2}", h.chunk.valid_from)
                ):
                    try:
                        vf = date.fromisoformat(h.chunk.valid_from)
                        if vf <= ref_dt:
                            valid_from_ordinals.append(vf.toordinal())
                            notice_rids.add(h.chunk.rid)
                    except ValueError:
                        pass
        vf_min = min(valid_from_ordinals) if valid_from_ordinals else 0
        vf_max = max(valid_from_ordinals) if valid_from_ordinals else 0
        vf_span = vf_max - vf_min
        specific_topic_forms = {
            cls._query_form(term) for term in accented_content_tokens(topic_query)
            if not cls._is_non_specific(term)
        }

        def rank(hit: RankedChunk) -> float:
            base_rel = (hit.score / peak_score) if hit.score > 0 else (hit.bm25 / peak_bm25)
            coverage = cls.lexical_coverage(topic_query, hit)
            phrase = cls.phrase_coverage(topic_query, hit)
            if specific_topic_forms and not doc_codes:
                supported_here = cls._supported_terms(topic_query, hit.chunk)
                if not (supported_here & specific_topic_forms):
                    # Generic boilerplate words ("trường", "tổ chức", "sinh viên") alone
                    # must not promote an off-topic clause above a higher-scoring retrieval hit.
                    coverage = 0.0
                    phrase = 0.0
            value = (
                (0.40 * coverage)
                + (0.30 * phrase)
                + (0.30 * base_rel)
            )
            if doc_codes:
                if cls._doc_code_matches_chunk(doc_codes, hit.chunk, rid_only=True):
                    value += 0.55
                elif cls._doc_code_matches_chunk(doc_codes, hit.chunk, id_only=True):
                    value += 0.15
            if asks_definition and hit.chunk.seq == 1:
                # Definition asks ("OneGate là gì?") should prefer the overview/Mục 1 section.
                value += 0.12
            if ref_dt is not None and coverage >= 0.45:
                is_period_notice = bool(re.search(r"/(?:tb|kh)-", hit.chunk.rid.lower()))
                if is_period_notice:
                    # Penalize older/past-window notices relative to the newest notice instead of
                    # giving a positive bonus that could let a TB outrank a permanent Decision (QĐ).
                    if len(notice_rids) >= 2 and vf_span >= 30 and hit.chunk.valid_from and re.fullmatch(r"\d{4}-\d{2}-\d{2}", hit.chunk.valid_from):
                        try:
                            vf_ord = date.fromisoformat(hit.chunk.valid_from).toordinal()
                            if vf_min <= vf_ord <= vf_max:
                                value -= 0.18 * ((vf_max - vf_ord) / vf_span)
                        except ValueError:
                            pass
                    sched_dates = cls.notice_schedule_dates(hit.chunk.text)
                    if len(notice_rids) >= 2 and sched_dates and max(sched_dates) < ref_dt:
                        value -= 0.28
                    elif not sched_dates and asks_schedule_or_how:
                        # Within a notice, timing/procedure asks prefer the schedule/steps clause
                        # over an eligibility/subject-only intro clause.
                        value -= 0.18
            title_heading_ascii = strip_accents(f"{hit.chunk.reg_title} {hit.chunk.art_heading}").lower()
            heading_ascii = strip_accents(hit.chunk.art_heading).lower()
            if not asks_grad and re.search(r"\b(?:thac\s+si|tien\s+si|cao\s+hoc|sau\s+dai\s+hoc)\b", title_heading_ascii):
                value -= 0.25
            if not asks_second_prog and re.search(r"\b(?:thu\s+2|song\s+nganh|van\s+bang\s+thu\s+hai|vb2)\b", heading_ascii):
                value -= 0.22
            if not asks_clc and re.search(r"\b(?:chat\s+luong\s+cao|clc)\b", heading_ascii):
                value -= 0.18
            if not asks_non_regular and re.search(r"\b(?:vua\s+lam\s+vua\s+hoc|vlvh|tu\s+xa|nuoc\s+ngoai)\b", heading_ascii):
                value -= 0.18
            # When asking specifically about tuition fees (not scholarships), prefer tuition-rate
            # articles over scholarship/admission-incentive articles that merely mention tuition.
            if re.search(r"\bhoc\s+phi\b", q_ascii_norm) and not re.search(r"\bhoc\s+bong\b", q_ascii_norm):
                if re.search(r"\bhoc\s+bong\b", heading_ascii) and not re.search(r"\bhoc\s+phi\b", heading_ascii):
                    value -= 0.25
            if asks_for_conditions:
                evidence = cls._chunk_features(hit.chunk).body_lower
                # "Từ" alone also occurs in funding/payment descriptions,
                # so it does not establish an eligibility condition.
                if any(marker in evidence for marker in ("khi ", "tối thiểu", "không được", "phải", "điều kiện", "được xét", "chỉ xét")):
                    value += 0.18 * coverage
            if credit_topic:
                # A credit question needs an amount in the clause body.
                # Heading/topic overlap alone cannot distinguish attendance,
                # thesis credits, and the full graduation requirement.
                body = cls._chunk_features(hit.chunk).body_ascii
                if re.search(r"\b\d+(?:[.,]\d+)?\s+tin\s+chi\b", body):
                    coverage = cls.lexical_coverage(credit_topic, hit)
                    value += 0.45 * coverage
                    if graduation_total and any(
                        marker in body for marker in ("tich luy du", "chuong trinh dao tao")
                    ):
                        value += 0.30 * coverage
            return value
        return sorted(
            hits,
            key=lambda hit: (
                cls.has_specific_evidence(query, [hit]) if has_focus else True,
                (reward_amount(cls._chunk_features(hit.chunk).body_ascii) or ("", 0))[1] if comparable_amounts else 0,
                rank(hit),
            ),
            reverse=True,
        )

    # Written with diacritics so that, e.g., "dạ" (a polite particle) does not
    # also discard "đá"; unaccented query words compare on stripped forms.
    _generic_institutional_words = (
        "đại", "học", "trường", "sinh", "viên", "quy", "định", "văn", "bản",
        "tổ", "chức", "có", "cơ", "sở", "số", "yêu", "cầu", "bộ", "làm", "vào", "ở",
        "đào", "tạo", "thủ", "tục", "hpu", "đhhp", "dhhp",
    )
    _conversational_words = ("em", "mình", "gặp", "xin", "ạ", "dạ", "muốn", "gồm")
    _non_specific_accented = frozenset(map(accent_key, _generic_institutional_words + _conversational_words))
    _non_specific_ascii = frozenset(map(strip_accents, _generic_institutional_words + _conversational_words))

    # Unaccented spellings of a non-specific word that are also meaningful
    # words: "da" is "dạ" (particle) but also "đá" (bóng đá) and "đa" (tối đa).
    _ambiguous_unaccented = frozenset({"da"})

    @classmethod
    def _is_non_specific(cls, term: str) -> bool:
        if has_diacritics(term):
            return accent_key(term) in cls._non_specific_accented
        if term in cls._ambiguous_unaccented:
            return False
        return term in cls._non_specific_ascii

    @classmethod
    def _yes_no_focus(cls, query: str) -> str:
        """The proposition asked about in Vietnamese ``có ... không``.

        A long subject (e.g. "ký túc xá") must not hide an unsupported
        predicate ("wifi"). Keep accents: "cơ" is not the question marker
        "có", although both may be typed as "co" without diacritics.
        """
        words = cls._raw_words(query)
        starts = set(cls._term_forms("có"))
        ends = set(cls._term_forms("không"))
        for start, word in enumerate(words):
            if cls._query_form(word) in starts:
                for end in range(start + 1, len(words)):
                    if cls._query_form(words[end]) in ends:
                        return " ".join(words[start + 1:end])
                break
        return ""

    @classmethod
    def _question_focus(cls, query: str) -> str:
        """Separate a requested feature from its location in descriptive asks.

        In "Wifi ở ký túc xá thế nào?", the location is not evidence about
        wifi. Recognize question structure, never a list of feature topics.
        Match markers with the same accent rules as evidence words.
        """
        yes_no = cls._yes_no_focus(query)
        if yes_no:
            return yes_no
        words = cls._raw_words(query)
        polite = set(form for word in cls._conversational_words for form in cls._term_forms(word))
        while words and cls._query_form(words[-1]) in polite:
            words.pop()
        forms = [cls._query_form(word) for word in words]
        for ending in (
            ("như", "thế", "nào"), ("thế", "nào"), ("ra", "sao"), ("như", "nào"),
            ("là", "gì"), ("là", "bao", "nhiêu"),
        ):
            if len(words) <= len(ending):
                continue
            if not all(form in cls._term_forms(marker) for form, marker in zip(forms[-len(ending):], ending)):
                continue
            topic = words[:-len(ending)]
            # Strip leading temporal scope modifiers ("Năm 2024, TOEIC tối thiểu là bao nhiêu?").
            if len(topic) > 2 and cls._query_form(topic[0]) in cls._term_forms("năm") and re.fullmatch(r"20\d{2}", topic[1]):
                topic = topic[2:]
            # These introduce a request for rules/information, rather than
            # naming the requested subject ("Chính sách học phí ...").
            for prefix in (("chính", "sách"), ("quy", "định"), ("thông", "tin"), ("thủ", "tục"), ("mức",), ("muốn",), ("xin",)):
                if all(cls._query_form(word) in cls._term_forms(marker) for word, marker in zip(topic, prefix)) and len(topic) > len(prefix):
                    topic = topic[len(prefix):]
                    break
            locations = set(form for word in ("ở", "tại", "trong", "của") for form in cls._term_forms(word))
            for index, word in enumerate(topic):
                if index and cls._query_form(word) in locations:
                    return " ".join(topic[:index])
            return " ".join(topic)
        return ""

    @classmethod
    def _off_topic_guard_violated(cls, original_query: str, hit: RankedChunk) -> bool:
        """Answer-relevance gate: verify the candidate passage actually answers the question's focus,
        interrogated unit/dimension, intact domain concepts, and target cohort rather than bag-of-words overlap.
        """
        raw_cased = normalize(original_query)
        raw_norm = raw_cased.lower()
        q_ascii = strip_accents(raw_norm)
        features = cls._chunk_features(hit.chunk)
        body_lower = features.body_lower
        body_ascii = features.body_ascii

        # 0a. Explicit official document number reference (e.g. "QĐ 1063", "VBHN 5205"):
        # a candidate chunk from an unrelated document that never cites that code cannot answer it.
        doc_codes = cls.extract_doc_codes(original_query)
        if doc_codes and not cls._doc_code_matches_chunk(doc_codes, hit.chunk):
            return True

        # 0b. High-risk intact domain concepts: must genuinely appear in the candidate passage,
        # never matched via incidental shared words ("điểm" + "thi", "hải phòng", "nội trú", etc.).
        evidence_ascii = f"{strip_accents(hit.chunk.art_heading).lower()} {body_ascii}"

        # 0c. Explicit cohort code (e.g. "K24", "K25", "K26", "K27"): if the student names a
        # specific cohort, a passage that never mentions that cohort or a range covering it cannot match.
        q_cohorts = [int(n) for n in re.findall(r"\bk(2[0-9])\b", q_ascii)]
        if q_cohorts:
            full_doc_ascii = strip_accents(f"{hit.chunk.reg_title} {evidence_ascii}").lower()
            has_cohort = any(
                re.search(rf"\b(?:k|khoa\s*){num}\b", full_doc_ascii)
                for num in q_cohorts
            )
            if not has_cohort and re.search(r"\b(?:tat\s+ca\s+cac\s+khoa|cac\s+khoa\s+con\s+lai)\b", full_doc_ascii):
                has_cohort = True
            if not has_cohort:
                for m in re.finditer(r"\btu\s+khoa\s+(\d{2})(?:\s*\([^)]*\))?\s+tro\s+ve\s+truoc\b", full_doc_ascii):
                    if any(num <= int(m.group(1)) for num in q_cohorts):
                        has_cohort = True
                        break
            if not has_cohort:
                for m in re.finditer(r"\btu\s+khoa\s+(\d{2})(?:\s*\([^)]*\))?\s+tro\s+(?:di|ve\s+sau)\b", full_doc_ascii):
                    if any(num >= int(m.group(1)) for num in q_cohorts):
                        has_cohort = True
                        break
            if not has_cohort:
                return True

        for q_pat, b_pat in (
            (r"\b(?:phuc\s+khao|phuc\s+tra)\b", r"\b(?:phuc\s+khao|phuc\s+tra)\b"),
            (r"\bthoi\s+tiet\b", r"\bthoi\s+tiet\b"),
            (r"\b(?:ky\s+tuc\s+xa|ktx)\b", r"\b(?:ky\s+tuc\s+xa|ktx)\b"),
            (r"\bnoi\s+tru\b", r"\b(?:ky\s+tuc\s+xa|ktx|noi\s+tru)\b"),
            (r"\bbao\s+luu\b", r"\b(?:bao\s+luu|nghi\s+hoc\s+tam\s+thoi)\b"),
            (r"\bhoc\s+vuot\b", r"\bhoc\s+vuot\b"),
            (r"\brut\s+(?:bot\s+)?hoc\s+phan\b", r"\brut\s+(?:bot\s+)?hoc\s+phan\b"),
            (r"\b(?:lich\s+hoc|thoi\s+khoa\s+bieu)\b", r"\b(?:lich\s+hoc|thoi\s+khoa\s+bieu)\b"),
            (r"\b(?:chuan\s+dau\s+ra|cdr)\b", r"\b(?:chuan\s+dau\s+ra|cdr)\b"),
            (r"\bgom\s+lop\b", r"\b(?:gom\s+lop|mo\s+lop)\b"),
            (r"\bdiem\s+uu\s+tien\b", r"\bdiem\s+uu\s+tien\b"),
            (r"\b(?:nghi\s+tet|lich\s+nghi(?:\s+le)?)\b[^?]{0,30}\b2027\b", r"\b(?:nghi\s+tet|nghi\s+le)[^.]{0,80}2027\b"),
            (r"\b(?:dieu\s+kien\s+(?:xet\s+)?tot\s+nghiep|cong\s+nhan\s+tot\s+nghiep)\b", r"\b(?:xet\s+(?:cong\s+nhan\s+)?tot\s+nghiep|dieu\s+kien\s+(?:xet\s+)?tot\s+nghiep|cong\s+nhan\s+tot\s+nghiep)\b"),
            (r"\b(?:quan\s+an|nha\s+hang|tra\s+sua|ca\s+phe)\b", r"\b(?:quan\s+an|nha\s+hang|tra\s+sua|ca\s+phe)\b"),
        ):
            if re.search(q_pat, q_ascii) and not re.search(b_pat, evidence_ascii):
                return True

        # 0c. Anti-confusion guard: "học lại / điểm F / trượt môn" must NEVER fall into a scholarship
        # or student-title exclusion clause ("không có học phần điểm F") when the student did not ask about scholarships.
        title_heading_ascii = strip_accents(f"{hit.chunk.reg_title} {hit.chunk.art_heading}").lower()
        if (
            re.search(r"\b(?:hoc\s+lai|thi\s+lai|diem\s+f|rot\s+mon|truot\s+mon)\b", q_ascii)
            and not re.search(r"\b(?:hoc\s+bong|hbkkht|danh\s+hieu|khen\s+thuong|sinh\s+vien\s+gioi|sinh\s+vien\s+xuat\s+sac)\b", q_ascii)
        ):
            if (
                re.search(r"\b(?:hoc\s+bong|danh\s+hieu|khen\s+thuong)\b", title_heading_ascii)
                and not re.search(r"\b(?:dang\s+ky\s+hoc\s+lai|phai\s+hoc\s+lai|hoc\s+phan\s+bat\s+buoc)\b", body_ascii)
            ):
                return True

        # 0f. Anti-confusion guard: "điều kiện xét tốt nghiệp" / "xét tốt nghiệp đại học" must NEVER
        # be answered by scholarships, library textbook-return notices, OneGate copy forms, or CĐR-only docs
        # unless the student specifically asked about CĐR / thư viện / OneGate / giấy chứng nhận tạm thời.
        if (
            re.search(r"\b(?:dieu\s+kien\s+(?:xet\s+)?tot\s+nghiep|xet\s+tot\s+nghiep)\b", q_ascii)
            and not re.search(r"\b(?:chuan\s+dau\s+ra|cdr|ngoai\s+ngu|tin\s+hoc|thu\s+vien|giao\s+trinh|onegate|ban\s+sao|chung\s+nhan\s+tot\s+nghiep\s+tam\s+thoi|qldt0[18])\b", q_ascii)
        ):
            if (
                re.search(r"\b(?:hoc\s+bong|thu\s+vien|chuan\s+dau\s+ra|onegate|mot\s+cua)\b", title_heading_ascii)
                and not re.search(r"\b(?:tich\s+luy\s+du\s+so\s+tin\s+chi|diem\s+trung\s+binh\s+tich\s+luy\s+cua\s+toan\s+khoa|dieu\s+kien\s+xet\s+cong\s+nhan\s+tot\s+nghiep)\b", body_ascii)
            ):
                return True

        # 0g. Anti-confusion guard: "điểm rèn luyện / ĐRL" or "chuẩn đầu ra / CĐR" queries without
        # SV5T/scholarship/award wording must hit their dedicated regulation (1057/TB-ĐHHP or 2079/QĐ-ĐHHP),
        # never an incidental criterion inside Sinh viên 5 tốt (24-QĐ/HSV) or a scholarship/title notice.
        if (
            re.search(r"\b(?:diem\s+ren\s+luyen|ket\s+qua\s+ren\s+luyen|drl|chuan\s+dau\s+ra|cdr)\b", q_ascii)
            and not re.search(r"\b(?:sinh\s+vien\s+5\s+tot|sv5t|hoc\s+bong|hbkkht|danh\s+hieu|khen\s+thuong|tinh\s+nguyen)\b", q_ascii)
        ):
            if (
                re.search(r"\b(?:sinh\s+vien\s+5\s+tot|hoc\s+bong|danh\s+hieu|khen\s+thuong)\b", title_heading_ascii)
                and not re.search(r"\b(?:thang\s+diem\s+ren\s+luyen|quy\s+trinh\s+danh\s+gia\s+diem\s+ren\s+luyen)\b", body_ascii)
            ):
                return True

        # 0d. Anti-confusion guard: "bảo lưu / nghỉ học tạm thời" asks must NEVER be answered
        # by an expulsion-review notice ("buộc thôi học") or by CĐR transfer for dual-degree ("song ngành").
        if re.search(r"\b(?:bao\s+luu|nghi\s+hoc\s+tam\s+thoi)\b", q_ascii):
            if (
                not re.search(r"\b(?:buoc\s+thoi\s+hoc|xu\s+ly\s+thoi\s+hoc|canh\s+bao|het\s+thoi\s+han\s+bao\s+luu)\b", q_ascii)
                and re.search(r"\b(?:xu\s+ly\s+thoi\s+hoc|buoc\s+thoi\s+hoc)\b", title_heading_ascii)
                and not re.search(r"\b(?:thu\s+tuc\s+bao\s+luu|don\s+xin\s+nghi\s+hoc\s+tam\s+thoi|ctsv03)\b", body_ascii)
            ):
                return True
            if (
                not re.search(r"\b(?:chuan\s+dau\s+ra|cdr|chung\s+chi|song\s+nganh|hai\s+chuong\s+trinh|chuong\s+trinh\s+thu\s+hai)\b", q_ascii)
                and re.search(r"\b(?:chuan\s+dau\s+ra|ngoai\s+ngu|tin\s+hoc)\b", title_heading_ascii)
            ):
                return True
            if (
                re.search(r"\b(?:mot\s+ky|1\s+ky|bao\s+nhieu\s+(?:ky|hoc\s+ky|nam)|toi\s+da|dieu\s+kien\s+bao\s+luu|co\s+duoc\s+khong)\b", q_ascii)
                and not re.search(r"\b(?:toi\s+da|hoc\s+ky|thoi\s+gian\s+bao\s+luu|dieu\s+kien\s+bao\s+luu)\b", body_ascii)
            ):
                return True

        # 0e. Anti-confusion guard: general KTX / ký túc xá queries must NOT be answered solely by the
        # 1st-year CLC admission scholarship waiver when the student did not ask about CLC/ưu đãi đầu vào.
        if (
            re.search(r"\b(?:ky\s+tuc\s+xa|ktx)\b", q_ascii)
            and not re.search(r"\b(?:chat\s+luong\s+cao|clc|hoc\s+bong|uu\s+dai|tan\s+sinh\s+vien)\b", q_ascii)
        ):
            if (
                re.search(r"\b(?:chat\s+luong\s+cao|clc|tuyen\s+sinh)\b", title_heading_ascii)
                and not re.search(r"\b(?:gia\s+phong|le\s+phi\s+ky\s+tuc\s+xa|noi\s+quy\s+ky\s+tuc\s+xa|dang\s+ky\s+o\s+ky\s+tuc\s+xa)\b", body_ascii)
            ):
                return True

        # 0. Explicit single-year scope: a regulation effective only in 2026 cannot answer an explicit 2024 query
        years = set(re.findall(r"\b(20\d{2})\b", raw_norm))
        if len(years) == 1:
            year = next(iter(years))
            if year not in body_lower and hit.chunk.version != year:
                vf_year = (hit.chunk.valid_from or "")[:4]
                vu_year = (hit.chunk.valid_until or "9999")[:4]
                if (vf_year and year < vf_year) or (vu_year and year > vu_year):
                    return True

        # 1. Subjective advisory asks ("Nên học/chọn...", "có nên đăng ký không?")
        if re.search(r"\bnên\s+(?:học|chọn|thi|đổi|đăng\s+ký)\b", raw_norm) or re.search(
            r"\bcó\s+nên\b", raw_norm
        ):
            if not re.search(r"\b(?:nên|khuyến\s+nghị)\b", body_lower):
                return True

        # 2. Named-major curriculum/quality review or major offering/discontinuation
        if not re.search(r"\b(?:song\s+ngành|chuyển\s+ngành|hai\s+ngành)\b", raw_norm):
            if re.search(
                r"\b(?:các\s+)?ngành\b.+?\b(?:học\s+(?:như\s+thế\s+nào|thế\s+nào|những\s+gì|có\s+khó\s+không|có\s+ổn\s+không|trực\s+tiếp)|cơ\s+hội\s+việc\s+làm|chất\s+lượng\s+giảng\s+dạy)",
                raw_norm,
            ):
                if not re.search(r"\b(?:chương\s+trình\s+đào\s+tạo\s+ngành|cơ\s+hội\s+việc\s+làm|môn\s+học\s+chuyên\s+ngành)\b", body_lower):
                    return True
            if re.search(r"\btrường\s+có\s+(?:bỏ|mở|tuyển\s+sinh|đào\s+tạo)\s+(?:chương\s+trình\s+)?ngành\b", raw_norm):
                if not re.search(r"\b(?:bỏ\s+ngành|mở\s+ngành|ngừng\s+tuyển\s+sinh|danh\s+mục\s+ngành)\b", body_lower):
                    return True

        # 3. Idiomatic compound terms must occur as intact adjacent bigrams, never split across unrelated clauses
        for w1, w2 in (
            ("điểm", "chuẩn"), ("xét", "tuyển"), ("lịch", "thi"), ("thi", "lại"),
            ("mở", "lớp"), ("nước", "ngoài"), ("hủy", "đăng"), ("hoàn", "lại"),
            ("bảng", "điểm"), ("vùng", "tuyển"), ("sớm", "hơn"), ("điểm", "cũ"),
            ("trùng", "nhau"), ("hết", "hạn"), ("thực", "tập"), ("phụ", "thu"),
        ):
            w1_a, w2_a = strip_accents(w1), strip_accents(w2)
            if re.search(rf"\b{w1}\s+{w2}\b", raw_norm) or (
                not has_diacritics(raw_norm) and re.search(rf"\b{w1_a}\s+{w2_a}\b", q_ascii)
            ):
                req_pairs = {
                    (left, right)
                    for left in cls._term_forms(w1)
                    for right in cls._term_forms(w2)
                }
                if not (req_pairs & features.evidence_pairs):
                    return True

        # "chuyên ngành" (when not "không chuyên") must match as an intact bigram, not "không chuyên ... ngành"
        if re.search(r"(?<!không\s)\bchuyên\s+ngành\b", raw_norm):
            if "chuyên ngành" not in body_lower:
                return True

        # 4. Specific admission/external/course/weekend/reissue/tampering qualifiers must be present when explicitly asked
        for phrase in (
            "sửa điểm", "cấp lại", "học bạ", "thi năng khiếu", "luyện thi", "ôn thi", "ôn tập", "gần trường",
            "trường đại học khác", "trường khác", "công nghệ số", "tin học cơ sở",
            "ở hải phòng", "có làm việc", "thứ bảy", "chủ nhật", "điểm thành phần",
            "hiện tại", "học kỳ 1 hay học kỳ 2",
        ):
            if re.search(rf"\b{re.escape(phrase)}\b", raw_norm) and phrase not in body_lower:
                return True

        # 5. Financial / fee answer-dimension check: a question explicitly asking about tuition/fees/refunds
        # cannot be answered by a non-financial clause that mentions no fee/monetary policy at all.
        if re.search(r"\b(?:học\s+phí|lệ\s+phí|phụ\s+thu|hoàn\s+tiền|hoàn\s+lại\s+tiền|miễn\s+đóng\s+tiền)\b", raw_norm) or (
            not has_diacritics(raw_norm)
            and re.search(r"\b(?:hoc\s+phi|le\s+phi|phu\s+thu|hoan\s+tien|hoan\s+lai\s+tien|mien\s+dong\s+tien)\b", q_ascii)
        ):
            if not re.search(
                r"\b(?:hoc\s+phi|le\s+phi|phu\s+phi|phu\s+thu|kinh\s+phi|tien|dong|vnd|mien|giam|hoan)\b",
                body_ascii,
            ):
                return True

        # 6. Counted-unit answer-type check ("bao nhiêu người / nguyện vọng / đợt / kỹ năng"):
        # the passage must quantify or address the interrogated unit, not an unrelated quantity.
        for unit_pat, body_unit_pat in (
            (r"\b(?:bao\s+nhiêu|mấy)\s+(?:người|sinh\s+viên|bạn|học\s+viên)\b", r"\b\d+\s*(?:sinh\s+viên|người|học\s+viên)\b"),
            (r"\b(?:bao\s+nhiêu|mấy)\s+nguyện\s+vọng\b", r"\bnguyện\s+vọng\b"),
            (r"\bnợ\s+(?:bao\s+nhiêu|mấy|quá\s+\d+)\s+(?:tín\s+chỉ|học\s+phần|môn)\b", r"\bnợ\b"),
        ):
            if re.search(unit_pat, raw_norm) and not re.search(body_unit_pat, body_lower):
                return True

        # 7. Target cohort / program / named-major check:
        # "Sinh viên sư phạm / liên thông / tại chức..." must not borrow rules for "hộ nghèo" or general cohorts.
        for cohort in ("sư phạm", "liên thông", "vừa làm vừa học", "tại chức", "cao đẳng", "thạc sĩ", "văn bằng 2"):
            if re.search(rf"\b{re.escape(cohort)}\b", raw_norm):
                cohort_pat = r"\b(?:văn\s+bằng\s+2|văn\s+bằng\s+thứ\s+hai)\b" if cohort == "văn bằng 2" else rf"\b{re.escape(cohort)}\b"
                if not re.search(cohort_pat, body_lower):
                    return True

        # 8. Post-"nhưng ... thì" contrastive interrogated-action check:
        # In "Đã X rồi nhưng Y thì [HỎI]?", background premise X must not mask an unsupported action in [HỎI].
        contrast_m = re.search(r"\bnhưng\b.+?\bthì\s+(.+)$", raw_norm)
        if contrast_m:
            asked_clause = contrast_m.group(1)
            asked_clause_clean = re.sub(
                r"\b(?:làm\s+thế\s+nào|như\s+thế\s+nào|thế\s+nào|ra\s+sao|có\s+được\s+không|được\s+không|hay\s+không|không)\b",
                " ",
                asked_clause,
            )
            asked_specific = [
                cls._query_form(term) for term in accented_content_tokens(asked_clause_clean)
                if not cls._is_non_specific(term) and not term.isdigit()
            ]
            if asked_specific:
                sup, anc = cls._evidence_support(asked_clause_clean, hit.chunk)
                if len(set(asked_specific) & sup) / len(set(asked_specific)) < 0.5 or not (set(asked_specific) & anc):
                    return True

        # 9. How-a-course-is-studied vs registration-only mismatch ("Học kỳ phụ học như thế nào")
        if re.search(r"\bhọc\s+kỳ\s+phụ\b.*\bhọc\s+(?:như\s+thế\s+nào|thế\s+nào)\b", raw_norm) and "đăng ký" not in raw_norm:
            if not re.search(r"\b(?:hình\s+thức\s+học|tổ\s+chức\s+giảng\s+dạy|số\s+tuần\s+học)\b", body_lower):
                return True

        # 10. Alphanumeric/acronym credential & program codes (general uppercase acronyms + known lowercase codes)
        acronym_synonyms = {
            "clc": r"\b(?:clc|chất\s+lượng\s+cao)\b",
            "gdtx": r"\b(?:gdtx|giáo\s+dục\s+thường\s+xuyên)\b",
            "hsa": r"\b(?:hsa|đánh\s+giá\s+năng\s+lực)\b",
            "tsa": r"\b(?:tsa|đánh\s+giá\s+tư\s+duy)\b",
            "b1": r"\b(?:b1|bậc\s+3)\b",
            "b2": r"\b(?:b2|bậc\s+4)\b",
            "c1": r"\b(?:c1|bậc\s+5)\b",
            "c2": r"\b(?:c2|bậc\s+6)\b",
            "gpa": r"\b(?:gpa|điểm\s+trung\s+bình|thang\s+điểm\s+4)\b",
            "drl": r"\b(?:đrl|điểm\s+rèn\s+luyện)\b",
            "đrl": r"\b(?:đrl|điểm\s+rèn\s+luyện)\b",
            "hbkkht": r"\b(?:hbkkht|học\s+bổng\s+khuyến\s+khích)\b",
            "ktx": r"\b(?:ktx|ký\s+túc\s+xá)\b",
            "cntt": r"\b(?:cntt|công\s+nghệ\s+thông\s+tin)\b",
            "gdqp": r"\b(?:gdqp|giáo\s+dục\s+quốc\s+phòng)\b",
            "gdtc": r"\b(?:gdtc|giáo\s+dục\s+thể\s+chất)\b",
            "cccd": r"\b(?:cccd|căn\s+cước)\b",
            "hpu": r"\b(?:hpu|đại\s+học\s+hải\s+phòng)\b",
            "dhhp": r"\b(?:đhhp|hpu|đại\s+học\s+hải\s+phòng)\b",
            "đhhp": r"\b(?:đhhp|hpu|đại\s+học\s+hải\s+phòng)\b",
            "bhyt": r"\b(?:bhyt|bảo\s+hiểm\s+y\s+tế)\b",
            "cdr": r"\b(?:cđr|cdr|chuẩn\s+đầu\s+ra)\b",
            "cđr": r"\b(?:cđr|cdr|chuẩn\s+đầu\s+ra)\b",
            "sv": r"\b(?:sv|sinh\s+viên)\b",
            "tbc": r"\b(?:tbc|trung\s+bình\s+chung)\b",
            "nvqs": r"\b(?:nvqs|nghĩa\s+vụ\s+quân\s+sự)\b",
            "nckh": r"\b(?:nckh|nghiên\s+cứu\s+khoa\s+học)\b",
            "ctsv": r"\b(?:ctsv|công\s+tác\s+sinh\s+viên)\b",
            "qldt": r"\b(?:qldt|quản\s+lý\s+đào\s+tạo)\b",
            "khtc": r"\b(?:khtc|kế\s+hoạch\s+[-–]\s+tài\s+chính|kế\s+hoạch\s+tài\s+chính)\b",
            "ktdb": r"\b(?:ktdb|khảo\s+thí)\b",
            "sv5t": r"\b(?:sv5t|sinh\s+viên\s+5\s+tốt)\b",
            "vbhn": r"\b(?:vbhn|văn\s+bản\s+hợp\s+nhất)\b",
        }
        explicit_codes = set(re.findall(r"\b(?:hsk\d*|icdl|ic3|aptis|pte|jlpt|topik|toefl|sat|b2|c1|c2|gdtx|hsa|tsa|clc)\b", raw_norm))
        # Also detect any uppercase Latin credential/code token (e.g. ICDL, APTIS, PTE) in single-sentence queries.
        # Multi-question inputs ("...? ...?") may ground each sentence from a complementary clause of the regulation.
        multi_question = raw_cased.count("?") >= 2
        if not raw_cased.isupper() and not multi_question:
            for tok in re.findall(r"\b[A-ZĐ][A-Z0-9Đ]{2,}\b", raw_cased):
                low_tok = tok.lower()
                if low_tok not in {"pdf", "otp", "sms", "atm", "ubnd", "vbhn"}:
                    explicit_codes.add(low_tok)
        for code in explicit_codes:
            pat = acronym_synonyms.get(code, rf"\b{re.escape(code)}\b")
            if not re.search(pat, body_lower) and not re.search(pat, body_ascii):
                return True

        # 11. Purpose-restriction asks ("chỉ để ngủ trưa có được không", "có được ... để dạy tiểu học ... không")
        if re.search(r"\bcó\b", raw_norm):
            purpose_match = re.search(r"\b(?:chỉ\s+)?để\s+(.+?)\s+(?:(?:có\s+)?được\s+)?không\b", raw_norm)
            if purpose_match:
                purpose = purpose_match.group(1)
                purpose_ordered = [
                    cls._query_form(term) for term in accented_content_tokens(purpose)
                    if not cls._is_non_specific(term)
                ]
                if purpose_ordered:
                    purpose_supported, purpose_anchored = cls._evidence_support(purpose, hit.chunk)
                    if purpose_ordered[0] not in purpose_supported or not (set(purpose_ordered) & purpose_anchored):
                        return True

        # 12. Accented venue/target-change permission ("có đổi sang địa điểm thực tập khác được không")
        if re.search(r"\bcó\s+(?:đổi|chuyển)\s+sang\b.+?\bđược\s+không\b", raw_norm):
            if not re.search(r"\b(?:đổi|chuyển|thay\s+đổi)\b", body_lower):
                return True

        return False

    @classmethod
    def has_specific_evidence(cls, query: str, hits: list[RankedChunk]) -> bool:
        """Reject coincidental overlap on only university-generic words.

        The clause must state at least half of the specific query words, and
        at least one of them unambiguously (see ``_evidence_support``), so an
        unaccented "giai bong da" is not answered from "học bổng ... tối đa".
        For "có ... không" and descriptive feature/location questions, that
        same clause must also anchor a specific word of the focus, not just
        the subject or location. Do not
        impose another ratio on the predicate: paraphrased verbs such as
        "ảnh hưởng" need not appear verbatim in a clause about graduation.
        """
        requested = question_focus(query)
        original_query = query
        query = requested.topic or query

        # Explicit official document number lookup ("QĐ 1063", "QĐ 1063 quy định những gì?", "VBHN 5205")
        doc_codes = cls.extract_doc_codes(original_query)
        if doc_codes and cls._is_pure_doc_code_lookup(original_query, doc_codes):
            for hit in hits:
                if cls._off_topic_guard_violated(original_query, hit):
                    continue
                if cls._doc_code_matches_chunk(doc_codes, hit.chunk):
                    body = cls._chunk_features(hit.chunk).body_ascii
                    if facet_supported(requested.kind, body):
                        return True
            return False

        # A standalone 1-word query (like "ngu", "quan", "anh", "thi", "an")
        # is almost always noise or an incomplete syllable in Vietnamese, NOT a
        # complete regulation lookup — unless it is a recognized academic alias
        # (GPA, ĐRL, HBKKHT...) or matches an uppercase/alphanumeric code in a
        # candidate clause (IELTS, TOEIC, VSTEP, MOS, B1, CCCD, VNeID...).
        raw_orig = cls._raw_words(original_query)
        if len(raw_orig) == 1:
            lone_ascii = strip_accents(raw_orig[0])
            if lone_ascii not in ACADEMIC_TOKEN_ALIASES:
                has_code = any(
                    any(
                        tok.lower() == lone_ascii and (
                            sum(c.isupper() for c in tok) >= 2
                            or (any(c.isalpha() for c in tok) and any(c.isdigit() for c in tok))
                        )
                        for tok in re.findall(r"[A-Za-z0-9]+", cls._evidence_text(h.chunk))
                    )
                    for h in hits
                )
                if not has_code:
                    return False

        groups = []
        focus = cls._question_focus(query)
        descriptive = bool(focus) and not cls._yes_no_focus(query)
        for text, minimum in ((query, 0.5), (focus, 0.0)):
            # Exclude ONLY the intact city-name bigram "Hải Phòng" / "hai phong"
            # from specific topic evidence so institutional mentions of "Đại học Hải Phòng"
            # cannot anchor out-of-scope unaccented queries, while preserving standalone
            # "phòng" (e.g. "phòng tuyển sinh", "phòng đào tạo").
            spec_text = re.sub(r"(?i)\b(?:hải|hai)\s+(?:phòng|phong)\b", " ", normalize(text))
            ordered_specific = list(dict.fromkeys(
                cls._query_form(term) for term in accented_content_tokens(spec_text) if not cls._is_non_specific(term)
            ))
            specific = set(ordered_specific)
            if text == query and not specific:
                return False
            if specific:
                groups.append((text, specific, minimum, True))
                if text == focus and descriptive:
                    # With an omitted preposition ("Wifi ký túc xá thế
                    # nào"), any later location words must not hide a
                    # missing leading topic. A single requested term need
                    # only be supported here; the full focus still needs
                    # its normal accent/phrase anchor. Keep neighbours for
                    # abbreviation support rather than testing it alone.
                    groups.append((text, {ordered_specific[0]}, 1.0, False))
        for hit in hits:
            if cls._off_topic_guard_violated(original_query, hit):
                continue
            body = cls._chunk_features(hit.chunk).body_ascii
            duration_evidence = requested.duration and bool(re.search(r"\bthoi (?:han|gian)\b", body))
            if not facet_supported(requested.kind, body) and not duration_evidence:
                continue
            if requested.kind == "monetary_amount":
                query_ascii = strip_accents(normalize(query)).lower()
                if "hoc phi" in query_ascii and not re.search(r"\b(?:tro cap|hoc bong|sinh hoat)\b", query_ascii):
                    if not tuition_amount_supported(body):
                        continue
            if requested.kind == "conditions":
                category = re.search(r"\b(?:loại|loai)\s+(\w+)", query)
                if category and cls._query_form(category[1]) not in cls._supported_terms(query, hit.chunk):
                    continue
            if requested.kind in {"timing", "payment_time", "trigger", "actor", "amount", "monetary_amount", "conditions"}:
                terms = {cls._query_form(term) for term in accented_content_tokens(query)
                         if not cls._is_non_specific(term) and not term.isdigit()}
                if requested.kind == "trigger":
                    # The passive question operator need not be repeated in
                    # "Warning applies when ..."; keep every substantive term.
                    terms.difference_update(cls._term_forms("bị"))
                if requested.duration:
                    # Conjoined aspects may be grounded by complementary
                    # clauses; each clause must still state the whole subject.
                    terms -= {form for word in ("thời", "hạn", "gian") for form in cls._term_forms(word)}
                supported, anchored = cls._evidence_support(query, hit.chunk)
                if requested.kind == "actor":
                    # A procedure's document title may identify *what* is
                    # evaluated. The operation and actor still need body proof.
                    title = cls._chunk_features(hit.chunk).title
                    title_supported, _ = cls._support_from_features(query, title.words, title.pairs, title.aliases)
                    supported |= title_supported
                if not terms or not terms <= supported or not terms & anchored:
                    continue
            # Do not let the predicate hide an unsupported antecedent/event:
            # "forget homework" cannot borrow an unrelated training-score rule.
            prefix = cls._yes_no_subject(original_query)
            if prefix:
                terms = {cls._query_form(term) for term in accented_content_tokens(prefix)
                         if not cls._is_non_specific(term) and not term.isdigit()}
                supported = cls._supported_terms(prefix, hit.chunk)
                if terms and len(terms & supported) / len(terms) < 0.5:
                    continue
            cause = causal_focus(original_query)
            if cause:
                consequence = causal_consequence(original_query)
                effect_terms = {cls._query_form(term) for term in accented_content_tokens(consequence)
                                if not cls._is_non_specific(term) and not term.isdigit()}
                if not effect_terms <= cls._supported_terms(consequence, hit.chunk):
                    continue
                terms = {cls._query_form(term) for term in accented_content_tokens(cause)
                         if not cls._is_non_specific(term) and not term.isdigit()}
                if not terms or not any(
                    len(terms & supported) / len(terms) >= 0.5 and bool(terms & anchored)
                    for fields in cls._chunk_features(hit.chunk).conditions
                    for supported, anchored in [cls._support_from_features(cause, fields.words, fields.pairs, fields.aliases)]
                ):
                    continue
            for text, specific, minimum, require_anchor in groups:
                supported, anchored = cls._evidence_support(text, hit.chunk)
                covered = len(specific & supported) / len(specific)
                if covered < minimum or (require_anchor and not specific & anchored):
                    break
            else:
                return True
        return False

    @classmethod
    def _yes_no_subject(cls, query: str) -> str:
        words = cls._raw_words(query)
        predicate = cls._yes_no_focus(query)
        # Eligibility asks often describe a status in different words from the
        # source ("chưa học xong" vs "đã hoàn thành"). Apply this event guard
        # to consequences/rewards; ordinary eligibility retains its own gates.
        if not re.match(r"^(?:bi\b|duoc (?:cong|thuong)\b)", strip_accents(predicate)):
            return ""
        for index, word in enumerate(words):
            if cls._query_form(word) in cls._term_forms("có"):
                return " ".join(words[:index])
        return ""

    @classmethod
    def has_root_topic(cls, root: str, hit: RankedChunk) -> bool:
        topic = question_focus(root).topic
        specific = [cls._query_form(term) for term in accented_content_tokens(topic) if not cls._is_non_specific(term)]
        return bool(specific) and specific[0] in cls._supported_terms(topic, hit.chunk) and cls.has_specific_evidence(topic, [hit])

    @staticmethod
    def _is_valid(chunk: Chunk, ref_date: str | None, include_expired: bool = False) -> bool:
        if include_expired:
            return True
        if not ref_date:
            return True
        if not isinstance(ref_date, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", ref_date):
            return False
        try:
            at = date.fromisoformat(ref_date)
            if chunk.valid_from:
                if not isinstance(chunk.valid_from, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", chunk.valid_from):
                    return False
                start = date.fromisoformat(chunk.valid_from)
            else:
                start = date.min
            if chunk.valid_until:
                if not isinstance(chunk.valid_until, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", chunk.valid_until):
                    return False
                end = date.fromisoformat(chunk.valid_until)
            else:
                end = date.max
            return start <= at <= end
        except (ValueError, TypeError):
            # Invalid metadata must never make a document appear valid.
            return False
