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
    ):
        for ending in ("", "là bao lâu", "bao lâu", "là bao nhiêu", "bao nhiêu", "thế nào"):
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
    r"\b(?:như\s+thế\s+nào|nhu\s+the\s+nao|thế\s+nào|the\s+nao|như\s+nào|nhu\s+nao|ra\s+sao"
    r"|bao\s+nhiêu|bao\s+nhieu|bao\s+lâu|bao\s+lau|khi\s+nào|khi\s+nao|bao\s+giờ|bao\s+gio"
    r"|ở\s+đâu|o\s+dau|mục\s+nào|muc\s+nao|phòng\s+nào|phong\s+nao|là\s+gì|la\s+gi"
    r"|những\s+gì|nhung\s+gi|giấy\s+tờ\s+gì|giay\s+to\s+gi|phải\s+không|phai\s+khong"
    r"|được\s+không|duoc\s+khong|hay\s+không|hay\s+khong|chưa|chua)\b"
    r"|\bcó\b.+\bkhông\b|\bnên\b.+\bhay\b",
    flags=re.IGNORECASE,
)

_EXPLICIT_SECOND_ASPECT_RE = re.compile(
    r"^(?:hạn\s+nộp|han\s+nop|hạn\s+đóng|han\s+dong|thời\s+hạn|thoi\s+han"
    r"|lịch\s+thu|lich\s+thu|lịch\s+đóng|lich\s+dong|lịch\s+học|lich\s+hoc|lịch\s+thi|lich\s+thi"
    r"|học\s+phí|hoc\s+phi|lệ\s+phí|le\s+phi|thủ\s+tục|thu\s+tuc|cách\s+đăng\s+ký|cach\s+dang\s+ky"
    r"|địa\s+điểm|dia\s+diem|liên\s+hệ|lien\s+he)\b",
    flags=re.IGNORECASE,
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

    # 3. Conjoined two-part interrogative joined by " và " / " va "
    # e.g. "Học phí năm học 2026-2027 là bao nhiêu và hạn nộp khi nào?"
    #      "Học phí bao nhiêu và hạn nộp học phí kỳ 1 khi nào?"
    if "," not in single:
        va_match = re.match(r"^(.+?)\s+(?:và|va)\s+(.+)$", single, flags=re.IGNORECASE)
        if va_match:
            left_c, right_c = va_match.group(1).strip(), va_match.group(2).strip()
            left_q = bool(_INTERROGATIVE_CLAUSE_RE.search(left_c))
            right_q = bool(_INTERROGATIVE_CLAUSE_RE.search(right_c))
            right_aspect = bool(_EXPLICIT_SECOND_ASPECT_RE.search(right_c))
            left_toks = content_tokens(left_c)
            right_toks = content_tokens(right_c)
            if left_q and (right_q or right_aspect) and len(left_toks) >= 2 and len(right_toks) >= 2:
                # If the second clause omits the core topic (e.g. "hạn nộp khi nào"),
                # carry the leading topic noun + year span from the first clause.
                right_out = right_c
                if len(right_toks) < 3 or not (set(left_toks[:2]) & set(right_toks)):
                    head_words = re.findall(r"\w+(?:[-–]\d{4})?", left_c)
                    topic_prefix = " ".join(head_words[:2]) if len(head_words) >= 2 else ""
                    yr_m = re.search(r"\b20\d{2}(?:[-–]20\d{2})?\b", left_c)
                    yr_txt = yr_m.group(0) if yr_m and yr_m.group(0) not in right_c else ""
                    if topic_prefix and strip_accents(topic_prefix).lower() not in strip_accents(right_c).lower():
                        # Only inherit head topic when right_c is an elliptical aspect ("hạn nộp khi nào", "thời hạn...")
                        if right_aspect or len(right_toks) <= 2:
                            right_out = f"{topic_prefix} {yr_txt} {right_c}".replace("  ", " ").strip()
                if not right_q and right_aspect:
                    right_out = f"{right_out} khi nào" if re.match(r"^(?:hạn|han|lịch|lich|thời\s+hạn|thoi\s+han)\b", right_c, re.I) else f"{right_out} thế nào"
                return [f"{left_c}?", f"{right_out}?"]
        return []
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
                or re.match(r"^(?:đăng\s+ký|xem|lấy|nộp|làm|thủ\s+tục|khi\s+nào|bao\s+lâu|bao\s+nhiêu)\b", clause, flags=re.IGNORECASE)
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
