"""Small, transparent query understanding rules for common student scenarios."""
from __future__ import annotations

from datetime import date
import re

from .nlp import accent_key, content_tokens, expand_academic_terms, normalize, strip_accents

MAX_COMPOUND_QUESTIONS = 4


def is_attendance_training_scenario(question: str) -> bool:
    q = strip_accents(normalize(question)).lower()
    def has_phrase(phrase: str) -> bool:
        return bool(re.search(rf"(?<!\w){re.escape(phrase)}(?!\w)", q))
    mentions_absence = any(has_phrase(term) for term in ("nghi", "vang mat", "bo hoc"))
    mentions_class_time = any(has_phrase(term) for term in ("tiet", "buoi hoc", "di hoc"))
    mentions_training = has_phrase("ren luyen") or has_phrase("drl")
    return mentions_absence and mentions_class_time and mentions_training


def _matches_follow_up_phrase(words: list[str], phrase: str, start: int = 0) -> bool:
    markers = phrase.split()
    candidate = words[start:start + len(markers)]
    return len(candidate) == len(markers) and all(
        accent_key(word) == accent_key(marker) or word == strip_accents(marker)
        for word, marker in zip(candidate, markers)
    )


def is_context_dependent(question: str) -> bool:
    """References/ellipses lack a standalone subject, even if words retrieve hits."""
    words = re.findall(r"\w+", normalize(question).lower())
    # A whole reference phrase is required: "đồ" is not the pronoun "đó",
    # and a final "không"/"sao" says nothing about the question's subject.
    for noun in ("cái", "điều", "việc", "trường hợp", "quy định", "mức", "khoản"):
        for demonstrative in ("đó", "này", "ấy", "kia"):
            if any(_matches_follow_up_phrase(words, f"{noun} {demonstrative}", index)
                   for index in range(len(words))):
                return True
    # A dimension without a subject ("Thế còn thời gian tối đa?") needs its
    # antecedent; a new named subject ("Thế còn học phí?") does not. Match the
    # whole remaining phrase so "thời gian thực tập" stays independent.
    facet_words = words
    for prefix in ("thế còn", "vậy còn", "còn"):
        if _matches_follow_up_phrase(words, prefix):
            facet_words = words[len(prefix.split()):]
            break
    for facet in (
        "thời gian", "thời gian tối đa", "thời gian tối thiểu", "thời hạn",
        "thời hạn tối đa", "thời hạn tối thiểu", "điều kiện", "mức tối đa", "mức tối thiểu",
        "hạn nộp", "hạn đóng", "cách đóng", "cách nộp", "nộp ở đâu", "đóng ở đâu",
        "nộp qua đâu", "đóng qua đâu", "lịch thu", "cổng nộp", "cổng đóng",
    ):
        for ending in ("", "là bao lâu", "bao lâu", "là bao nhiêu", "bao nhiêu", "thế nào", "như thế nào", "thì sao", "thì thế nào", "khi nào", "ở đâu"):
            phrase = f"{facet} {ending}".strip()
            if len(facet_words) == len(phrase.split()) and _matches_follow_up_phrase(facet_words, phrase):
                return True
    ellipses = (
        "còn điều kiện", "còn điều kiện nào khác", "còn trường hợp",
        "còn trường hợp nào khác", "còn gì", "còn gì nữa", "còn nữa không",
        "nói rõ hơn", "cụ thể hơn", "thế còn", "vậy còn", "nếu vậy", "nếu thế",
        "vậy thì", "thế thì", "tại sao", "vì sao", "được không", "thế nào",
        "như thế nào", "ra sao", "vậy sao", "sao vậy", "sao thế", "đó là gì",
        "bao nhiêu", "mấy lần",
    )
    variants = [words]
    if words and _matches_follow_up_phrase(words, "không", len(words) - 1):
        variants.append(words[:-1])
    return any(len(candidate) == len(phrase.split()) and _matches_follow_up_phrase(candidate, phrase)
               for candidate in variants for phrase in ellipses)


