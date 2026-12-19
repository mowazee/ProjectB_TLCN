"""Nguồn tải VietOCR: ưu tiên vocr.vn, lỗi thì dùng cấu hình đóng gói và weights dự phòng có kiểm tra SHA-256.

Tái hiện sự cố 08/12/2026: chứng chỉ HTTPS của vocr.vn hết hạn, máy mới (CI compose) không khởi tạo được OCR.
"""

import hashlib
from pathlib import Path

import pytest
import requests
import yaml

from app.modules.ocr.infrastructure.engines import vietocr

MIRROR = "https://mirror.example/models"


class FakeResponse:
    def __init__(self, body: bytes) -> None:
        self.body = body
        self.text = body.decode("utf-8", "replace")

    def raise_for_status(self) -> None:
        pass

    def iter_content(self, _size: int):
        yield self.body

    def __enter__(self):
        return self

    def __exit__(self, *_exc) -> None:
        pass


@pytest.fixture
def web(monkeypatch):
    """Giả lập mạng: vocr.vn trả nội dung trong `vocr` hoặc lỗi chứng chỉ khi vocr_down; mirror trả nội dung trong `mirror`."""
    state: dict = {"vocr_down": False, "vocr": {}, "mirror": {}, "calls": []}

    def fake_get(url, **_kw):
        state["calls"].append(url)
        if url.startswith("https://vocr.vn/"):
            if state["vocr_down"]:
                raise requests.exceptions.SSLError("certificate has expired")
            return FakeResponse(state["vocr"][url.rsplit("/", 1)[-1]])
        if url.startswith(MIRROR):
            return FakeResponse(state["mirror"][url.rsplit("/", 1)[-1]])
        raise AssertionError(url)

    monkeypatch.setattr(requests, "get", fake_get)
    monkeypatch.setattr(vietocr.settings, "VIETOCR_MIRROR_URL", MIRROR)
    return state


def test_config_prefers_vocr(web):
    web["vocr"] = {"base.yml": b"device: cpu\nquiet: false\n", "vgg-seq2seq.yml": b"weights: https://vocr.vn/new.pth\n"}
    cfg = vietocr._load_config("vgg_seq2seq")
    assert cfg == {"device": "cpu", "quiet": False, "weights": "https://vocr.vn/new.pth"}


def test_config_falls_back_to_bundled_copy(web):
    web["vocr_down"] = True
    cfg = vietocr._load_config("vgg_transformer")
    bundled = yaml.safe_load((vietocr.BUNDLED_CONFIG_DIR / "vgg_transformer.yml").read_text(encoding="utf-8"))
    assert cfg == bundled
    assert cfg["seq_modeling"] == "transformer"


def test_error_page_from_vocr_is_not_used_as_config(web):
    web["vocr"] = {"base.yml": b"<html>502</html>", "vgg-seq2seq.yml": b"weights: x\n"}
    assert vietocr._load_config("vgg_seq2seq")["seq_modeling"] == "seq2seq"  # bản đóng gói


def test_bundled_configs_exist_for_used_models():
    for name in ("vgg_transformer", "vgg_seq2seq"):
        cfg = yaml.safe_load((vietocr.BUNDLED_CONFIG_DIR / f"{name}.yml").read_text(encoding="utf-8"))
        assert Path(cfg["weights"]).name in vietocr.MIRROR_SHA256


def test_weights_prefer_vocr_without_hash_check(web, tmp_path):
    web["vocr"] = {"vgg_seq2seq.pth": b"phien ban moi cua tac gia"}
    dest = tmp_path / "vgg_seq2seq.pth"
    vietocr._download_weights("https://vocr.vn/data/vietocr/vgg_seq2seq.pth", dest)
    assert dest.read_bytes() == b"phien ban moi cua tac gia"
    assert not any(u.startswith(MIRROR) for u in web["calls"])


def test_weights_fall_back_to_mirror_with_matching_hash(web, tmp_path, monkeypatch):
    body = b"weights dung"
    monkeypatch.setitem(vietocr.MIRROR_SHA256, "vgg_seq2seq.pth", hashlib.sha256(body).hexdigest())
    web.update(vocr_down=True, mirror={"vgg_seq2seq.pth": body})
    dest = tmp_path / "vgg_seq2seq.pth"
    vietocr._download_weights("https://vocr.vn/data/vietocr/vgg_seq2seq.pth", dest)
    assert dest.read_bytes() == body


def test_mirror_file_with_wrong_hash_is_rejected(web, tmp_path):
    web.update(vocr_down=True, mirror={"vgg_seq2seq.pth": b"file bi thay doi"})
    dest = tmp_path / "vgg_seq2seq.pth"
    with pytest.raises(ValueError, match="SHA-256"):
        vietocr._download_weights("https://vocr.vn/data/vietocr/vgg_seq2seq.pth", dest)
    assert list(tmp_path.iterdir()) == []  # không để lại file dở dang


def test_no_mirror_configured_raises_original_error(web, tmp_path, monkeypatch):
    monkeypatch.setattr(vietocr.settings, "VIETOCR_MIRROR_URL", "")
    web["vocr_down"] = True
    with pytest.raises(requests.exceptions.SSLError):
        vietocr._download_weights("https://vocr.vn/data/vietocr/vgg_seq2seq.pth", tmp_path / "vgg_seq2seq.pth")
