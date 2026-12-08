"""Engine VietOCR: PaddleOCR chỉ DÒ DÒNG (TextDetection), VietOCR (huấn luyện riêng tiếng Việt) ĐỌC từng dòng.

Dùng cho chữ viết tay (P2-03) và, từ GUIDE 9 phương án 1, cho cả chữ in: bộ ký tự của VietOCR chỉ gồm chữ tiếng Việt
nên không chèn chữ Hán, và đọc dấu chồng ("ệ", "ổ", "ẫ") tốt hơn model PaddleOCR đa ngôn ngữ/latin.
Cài: backend/requirements-hw.txt (PyTorch CPU + vietocr --no-deps).
"""

import hashlib
import logging
import math
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from app.modules.ocr.domain.ports import OcrLine, OcrOutput
from app.modules.ocr.infrastructure.engines.paddle import _box
from app.shared.config import settings

logger = logging.getLogger(__name__)


def paddle_env() -> None:
    if not settings.OCR_MODEL_SOURCE_CHECK:
        os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")


def vietocr_cache_dir() -> Path:
    return Path(settings.VIETOCR_CACHE_DIR) if settings.VIETOCR_CACHE_DIR else Path.home() / ".cache" / "vietocr"


VOCR_CONFIG_URL = "https://vocr.vn/data/vietocr/config/"
VOCR_CONFIG_FILES = {"vgg_transformer": "vgg-transformer.yml", "vgg_seq2seq": "vgg-seq2seq.yml"}
BUNDLED_CONFIG_DIR = Path(__file__).with_name("vietocr_configs")
# Mã SHA-256 của weights đặt trên nguồn dự phòng (VIETOCR_MIRROR_URL), lấy từ bản đã tải từ vocr.vn và dùng thật
# từ 10/2026. Tải từ vocr.vn không so mã: chấp nhận bản mới tác giả cập nhật (TLS đã xác thực nguồn).
MIRROR_SHA256 = {
    "vgg_transformer.pth": "380512193a8b6cbf6fad80deacdc9b6939d10d473d199892fc6408d13775ea59",
    "vgg_seq2seq.pth": "0921503a41375a0584268e23ef3d414ea478a8fe8777865c7745d38f2d0bc5db",
}


def _download_config(name: str) -> dict[str, Any]:
    """Cấu hình từ vocr.vn (base + model), như Cfg.load_config_from_name nhưng có timeout và kiểm tra lỗi
    (bản gốc không đặt timeout, trang lỗi bị đọc thành YAML rác)."""
    import requests
    import yaml

    merged: dict[str, Any] = {}
    for file in ("base.yml", VOCR_CONFIG_FILES.get(name, f"{name}.yml")):
        r = requests.get(VOCR_CONFIG_URL + file, timeout=30)
        r.raise_for_status()
        part = yaml.safe_load(r.text)
        if not isinstance(part, dict):
            raise ValueError(f"cấu hình VietOCR {file} không hợp lệ")
        merged.update(part)
    return merged


def _load_config(name: str) -> dict[str, Any]:
    """Ưu tiên cấu hình mới nhất trên vocr.vn; không tải được (mất mạng, chứng chỉ hết hạn - 06/12/2026) thì
    dùng bản đóng gói trong mã nguồn."""
    import yaml

    try:
        return _download_config(name)
    except Exception as exc:  # noqa: BLE001 - lỗi mạng/TLS/HTTP/YAML đều chuyển sang bản đóng gói
        bundled = BUNDLED_CONFIG_DIR / f"{name}.yml"
        if not bundled.is_file():
            raise
        logger.warning("Không tải được cấu hình VietOCR %s từ vocr.vn (%s), dùng bản đóng gói", name, exc)
        loaded: dict[str, Any] = yaml.safe_load(bundled.read_text(encoding="utf-8"))
        return loaded


