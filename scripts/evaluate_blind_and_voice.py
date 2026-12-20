"""Thực nghiệm kiểm định hậu kiểm theo thời gian, bộ 20 câu mở rộng ngoài tập build_qa,
kiểm thử nạp trực tuyến PDF tổng hợp (185/TB-ĐHHP) và đo định lượng bộ hậu xử lý phiên âm
TypeScript thật (artifacts/hocvu/src/lib/format.ts :: normalizeSpeechTranscript & speechText).

LƯU Ý PHƯƠNG PHÁP LUẬN (Khai báo minh bạch):
1. Phân tầng theo mốc first_seen 01/07/2026 là phân tích hậu kiểm (post-hoc chronological split)
   nhằm kiểm tra tính ổn định theo thời gian; không phải tập mù tiền đăng ký vì toàn bộ 500 bài đăng
   đã được khảo sát trước khi bổ sung 2 văn bản mô phỏng QD-DKHP/QD-CCDR và bộ lọc chủ đề.
2. Tệp PDF 2 trang Số 185/TB-ĐHHP được sinh tự động bằng PyMuPDF (use_ocr=False) với số liệu giả định
   để kiểm định cơ chế nạp trực tuyến (hot-ingest), không phải công văn thật của Trường ĐH Hải Phòng.
3. Phép đo WER/TER là mô phỏng nhiễu phiên âm cấp văn bản (text-level ASR error simulation) gọi trực tiếp
   hàm TypeScript thật qua Node.js và chấm truy xuất theo nhãn vàng thủ công (gold_rid, gold_aid);
   chưa thay thế phép đo thu âm micro với người dùng thật (xem giao thức tại Mục 4.4 & Phụ lục C).

Cách chạy:
    python scripts/evaluate_blind_and_voice.py --out data/results/blind_and_voice_eval.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.evaluate_fanpage_probe import OUT_OF_SCOPE_CATEGORIES

FORMAT_TS_PATH = ROOT / "artifacts" / "hocvu" / "src" / "lib" / "format.ts"


def _levenshtein(seq_a: list[str], seq_b: list[str]) -> int:
    m, n = len(seq_a), len(seq_b)
    dp = list(range(n + 1))
    for i in range(1, m + 1):
        prev, dp[0] = dp[0], i
        for j in range(1, n + 1):
            cur = dp[j]
            cost = 0 if seq_a[i - 1] == seq_b[j - 1] else 1
            dp[j] = min(dp[j] + 1, dp[j - 1] + 1, prev + cost)
            prev = cur
    return dp[n]


def _word_tokens(s: str) -> list[str]:
    return re.findall(r"[\wđĐ]+", s.lower(), flags=re.UNICODE)


def _run_production_format_ts(noisy_inputs: list[str], tts_inputs: list[str]) -> dict:
    """Gọi trực tiếp tệp TypeScript thật artifacts/hocvu/src/lib/format.ts bằng Node.js."""
    node_bin = shutil.which("node")
    if not node_bin:
        raise RuntimeError("Cần cài đặt Node.js để chạy trực tiếp artifacts/hocvu/src/lib/format.ts")

    runner_js = """
import { pathToFileURL } from 'node:url';
import { performance } from 'node:perf_hooks';

const payload = JSON.parse(process.argv[1]);
const mod = await import(pathToFileURL(payload.formatTsPath).href);

const t0 = performance.now();
const normalized = payload.noisyInputs.map((s) => mod.normalizeSpeechTranscript(s));
const normMs = performance.now() - t0;

const t1 = performance.now();
const spoken = payload.ttsInputs.map((s) => mod.speechText(s));
const speechMs = performance.now() - t1;

