"""Kiểm toán tự động sự đồng bộ giữa 3 định dạng báo cáo NCKH (DOCX, PDF, Markdown).

Trích xuất trực tiếp cấu trúc tiêu đề, mục lục + số trang, danh mục bảng biểu, danh mục hình vẽ,
tài liệu tham khảo và các chỉ số thực nghiệm cốt lõi từ cả 3 tệp `.docx`, `.pdf`, `.md` trong
`01_Bao_cao/`, đối chiếu chéo và xuất bằng chứng JSON có mã băm SHA-256.

Cách chạy:
    python scripts/verify_report_sync.py --report-dir "../01_Bao_cao"
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET
import zipfile

import pymupdf as fitz


W_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def extract_docx_text_and_structure(docx_path: Path) -> dict:
    """Parse DOCX XML directly via stdlib zipfile + ElementTree (zero external docx dependency)."""
    paragraphs: list[str] = []
    table_cells: list[str] = []
    with zipfile.ZipFile(docx_path, "r") as zf:
        xml_bytes = zf.read("word/document.xml")
    root = ET.fromstring(xml_bytes)
    body = root.find(f"{W_NS}body")
    if body is None:
        raise RuntimeError("Invalid DOCX: missing w:body")

    for child in body:
        if child.tag == f"{W_NS}p":
            txt = "".join(t.text or "" for t in child.iter(f"{W_NS}t")).strip()
            if txt:
                paragraphs.append(txt)
        elif child.tag == f"{W_NS}tbl":
            for tc in child.iter(f"{W_NS}tc"):
                cell_txt = " ".join(
                    "".join(t.text or "" for t in p.iter(f"{W_NS}t")).strip()
                    for p in tc.findall(f"{W_NS}p")
                ).strip()
                if cell_txt:
                    table_cells.append(cell_txt)

    full_text = "\n".join(paragraphs + table_cells)
    tables_found = sorted(
        set(re.findall(r"\bBảng\s+(\d+\.\d+|[A-C]\.\d+)\.", full_text)),
        key=lambda s: (s[0].isalpha(), s.split(".")[0].zfill(2), int(s.split(".")[1])),
    )
    figures_found = sorted(
        set(re.findall(r"\bHình\s+(\d+\.\d+)\.", full_text)),
        key=lambda s: (int(s.split(".")[0]), int(s.split(".")[1])),
    )
    refs_found = sorted({int(m) for m in re.findall(r"(?m)^\[(\d{1,2})\]\s+", "\n".join(paragraphs))})
    return {
        "paragraph_count": len(paragraphs),
        "nonempty_table_cells": len(table_cells),
        "numbered_tables": tables_found,
        "numbered_figures": figures_found,
        "bibliography_numbers": refs_found,
        "full_text": full_text,
    }


def extract_pdf_text_and_structure(pdf_path: Path) -> dict:
    pdf = fitz.open(str(pdf_path))
    page_texts: list[str] = []
    blank_pages: list[int] = []
    for idx in range(len(pdf)):
        txt = pdf[idx].get_text("text")
        page_texts.append(txt)
        lines = [ln.strip() for ln in txt.splitlines() if ln.strip()]
        if len(lines) <= 1 and not pdf[idx].get_images():
            blank_pages.append(idx + 1)

    full_text = "\n".join(page_texts)
    # Normalize linebreaks inside captions when PDF wraps long lines
    flat_text = re.sub(r"\s+", " ", full_text)
    tables_found = sorted(
        set(re.findall(r"\bBảng\s+(\d+\.\d+|[A-C]\.\d+)\.", flat_text)),
        key=lambda s: (s[0].isalpha(), s.split(".")[0].zfill(2), int(s.split(".")[1])),
    )
    figures_found = sorted(
        set(re.findall(r"\bHình\s+(\d+\.\d+)\.", flat_text)),
        key=lambda s: (int(s.split(".")[0]), int(s.split(".")[1])),
    )
    refs_found = sorted({int(m) for m in re.findall(r"(?m)^\[(\d{1,2})\]\s+", full_text)})

    # Locate PDF physical pages where key major sections start (after front-matter TOC)
    section_pages: dict[str, int] = {}
    for idx in range(4, len(page_texts)):
        pt = page_texts[idx]
        for marker in (
            "MỞ ĐẦU",
            "CHƯƠNG 1.",
            "CHƯƠNG 2.",
            "CHƯƠNG 3.",
            "CHƯƠNG 4.",
            "KẾT LUẬN VÀ KIẾN NGHỊ",
            "TÀI LIỆU THAM KHẢO",
            "PHỤ LỤC A.",
            "PHỤ LỤC B.",
            "PHỤ LỤC C.",
        ):
            if marker not in section_pages and re.search(rf"(?m)^{re.escape(marker)}", pt):
                section_pages[marker] = idx + 1

    return {
        "total_pdf_pages": len(pdf),
        "cover_fits_page_1": "Hải Phòng, năm 2026" in page_texts[0] and "MỤC LỤC" in page_texts[1],
        "blank_pages": blank_pages,
        "physical_section_start_pages": section_pages,
        "numbered_tables": tables_found,
        "numbered_figures": figures_found,
        "bibliography_numbers": refs_found,
        "full_text": full_text,
        "flat_text": flat_text,
    }


def extract_md_text_and_structure(md_path: Path) -> dict:
    md_text = md_path.read_text(encoding="utf-8")
    tables_found = sorted(
        set(re.findall(r"\*\*Bảng\s+(\d+\.\d+|[A-C]\.\d+)\.", md_text)),
        key=lambda s: (s[0].isalpha(), s.split(".")[0].zfill(2), int(s.split(".")[1])),
    )
    figures_found = sorted(
        set(re.findall(r"\*Hình\s+(\d+\.\d+)\.", md_text)),
        key=lambda s: (int(s.split(".")[0]), int(s.split(".")[1])),
    )
    refs_found = sorted({int(m) for m in re.findall(r"(?m)^(?:- )?\[(\d{1,2})\]\s+", md_text)})
    img_links = re.findall(r"\]\(report_figs/([^)]+)\)", md_text)
    return {
        "line_count": len(md_text.splitlines()),
        "numbered_tables": tables_found,
        "numbered_figures": figures_found,
        "embedded_figure_files": img_links,
        "bibliography_numbers": refs_found,
        "full_text": md_text,
    }


def verify_sync(report_dir: Path) -> dict:
    docx_main = report_dir / "Bao_cao_Tong_ket_NCKH_HocVu_AI_2026_2027.docx"
    docx_copy = report_dir / "Bao_cao_Tong_ket_NCKH_HocVu_AI_2026_2027 - Copy.docx"
    pdf_main = report_dir / "Bao_cao_Tong_ket_NCKH_HocVu_AI_2026_2027.pdf"
    md_main = report_dir / "Bao_cao_Tong_ket_NCKH_HocVu_AI_2026_2027.md"

    for p in (docx_main, pdf_main, md_main):
        if not p.is_file():
            raise FileNotFoundError(f"Missing report artifact: {p}")

    d_info = extract_docx_text_and_structure(docx_main)
    p_info = extract_pdf_text_and_structure(pdf_main)
    m_info = extract_md_text_and_structure(md_main)

    docx_sha = sha256_file(docx_main)
    copy_present = docx_copy.is_file()
    copy_sha = sha256_file(docx_copy) if copy_present else None
    if copy_present and docx_sha != copy_sha:
        raise AssertionError("Main .docx and ' - Copy.docx' SHA-256 mismatch!")

    if not p_info["cover_fits_page_1"]:
        raise AssertionError("Cover page spilled off Page 1 in PDF!")
    if p_info["blank_pages"]:
        raise AssertionError(f"PDF contains blank pages: {p_info['blank_pages']}")

    if not (d_info["numbered_tables"] == p_info["numbered_tables"] == m_info["numbered_tables"]):
        raise AssertionError(
            f"Table list mismatch! DOCX={d_info['numbered_tables']} | PDF={p_info['numbered_tables']} | MD={m_info['numbered_tables']}"
        )
    if not (d_info["numbered_figures"] == p_info["numbered_figures"] == m_info["numbered_figures"]):
        raise AssertionError(
            f"Figure list mismatch! DOCX={d_info['numbered_figures']} | PDF={p_info['numbered_figures']} | MD={m_info['numbered_figures']}"
        )
    if not (d_info["bibliography_numbers"] == p_info["bibliography_numbers"] == m_info["bibliography_numbers"]):
        raise AssertionError(
            f"Bibliography numbering mismatch! DOCX={len(d_info['bibliography_numbers'])} | PDF={len(p_info['bibliography_numbers'])} | MD={len(m_info['bibliography_numbers'])}"
        )

    forbidden_phrases = ["100/100", "0 pii", "tuyệt đối", "triệt để", "đã sẵn sàng", "chỉ cần thay"]
    forbidden_hits: dict[str, dict[str, int]] = {}
    for fmt_name, raw_txt in (("docx", d_info["full_text"]), ("pdf", p_info["flat_text"]), ("md", m_info["full_text"])):
        low = raw_txt.lower()
        forbidden_hits[fmt_name] = {fp: low.count(fp) for fp in forbidden_phrases}
        for fp, cnt in forbidden_hits[fmt_name].items():
            if cnt != 0:
                raise AssertionError(f"Forbidden overclaiming phrase '{fp}' found {cnt} time(s) in {fmt_name.upper()}!")

    required_anchors = [
        "209/832",
        "25,12%",
        "18/40",
        "2/30",
        "3650/TB-ĐHHP",
        "DATA_LICENSE.md",
        "người gán",
        "trích dẫn thừa",
    ]
    anchor_presence: dict[str, dict[str, bool]] = {}
    for anchor in required_anchors:
        anchor_presence[anchor] = {
            "docx": anchor in d_info["full_text"],
            "pdf": anchor in p_info["flat_text"],
            "md": anchor in m_info["full_text"],
        }
        if not all(anchor_presence[anchor].values()):
            raise AssertionError(f"Required anchor '{anchor}' missing in one of the 3 formats: {anchor_presence[anchor]}")

    # Compute HPU Rule 2.2 & 2.4 page counts from PDF physical section starts
    sec_p = p_info["physical_section_start_pages"]
    intro_phys = sec_p["MỞ ĐẦU"]
    refs_phys = sec_p["TÀI LIỆU THAM KHẢO"]
    main_body_pages = refs_phys - intro_phys
    backmatter_pages = p_info["total_pdf_pages"] - refs_phys + 1
    if not (30 <= main_body_pages <= 80):
        raise AssertionError(f"HPU Rule 2.2 violation: main body is {main_body_pages} pages (must be 30..80)")
    if backmatter_pages > 40:
        raise AssertionError(f"HPU Rule 2.4 violation: references + appendices is {backmatter_pages} pages (must be <= 40)")

    return {
        "audit_status": "PASSED_ALL_3_FORMATS_SYNCHRONIZED",
        "files": {
            "docx": {
                "filename": docx_main.name,
                "size_bytes": docx_main.stat().st_size,
                "sha256": docx_sha,
            },
            "docx_copy": (
                {
                    "filename": docx_copy.name,
                    "present": True,
                    "size_bytes": docx_copy.stat().st_size,
                    "sha256": copy_sha,
                    "identical_to_main_docx": docx_sha == copy_sha,
                }
                if copy_present
                else {
                    "filename": docx_copy.name,
                    "present": False,
                    "note": "Optional local duplicate excluded by .gitignore in clean clones/CI.",
                }
            ),
            "pdf": {
                "filename": pdf_main.name,
                "size_bytes": pdf_main.stat().st_size,
                "sha256": sha256_file(pdf_main),
                "total_pages": p_info["total_pdf_pages"],
                "front_matter_pages": intro_phys - 1,
                "main_body_pages_rule_2_2": main_body_pages,
                "refs_and_appendices_pages_rule_2_4": backmatter_pages,
                "cover_fits_page_1": p_info["cover_fits_page_1"],
                "blank_pages_count": len(p_info["blank_pages"]),
                "physical_section_start_pages": sec_p,
            },
            "md": {
                "filename": md_main.name,
                "size_bytes": md_main.stat().st_size,
                "sha256": sha256_file(md_main),
                "line_count": m_info["line_count"],
                "embedded_figure_count": len(m_info["embedded_figure_files"]),
            },
        },
        "cross_format_parity": {
            "numbered_tables_count": len(d_info["numbered_tables"]),
            "numbered_tables_identical_docx_pdf_md": True,
            "numbered_tables": d_info["numbered_tables"],
            "numbered_figures_count": len(d_info["numbered_figures"]),
            "numbered_figures_identical_docx_pdf_md": True,
            "numbered_figures": d_info["numbered_figures"],
            "bibliography_entries_count": len(d_info["bibliography_numbers"]),
            "bibliography_identical_docx_pdf_md": True,
            "forbidden_overclaiming_counts": forbidden_hits,
            "key_metric_anchors_verified_across_all_3_formats": anchor_presence,
        },
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--report-dir",
        default=str(Path(__file__).resolve().parents[2] / "01_Bao_cao"),
        help="Path to 01_Bao_cao directory containing .docx, .pdf, and .md",
    )
    ap.add_argument(
        "--out",
        default="",
        help="Optional output JSON path (defaults to <report-dir>/report_format_sync_audit.json)",
    )
    args = ap.parse_args()
    rep_dir = Path(args.report_dir).resolve()
    out_path = Path(args.out).resolve() if args.out else (rep_dir / "report_format_sync_audit.json")
    result = verify_sync(rep_dir)
    out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"3-format sync audit PASSED -> {out_path}")
    print(
        f"  Pages: total={result['files']['pdf']['total_pages']} "
        f"(front={result['files']['pdf']['front_matter_pages']}, "
        f"main={result['files']['pdf']['main_body_pages_rule_2_2']}, "
        f"back={result['files']['pdf']['refs_and_appendices_pages_rule_2_4']})"
    )
    print(
        f"  Tables={result['cross_format_parity']['numbered_tables_count']} | "
        f"Figures={result['cross_format_parity']['numbered_figures_count']} | "
        f"Refs={result['cross_format_parity']['bibliography_entries_count']}"
    )


if __name__ == "__main__":
    sys.exit(main())