def _fetch(url: str, dest: Path, sha256: str | None = None) -> None:
    """Tải url về dest; dest chỉ xuất hiện khi tải xong (và đúng mã SHA-256 nếu có), không để file dở dang."""
    import requests

    fd, tmp = tempfile.mkstemp(dir=dest.parent, prefix=".tmp-")
    try:
        digest = hashlib.sha256()
        with os.fdopen(fd, "wb") as f, requests.get(url, stream=True, timeout=60) as r:
            r.raise_for_status()
            for chunk in r.iter_content(1 << 20):
                f.write(chunk)
                digest.update(chunk)
        if sha256 and digest.hexdigest() != sha256:
            raise ValueError(f"{url}: sai mã SHA-256 ({digest.hexdigest()})")
        os.replace(tmp, dest)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def _download_weights(url: str, dest: Path) -> None:
    """Ưu tiên vocr.vn (bản mới nhất); lỗi thì lấy bản dự phòng VIETOCR_MIRROR_URL, bắt buộc đúng MIRROR_SHA256."""
    try:
        _fetch(url, dest)
        return
    except Exception as exc:  # noqa: BLE001 - mọi lỗi tải đều thử nguồn dự phòng
        mirror, sha256 = settings.VIETOCR_MIRROR_URL, MIRROR_SHA256.get(dest.name)
        if not (mirror and sha256):
            raise
        logger.warning("Không tải được weights VietOCR từ %s (%s), dùng nguồn dự phòng", url, exc)
    _fetch(f"{mirror.rstrip('/')}/{dest.name}", dest, sha256)


def prepare_vietocr(name: str | None = None) -> dict[str, Any]:
    """Cấu hình VietOCR dùng file trên đĩa: tải cấu hình + weights MỘT lần vào cache.

    vietocr gốc tải cấu hình từ internet mỗi lần khởi tạo (mất mạng -> worker không lên được) và để
    cnn.pretrained=True làm torchvision tải thêm ~550 MB weights ImageNet vô ích (sau đó bị weights
    VietOCR ghi đè). Ở đây: cấu hình lưu thành <tên>.yml, weights lưu cạnh đó, pretrained=False.
    Lần tải đầu ưu tiên vocr.vn, lỗi thì dùng cấu hình đóng gói và weights từ nguồn dự phòng.
    """
    import yaml
    from vietocr.tool.config import Cfg

    name = name or settings.VIETOCR_CONFIG
    cache = vietocr_cache_dir()
    cache.mkdir(parents=True, exist_ok=True)
    cfg_path = cache / f"{name}.yml"
    if cfg_path.is_file():
        cfg = Cfg(yaml.safe_load(cfg_path.read_text(encoding="utf-8")))
    else:
        cfg = Cfg(_load_config(name))
        cfg_path.write_text(yaml.safe_dump(dict(cfg), allow_unicode=True), encoding="utf-8")
    url = str(cfg["weights"])
    weights = cache / url.rsplit("/", 1)[-1] if url.startswith("http") else Path(url)
    if not weights.is_file():
        _download_weights(url, weights)
    cfg["weights"] = str(weights)
    cfg["cnn"]["pretrained"] = False
    cfg["device"] = "cuda" if settings.OCR_DEVICE.startswith("gpu") else "cpu"
    return dict(cfg)


def fix_quotes(text: str) -> str:
    """Bảng ký tự VietOCR không có ngoặc kép cong “ ” nên model đọc thành "?". Đổi "?" ở vị trí mở ngoặc (ngay
    trước một chữ/số) và dấu đóng tương ứng thành '"'; dấu hỏi thật ("không?") giữ nguyên."""
    out = list(text)
    is_open = False
    for i, ch in enumerate(out):
        prev = out[i - 1] if i else " "
        nxt = out[i + 1] if i + 1 < len(out) else " "
        if ch == '"':
            is_open = not is_open
        elif ch == "?" and not is_open and nxt.isalnum() and not prev.isalnum():
            out[i], is_open = '"', True
        elif ch == "?" and is_open and prev.isalnum() and not nxt.isalnum():
            out[i], is_open = '"', False
    return "".join(out)


_detectors: dict[str | None, Any] = {}


def text_detector(model_name: str | None) -> Any:
    """Model dò dòng PaddleOCR dùng chung trong tiến trình: worker chính nạp cả engine chữ in và chữ viết tay, cùng
    tên model thì chỉ nạp một lần (tiết kiệm RAM). None = model mặc định của PaddleOCR."""
    if model_name not in _detectors:
        from paddleocr import TextDetection

        _detectors[model_name] = TextDetection(model_name=model_name) if model_name else TextDetection()
    return _detectors[model_name]


@dataclass(frozen=True)
class LineCrop:
    """Cách cắt dòng trước khi đưa VietOCR.

    pad: nới khung (pixel) mọi phía. Đo trên văn bản scan thật (GUIDE 9): nới thêm trên/dưới theo chiều cao dòng làm
    KÉM đi (lấn nét chữ dòng kề) nên không dùng. max_ratio: chia dòng dài hơn tỷ lệ rộng/cao này tại khoảng trắng giữa
    các từ (split_points); None = không chia (chữ viết tay: dòng ngắn).
    """

    pad: int = 4
    max_ratio: float | None = None


