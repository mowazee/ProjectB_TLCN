"""UC-07 Dashboard (FR-08): số liệu trong phạm vi quyền, 0 khi rỗng.

avg_confidence là "điểm tin cậy trung bình (confidence)" do model tự đánh giá, KHÔNG gọi là
độ chính xác/accuracy (độ chính xác chỉ lấy từ báo cáo CER/WER, NFR-08).
jobs_completed / jobs_failed / jobs_in_progress (v0.18): theo job OCR MỚI NHẤT của mỗi tài liệu - tài liệu lỗi rồi
"Xử lý lại" thành công thì không còn tính là lỗi, khớp danh sách mở ra khi bấm thẻ (/documents?status=failed).
Toàn bộ lịch sử job (tỉ lệ lỗi theo thời gian) xem ở Thống kê (analytics).
Lọc thời gian (v0.18): date_from/date_to (bao gồm cả hai ngày, theo giờ Việt Nam) giới hạn TẬP TÀI LIỆU theo ngày tải
lên; mọi số liệu tài liệu/trang/job/điểm tin cậy/danh mục tính trên cùng tập đó nên luôn khớp nhau. extras (chờ duyệt,
mượn chờ duyệt, quá hạn) là việc tồn đọng hiện tại: không lọc. Dọn thùng rác/audit/hàng đợi không làm sai số liệu: chỉ
đọc tài liệu đang hoạt động, trang, kết quả OCR và job mới nhất (purge_old_jobs luôn giữ job này).
Module P2 thêm số liệu qua register_contributor (vd. tài liệu chờ duyệt, yêu cầu mượn đang mở).
"""

from collections.abc import Callable
from datetime import UTC, date, datetime, time, timedelta
from typing import Any

from sqlalchemy.orm import Session

from app.modules.categories.application.manage import names as category_names
from app.modules.documents.application.queries import (
    created_between,
    dashboard_counts,
    expiring_count,
    visible_document_ids,
)
from app.modules.jobs.application.queries import latest_status_subquery
from app.modules.ocr.application.queries import avg_confidence_for_documents
from app.shared.config import settings
from app.shared.context import Principal
from app.shared.errors import UnprocessableError

Contributor = Callable[[Session, Principal], dict[str, int]]
_contributors: list[Contributor] = []

JOB_STATUSES = ("queued", "processing", "completed", "failed")


def register_contributor(fn: Contributor) -> None:
    if fn not in _contributors:
        _contributors.append(fn)


def reset() -> None:
    _contributors.clear()


def _local_midnight_utc(day: date) -> datetime:
    """0 giờ của ngày theo giờ Việt Nam (settings.tz), đổi sang UTC để so với cột timestamptz."""
    return datetime.combine(day, time.min, tzinfo=settings.tz).astimezone(UTC)


def get_stats(
    db: Session, principal: Principal, date_from: date | None = None, date_to: date | None = None
) -> dict[str, Any]:
    from sqlalchemy import func, select

    if date_from and date_to and date_from > date_to:
        raise UnprocessableError("Ngày bắt đầu phải trước hoặc bằng ngày kết thúc", fields={"date_from": "after_to"})
    start = _local_midnight_utc(date_from) if date_from else None
    end = _local_midnight_utc(date_to + timedelta(days=1)) if date_to else None
    ids = created_between(visible_document_ids(principal), start, end)
    counts = dashboard_counts(db, principal, ids)
    latest = latest_status_subquery()
    by_job = {
        str(s): n
        for s, n in db.execute(
            select(latest.c.status, func.count()).where(latest.c.document_id.in_(ids)).group_by(latest.c.status)
        ).all()
    }
    pages = counts["pages_by_status"]
    cats = category_names(db, set(counts["by_category"]))
    extras: dict[str, int] = {}
    for fn in _contributors:
        extras.update(fn(db, principal))
    return {
        "documents": counts["documents"],
        "pages": sum(pages.values()),
        "pages_ocr_done": pages.get("completed", 0) + pages.get("needs_review", 0),
        "pages_needs_review": pages.get("needs_review", 0),
        "documents_needs_review": counts["documents_needs_review"],
        "jobs_completed": by_job.get("completed", 0),
        "jobs_failed": by_job.get("failed", 0),
        "jobs_in_progress": by_job.get("queued", 0) + by_job.get("processing", 0),
        "avg_confidence": avg_confidence_for_documents(db, ids),
        "by_category": [
            {"label": cats.get(cid, str(cid)), "count": n}
            for cid, n in sorted(counts["by_category"].items(), key=lambda x: -x[1])
        ],
        "by_job_status": [{"label": s, "count": by_job.get(s, 0)} for s in JOB_STATUSES],
        "documents_expiring": expiring_count(db, principal),  # v1.2.0: hiện tại, không lọc theo ngày tải lên
        "extras": extras,
        "date_from": date_from,
        "date_to": date_to,
    }