def is_contextual_follow_up(question: str) -> bool:
    """Recognise reference phrases or discourse prefixes, not isolated particles."""
    if is_context_dependent(question):
        return True
    words = re.findall(r"\w+", normalize(question).lower())
    prefixes = (
        "còn điều kiện", "còn trường hợp", "thế còn", "nói rõ hơn", "cụ thể hơn",
        "vậy còn", "vậy nếu", "nếu vậy", "nếu thế", "vậy thì", "thế thì",
    )
    return any(_matches_follow_up_phrase(words, phrase) for phrase in prefixes)


def is_conditional_follow_up(question: str) -> bool:
    """A named condition whose consequence is left open: "Nếu ... thì sao?".

    Unlike a bare reference, the question retrieves evidence on its own. It
    may still be asking how that condition affects the previous topic, so the
    engine looks for one clause supporting both, never borrowing either side.
    """
    words = re.findall(r"\w+", normalize(question).lower())
    while words and any(_matches_follow_up_phrase(words, particle, len(words) - 1)
                        for particle in ("ạ", "nhỉ", "vậy", "thế", "nhé")):
        words = words[:-1]
    opening = next((len(phrase.split()) for phrase in (
        "trong trường hợp", "trường hợp", "giả sử", "nếu như", "nếu", "lỡ", "nhỡ",
    ) if _matches_follow_up_phrase(words, phrase)), 0)
    closing = next((len(phrase.split()) for phrase in (
        "thì có ảnh hưởng gì không", "thì có sao không", "thì như thế nào",
        "thì thế nào", "thì ra sao", "thì sao",
    ) if _matches_follow_up_phrase(words, phrase, len(words) - len(phrase.split()))), 0)
    # At least two words must name the condition itself.
    return bool(opening and closing) and len(words) - opening - closing >= 2


def is_historical_query(question: str, *, ref_year: int | None = None) -> bool:
    """Whether the user explicitly asks to inspect a superseded regulation."""
    q = strip_accents(normalize(question)).lower()
    if any(phrase in q for phrase in ("quy dinh cu", "ban cu", "phien ban cu", "nam 2024", "2024")):
        return True
    active_year = ref_year if ref_year is not None else date.today().year
    scoped_years = re.findall(
        r"\b(?:quy dinh|quy che|van ban|ban|phien ban|quyet dinh)\s+(?:nam\s+)?(20\d{2})\b",
        q,
    )
    return any(2000 <= int(yr) < active_year for yr in scoped_years)


def _distinct_compared_years(q_ascii: str) -> set[str]:
    """Extract distinct years while treating an academic-year span (e.g. '2026-2027') as one year."""
    collapsed = re.sub(
        r"\b(20\d{2})\s*[-–/]\s*(20\d{2})\b",
        lambda m: m.group(1) if int(m.group(2)) == int(m.group(1)) + 1 else m.group(0),
        q_ascii,
    )
    return set(re.findall(r"\b20\d{2}\b", collapsed))


def is_comparison_query(question: str) -> bool:
    q = strip_accents(normalize(question)).lower()
    years = _distinct_compared_years(q)
    return len(years) >= 2 or any(phrase in q for phrase in (
        "so sanh", "khac gi", "khac nhau", "doi chieu", "khac biet",
        "giua cac phien ban", "giua hai phien ban", "qua cac phien ban",
    )) or bool(re.search(
        r"\b(?:ban|quy dinh|van ban) (?:cu va (?:(?:ban|quy dinh|van ban) )?moi"
        r"|moi va (?:(?:ban|quy dinh|van ban) )?cu)\b", q,
    ))


def is_version_comparison_query(question: str) -> bool:
    """Only explicit version/history comparisons may include expired rules."""
    if not is_comparison_query(question):
        return False
    q = strip_accents(normalize(question)).lower()
    return (
        len(_distinct_compared_years(q)) >= 2
        or bool(re.search(r"\bphien ban\b", q))
        or bool(re.search(r"\b(?:quy dinh|van ban|ban) (?:cu|moi)\b", q))
    )


