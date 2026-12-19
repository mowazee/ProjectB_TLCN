"""v0.23: chuẩn hóa tiêu đề tài liệu trước khi lưu - bỏ khoảng trắng đầu/cuối, gộp khoảng trắng liên tiếp (kể cả tab,
xuống dòng, khoảng trắng không ngắt) thành một dấu cách; tối đa 255 ký tự (cột documents.title)."""

MAX_TITLE = 255


def clean_title(value: str | None) -> str:
    return " ".join((value or "").split())[:MAX_TITLE].rstrip()
