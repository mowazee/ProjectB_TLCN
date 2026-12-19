"""Lớp chữ PDF có ký tự NUL (\\x00) - gặp trên production: chữ xoay dọc / con dấu với font hỏng.

PostgreSQL không lưu được NUL trong cột text/JSONB nên job OCR lỗi INTERNAL_ERROR ở mọi lần thử. CI backend chạy trên
PostgreSQL nên các test này tái hiện đúng lỗi (SQLite thì chấp nhận NUL).
"""

import pymupdf
from sqlalchemy import select

from app.modules.jobs.infrastructure.models import ProcessingJob
from app.modules.ocr.domain.charset import strip_control
from app.modules.ocr.infrastructure.models import OcrResult
from app.modules.ocr.infrastructure.pdf import _clean
from tests.conftest import run_all_jobs, upload


def _pdf_with_nul() -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    y = 72
    for line in ["DAI DIEN BEN A - Ky, ghi ro ho ten, dong dau", "DAI DIEN BEN B - Ky, ghi ro ho ten, dong dau"] * 3:
        page.insert_text((72, y), line, fontsize=12)
        y += 20
    page.insert_text((72, y), "X\x00Y", fontsize=12)  # PyMuPDF trích lại đúng "X\x00Y"
    return bytes(doc.tobytes())


def test_strip_control_keeps_text_newlines_and_tabs():
    assert strip_control("A\x00\nB\tC\x07D Việt Nam") == "A\nB\tCD Việt Nam"
    assert strip_control("Hợp đồng số 12") == "Hợp đồng số 12"
    assert _clean("\x00X\x00Y\x00") == "XY"


def test_text_layer_pdf_with_nul_is_processed(seed, login, db, enqueued):
    c = login("officer")
    doc_id = upload(c, seed["category"].id, _pdf_with_nul(), "hop-dong.pdf").json()["document_id"]
    run_all_jobs(enqueued)
    db.expire_all()
    job = db.scalar(select(ProcessingJob).where(ProcessingJob.kind == "OCR"))
    assert job.status == "completed", (job.error_code, job.error_detail)
    result = db.scalar(select(OcrResult))
    assert result.engine_version.startswith("pymupdf")  # đi đúng đường lớp chữ
    assert "\x00" not in result.raw_text
    assert "XY" in result.raw_text
    assert all("\x00" not in box["text"] for box in result.boxes)
    assert c.get(f"/api/documents/{doc_id}/pages/1").status_code == 200


def test_correction_with_nul_is_saved(seed, login, enqueued):
    c = login("officer")
    doc_id = upload(c, seed["category"].id, _pdf_with_nul(), "hop-dong.pdf").json()["document_id"]
    run_all_jobs(enqueued)
    r = c.put(
        f"/api/documents/{doc_id}/pages/1/correction",
        json={"corrected_text": "Bản sửa\x00 có NUL", "base_version": 0},
    )
    assert r.status_code == 200, r.text
    assert c.get(f"/api/documents/{doc_id}/pages/1").json()["effective_text"] == "Bản sửa có NUL"
