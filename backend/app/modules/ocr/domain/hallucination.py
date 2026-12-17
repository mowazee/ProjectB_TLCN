"""Lọc dòng "bịa chữ" (hallucination) của model nhận dạng dạng seq2seq (VietOCR vgg_transformer). Python thuần (R3).

Gặp trên production (v0.21.3): biểu mẫu có dòng chấm trống "........" -> model tự sinh chuỗi tiếng Anh lặp lại, vd.
"Contransitionalism CONTRANSITIONALISTS", "CONTRACTIONALIZED CONTRACTIONS". Các chữ này không có ký tự lạ nên lọt qua
charset.clean. Dấu hiệu:
- Hạt giống: trong CÙNG một dòng có hai từ Latin không dấu dài >= LONG_WORD chữ cùng tiền tố >= STEM chữ (không phân
  biệt hoa thường). Văn bản tiếng Việt thật gần như không có (từ tiếng Việt dài nhất ~7 chữ).
- Lan ra: dòng chỉ gồm chữ Latin không dấu, có từ dài cùng tiền tố với một hạt giống trên trang, cũng là bịa
  (vd. "CONTRANSITIONALISTS minian" đứng riêng).
Dòng bị bỏ được đếm vào số ký tự lạ để trang vào "Cần xem lại".
"""

import re

from app.modules.ocr.domain.ports import OcrLine

LONG_WORD = 10
STEM = 8
_WORD = re.compile(r"[A-Za-z]+")
_LETTER = re.compile(r"[^\W\d_]")
_LINKS = re.compile(r"\S+@\S+|(?:https?://|www\.)\S+", re.IGNORECASE)  # email, URL: không xét


def _long_words(text: str) -> list[str]:
    return [w.lower() for w in _WORD.findall(_LINKS.sub(" ", text)) if len(w) >= LONG_WORD]


def _seed_stems(text: str) -> set[str]:
    words = _long_words(text)
    stems: set[str] = set()
    for i, a in enumerate(words):
        for b in words[i + 1 :]:
            if a[:STEM] == b[:STEM]:
                stems.add(a[:STEM])
    return stems


def _ascii_only(text: str) -> bool:
    """Mọi chữ cái trong dòng là Latin không dấu (không có chữ tiếng Việt có dấu, đ)."""
    return all(c.isascii() for c in _LETTER.findall(text))


def find_hallucinated(lines: list[OcrLine]) -> set[int]:
    """Chỉ số các dòng bị coi là bịa chữ."""
    seeds: set[str] = set()
    out: set[int] = set()
    for i, line in enumerate(lines):
        stems = _seed_stems(line.text)
        if stems and _ascii_only(line.text):
            seeds |= stems
            out.add(i)
    if not seeds:
        return out
    for i, line in enumerate(lines):
        if i in out or not _ascii_only(line.text):
            continue
        if any(w[:STEM] in seeds for w in _long_words(line.text)):
            out.add(i)
    return out