def comparison_subjects(question: str) -> tuple[str, ...]:
    """Extract two content subjects, retaining accents and shared category names.

    This deliberately handles explicit pairs, not arbitrary conjunctions in a
    long question. An unparseable comparison must not become a version lookup
    or silently fall back to answering just one side.
    """
    if not is_comparison_query(question) or is_version_comparison_query(question):
        return ()
    words = re.findall(r"\w+", normalize(question))

    def forms():
        return [strip_accents(word).lower() for word in words]

    for prefix in (
        "su khac biet giua", "khac biet giua", "so sanh giua",
        "doi chieu giua", "so sanh", "doi chieu",
    ):
        marker = prefix.split()
        if forms()[:len(marker)] == marker:
            words = words[len(marker):]
            break
    # Remove only the comparison's trailing question framing.
    for ending in (
        "co gi khac nhau", "khac nhau nhu the nao", "khac nhau the nao",
        "khac nhau ra sao", "khac nhau", "khac gi nhau", "khac biet the nao",
    ):
        marker = ending.split()
        if forms()[-len(marker):] == marker:
            words = words[:-len(marker)]
            break
    current = forms()
    separators = [(index, 1) for index, word in enumerate(current) if word in {"va", "voi"}]
    if not separators:
        separators = [(index, 2) for index in range(len(current) - 1)
                      if current[index:index + 2] == ["khac", "gi"]]
    if len(separators) != 1:
        return ()
    index, width = separators[0]
    left, right = words[:index], words[index + width:]
    if not left or not right:
        return ()
    # "học bổng loại Giỏi và Xuất sắc" names two scholarship categories,
    # not a scholarship and any unrelated rule containing "Xuất sắc".
    left_forms = [strip_accents(word).lower() for word in left]
    category = next((i for i in range(len(left_forms) - 1, -1, -1)
                     if left_forms[i] in {"loai", "hang", "muc", "nhom", "he"}), None)
    if category is not None and len(right) <= 2:
        right = left[:category + 1] + right
    return " ".join(left), " ".join(right)


def comparison_topic(question: str) -> str:
    """Remove version-comparison framing, not the subject or its predicates.

    Keep accents for the ordinary evidence gates. In particular an unsupported
    feature such as wifi must not be hidden by a supported location.
    """
    if not is_version_comparison_query(question):
        return question
    from .question_focus import without_phrases
    # Years and version operators scope the comparison, not its policy topic.
    # Everything else, especially unsupported requested features, is retained.
    topic = re.sub(r"\b(?:năm\s+|nam\s+)?20\d{2}\b", " ", normalize(question), flags=re.IGNORECASE)
    topic = without_phrases(topic, (
        "giữa các phiên bản quy định", "giữa hai phiên bản quy định",
        "qua các phiên bản quy định", "giữa các phiên bản", "giữa hai phiên bản",
        "qua các phiên bản", "bản cũ và bản mới", "bản mới và bản cũ",
        "quy định cũ và mới", "văn bản cũ và mới", "bản cũ và mới",
        "quy định mới và cũ", "văn bản mới và cũ", "bản mới và cũ",
        "khác nhau như thế nào", "khác nhau ra sao", "khác nhau thế nào",
        "có thay đổi", "thay đổi", "có khác nhau", "khác nhau",
        "khác gì", "so sánh", "đối chiếu",
    ))
    return topic + " như thế nào"


def expand_retrieval_query(question: str) -> str:
    """Add concepts implied by a student scenario, without altering its meaning."""
    expanded = expand_academic_terms(question)
    if is_attendance_training_scenario(expanded):
        return f"{expanded} vắng mặt điểm danh chuyên cần ý thức học tập điểm rèn luyện"
    return expanded


_ILLUSTRATIVE_PAREN_RE = re.compile(
    r"\(\s*(?:ví\s+dụ|vi\s+du|chẳng\s+hạn|chang\s+han|kể\s+cả|ke\s+ca|gom\s+sinh\s+viên|gom\s+nguoi)[^()]*\)",
    flags=re.IGNORECASE,
)

