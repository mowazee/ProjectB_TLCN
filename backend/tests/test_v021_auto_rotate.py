"""v0.21: tự phát hiện và xoay thẳng trang scan nằm ngang trước khi OCR (model hướng trang được giả lập)."""

import cv2
import numpy as np
from sqlalchemy import select

from app.modules.jobs.infrastructure.models import ProcessingJob
from app.modules.ocr.domain.ports import OcrOutput
from app.modules.ocr.infrastructure import orientation
from app.shared.config import settings
from tests.conftest import make_png, run_all_jobs, upload


def test_upright_maps_labels_to_correct_rotation(monkeypatch):
    monkeypatch.setattr(settings, "OCR_AUTO_ROTATE", True)
    img = np.zeros((100, 300, 3), dtype=np.uint8)  # ngang: 300 x 100
    img[:, :10] = 255  # đánh dấu mép trái để kiểm hướng xoay
    for label, expected_shape, angle in (("0", (100, 300), 0), ("90", (300, 100), 90), ("180", (100, 300), 180)):
        monkeypatch.setattr(orientation, "detect", lambda _img, label=label: (label, 0.95))
        out, got = orientation.upright(img)
        assert out.shape[:2] == expected_shape, label
        assert got == angle, label
    monkeypatch.setattr(orientation, "detect", lambda _img: ("270", 0.95))
    out, got = orientation.upright(img)
    assert got == 270
    assert np.array_equal(out, cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE))
    monkeypatch.setattr(orientation, "detect", lambda _img: ("90", 0.3))  # điểm thấp: không xoay
    assert orientation.upright(img)[1] == 0
    monkeypatch.setattr(settings, "OCR_AUTO_ROTATE", False)
    assert orientation.upright(img)[1] == 0


def test_rotated_scan_is_straightened_before_ocr(seed, login, db, fake_engine, enqueued, monkeypatch):
    monkeypatch.setattr(settings, "OCR_AUTO_ROTATE", True)
    monkeypatch.setattr(orientation, "detect", lambda _img: ("270", 0.92))  # model: trang đang nằm ngang
    seen: list[tuple[int, int]] = []
    original = fake_engine.recognize

    def recognize(image_bgr: np.ndarray) -> OcrOutput:
        seen.append(image_bgr.shape[:2])
        return original(image_bgr)

    monkeypatch.setattr(fake_engine, "recognize", recognize)
    c = login("officer")
    landscape = make_png(size=(1800, 600))  # ảnh ngang: rộng 1800, cao 600
    doc_id = upload(c, seed["category"].id, landscape, "scan-ngang.png").json()["document_id"]
    run_all_jobs(enqueued)
    db.expire_all()
    job = db.scalar(select(ProcessingJob).where(ProcessingJob.kind == "OCR"))
    assert job.status == "completed", (job.error_code, job.error_detail)
    assert job.result["rotated_pages"] == {"1": 270}
    h, w = seen[0]
    assert h > w  # engine nhận ảnh đã xoay đứng
    page = c.get(f"/api/documents/{doc_id}/pages/1").json()
    assert page["height"] > page["width"]  # ảnh trang lưu là ảnh đã xoay