def split_points(gray: np.ndarray, max_ratio: float) -> list[tuple[int, int]]:
    """Chia ảnh một dòng chữ thành các đoạn [x0, x1) có tỷ lệ rộng/cao <= max_ratio, cắt ở giữa khoảng trắng.

    VietOCR huấn luyện trên đoạn chữ ngắn: dòng văn bản A4 (~25:1) bị cụt đuôi khi giải mã. Khoảng trắng = cột
    không có điểm mực (ngưỡng Otsu); nếu trong vùng cho phép không có khoảng trắng nào thì cắt ở cột ít mực nhất.
    """
    import cv2

    h, w = gray.shape[:2]
    limit = max(int(h * max_ratio), 1)
    if w <= limit:
        return [(0, w)]
    ink = cv2.threshold(gray, 0, 1, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)[1].sum(axis=0)
    out: list[tuple[int, int]] = []
    start = 0
    while w - start > limit:
        lo, hi = start + limit // 2, start + limit  # đoạn ít nhất nửa giới hạn để không sinh mảnh vụn
        window = ink[lo:hi]
        blank = np.flatnonzero(window == 0)
        if blank.size:
            # giữa của dải trắng dài nhất gần cuối cửa sổ
            runs = np.split(blank, np.flatnonzero(np.diff(blank) > 1) + 1)
            best = max(runs, key=lambda r: (len(r), r[-1]))
            cut = lo + int(best[len(best) // 2])
        else:
            cut = lo + int(np.argmin(window))
        out.append((start, cut))
        start = cut
    out.append((start, w))
    return out


def _finite(value: Any) -> float:
    number = float(value)
    return number if math.isfinite(number) else 0.0


class VietOcrEngine:
    name = "vietocr"

    def __init__(self, crop: LineCrop, det_model: str | None = None, config: str | None = None) -> None:
        paddle_env()
        from importlib.metadata import version

        from vietocr.tool.config import Cfg
        from vietocr.tool.predictor import Predictor

        cfg = prepare_vietocr(config)
        self._crop = crop
        self._det = text_detector(det_model)
        self._rec = Predictor(Cfg(cfg))
        self.version: str | None = f"{version('vietocr')} {config or settings.VIETOCR_CONFIG}"  # engine_version

    def recognize(self, image_bgr: Any) -> OcrOutput:
        from PIL import Image

        out = OcrOutput(self.name, self.version)
        rgb = image_bgr[:, :, ::-1]
        height, width = rgb.shape[:2]
        polys: list[Any] = []
        for res in self._det.predict(image_bgr):
            polys.extend(res.get("dt_polys", []))
        boxes = sorted((_box(None, polys, i) for i in range(len(polys))), key=lambda b: (b[1] // 20, b[0]))
        boxes = [b for b in boxes if b[2] > 2 and b[3] > 2]
        crops: list[Any] = []
        owner: list[int] = []  # crops[i] thuộc dòng boxes[owner[i]]
        for i, (x, y, w, h) in enumerate(boxes):
            p = self._crop.pad
            x0, y0, x1, y1 = max(0, x - p), max(0, y - p), min(width, x + w + p), min(height, y + h + p)
            line = np.ascontiguousarray(rgb[y0:y1, x0:x1])
            parts = [(0, line.shape[1])]
            if self._crop.max_ratio:
                parts = split_points(np.ascontiguousarray(line[:, :, 0]), self._crop.max_ratio)
            for a, b in parts:
                crops.append(Image.fromarray(np.ascontiguousarray(line[:, a:b])))
                owner.append(i)
        if crops:
            texts, probs = self._rec.predict_batch(crops, return_prob=True)
            for i, box in enumerate(boxes):
                idx = [k for k, o in enumerate(owner) if o == i]
                text = " ".join(str(texts[k]).strip() for k in idx if str(texts[k]).strip())
                if not text:
                    continue  # vùng dò được nhưng không đọc ra ký tự nào (nét gạch, con dấu mờ): bỏ dòng rỗng
                weight = sum(max(len(str(texts[k])), 1) for k in idx)
                # VietOCR trả NaN cho đoạn không có ký tự (chia 0) -> coi là 0, không để NaN lọt vào JSONB
                prob = sum(_finite(probs[k]) * max(len(str(texts[k])), 1) for k in idx) / weight
                out.lines.append(OcrLine(fix_quotes(text), prob, box))
        return out