_INTERROGATIVE_CLAUSE_RE = re.compile(
    r"\b(?:như\s+thế\s+nào|nhu\s+the\s+nao|thế\s+nào|the\s+nao|như\s+nào|nhu\s+nao|ra\s+sao|làm\s+sao|lam\s+sao"
    r"|bao\s+nhiêu|bao\s+nhieu|bao\s+lâu|bao\s+lau|khi\s+nào|khi\s+nao|bao\s+giờ|bao\s+gio"
    r"|tháng\s+mấy|thang\s+may|ngày\s+nào|ngay\s+nao|thứ\s+mấy|thu\s+may"
    r"|ở\s+đâu|o\s+dau|qua\s+đâu|qua\s+dau|cổng\s+nào|cong\s+nao|kênh\s+nào|kenh\s+nao|cách\s+nào|cach\s+nào|cach\s+nao"
    r"|mục\s+nào|muc\s+nao|phòng\s+nào|phong\s+nao|là\s+gì|la\s+gi"
    r"|những\s+gì|nhung\s+gi|giấy\s+tờ\s+gì|giay\s+to\s+gi|phải\s+không|phai\s+khong"
    r"|được\s+không|duoc\s+khong|hay\s+không|hay\s+khong|chưa|chua)\b"
    r"|\bcó\b.+\bkhông\b|\bnên\b.+\bhay\b",
    flags=re.IGNORECASE,
)

_EXPLICIT_SECOND_ASPECT_RE = re.compile(
    r"^(?:hạn\s+nộp|han\s+nop|hạn\s+đóng|han\s+dong|thời\s+hạn|thoi\s+han"
    r"|cách\s+đóng|cach\s+dong|cách\s+nộp|cach\s+nop|hình\s+thức\s+đóng|hinh\s+thuc\s+dong"
    r"|đóng\s+ở\s+đâu|dong\s+o\s+dau|nộp\s+ở\s+đâu|nop\s+o\s+dau|đóng\s+qua|dong\s+qua|nộp\s+qua|nop\s+qua"
    r"|lịch\s+thu|lich\s+thu|lịch\s+đóng|lich\s+dong|lịch\s+học|lich\s+hoc|lịch\s+thi|lich\s+thi"
    r"|đăng\s+ký|dang\s+ky|rút\s+học\s+phần|rut\s+hoc\s+phan"
    r"|học\s+phí|hoc\s+phi|lệ\s+phí|le\s+phi|thủ\s+tục|thu\s+tuc|cách\s+đăng\s+ký|cach\s+dang\s+ky"
    r"|địa\s+điểm|dia\s+diem|liên\s+hệ|lien\s+he)\b",
    flags=re.IGNORECASE,
)

_FIXED_CONJOINED_PHRASES_ASCII = (
    "quoc phong va an ninh",
    "chinh tri va cong tac",
    "khao thi va dam bao",
    "ke hoach va tai chinh",
    "nghi hoc tam thoi va bao luu",
    "hoc lai va hoc cai thien",
    "hoc lai va cai thien",
    "kien truc va xay dung",
    "quan tri kinh doanh va marketing",
    "du lich va lu hanh",
    "thong tin va truyen thong",
    "giao duc va dao tao",
    "thiet ke game va",
    "vi mach va ban dan",
    "canh bao ket qua hoc tap va buoc thoi hoc",
)

_LEADING_PREDICATE_RE = re.compile(
    r"\b(?:xem\s+ở\s+đâu|lấy\s+ở\s+đâu|làm\s+thế\s+nào|làm\s+như\s+thế\s+nào|có\s+mở\s+không"
    r"|khi\s+nào\s+mở|khi\s+nào\s+xét|đăng\s+ký\s+ở\s+đâu)\b",
    flags=re.IGNORECASE,
)


def strip_illustrative_parentheticals(question: str) -> str:
    """Remove purely illustrative '(ví dụ ...)' parentheticals that dilute lexical coverage."""
    cleaned = _ILLUSTRATIVE_PAREN_RE.sub(" ", normalize(question))
    return normalize(re.sub(r"\s+([?,.;:])", r"\1", cleaned))


def is_advisory_clause(clause: str) -> bool:
    """Detect subjective preference asks ('nên ... hay ...', 'có nên ... không')."""
    low = normalize(clause).lower()
    return bool(
        re.search(r"\bnên\s+(?:học|chọn|thi|đổi|đăng\s+ký)\b.*\bhay\b", low)
        or re.search(r"\bcó\s+nên\b", low)
    )