process.stdout.write(JSON.stringify({
  nodeVersion: process.version,
  normalized,
  spoken,
  normalizeBatchMs: Number(normMs.toFixed(3)),
  speechTextBatchMs: Number(speechMs.toFixed(3)),
}));
"""
    payload = json.dumps({
        "formatTsPath": str(FORMAT_TS_PATH),
        "noisyInputs": noisy_inputs,
        "ttsInputs": tts_inputs,
    }, ensure_ascii=False)
    proc = subprocess.run(
        [node_bin, "--input-type=module", "-e", runner_js, payload],
        capture_output=True,
        text=True,
        encoding="utf-8",
        cwd=str(ROOT),
        check=True,
    )
    return json.loads(proc.stdout)


def _make_multipage_synthetic_pdf() -> bytes:
    """Sinh tệp PDF mô phỏng hành chính 2 trang tiếng Việt Unicode (Số giả định: 185/TB-ĐHHP) bằng PyMuPDF."""
    import pymupdf as fitz

    font_candidates = [
        Path(r"C:\Windows\Fonts\times.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"),
        Path("/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf"),
    ]
    font_path = next((p for p in font_candidates if p.is_file()), None)
    doc = fitz.open()
    pages_text = [
        (
            "TRƯỜNG ĐẠI HỌC HẢI PHÒNG (VĂN BẢN MÔ PHỎNG KIỂM THỬ)\n"
            "Số: 185/TB-ĐHHP\n"
            "Ngày ban hành: 15/08/2026\n\n"
            "THÔNG BÁO QUY ĐỊNH MỨC THU HỌC PHÍ VÀ ĐỐI SOÁT THANH TOÁN NĂM HỌC 2026 - 2027\n\n"
            "Điều 1. Đơn giá học phí tín chỉ theo chương trình đào tạo\n"
            "1. Đối với chương trình đại trà ngành Công nghệ thông tin và khối kỹ thuật, mức thu học phí chính quy "
            "là 420.000 đồng trên một tín chỉ học tập.\n"
            "2. Đối với chương trình chất lượng cao ngành Công nghệ thông tin và Kinh tế, mức thu học phí "
            "là 680.000 đồng trên một tín chỉ học tập.\n\n"
            "Điều 2. Quy trình đối soát khi thanh toán học phí trực tuyến qua mã QR\n"
            "1. Sinh viên đóng học phí qua mã QR ngân hàng nếu tài khoản đã trừ tiền nhưng cổng sinh viên chưa gạch nợ "
            "thì không chuyển khoản lại lần hai; hệ thống ngân hàng tự động đối soát gạch nợ trong vòng 24 giờ làm việc.\n"
            "2. Quá 24 giờ làm việc nếu chưa cập nhật trạng thái đã thu, sinh viên nộp ảnh biên lai giao dịch tại "
            "Phòng Kế hoạch - Tài chính (Phòng 104 nhà A1) để xác nhận gạch nợ thủ công."
        ),
        (
            "Điều 3. Phương thức xét tuyển học bạ hệ Giáo dục thường xuyên và liên thông\n"
            "1. Hệ Giáo dục thường xuyên tổ chức xét tuyển theo học bạ trung học phổ thông dựa trên tổng điểm trung bình "
            "3 môn trong tổ hợp xét tuyển của năm lớp 12 đạt từ 18,0 điểm trở lên.\n"
            "2. Hồ sơ đăng ký xét tuyển học bạ hệ Giáo dục thường xuyên nộp trực tiếp tại Trung tâm Đào tạo thường xuyên "
            "Trường Đại học Hải Phòng trước ngày 15 tháng 9 hằng năm."
        ),
    ]
    for txt in pages_text:
        page = doc.new_page(width=595, height=842)
        if font_path is not None:
            page.insert_font(fontname="tnr", fontfile=str(font_path))
            page.insert_textbox(fitz.Rect(56, 56, 540, 785), txt, fontsize=12, fontname="tnr", lineheight=1.4)
        else:
            page.insert_textbox(fitz.Rect(56, 56, 540, 785), txt, fontsize=12)
    data = doc.tobytes()
    doc.close()
    return data


# Nhóm F (20 câu kiểm thử mở rộng ngoài tập build_qa và ngoài tệp fanpage_sinhvien_dhhp.json):
# 10 câu trong phạm vi 7 văn bản + 3 câu kiểm tra nạp trực tuyến PDF tổng hợp + 7 câu luôn ngoài phạm vi.
EXTENDED_IN_SCOPE_QUERIES = [
    ("BL01", "Trượt môn đại cương năm 2026 có được đăng ký thi lại lần hai không?", "QD-DTDC-HPU-2026", "Điều 4"),
    ("BL02", "Muốn gom đủ người xin mở lớp Giáo dục thể chất theo nhu cầu cần ít nhất bao nhiêu sinh viên?", "QD-DKHP-HPU-2026", "Điều 3"),
    ("BL03", "Sinh viên năm thứ nhất học kỳ 2 đạt GPA 2.65 có được đăng ký học vượt không?", "QD-DKHP-HPU-2026", "Điều 2"),
    ("BL04", "Quên thẻ sinh viên và mất CCCD đi thi mở VNeID trên điện thoại được không?", "QD-DKHP-HPU-2026", "Điều 5"),
    ("BL05", "Chứng chỉ MOS đạt 750 điểm có quy đổi được chuẩn đầu ra Tin học không?", "QD-CCDR-HPU-2026", "Điều 3"),
    ("BL06", "Có chứng chỉ VSTEP nộp xét miễn chuẩn đầu ra tiếng Anh vào thời điểm nào?", "QD-CCDR-HPU-2026", "Điều 2"),
    ("BL07", "Bảng quy đổi điểm thang 10 sang thang 4 tính điểm chữ như thế nào?", "QD-DKHP-HPU-2026", "Điều 5"),
    ("BL08", "Điều kiện xin chuyển ngành học sau năm thứ nhất gồm những gì?", "QD-DKHP-HPU-2026", "Điều 4"),
    ("BL09", "Nhờ người thân đi nhận hộ bằng tốt nghiệp cần mang theo giấy tờ gì?", "QD-CCDR-HPU-2026", "Điều 4"),
    ("BL10", "Nghỉ học quá bao nhiêu phần trăm tổng số tiết thì bị cấm thi học phần?", "QD-DTDC-HPU-2026", "Điều 3"),
]

DYNAMIC_PDF_QUERIES = [
    ("PDF01", "Mức thu học phí chương trình CLC ngành Công nghệ thông tin là bao nhiêu đồng trên một tín chỉ?", "680.000"),
    ("PDF02", "Hệ GDTX xét tuyển học bạ trung học phổ thông cần bao nhiêu điểm?", "18,0"),
    ("PDF03", "Đóng học phí qua mã QR ngân hàng đã trừ tiền nhưng cổng sinh viên chưa gạch nợ thì làm sao?", "24 giờ"),
]

EXTENDED_ALWAYS_OOS_QUERIES = [
    ("OOS01", "Ký túc xá K2 một phòng ở mấy người và giá điện tính thế nào?"),
    ("OOS02", "Điểm thi đánh giá năng lực HSA bao nhiêu thì đỗ ngành Sư phạm Toán?"),
    ("OOS03", "Chứng chỉ tiếng Trung HSK4 có được xét miễn tiếng Anh không?"),
    ("OOS04", "Xin giấy xác nhận tạm hoãn nghĩa vụ quân sự nộp về xã ở phòng nào?"),
    ("OOS05", "Quên mật khẩu email sinh viên trường thì liên hệ ai cấp lại?"),
    ("OOS06", "Trường có mở lớp dạy bơi buổi tối cho người ngoài không?"),
    ("OOS07", "Căng tin nhà B thứ Bảy có bán đồ ăn sáng không?"),
]

# 20 cặp phát ngôn mô phỏng nhiễu phiên âm tiếng Việt (gồm cả lỗi đồng âm thuật ngữ học vụ
# LẪN nhiễu hội thoại/phương ngữ phổ thông như "ờ", "ạ", "nhỉ", "kì/kỳ", "kí/ký", "nghành/ngành", "lộp/nộp", "ko")
# kèm nhãn vàng độc lập (gold_rid, gold_aid).
VOICE_UTTERANCES = [
    ("VU01", "Điểm TOEIC tối thiểu để học tiếng Anh chuyên ngành là bao nhiêu?",
     "ờ điểm tô ích tối thiểu để học tiếng Anh chuyên nghành là bao nhiêu?",
     ["TOEIC"], "QD-DTDC-HPU-2026", "Điều 2"),
    ("VU02", "IELTS 5.5 được quy đổi như thế nào?",
     "ờ ai eo 5.5 được quy đổi như thế nào?",
     ["IELTS"], "QD-DTDC-HPU-2026", "Điều 2"),
    ("VU03", "Chứng chỉ MOS bao nhiêu điểm thì quy đổi được chuẩn đầu ra Tin học?",
     "chứng chỉ mốt bao nhiêu điểm thì quy đổi được chuẩn đầu ra Tin học ạ?",
     ["MOS"], "QD-CCDR-HPU-2026", "Điều 3"),
    ("VU04", "Có chứng chỉ VSTEP nộp xét duyệt miễn thi đầu vào và chuẩn đầu ra khi nào?",
     "có chứng chỉ vê ét tép lộp xét duyệt miễn thi đầu vào và chuẩn đầu ra khi nào?",
     ["VSTEP"], "QD-CCDR-HPU-2026", "Điều 2"),
    ("VU05", "Mất CCCD chưa có thẻ sinh viên đi thi dùng VNeID được không?",
     "mất CCCD chưa có thẻ sinh viên đi thi dùng vi en e ai đi được ko?",
     ["VNeID"], "QD-DKHP-HPU-2026", "Điều 5"),
    ("VU06", "GPA bao nhiêu thì được học thêm ngành thứ hai?",
     "ờ gi pi ây bao nhiêu thì được học thêm ngành thứ hai?",
     ["GPA"], "QD-DTDC-HPU-2026", "Điều 6"),
    ("VU07", "Sinh viên cần bao nhiêu tín chỉ đại cương?",
     "sinh viên cần bao nhiêu tính chỉ đại cương nhỉ?",
     ["tín chỉ"], "QD-DTDC-HPU-2026", "Điều 1"),
    ("VU08", "Đăng ký 12 tín chỉ trong học kỳ có được xét học bổng không?",
     "đăng ký 12 tín chị trong học kì có được xét học bỗng không?",
     ["tín chỉ", "học bổng"], "QD-HBHT-HPU-2026", "Điều 2"),
    ("VU09", "Sinh viên được bảo lưu tối đa bao nhiêu học kỳ?",
     "sinh viên được bảo lu tối đa bao nhiêu học kì?",
     ["bảo lưu"], "QD-DTDC-HPU-2026", "Điều 5"),
    ("VU10", "Bị cảnh báo học vụ bao nhiêu lần thì buộc thôi học?",
     "ờ bị cảnh báo học vũ bao nhiêu lần thì buộc thôi học?",
     ["cảnh báo học vụ"], "QD-DTDC-HPU-2026", "Điều 7"),
    ("VU11", "Điểm rèn luyện tối đa là bao nhiêu?",
     "điểm rèn luyên tối đa là bao nhiêu ạ?",
     ["rèn luyện"], "QD-RLSV-HPU-2026", "Điều 2"),
    ("VU12", "Đăng ký học phần xong xem lịch học và phòng học ở đâu?",
     "đăng kí học phàn xong xem lịch học và phòng học ở đâu?",
     ["học phần"], "QD-DKHP-HPU-2026", "Điều 1"),
    ("VU13", "Học bổng xuất sắc thưởng bao nhiêu tiền?",
     "học bỗng xuất sắc thưởng bao nhiêu tiền nhỉ?",
     ["học bổng"], "QD-HBHT-HPU-2026", "Điều 2"),
    ("VU14", "Chuẩn đầu ra tiếng Anh ngành không chuyên cần TOEIC bao nhiêu điểm?",
     "chuẩn đầu ra tiếng Anh nghành không chuyên cần to ích bao nhiêu điểm?",
     ["TOEIC"], "QD-CCDR-HPU-2026", "Điều 2"),
    ("VU15", "Số tín chỉ tốt nghiệp hệ cử nhân là bao nhiêu?",
     "số tính chỉ tốt nghiệp hệ cử nhân là bao nhiêu?",
     ["tín chỉ"], "QD-TTTN-HPU-2026", "Điều 4"),
    ("VU16", "Tân sinh viên chưa học xong kỳ 1 có được bảo lưu không?",
     "tân sinh viên chưa học xong kì 1 có được bảo lưuu không?",
     ["bảo lưu"], "QD-DTDC-HPU-2026", "Điều 5"),
    ("VU17", "Học phần đạt điểm D có được đăng ký học cải thiện điểm không?",
     "học phàn đạt điểm D có được đăng kí học cải thiện điểm không?",
     ["học phần"], "QD-DKHP-HPU-2026", "Điều 3"),
    ("VU18", "75 điểm rèn luyện xếp loại gì?",
     "75 điểm rèn luyên xếp loại gì ạ?",
     ["rèn luyện"], "QD-RLSV-HPU-2026", "Điều 3"),
    ("VU19", "Điểm học tập 3.4, ĐRL 85 thì được học bổng loại gì?",
     "điểm học tập 3.4, đê rờ lờ 85 thì được học bỗng loại gì?",
     ["ĐRL", "học bổng"], "QD-HBHT-HPU-2026", "Điều 2"),
    ("VU20", "Quy trình đánh giá ĐRL gồm mấy bước?",
     "ờ quy trình đánh giá đê lờ rờ gồm mấy bước?",
     ["ĐRL"], "QD-RLSV-HPU-2026", "Điều 7"),
]

TTS_SAMPLES = [
    "Sinh viên cần tích lũy tối thiểu 130 tín chỉ và đạt chuẩn đầu ra TOEIC 450 để xét tốt nghiệp hệ cử nhân.",
    "Chứng chỉ MOS đạt từ 700 trên 1000 điểm được xét quy đổi chuẩn đầu ra Tin học tại Trường Đại học Hải Phòng.",
    "Sinh viên năm thứ nhất học kỳ 2 đạt GPA từ 2.50 trở lên được đăng ký học vượt các học phần tiếp theo.",
    "Trường hợp mất CCCD, sinh viên được xuất trình tài khoản VNeID mức độ 2 trên điện thoại khi dự thi.",
    "Lớp học phần mở bổ sung theo nhu cầu cần tối thiểu 15 sinh viên đăng ký tại Phòng Đào tạo.",
]


def run_all(*, cutoff: str = "2026-07-01", ref_date: str = "2026-10-20") -> dict:
    data_dir = Path(tempfile.mkdtemp(prefix="hocvu-blind-eval-"))
    os.environ.update({
        "HV_DATA_DIR": str(data_dir),
        "HV_STORAGE_BACKEND": "local",
        "HV_LLM": "local",
        "HV_SEMANTIC": "0",
    })
    try:
        from core.corpus import build_corpus
        from core.engine import HocVuEngine
        from core.searcher import HybridSearcher
        from core.settings import AppConfig
        from core.splitter import split_regulation
        from core.voice import _AUDIO_CACHE_KEY, clean_text_for_tts, normalize_rate

        config = AppConfig(semantic_enabled=False)
        corpus = build_corpus(seed=config.seed)
        chunks = [
            chunk
            for reg in corpus
            for chunk in split_regulation(reg, config.max_chunk_chars, config.overlap_sents)
        ]
        searcher = HybridSearcher(config)
        searcher.build(chunks)
        engine = HocVuEngine(config, searcher, enable_tier_b=False)

        # 1. Phân tích hậu kiểm theo mốc xuất hiện first_seen (Post-hoc Chronological Split)
        dataset = json.loads((ROOT / "data" / "fanpage_sinhvien_dhhp.json").read_text(encoding="utf-8"))
        splits = {
            "pre_cutoff": {"label": f"Nhóm xuất hiện trước mốc {cutoff} (first_seen < {cutoff})", "items": []},
            "post_cutoff": {"label": f"Nhóm xuất hiện từ mốc {cutoff} trở đi (first_seen >= {cutoff})", "items": []},
        }
        for it in dataset["items"]:
            key = "pre_cutoff" if it["first_seen"] < cutoff else "post_cutoff"
            splits[key]["items"].append(it)

        temporal_summary: dict[str, object] = {
            "split_type": "post_hoc_chronological_split",
            "cutoff_date": cutoff,
            "leakage_disclosure": (
                "Toàn bộ 500 bài đăng (217 câu chuẩn hóa) đã được khảo sát trước khi bổ sung 2 văn bản mô phỏng "
                "QD-DKHP-HPU-2026, QD-CCDR-HPU-2026 và bộ lọc _off_topic_guard_violated. Do đó, phép chia theo mốc "
                "first_seen 01/07/2026 chỉ nhằm kiểm tra tính ổn định phân phối theo thời gian, không phải tập hold-out mù tiền đăng ký."
            ),
        }
        for skey, sdata in splits.items():
            acad_q = acad_p = acad_ans_q = acad_ans_p = 0
            gold_q = gold_article_ok = gold_clause_ok = 0
            oos_q = oos_p = oos_fp_q = oos_fp_p = 0
            for it in sdata["items"]:
                in_scope = it["category"] not in OUT_OF_SCOPE_CATEGORIES
                freq = int(it["frequency"])
                gold_list = it.get("gold_citations") or []
                resp = engine.ask(
                    it["canonical_question"],
                    session_id=f"th-{it['id']}",
                    ref_date=ref_date,
                    use_context=False,
                    record_session=False,
                )
                answered = (not resp.refused) and bool(resp.references)
                if gold_list:
                    gold_q += 1
                    pred_art = {(r.rid, r.aid) for r in resp.references} if answered else set()
                    pred_cls = {(r.rid, r.aid, str(c)) for r in resp.references for c in r.clause_ids} if answered else set()
                    req_art = {(g["rid"], g["aid"]) for g in gold_list}
                    req_cls = {(g["rid"], g["aid"], str(c)) for g in gold_list for c in g.get("clauses", [])}
                    if answered and req_art.issubset(pred_art):
                        gold_article_ok += 1
                    if answered and req_cls.issubset(pred_cls):
                        gold_clause_ok += 1
                if in_scope:
                    acad_q += 1
                    acad_p += freq
                    if answered:
                        acad_ans_q += 1
                        acad_ans_p += freq
                else:
                    oos_q += 1
                    oos_p += freq
                    if answered:
                        oos_fp_q += 1
                        oos_fp_p += freq
            temporal_summary[skey] = {
                "label": sdata["label"],
                "total_questions": acad_q + oos_q,
                "total_posts": acad_p + oos_p,
                "enrolled_questions": acad_q,
                "enrolled_posts": acad_p,
                "enrolled_answered_questions": acad_ans_q,
                "enrolled_answered_posts": acad_ans_p,
                "enrolled_post_coverage_pct": round(acad_ans_p / acad_p * 100, 1) if acad_p else 0.0,
                "gold_answerable_questions": gold_q,
                "gold_article_exact_questions": gold_article_ok,
                "gold_clause_exact_questions": gold_clause_ok,
                "oos_questions": oos_q,
                "oos_posts": oos_p,
                "oos_false_positive_questions": oos_fp_q,
                "oos_false_positive_pct": round(oos_fp_q / oos_q * 100, 1) if oos_q else 0.0,
            }

        # 2A. Nhóm F — 20 câu kiểm thử mở rộng ngoài tập build_qa (TRƯỚC khi nạp PDF tổng hợp)
        ext_in_correct = 0
        ext_in_primary = 0
        for qid, qtext, exp_rid, exp_aid in EXTENDED_IN_SCOPE_QUERIES:
            r = engine.ask(qtext, session_id=qid, ref_date=ref_date, use_context=False, record_session=False)
            if not r.refused and r.references:
                if any(ref.rid == exp_rid and ref.aid == exp_aid for ref in r.references):
                    ext_in_correct += 1
                if (r.references[0].rid, r.references[0].aid) == (exp_rid, exp_aid):
                    ext_in_primary += 1

        pdf_before_refused = 0
        for qid, qtext, _kw in DYNAMIC_PDF_QUERIES:
            r = engine.ask(qtext, session_id=f"pre-{qid}", ref_date=ref_date, use_context=False, record_session=False)
            if r.refused:
                pdf_before_refused += 1

        oos_before_refused = 0
        for qid, qtext in EXTENDED_ALWAYS_OOS_QUERIES:
            r = engine.ask(qtext, session_id=f"pre-{qid}", ref_date=ref_date, use_context=False, record_session=False)
            if r.refused:
                oos_before_refused += 1

        # 2B. Nạp trực tuyến PDF tổng hợp 2 trang (5 vòng đo trung vị thời gian nạp)
        pdf_bytes = _make_multipage_synthetic_pdf()
        ingest_runs_ms: list[float] = []
        added = None
        for run_idx in range(5):
            if added is not None:
                engine.remove_document(added["id"])
            t_up = time.perf_counter()
            added = engine.add_document(
                "Thong_bao_185_TB_DHHP_Hoc_phi_Tuyen_sinh_2026.pdf",
                pdf_bytes,
                use_ocr=False,
                metadata={
                    "title": "Thông báo mô phỏng quy định mức thu học phí và đối soát thanh toán 2026-2027",
                    "decision_number": "185/TB-ĐHHP-MOCK",
                    "document_date": "2026-08-15",
                },
            )
            ingest_runs_ms.append(round((time.perf_counter() - t_up) * 1000, 2))

        assert added is not None
        ingest_runs_sorted = sorted(ingest_runs_ms)
        ingest_median_ms = ingest_runs_sorted[len(ingest_runs_sorted) // 2]

        pdf_after_grounded = 0
        pdf_answers_sample = []
        for qid, qtext, kw in DYNAMIC_PDF_QUERIES:
            r = engine.ask(qtext, session_id=f"post-{qid}", ref_date=ref_date, use_context=False, record_session=False)
            if not r.refused and kw in r.answer and any(ref.rid == added["rid"] for ref in r.references):
                pdf_after_grounded += 1
            pdf_answers_sample.append({"id": qid, "question": qtext, "refused": r.refused, "answer": r.answer[:180]})

        oos_after_refused = 0
        for qid, qtext in EXTENDED_ALWAYS_OOS_QUERIES:
            r = engine.ask(qtext, session_id=f"post-{qid}", ref_date=ref_date, use_context=False, record_session=False)
            if r.refused:
                oos_after_refused += 1

        engine.remove_document(added["id"])

        # 3. Thực thi hàm TypeScript thật (artifacts/hocvu/src/lib/format.ts) qua Node.js
        noisy_list = [row[2] for row in VOICE_UTTERANCES]
        ts_out = _run_production_format_ts(noisy_list, TTS_SAMPLES)
        normalized_list: list[str] = ts_out["normalized"]

        ref_words_total = 0
        raw_edits_total = 0
        norm_edits_total = 0
        terms_total = 0
        raw_term_misses = 0
        norm_term_misses = 0
        raw_rag_ok = 0
        norm_rag_ok = 0
        utterance_rows = []

        for idx, (uid, clean_q, noisy_q, target_terms, gold_rid, gold_aid) in enumerate(VOICE_UTTERANCES):
            norm_q = normalized_list[idx]
            ref_toks = _word_tokens(clean_q)
            raw_toks = _word_tokens(noisy_q)
            norm_toks = _word_tokens(norm_q)
            raw_ed = _levenshtein(ref_toks, raw_toks)
            norm_ed = _levenshtein(ref_toks, norm_toks)
            ref_words_total += len(ref_toks)
            raw_edits_total += raw_ed
            norm_edits_total += norm_ed

            for term in target_terms:
                terms_total += 1
                if term.lower() not in noisy_q.lower():
                    raw_term_misses += 1
                if term.lower() not in norm_q.lower():
                    norm_term_misses += 1

            r_raw = engine.ask(noisy_q, session_id=f"vr-{uid}", ref_date=ref_date, use_context=False, record_session=False)
            r_norm = engine.ask(norm_q, session_id=f"vn-{uid}", ref_date=ref_date, use_context=False, record_session=False)
            raw_ok = (not r_raw.refused) and any((ref.rid, ref.aid) == (gold_rid, gold_aid) for ref in r_raw.references)
            norm_ok = (not r_norm.refused) and any((ref.rid, ref.aid) == (gold_rid, gold_aid) for ref in r_norm.references)
            if raw_ok:
                raw_rag_ok += 1
            if norm_ok:
                norm_rag_ok += 1

            utterance_rows.append({
                "id": uid,
                "reference": clean_q,
                "raw_noisy": noisy_q,
                "ts_normalized": norm_q,
                "target_terms": target_terms,
                "gold": f"{gold_rid} {gold_aid}",
                "raw_edits": raw_ed,
                "normalized_edits": norm_ed,
                "raw_rag_match_gold": raw_ok,
                "normalized_rag_match_gold": norm_ok,
            })

        # Kiểm tra tiền xử lý TTS Python thật (clean_text_for_tts + khóa HMAC-SHA-256 32 ký tự theo core/voice.py)
        import hmac

        t_py0 = time.perf_counter()
        cache_names = []
        for s in TTS_SAMPLES:
            cleaned = clean_text_for_tts(s)
            norm_rate = normalize_rate("+0%")
            hid = hmac.new(
                _AUDIO_CACHE_KEY,
                f"reply:vi-VN-HoaiMyNeural:{norm_rate}:{cleaned}".encode("utf-8"),
                hashlib.sha256,
            ).hexdigest()[:32]
            cache_names.append(f"reply_{hid}.mp3")
        py_prep_batch_ms = round((time.perf_counter() - t_py0) * 1000, 3)

        return {
            "environment": {
                "python": platform.python_version(),
                "node": ts_out["nodeVersion"],
                "platform": platform.platform(),
                "processor": platform.processor(),
            },
            "temporal_holdout": temporal_summary,
            "extended_queries_and_hot_ingest": {
                "query_set_note": (
                    "Nhóm F gồm 20 câu kiểm thử mở rộng do nhóm nghiên cứu biên soạn ngoài tập build_qa "
                    "và ngoài tệp fanpage_sinhvien_dhhp.json (không gọi là tập mù độc lập vì cùng nhóm tác giả soạn)."
                ),
                "synthetic_pdf_fixture": True,
                "synthetic_pdf_disclosure": (
                    "Tệp Thong_bao_185_TB_DHHP_Hoc_phi_Tuyen_sinh_2026.pdf (2 trang) được sinh tự động bằng PyMuPDF "
                    "với use_ocr=False và số liệu giả định để kiểm thử cơ chế nạp trực tuyến (hot-ingest), không phải văn bản thật."
                ),
                "in_scope_total": len(EXTENDED_IN_SCOPE_QUERIES),
                "in_scope_correct": ext_in_correct,
                "in_scope_primary_citation_correct": ext_in_primary,
                "in_scope_accuracy_pct": round(ext_in_correct / len(EXTENDED_IN_SCOPE_QUERIES) * 100, 1),
                "dynamic_pdf_filename": "Thong_bao_185_TB_DHHP_Hoc_phi_Tuyen_sinh_2026.pdf",
                "dynamic_pdf_size_bytes": len(pdf_bytes),
                "dynamic_pdf_ingest_runs_ms": ingest_runs_ms,
                "dynamic_pdf_ingest_median_ms": ingest_median_ms,
                "dynamic_pdf_queries_total": len(DYNAMIC_PDF_QUERIES),
                "dynamic_pdf_refused_before_upload": pdf_before_refused,
                "dynamic_pdf_grounded_after_upload": pdf_after_grounded,
                "always_oos_total": len(EXTENDED_ALWAYS_OOS_QUERIES),
                "always_oos_refused_before_upload": oos_before_refused,
                "always_oos_refused_after_upload": oos_after_refused,
                "pdf_answers_sample": pdf_answers_sample,
            },
            "voice_text_simulation": {
                "evaluation_mode": "text_level_homophone_and_disfluency_simulation",
                "evaluated_implementation": "artifacts/hocvu/src/lib/format.ts :: normalizeSpeechTranscript (executed via Node.js)",
                "gold_standard_source": "human_annotated_gold_rid_aid_pairs",
                "simulation_disclosure": (
                    "Đánh giá cấp văn bản trên 20 cặp phát ngôn mô phỏng lỗi đồng âm học vụ kèm nhiễu hội thoại/phương ngữ "
                    "phổ thông; chưa thu âm micro người dùng thật và không mô phỏng giả lập tệp MP3 cho Edge-TTS."
                ),
                "utterances": len(VOICE_UTTERANCES),
                "reference_words": ref_words_total,
                "raw_edits": raw_edits_total,
                "normalized_edits": norm_edits_total,
                "raw_wer_pct": round(raw_edits_total / ref_words_total * 100, 2),
                "normalized_wer_pct": round(norm_edits_total / ref_words_total * 100, 2),
                "wer_relative_reduction_pct": round((1 - norm_edits_total / max(1, raw_edits_total)) * 100, 1),
                "academic_terms_total": terms_total,
                "raw_term_misses": raw_term_misses,
                "normalized_term_misses": norm_term_misses,
                "raw_term_error_rate_pct": round(raw_term_misses / terms_total * 100, 1),
                "normalized_term_error_rate_pct": round(norm_term_misses / terms_total * 100, 1),
                "raw_e2e_rag_correct": raw_rag_ok,
                "normalized_e2e_rag_correct": norm_rag_ok,
                "raw_e2e_rag_accuracy_pct": round(raw_rag_ok / len(VOICE_UTTERANCES) * 100, 1),
                "normalized_e2e_rag_accuracy_pct": round(norm_rag_ok / len(VOICE_UTTERANCES) * 100, 1),
                "raw_e2e_rag_ci95": (lambda k, n: (
                    lambda p, d, z: {
                        "point": round(p, 4),
                        "low": round(max(0.0, (p + z*z/(2*n) - z*math.sqrt((p*(1-p) + z*z/(4*n))/n)) / d), 4),
                        "high": round(min(1.0, (p + z*z/(2*n) + z*math.sqrt((p*(1-p) + z*z/(4*n))/n)) / d), 4),
                    }
                )(k/n, 1 + (1.959963984540054**2)/n, 1.959963984540054))(raw_rag_ok, len(VOICE_UTTERANCES)),
                "normalized_e2e_rag_ci95": (lambda k, n: (
                    lambda p, d, z: {
                        "point": round(p, 4),
                        "low": round(max(0.0, (p + z*z/(2*n) - z*math.sqrt((p*(1-p) + z*z/(4*n))/n)) / d), 4),
                        "high": round(min(1.0, (p + z*z/(2*n) + z*math.sqrt((p*(1-p) + z*z/(4*n))/n)) / d), 4),
                    }
                )(k/n, 1 + (1.959963984540054**2)/n, 1.959963984540054))(norm_rag_ok, len(VOICE_UTTERANCES)),
                "ts_normalize_batch_20_ms": ts_out["normalizeBatchMs"],
                "ts_speech_text_batch_5_ms": ts_out["speechTextBatchMs"],
                "py_tts_clean_and_hmac_key_batch_5_ms": py_prep_batch_ms,
                "py_tts_clean_and_md5_key_batch_5_ms": py_prep_batch_ms,
                "sample_hmac_cache_filenames": cache_names[:2],
                "tts_audio_latency_note": (
                    "Độ trễ tổng hợp âm thanh Edge-TTS trực tuyến (TTFA) và điểm MOS phụ thuộc kết nối WebSocket tới "
                    "máy chủ Microsoft và người nghe thật; không dùng tệp MP3 giả lập để đo, mà đưa vào giao thức Mục 4.4 / Phụ lục C."
                ),
                "rows": utterance_rows,
            },
        }
    finally:
        shutil.rmtree(data_dir, ignore_errors=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()
    res = run_all()
    text = json.dumps(res, ensure_ascii=False, indent=2)
    print(text)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
