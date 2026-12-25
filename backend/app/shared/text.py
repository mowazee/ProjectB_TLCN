"""So khớp chuỗi tiếng Việt không phân biệt dấu, hoa/thường (BUG-24, BUG-40).

Ô "Tìm theo tên" ở danh sách tài liệu và danh sách người dùng: gõ "hop dong" khớp "Hợp đồng", "ke toan" khớp
"Kế Toán", giống trang Tìm kiếm (FR-06). So khớp làm bằng Python để chạy giống nhau trên PostgreSQL và SQLite
(SQLite không hạ chữ hoa có dấu, PostgreSQL cần extension unaccent).
"""

import unicodedata
from collections.abc import Iterable


def fold(text: str | None) -> str:
    """Chữ thường, bỏ dấu, đ -> d, gộp khoảng trắng."""
    if not text:
        return ""
    decomposed = unicodedata.normalize("NFD", text.replace("đ", "d").replace("Đ", "d"))
    plain = "".join(c for c in decomposed if unicodedata.category(c) != "Mn")
    return " ".join(plain.lower().split())


def contains_folded(query: str, values: Iterable[str | None]) -> bool:
    """True khi một trong các giá trị chứa từ khóa (đã bỏ dấu cả hai phía)."""
    needle = fold(query)
    return any(needle in fold(v) for v in values)
