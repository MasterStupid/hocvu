"""Conservative question framing and source-facet checks, not answer templates.

Only request operators are removed. Unknown subjects and requested features stay
in the topic and must be supported; source titles are not ordinary policy proof.
"""
from dataclasses import dataclass
from decimal import Decimal
import re

from .nlp import accent_key, has_diacritics, normalize, strip_accents


def without_phrases(text: str, phrases: tuple[str, ...]) -> str:
    words = re.findall(r"\w+", normalize(text).lower())
    for phrase in phrases:
        marker = phrase.split()
        index = 0
        while index <= len(words) - len(marker):
            if all(
                accent_key(word) == accent_key(expected) if has_diacritics(word)
                else strip_accents(word) == strip_accents(expected)
                for word, expected in zip(words[index:index + len(marker)], marker)
            ):
                del words[index:index + len(marker)]
            else:
                index += 1
    return " ".join(words)


@dataclass(frozen=True, slots=True)
class QuestionFocus:
    topic: str
    kind: str = ""
    maximum: bool = False
    duration: bool = False


def question_focus(question: str) -> QuestionFocus:
    q = strip_accents(normalize(question)).lower()
    if "|" in question:
        # Keep resolved antecedents and all substantive follow-up features,
        # while removing pure elaboration/request markers that are never in source text.
        return QuestionFocus(without_phrases(question, (
            "còn điều kiện nào khác không", "còn điều kiện nào khác",
            "còn trường hợp nào khác không", "còn trường hợp nào khác",
            "còn gì nữa không", "còn gì nữa", "còn nữa không",
            "còn điều kiện", "còn cái đó", "cụ thể hơn", "nói rõ hơn",
            "chi tiết hơn", "cần những điều kiện gì", "cần điều kiện gì",
            "cần điều kiện", "điều kiện", "là gì",
        )))
    if "hieu luc" in q and re.search(r"\b(?:tu khi nao|tu ngay nao|khi nao|tu bao gio)\b", q):
        return QuestionFocus(without_phrases(question, (
            "có hiệu lực từ khi nào", "có hiệu lực từ ngày nào",
            "hiệu lực từ khi nào", "hiệu lực từ ngày nào", "có hiệu lực khi nào",
            "hiệu lực khi nào", "có hiệu lực từ bao giờ",
        )), "metadata_start")
    identity_question = bool(re.search(r"\b(?:ban nao|van ban nao|quy dinh\b.*\bnao)\b", q))
    if identity_question and (
        "hien hanh" in q or ("hieu luc" in q and ("hien tai" in q or "dang" in q))
    ):
        return QuestionFocus(without_phrases(question, (
            "đang có hiệu lực hiện tại", "đang có hiệu lực", "có hiệu lực hiện tại",
            "hiện hành", "là bản nào", "là văn bản nào", "nào", "hiện tại",
        )), "metadata_current")
    duration_unit_ask = bool(re.search(
        r"\b(?:bao nhieu|may)\s+(?:ngay|tuan|thang|nam|hoc ky)\b", q,
    ))
    if re.search(r"\b(?:thoi gian nao|khi nao|luc nao|bao gio|bao lau)\b", q) or duration_unit_ask:
        topic = without_phrases(question, (
            "vào thời gian nào", "thời gian nào", "khi nào", "lúc nào",
            "bao giờ", "bao lâu", "được phát", "được chi trả", "chi trả",
            "lấy được", "nhận được", "được nhận",
            "thời gian", "thì được", "được", "là",
        ))
        if duration_unit_ask:
            topic = without_phrases(topic, (
                "bao nhiêu ngày", "bao nhiêu tuần", "bao nhiêu tháng", "bao nhiêu năm", "bao nhiêu học kỳ",
                "mấy ngày", "mấy tuần", "mấy tháng", "mấy năm", "mấy học kỳ",
            ))
            topic = re.sub(r"^(?:đi|di)\s+", "", topic)
        if "hoc phi" in q:
            topic = without_phrases(topic, ("tài chính",))
        topic = re.sub(r"^(?:muốn|muon)\s+", "", topic)
        kind = "timing"
        # "When is a student warned?" / "When does warning apply?" asks for a
        # trigger condition, not a calendar. Explicit duration questions
        # ("bị ... bao lâu", "mấy tuần") remain temporal.
        if (
            not duration_unit_ask
            and re.search(r"\b(?:khi nao|luc nao|bao gio)\b", q)
            and not re.search(r"\b(?:bao lau|thoi gian nao)\b", q)
            and re.search(r"\b(?:bị|bi|áp dụng|ap dung)\b", normalize(question).lower())
        ):
            kind = "trigger"
        if re.search(r"\b(?:phat|chi tra|chuyen khoan)\b", q):
            kind = "payment_time"
        return QuestionFocus(topic, kind)
    if re.match(r"^(?:ai|nguoi nao|don vi nao)\b", q):
        topic = without_phrases(question, ("ai là người", "người nào", "đơn vị nào", "ai", "là"))
        # The ordinary Vietnamese operation, not a corpus-specific answer.
        topic = re.sub(r"\bchấm điểm\b", "đánh giá", topic)
        topic = re.sub(r"\bcham diem\b", "danh gia", topic)
        return QuestionFocus(topic, "actor")
    if "tien thuong" in q or re.search(r"\b(?:thuong|nhan) bao nhieu tien\b", q):
        maximum = "nhat" in q or "cao nhat" in q or "toi da" in q
        phrases = ("tiền", "cho sinh viên", "sinh viên", "là bao nhiêu", "bao nhiêu", "cao nhất", "nhất")
        # Colloquial "học giỏi nhất" is a superlative, not the named "loại Giỏi".
        if maximum and "loai" not in q:
            phrases = ("học giỏi",) + phrases
        return QuestionFocus(without_phrases(question, phrases), "amount", maximum)
    if (
        re.search(r"\b(?:bao nhieu|may)\b", q)
        and not re.search(r"\b(?:phan tram|giam|mien|trich|thuong)\b", q)
        and "%" not in question
        and (
            re.search(r"\bbao nhieu tien\b", q)
            or re.search(r"\b(?:dong|nop)\s+bao\s+nhieu\b", q)
            or re.search(
                r"\b(?:hoc phi|le phi|chi phi|sinh hoat phi|tri gia|gia (?:tien|ca|ban|ve|com|phong|suat|bao nhieu|la bao nhieu|may)|tien hoc|tien gui|tien phong|tien dien|tien nuoc|tien an|tien xe)\b",
                q,
            )
        )
    ):
        phrases = (
            "mất bao nhiêu tiền", "mất bao nhiêu",
            "đóng bao nhiêu tiền", "đóng bao nhiêu",
            "nộp bao nhiêu tiền", "nộp bao nhiêu",
            "là bao nhiêu tiền", "bao nhiêu tiền", "là bao nhiêu", "bao nhiêu",
            "mấy", "tiền", "mức", "một", "mỗi",
        )
        if "hoc phi" in q:
            # Retrieval expands "học phí" -> "học phí tài chính"; do not require
            # "tài chính" to appear verbatim in an uploaded tuition schedule.
            phrases = ("tài chính",) + phrases
        return QuestionFocus(without_phrases(question, phrases), "monetary_amount")
    if "dieu kien" in q:
        topic = without_phrases(question, (
            "muốn được", "muốn nhận", "để được", "điều kiện để nhận",
            "điều kiện nhận", "cần những điều kiện", "cần điều kiện",
            "cần những", "những điều kiện", "đủ điều kiện", "điều kiện", "là gì",
        ))
        words = topic.split()
        if words and words[0] in {"muốn", "muon"}:
            words.pop(0)
        if words and words[-1] in {"gì", "gi"}:
            words.pop()
        duration = bool(re.search(
            r"\b(?:dieu kien\b.*\bva\b.*\bthoi (?:han|gian)"
            r"|thoi (?:han|gian)\b.*\bva\b.*\bdieu kien)\b", q,
        ))
        return QuestionFocus(" ".join(words), "conditions", duration=duration)
    return QuestionFocus(question)