def _group_interrogative_clauses(text: str) -> list[str]:
    """Split comma-separated text only at boundaries between complete interrogative clauses."""
    raw_parts = [p.strip() for p in text.split(",") if p.strip()]
    if len(raw_parts) < 2:
        return []
    grouped: list[str] = []
    buffer = raw_parts[0]
    for part in raw_parts[1:]:
        if _INTERROGATIVE_CLAUSE_RE.search(buffer):
            grouped.append(buffer)
            buffer = part
        else:
            buffer = f"{buffer}, {part}"
    if buffer:
        grouped.append(buffer)
    if len(grouped) >= 2 and all(_INTERROGATIVE_CLAUSE_RE.search(c) for c in grouped):
        return grouped
    return []


def split_compound_questions(question: str) -> list[str]:
    """Decompose multi-question student posts conservatively into standalone sub-questions."""
    cleaned = strip_illustrative_parentheticals(question)
    if not cleaned or is_comparison_query(cleaned) or is_context_dependent(cleaned):
        return []

    # 1. Explicit multi-sentence questions separated by '?'
    q_parts = [part.strip(" ?.,;") for part in cleaned.split("?") if part.strip(" ?.,;")]
    if len(q_parts) > MAX_COMPOUND_QUESTIONS:
        return []
    if 2 <= len(q_parts) <= MAX_COMPOUND_QUESTIONS and all(len(content_tokens(part)) >= 3 for part in q_parts):
        return [f"{part}?" for part in q_parts]

    single = cleaned.rstrip(" ?.;")
    # 2. Topic-colon lists: "Topic: ask1, ask2"
    if ":" in single:
        head, tail = single.split(":", 1)
        head = head.strip()
        raw_clauses = _group_interrogative_clauses(tail)
        if head and 2 <= len(raw_clauses) <= MAX_COMPOUND_QUESTIONS:
            built = [f"{head} {c}?" for c in raw_clauses]
            if all(len(content_tokens(item)) >= 3 for item in built):
                return built

    # 3. Conjoined two-part or multi-aspect interrogatives joined by " và " / " va "
    #    Case 3a: "A <interrogative> và B <interrogative/aspect>"
    #    Case 3b: "A và B <shared predicate/tail>" (e.g. "Học phí và BHYT năm 2026-2027 là bao nhiêu?",
    #             "Miễn giảm học phí và học bổng KKHT điều kiện thế nào?",
    #             "Đăng ký học lại và rút học phần làm thế nào?",
    #             "Chuẩn đầu ra tiếng Anh và tin học là gì?")
    #    Case 3c: "Subject, aspect1 và aspect2 <tail>" (e.g. "Học phí ngành CNTT, hạn nộp và cách đóng như thế nào?")
    single_ascii = strip_accents(single).lower()
    has_clause_comma = bool(re.search(r",(?!\d)", single))
    if not has_clause_comma and not any(fp in single_ascii for fp in _FIXED_CONJOINED_PHRASES_ASCII):
        va_match = re.match(r"^(.+?)\s+(?:và|va)\s+(.+)$", single, flags=re.IGNORECASE)
        if va_match:
            left_c, right_c = va_match.group(1).strip(), va_match.group(2).strip()
            left_q = bool(_INTERROGATIVE_CLAUSE_RE.search(left_c))
            right_q = bool(_INTERROGATIVE_CLAUSE_RE.search(right_c))
            right_aspect = bool(_EXPLICIT_SECOND_ASPECT_RE.search(right_c))
            left_toks = content_tokens(left_c)
            right_toks = content_tokens(right_c)
            if left_q and (right_q or right_aspect) and len(left_toks) >= 2 and len(right_toks) >= 2:
                # If the second clause omits the core topic (e.g. "hạn nộp khi nào", "đóng ở đâu", "đăng ký khi nào"),
                # carry the leading topic noun + year span from the first clause.
                right_out = right_c
                head_words = re.findall(r"\w+(?:[-–]\d{4})?", left_c)
                # Prefer leading topic before interrogative verb ("Học phí CNTT", "BHYT", "Học lại")
                inter_m = _INTERROGATIVE_CLAUSE_RE.search(left_c)
                topic_span = left_c[:inter_m.start()].strip() if inter_m and inter_m.start() >= 3 else " ".join(head_words[:2])
                topic_words = re.findall(r"\w+(?:[-–]\d{4})?", topic_span)
                # Strip trailing verbs like "đóng", "nộp", "là" from carried topic prefix
                while len(topic_words) > 1 and strip_accents(topic_words[-1]).lower() in {"la", "dong", "nop", "bao", "tien", "mot", "tin", "chi"}:
                    topic_words.pop()
                topic_prefix = " ".join(topic_words[:4]) if topic_words else (" ".join(head_words[:2]) if len(head_words) >= 2 else "")
                # Universal tuition administrative aspects (deadline / payment portal / schedule)
                # apply across all majors; strip major-specific modifier so retrieval hits TB 3465 / TB 4382 directly.
                right_ascii_head = strip_accents(right_c).lower()
                if (
                    strip_accents(topic_prefix).lower().startswith("hoc phi")
                    and re.match(
                        r"^(?:han\s+(?:nop|dong)|thoi\s+han|lich\s+(?:thu|dong)|cach\s+(?:dong|nop)|"
                        r"(?:dong|nop)\s+(?:o\s+dau|qua\s+dau|qua\s+cong|bang\s+cach))\b",
                        right_ascii_head,
                    )
                ):
                    topic_prefix = "Học phí"
                yr_m = re.search(r"\b20\d{2}(?:[-–]20\d{2})?\b", left_c)
                yr_txt = yr_m.group(0) if yr_m and yr_m.group(0) not in right_c else ""
                if len(right_toks) <= 2 and topic_prefix and strip_accents(topic_prefix).lower() not in strip_accents(right_c).lower():
                    # Elliptical second clause ("hạn nộp khi nào", "đóng ở đâu"): inherit core topic + year.
                    right_out = f"{topic_prefix} {yr_txt} {right_c}".replace("  ", " ").strip()
                elif yr_txt and right_aspect and not (set(left_toks[:2]) - set(right_toks) - {"nganh", "cntt"}):
                    # Self-contained second clause sharing the same topic: carry only the year span.
                    right_out = f"{yr_txt} {right_c}".strip()
                if not right_q and right_aspect:
                    right_out = f"{right_out} khi nào" if re.match(r"^(?:hạn|han|lịch|lich|thời\s+hạn|thoi\s+han)\b", right_c, re.I) else f"{right_out} thế nào"
                return [f"{left_c}?", f"{right_out}?"]

            # Case 3b: Shared predicate on the right ("Subject1 và Subject2 <shared tail>")
            _GENERIC_FACET_ASCII = {
                "dieu kien", "thu tuc", "thoi han", "thoi gian", "muc dong",
                "muc thu", "ho so", "doi tuong", "quy dinh", "cach thuc",
                "cach dong", "cach nop", "han nop", "han dong", "lich thu",
            }
            left_norm_ascii = strip_accents(left_c).lower().strip()
            right_norm_ascii = strip_accents(right_c).lower().strip()
            left_exp_toks = content_tokens(expand_academic_terms(left_c))
            right_exp_toks = content_tokens(expand_academic_terms(right_c))
            if not left_q and right_q and len(left_exp_toks) >= 2 and len(right_exp_toks) >= 2:
                # Special Case 3b-facet: "Điều kiện và thủ tục <subject> <tail>" -> carry <subject> to both facets
                if left_norm_ascii in _GENERIC_FACET_ASCII:
                    facet_m = re.match(
                        r"^(thủ\s+tục|thu\s+tuc|điều\s+kiện|dieu\s+kien|thời\s+hạn|thoi\s+han|thời\s+gian|thoi\s+gian|"
                        r"hồ\s+sơ|ho\s+so|mức\s+đóng|muc\s+dong|mức\s+thu|muc\s+thu|cách\s+đóng|cach\s+dong)\s+(.+)$",
                        right_c,
                        flags=re.IGNORECASE,
                    )
                    if facet_m and len(content_tokens(facet_m.group(2))) >= 2:
                        shared_body = facet_m.group(2).strip()
                        return [f"{left_c} {shared_body}?", f"{right_c}?"]
                # If right_c has a subject-specific fee predicate ("GDQP đóng bao nhiêu") while
                # left_c is a non-fee standalone topic ("TKB K26"), keep both standalone rather than
                # copying "đóng bao nhiêu" onto TKB.
                left_ascii_c = strip_accents(expand_academic_terms(left_c)).lower()
                right_ascii_c = strip_accents(right_c).lower()
                if (
                    re.search(r"\b(?:dong|nop)\s+bao\s+nhieu\b", right_ascii_c)
                    and not re.search(r"\b(?:hoc\s+phi|le\s+phi|bao\s+hiem|bhyt|ky\s+tuc\s+xa|ktx|quoc\s+phong|gdqp)\b", left_ascii_c)
                ):
                    return [f"{left_c}?", f"{right_c}?"]

                tail_m = re.search(
                    r"\s+((?:năm\s+học\s+|nam\s+hoc\s+|năm\s+|nam\s+)?20\d{2}(?:[-–]20\d{2})?\b.*|"
                    r"(?:có\s+(?:đạt|được|miễn|phải|cần|bị)|co\s+(?:dat|duoc|mien|phai|can|bi))\b.*|"
                    r"(?:điều\s+kiện|dieu\s+kien|thủ\s+tục|thu\s+tuc|mức\s+thu|muc\s+thu|"
                    r"quy\s+định|quy\s+dinh|tính\s+(?:như\s+)?thế\s+nào|tinh\s+(?:nhu\s+)?the\s+nao|"
                    r"làm\s+thế\s+nào|lam\s+the\s+nao|như\s+thế\s+nào|nhu\s+the\s+nao|"
                    r"thế\s+nào|the\s+nao|là\s+gì|la\s+gi|là\s+bao\s+nhiêu|la\s+bao\s+nhieu|"
                    r"bao\s+nhiêu|bao\s+nhieu|khi\s+nào|khi\s+nao|ở\s+đâu|o\s+dau).*)$",
                    right_c,
                    flags=re.IGNORECASE,
                )
                if tail_m and tail_m.start() >= 2:
                    right_subj = right_c[:tail_m.start()].strip()
                    shared_tail = tail_m.group(1).strip()
                    # Check if left_c shares a leading category prefix with right_subj
                    # (e.g. "Chuẩn đầu ra tiếng Anh" + "tin học" -> carry "Chuẩn đầu ra").
                    shared_prefix = ""
                    if len(content_tokens(right_subj)) <= 2:
                        pref_m = re.match(r"^(chuẩn\s+đầu\s+ra|chuan\s+dau\s+ra|học\s+phí|hoc\s+phi|đăng\s+ký|dang\s+ky)\s+(.+)$", left_c, flags=re.IGNORECASE)
                        if pref_m:
                            shared_prefix = pref_m.group(1).strip()
                    sub1 = f"{left_c} {shared_tail}?"
                    sub2 = f"{shared_prefix} {right_subj} {shared_tail}?".strip() if shared_prefix else f"{right_subj} {shared_tail}?"
                    if (
                        len(content_tokens(expand_academic_terms(right_subj))) >= 1
                        and len(content_tokens(expand_academic_terms(sub1))) >= 2
                        and len(content_tokens(expand_academic_terms(sub2))) >= 2
                    ):
                        return [sub1, sub2]

            # Case 3d: Bare conjoined multi-abbreviation/topic lookup without interrogatives
            # (e.g. "hp cntt va dkhp hk2", "gpa va vbhn 5205", "bhyt va ktx", "cdr va drl").
            if (
                not left_q
                and not right_q
                and left_norm_ascii not in _GENERIC_FACET_ASCII
                and right_norm_ascii not in _GENERIC_FACET_ASCII
                and 2 <= len(left_exp_toks)
                and 2 <= len(right_exp_toks)
                and len(left_c.split()) <= 5
                and len(right_c.split()) <= 5
            ):
                overlap = set(left_exp_toks) & set(right_exp_toks)
                if len(overlap) < min(len(set(left_exp_toks)), len(set(right_exp_toks))):
                    return [f"{left_c}?", f"{right_c}?"]
        return []
    # Case 3c: Comma + "và" multi-aspect list with shared subject and trailing question:
    # e.g. "Học phí ngành CNTT, hạn nộp và cách đóng như thế nào?"
    if has_clause_comma and not any(fp in single_ascii for fp in _FIXED_CONJOINED_PHRASES_ASCII):
        first_comma_left, first_comma_right = [p.strip() for p in single.split(",", 1)]
        if (
            not _INTERROGATIVE_CLAUSE_RE.search(first_comma_left)
            and re.search(r"\s+(?:và|va)\s+", first_comma_right, flags=re.IGNORECASE)
            and _INTERROGATIVE_CLAUSE_RE.search(first_comma_right)
            and len(content_tokens(first_comma_left)) >= 2
        ):
            va_m = re.match(r"^(.+?)\s+(?:và|va)\s+(.+)$", first_comma_right, flags=re.IGNORECASE)
            if va_m:
                mid_aspect = va_m.group(1).strip()
                last_part = va_m.group(2).strip()
                inter_m = _INTERROGATIVE_CLAUSE_RE.search(last_part)
                if inter_m and inter_m.start() >= 3 and _EXPLICIT_SECOND_ASPECT_RE.search(mid_aspect):
                    last_aspect = last_part[:inter_m.start()].strip()
                    tail_q = last_part[inter_m.start():].strip()
                    if _EXPLICIT_SECOND_ASPECT_RE.search(last_aspect):
                        q1 = f"{first_comma_left} bao nhiêu?" if "hoc phi" in strip_accents(first_comma_left).lower() or "le phi" in strip_accents(first_comma_left).lower() else f"{first_comma_left} {tail_q}?"
                        q2 = f"{first_comma_left} {mid_aspect} khi nào?" if re.match(r"^(?:hạn|han|lịch|lich|thời\s+hạn|thoi\s+han)\b", mid_aspect, re.I) else f"{first_comma_left} {mid_aspect} {tail_q}?"
                        q3 = f"{first_comma_left} {last_aspect} {tail_q}?"
                        return [q1, q2, q3][:MAX_COMPOUND_QUESTIONS]
    prefix = ""
    body = single
    thi_match = re.match(r"^(.+?)\s+thì\s+(.+)$", single, flags=re.IGNORECASE)
    if thi_match and not _INTERROGATIVE_CLAUSE_RE.search(thi_match.group(1)):
        prefix = thi_match.group(1).strip()
        body = thi_match.group(2).strip()

    clauses = _group_interrogative_clauses(body)
    if len(clauses) < 2 or len(clauses) > MAX_COMPOUND_QUESTIONS:
        return []

    if not prefix:
        pred_match = _LEADING_PREDICATE_RE.search(clauses[0]) or _INTERROGATIVE_CLAUSE_RE.search(clauses[0])
        candidate_subject = clauses[0][:pred_match.start()].strip() if (pred_match and pred_match.start() >= 6) else ""
        has_subject = len(content_tokens(candidate_subject)) >= 2
        result = [f"{clauses[0]}?"]
        for clause in clauses[1:]:
            if is_advisory_clause(clause):
                result.append(f"{clause}?")
            elif has_subject and (
                len(content_tokens(clause)) < 4
                or re.match(
                    r"^(?:đăng\s+ký|xem|lấy|nộp|làm|thủ\s+tục|khi\s+nào|bao\s+lâu|bao\s+nhiêu|"
                    r"thời\s+gian|thời\s+hạn|hạn\s+nộp|hạn\s+đóng|giờ|mức|giá|cơ\s+sở|khi\s+|cần\s+|có\s+|điều\s+kiện)\b",
                    clause,
                    flags=re.IGNORECASE,
                )
            ):
                result.append(f"{candidate_subject} {clause}?")
            elif len(content_tokens(clause)) >= 3:
                result.append(f"{clause}?")
            else:
                return []
        return result if all(len(content_tokens(r)) >= 3 or is_advisory_clause(r) for r in result) else []

    built = [
        f"{clause}?" if is_advisory_clause(clause) else f"{prefix} thì {clause}?"
        for clause in clauses
    ]
    return built if all(len(content_tokens(r)) >= 3 or is_advisory_clause(r) for r in built) else []
