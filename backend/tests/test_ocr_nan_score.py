"""Điểm OCR NaN (VietOCR chia 0 khi một đoạn không đọc ra ký tự) - gặp trên production với ảnh/PDF scan.

PostgreSQL không nhận NaN trong JSONB (ocr_results.boxes, processing_jobs.result) nên job OCR lỗi INTERNAL_ERROR ở
trang có NaN; các trang trước đã lưu nên trông như "OCR được đến trang 6 rồi dừng". CI chạy trên PostgreSQL; ở đây
kiểm thêm bằng json.dumps(allow_nan=False) để SQLite (chấp nhận NaN) cũng bắt được.
"""

import json
import math

from sqlalchemy import select

from app.modules.jobs.infrastructure.models import ProcessingJob
from app.modules.ocr.domain.charset import safe_score, sanitize
from app.modules.ocr.domain.ports import OcrLine, OcrOutput
from app.modules.ocr.infrastructure.engines.vietocr import _finite
from app.modules.ocr.infrastructure.models import OcrResult
from tests.conftest import make_png, run_all_jobs, upload


def test_safe_score_and_sanitize():
    assert safe_score(None) is None
    assert safe_score(0.9) == 0.9
    assert safe_score(float("nan")) == 0.0
    assert safe_score(float("inf")) == 0.0
    assert safe_score(1.7) == 1.0
    out = sanitize(OcrOutput("vietocr", "x", [OcrLine("Hợp đồng", float("nan"), (0, 0, 10, 10))]))
    assert out.lines[0].score == 0.0
    assert out.confidence is not None
    assert math.isfinite(float(out.confidence))
    assert _finite(float("nan")) == 0.0
    assert _finite("0.5") == 0.5


def test_nan_score_from_engine_does_not_break_job(seed, login, db, fake_engine, enqueued):
    fake_engine.lines = [
        OcrLine("HỢP ĐỒNG NGUYÊN TẮC", 0.95, (20, 20, 300, 30)),
        OcrLine("", float("nan"), (20, 60, 250, 30)),  # vùng không đọc ra chữ
        OcrLine("Bên A", float("nan"), (20, 100, 250, 30)),
    ]
    c = login("officer")
    doc_id = upload(c, seed["category"].id, make_png(), "scan.png").json()["document_id"]
    run_all_jobs(enqueued)
    db.expire_all()
    job = db.scalar(select(ProcessingJob).where(ProcessingJob.kind == "OCR"))
    assert job.status == "completed", (job.error_code, job.error_detail)
    json.dumps(job.result, allow_nan=False)  # NaN trong result -> ValueError
    result = db.scalar(select(OcrResult))
    json.dumps(result.boxes, allow_nan=False)
    assert result.confidence is not None
    assert math.isfinite(float(result.confidence))
    assert c.get(f"/api/documents/{doc_id}/pages/1").status_code == 200