def facet_supported(kind: str, body_ascii: str) -> bool:
    """A topic match alone cannot answer when/who/how-much questions."""
    if kind == "trigger":
        return bool(re.search(r"\b(?:khi|neu|se bi|thi bi)\b|:\s*bi\b", body_ascii))
    if kind in {"timing", "payment_time"}:
        if kind == "payment_time" and not re.search(r"\b(?:chuyen khoan|chi tra|phat|thanh toan|tra tien)\b", body_ascii):
            return False
        return bool(re.search(
            r"\b\d+\s*(?:ngay|thang|tuan|nam|hoc ky|gio)\b"
            r"|\b(?:ngay|thang|tuan|nam|hoc ky)\s+(?:thu\s+)?\d+\b"
            r"|\b(?:dau|cuoi|hang|moi|tung)\s+(?:ngay|thang|tuan|nam|hoc ky)\b", body_ascii,
        ))
    if kind == "conditions":
        return bool(re.search(
            r">=|<=|≥|≤|\b(?:dieu kien|tieu chuan|thuoc dien|chi xet|duoc xet|toi thieu|it nhat"
            r"|toi da|khong qua|khong duoc|khong bi|phai|da hoan thanh|tich luy du|tu\s+\d+)\b", body_ascii,
        ))
    if kind == "actor":
        return bool(re.search(
            r"->|→|\b(?:buoc|hoi dong|tap the|ca nhan|phong|khoa|giao vien|giang vien)\b"
            r".*\b(?:danh gia|duyet|cham|quyet dinh|thuc hien)\b", body_ascii,
        ))
    if kind == "amount":
        return bool(re.search(r"\d+(?:[.,]\d+)?\s*(?:%|(?:trieu\s+)?dong\b|vnd\b|vnd/thang\b)|\d+(?:[.,]\d+)+\s*d(?:/|\b)", body_ascii))
    if kind == "monetary_amount":
        return bool(re.search(
            r"\d+(?:[.,]\d+)?\s*(?:(?:trieu|nghin|ngan|tram)\s*dong\b|dong\b|vnd\b)|\d+(?:[.,]\d+)+\s*d(?:/|\b)",
            body_ascii,
        ))
    return True


