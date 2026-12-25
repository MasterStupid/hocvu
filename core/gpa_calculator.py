"""Deterministic academic GPA / weighted-average calculator (Thông tư 08/2021/TT-BGDĐT).

Parses explicit (score, credits) pairs from a Vietnamese student prompt and computes
exact weighted 10-point and standard 4-point GPA with Decimal arithmetic — zero LLM
hallucination and works even in strict Extractive mode.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
import re

from .nlp import normalize, strip_accents

_GPA_TRIGGER_RE = re.compile(
    r"\b(?:tinh\s+(?:diem\s+)?(?:gpa|tbc|trung\s+binh)|gpa\b|diem\s+trung\s+binh\s+(?:tich\s+luy|hoc\s+ky|chung))\b"
)
_NUM = r"(\d+(?:[.,]\d+)?)"

# Pattern A: score followed by credits in parentheses or with keyword:
#   "môn 1 được 8.5 (3 tín chỉ)", "8,5 (3tc)", "8.5 - 3 tín chỉ", "8.5 điểm 3 tín"
_SCORE_THEN_CREDITS_RE = re.compile(
    rf"(?:diem|duoc|dat|:|-|,|\b)\s*{_NUM}\s*(?:diem\s*)?"
    rf"(?:\(\s*{_NUM}\s*(?:tin\s*chi|tc|tin)\b[^)]*\)|[-–/,\s]+{_NUM}\s*(?:tin\s*chi|tc|tin|he\s*so)\b)"
)

# Pattern B: credits followed by score:
#   "3 tín chỉ được 8.5", "3 tc: 8,5 điểm", "(3 tín chỉ) 8.5", "3TC×8,0"
_CREDITS_THEN_SCORE_RE = re.compile(
    rf"{_NUM}\s*(?:tin\s*chi|tc|tin)\b[\s:,\-–)x×*]*(?:diem|duoc|dat|:|-)?\s*{_NUM}\b"
)
_COURSE_ORDINAL_RE = re.compile(r"\b(?:mon(?:\s+thu)?|hoc\s+phan|hp)\s*\d+\b")


@dataclass(frozen=True)
class CourseScore:
    index: int
    score: Decimal
    credits: Decimal


@dataclass(frozen=True)
class GpaResult:
    courses: tuple[CourseScore, ...]
    total_credits: Decimal
    weighted_sum: Decimal
    scale: int  # 10 or 4
    avg_10: Decimal | None
    avg_4: Decimal
    answer: str


def _to_dec(raw: str) -> Decimal:
    return Decimal(raw.replace(",", "."))


def _fmt_vi(val: Decimal, places: int = 2) -> str:
    q = Decimal("1").scaleb(-places)
    rounded = val.quantize(q, rounding=ROUND_HALF_UP)
    s = f"{rounded:.{places}f}"
    return s.replace(".", ",")


def _score10_to_4_and_letter(score: Decimal) -> tuple[Decimal, str]:
    """Standard 5-level scale per Điều 10 Thông tư 08/2021/TT-BGDĐT."""
    if score >= Decimal("8.5"):
        return Decimal("4.0"), "A"
    if score >= Decimal("7.0"):
        return Decimal("3.0"), "B"
    if score >= Decimal("5.5"):
        return Decimal("2.0"), "C"
    if score >= Decimal("4.0"):
        return Decimal("1.0"), "D"
    return Decimal("0.0"), "F"


def _extract_courses(q_ascii: str) -> list[CourseScore]:
    cleaned = _COURSE_ORDINAL_RE.sub(" ", q_ascii)

    def _collect_stc(text: str) -> list[tuple[Decimal, Decimal]]:
        out: list[tuple[Decimal, Decimal]] = []
        for m in _SCORE_THEN_CREDITS_RE.finditer(text):
            score_s = m.group(1)
            cred_s = m.group(2) or m.group(3)
            if not score_s or not cred_s:
                continue
            score, cred = _to_dec(score_s), _to_dec(cred_s)
            if Decimal("0") <= score <= Decimal("10") and Decimal("0") < cred <= Decimal("30"):
                out.append((score, cred))
        return out

    def _collect_cts(text: str) -> list[tuple[Decimal, Decimal]]:
        out: list[tuple[Decimal, Decimal]] = []
        for m in _CREDITS_THEN_SCORE_RE.finditer(text):
            cred, score = _to_dec(m.group(1)), _to_dec(m.group(2))
            if Decimal("0") <= score <= Decimal("10") and Decimal("0") < cred <= Decimal("30"):
                out.append((score, cred))
        return out

    stc = _collect_stc(cleaned)
    cts = _collect_cts(cleaned)
    # Detect whether the prompt puts credits before score (e.g. "3 tín chỉ được 8.0", "3TC×8,0")
    first_num = re.search(rf"{_NUM}\s*(?:(tin\s*chi|tc|tin)\b)?", cleaned)
    credits_first = bool(first_num and first_num.group(2))

    if len(cts) > len(stc) or (credits_first and len(cts) >= 2 and len(cts) >= len(stc)):
        pairs = cts
    else:
        pairs = stc if len(stc) >= 2 else cts

    return [CourseScore(index=i + 1, score=s, credits=c) for i, (s, c) in enumerate(pairs)]


def try_calculate_gpa(question: str) -> GpaResult | None:
    """Detect and deterministically solve explicit weighted-GPA calculation prompts."""
    if not question:
        return None
    q_ascii = strip_accents(normalize(question).lower())
    if not _GPA_TRIGGER_RE.search(q_ascii):
        return None
    if not re.search(r"(?:\d\s*tc\b|\b(?:tin\s*chi|tc|tin|he\s*so)\b)", q_ascii):
        return None

    courses = _extract_courses(q_ascii)
    if len(courses) < 2:
        return None

    total_credits = sum((c.credits for c in courses), Decimal("0"))
    if total_credits <= 0:
        return None

    explicit_scale4 = bool(re.search(r"\b(?:thang\s*4|he\s*4|diem\s*4)\b", q_ascii))
    is_scale4 = explicit_scale4 and all(c.score <= Decimal("4") for c in courses)

    weighted_sum = sum((c.score * c.credits for c in courses), Decimal("0"))
    cred_fmt = _fmt_vi(total_credits, 0) if total_credits == total_credits.to_integral_value() else _fmt_vi(total_credits, 2)

    if is_scale4:
        avg_4 = weighted_sum / total_credits
        terms_str = " + ".join(f"{_fmt_vi(c.score, 2)}×{c.credits.normalize()}" for c in courses)
        answer = (
            f"**Kết quả tính điểm trung bình tích lũy (GPA thang 4):** **{_fmt_vi(avg_4, 2)} / 4,00** "
            f"(tổng **{cred_fmt} tín chỉ**).\n\n"
            f"- **Công thức (Điều 10 Thông tư 08/2021/TT-BGDĐT):** "
            f"GPA = ({terms_str}) / {cred_fmt} = {_fmt_vi(weighted_sum, 2)} / {cred_fmt} = **{_fmt_vi(avg_4, 2)}**.\n"
            f"- *Lưu ý:* Đây là kết quả tính toán xác định từ số liệu bạn nhập; để kiểm tra điểm chính thức và quy đổi chi tiết từng học phần, "
            f"hãy đối chiếu bảng điểm trên Cổng eHPUni (https://sv.dhhp.edu.vn)."
        )
        return GpaResult(
            courses=tuple(courses),
            total_credits=total_credits,
            weighted_sum=weighted_sum,
            scale=4,
            avg_10=None,
            avg_4=avg_4,
            answer=answer,
        )

    avg_10 = weighted_sum / total_credits
    weighted_sum_4 = Decimal("0")
    breakdown_lines: list[str] = []
    for c in courses:
        s4, letter = _score10_to_4_and_letter(c.score)
        weighted_sum_4 += s4 * c.credits
        c_str = str(c.credits.normalize())
        breakdown_lines.append(
            f"- Học phần {c.index}: **{_fmt_vi(c.score, 2)}** ({c_str} tín chỉ) → điểm chữ **{letter}** ({_fmt_vi(s4, 1)} thang 4)"
        )
    avg_4 = weighted_sum_4 / total_credits
    terms_10 = " + ".join(f"{_fmt_vi(c.score, 2)}×{c.credits.normalize()}" for c in courses)
    terms_4 = " + ".join(f"{_fmt_vi(_score10_to_4_and_letter(c.score)[0], 1)}×{c.credits.normalize()}" for c in courses)

    answer = (
        f"**Kết quả tính điểm trung bình theo tín chỉ (tổng {cred_fmt} tín chỉ):**\n"
        f"- **Thang điểm 10:** **{_fmt_vi(avg_10, 2)} / 10**\n"
        f"- **Thang điểm 4 (quy đổi chuẩn A/B/C/D/F theo Thông tư 08/2021/TT-BGDĐT):** **{_fmt_vi(avg_4, 2)} / 4,00**\n\n"
        f"**Chi tiết phép tính (Công thức Điều 10 Thông tư 08/2021/TT-BGDĐT):**\n"
        + "\n".join(breakdown_lines)
        + f"\n- **TBC thang 10:** ({terms_10}) / {cred_fmt} = {_fmt_vi(weighted_sum, 2)} / {cred_fmt} = **{_fmt_vi(avg_10, 2)}**\n"
        + f"- **GPA thang 4 (mức chuẩn A=4, B=3, C=2, D=1, F=0):** ({terms_4}) / {cred_fmt} = {_fmt_vi(weighted_sum_4, 2)} / {cred_fmt} = **{_fmt_vi(avg_4, 2)}**\n\n"
        + "*Lưu ý:* Công cụ tính toán xác định theo thang 5 bậc chuẩn của Thông tư 08/2021/TT-BGDĐT; "
        + "nếu chương trình đào tạo áp dụng thêm các bậc cộng (B+ = 3,5; C+ = 2,5; D+ = 1,5), "
        + "bạn đối chiếu bảng quy đổi chi tiết trên Cổng sinh viên eHPUni (https://sv.dhhp.edu.vn)."
    )
    return GpaResult(
        courses=tuple(courses),
        total_credits=total_credits,
        weighted_sum=weighted_sum,
        scale=10,
        avg_10=avg_10,
        avg_4=avg_4,
        answer=answer,
    )
