"""FR-14 (SDD v0.13): khoảng hợp lệ của thời gian lưu trữ (Python thuần).

v0.18: thời gian lưu hàng đợi xử lý (job) tối thiểu 7 ngày - Thống kê tổng hợp lại số job của hôm qua và hôm kia từ
processing_jobs mỗi đêm, job phải còn tới lúc đó; dư thêm để dò lỗi khi có sự cố.
"""

TRASH_KEY = "trash_retention_days"
AUDIT_KEY = "audit_retention_days"
JOB_KEY = "job_retention_days"
KEYS = (TRASH_KEY, AUDIT_KEY, JOB_KEY)
LIMITS: dict[str, tuple[int, int]] = {TRASH_KEY: (1, 365), AUDIT_KEY: (180, 3650), JOB_KEY: (7, 365)}
LABELS = {
    TRASH_KEY: "Thời gian giữ tài liệu trong thùng rác",
    AUDIT_KEY: "Thời gian lưu audit log",
    JOB_KEY: "Thời gian lưu hàng đợi xử lý",
}


def violations(values: dict[str, int]) -> dict[str, str]:
    """Trả {key: lý do} cho giá trị ngoài khoảng."""
    out = {}
    for key, value in values.items():
        lo, hi = LIMITS[key]
        if not lo <= value <= hi:
            out[key] = f"{LABELS[key]} phải từ {lo} đến {hi} ngày"
    return out
