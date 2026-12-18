"""Điểm mở rộng "nhãn phụ của tài liệu" (v0.22).

Module P2 gắn nhãn hiển thị cạnh trạng thái tài liệu và bộ lọc tương ứng mà lõi documents không phải import module
đó (R9). Ví dụ workflow: "Trả lại – Hủy xuất bản" cho tài liệu Nháp được Kiểm duyệt viên trả lại sau khi hủy xuất bản.

- MarkReader(db, ids) -> {document_id: [Mark, ...]}: đọc nhãn cho một trang tài liệu.
- Bộ lọc: tên mã nhãn -> hàm trả câu SELECT id tài liệu mang nhãn (lõi dùng Document.id IN (...)).
"""

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session


@dataclass(frozen=True)
class Mark:
    code: str
    label: str
    note: str | None = None


MarkReader = Callable[[Session, list[uuid.UUID]], dict[uuid.UUID, list[Mark]]]

_readers: list[MarkReader] = []
_filters: dict[str, Callable[[], Any]] = {}


def register(reader: MarkReader, filters: dict[str, Callable[[], Any]] | None = None) -> None:
    if reader not in _readers:
        _readers.append(reader)
    _filters.update(filters or {})


def reset() -> None:
    _readers.clear()
    _filters.clear()


def read(db: Session, ids: list[uuid.UUID]) -> dict[uuid.UUID, list[Mark]]:
    out: dict[uuid.UUID, list[Mark]] = {}
    if not ids:
        return out
    for reader in _readers:
        for doc_id, marks in reader(db, ids).items():
            out.setdefault(doc_id, []).extend(marks)
    return out


def filter_ids(code: str) -> Any | None:
    """SELECT id tài liệu mang nhãn code; None nếu không module nào cung cấp (module tắt)."""
    fn = _filters.get(code)
    return fn() if fn else None