def tuition_amount_supported(body_ascii: str) -> bool:
    """Ensure a monetary figure is tied to tuition, not an unrelated stipend/scholarship/bonus/activity fee."""
    for match in re.finditer(
        r"\d+(?:[.,]\d+)?\s*(?:(?:trieu|nghin|ngan|tram)\s*dong\b|dong\b|vnd\b)|\d+(?:[.,]\d+)+\s*d(?:/|\b)",
        body_ascii,
    ):
        prefix = body_ascii[max(0, match.start() - 65):match.start()]
        window = body_ascii[max(0, match.start() - 65):min(len(body_ascii), match.end() + 45)]
        if re.search(
            r"\b(?:tro cap|hoc bong|sinh hoat|hoat dong sinh vien|phi hoat dong|le phi|ve gui xe|thuong|tuyen dung|bo sung kien thuc|di lai)\b",
            prefix,
        ):
            continue
        if re.search(r"\b(?:hoc phi|muc thu|don gia|tin chi)\b|/(?:tc|tin|thang|nam|hoc ky|khoa(?:\s+hoc)?)\b", window):
            return True
    return False


def reward_amount(body_ascii: str) -> tuple[str, Decimal] | None:
    match = re.search(r"\bthuong\s+(\d{1,12}(?:[.,]\d{1,4})?)\s*(%|dong\b|vnd\b)", body_ascii)
    return (match[2], Decimal(match[1].replace(",", "."))) if match else None


_VI_NON_CAUSAL_FOLLOWERS = frozenset({"pham", "mach", "tinh", "du", "tri", "sinh", "rut"})


def _is_causal_vi(word: str, index: int, forms: list[str], text_has_accents: bool) -> bool:
    if word == "vì":
        return True
    if word == "vi":
        if text_has_accents:
            return False
        if index and forms[index - 1] == "don":
            return False
        if index + 1 < len(forms) and forms[index + 1] in _VI_NON_CAUSAL_FOLLOWERS:
            return False
        return True
    return False


def _causal_parts(question: str) -> tuple[str, str]:
    norm = normalize(question)
    text_has_accents = has_diacritics(norm)
    words = re.findall(r"\w+", norm.lower())
    forms = [strip_accents(word) for word in words]
    for index, word in enumerate(forms):
        if (words[index] == "do" or _is_causal_vi(words[index], index, forms, text_has_accents)) and index and forms[index - 1] != "don":
            return " ".join(words[:index]), without_phrases(" ".join(words[index + 1:]), (
                "trong trường hợp nào", "trường hợp nào", "thì sao", "không",
            ))
    return "", ""


def causal_focus(question: str) -> str:
    """An explicit 'because of X' needs evidence for X as a cause, not a result."""
    return _causal_parts(question)[1]


def causal_consequence(question: str) -> str:
    return _causal_parts(question)[0]


def condition_fragments(body: str) -> tuple[str, ...]:
    fragments = []
    body_has_accents = has_diacritics(body)
    for sentence in re.split(r"(?<!\d)[.;](?!\d)|\n", body):
        words = re.findall(r"\w+|>=|<=", sentence.lower())
        forms = [strip_accents(word) for word in words]
        for index, word in enumerate(forms):
            if words[index] in {"bị", "bi", "được", "duoc"} and index:
                fragments.append(" ".join(words[:index]))
            if (
                words[index] in {"nếu", "neu", "khi", "do"}
                or _is_causal_vi(words[index], index, forms, body_has_accents)
            ) and (not index or forms[index - 1] != "don"):
                fragments.append(" ".join(words[index + 1:]))
    return tuple(fragment for fragment in fragments if fragment)
