"""v0.23: chuẩn hóa tiêu đề tài liệu trước khi lưu - bỏ khoảng trắng đầu/cuối, gộp khoảng trắng liên tiếp (kể cả tab,
xuống dòng, khoảng trắng không ngắt) thành một dấu cách; tối đa 255 ký tự (cột documents.title)."""

MAX_TITLE = 255


def clean_title(value: str | None) -> str:
    return " ".join((value or "").split())[:MAX_TITLE].rstrip()


MAX_CODE = 100


def document_code_problem(value: str | None) -> str | None:
    """BUG-30: số hiệu phải có chữ hoặc số; chỉ gồm chữ (kể cả tiếng Việt), số, khoảng trắng và / - . _ ( ).
    None = hợp lệ (kể cả để trống)."""
    code = (value or "").strip()
    if not code:
        return None
    if len(code) > MAX_CODE:
        return f"Số hiệu tối đa {MAX_CODE} ký tự"
    if not any(c.isalnum() for c in code) or any(not (c.isalnum() or c in " /-._()") for c in code):
        return "Số hiệu chỉ gồm chữ, số, khoảng trắng và các dấu / - . _ ( ), ví dụ 15/2026/QĐ-UBND"
    return None
