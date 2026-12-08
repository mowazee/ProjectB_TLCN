"""Tự phát hiện và xoay thẳng trang scan nằm ngang / lộn ngược trước khi OCR (v0.21).

Model PP-LCNet_x1_0_doc_ori của PaddleOCR (PaddleX) phân loại hướng trang tài liệu 0/90/180/270 (~0,02-0,08 giây/trang
CPU, nạp một lần, weights lưu ở thư mục model như các model OCR khác). Nhãn là góc nội dung đang bị xoay theo chiều kim
đồng hồ; xoay ngược lại đúng góc đó để trang thẳng (đã đo: trang xoay 90° ngược chiều kim đồng hồ -> nhãn "270").
Chỉ xoay khi điểm >= OCR_ORIENTATION_MIN_SCORE; model không nạp được thì bỏ qua (OCR như trước), không làm hỏng job.
deskew trong images.preprocess vẫn xử lý độ nghiêng nhỏ sau bước này.
"""

import logging
import threading
from typing import Any

import cv2
import numpy as np

from app.shared.config import settings

logger = logging.getLogger(__name__)

# nhãn của model -> phép xoay đưa trang về thẳng
_CORRECTION = {"90": cv2.ROTATE_90_COUNTERCLOCKWISE, "180": cv2.ROTATE_180, "270": cv2.ROTATE_90_CLOCKWISE}

_lock = threading.Lock()
_model: Any = None
_unavailable = False


def _classifier() -> Any:
    global _model, _unavailable
    with _lock:
        if _model is None and not _unavailable:
            try:
                from paddleocr import DocImgOrientationClassification

                _model = DocImgOrientationClassification(model_name=settings.OCR_ORIENTATION_MODEL)
            except Exception:
                logger.exception("Không nạp được model hướng trang %s: bỏ qua tự xoay", settings.OCR_ORIENTATION_MODEL)
                _unavailable = True
        return _model


def detect(image_bgr: np.ndarray) -> tuple[str, float]:
    """(nhãn "0"|"90"|"180"|"270", điểm); ("0", 0.0) nếu không phân loại được."""
    model = _classifier()
    if model is None:
        return "0", 0.0
    try:
        res = next(iter(model.predict(image_bgr, batch_size=1)))
        data = res.json.get("res", {}) if hasattr(res, "json") else dict(res)
        return str(data["label_names"][0]), float(data["scores"][0])
    except Exception:
        logger.exception("Phân loại hướng trang lỗi: giữ nguyên trang")
        return "0", 0.0


def upright(image_bgr: np.ndarray) -> tuple[np.ndarray, int]:
    """(ảnh đã xoay thẳng, góc đã sửa theo chiều kim đồng hồ: 0|90|180|270)."""
    if not settings.OCR_AUTO_ROTATE:
        return image_bgr, 0
    label, score = detect(image_bgr)
    code = _CORRECTION.get(label)
    if code is None or score < settings.OCR_ORIENTATION_MIN_SCORE:
        return image_bgr, 0
    return cv2.rotate(image_bgr, code), int(label)
