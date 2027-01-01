"""GET /api/dashboard (SDD mục 7.1): thống kê theo quyền.

v0.18: ?date_from=YYYY-MM-DD&date_to=YYYY-MM-DD (tùy chọn, bao gồm cả hai ngày, giờ Việt Nam) lọc theo ngày tải lên
của tài liệu; extras (việc tồn đọng hiện tại) không lọc.
"""

from datetime import date

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from app.modules.auth.presentation.deps import CurrentPrincipal, DbSession
from app.modules.dashboard.application.stats import get_stats

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


class CountItem(BaseModel):
    label: str
    count: int


class DashboardOut(BaseModel):
    documents: int
    pages: int
    pages_ocr_done: int
    pages_needs_review: int
    documents_needs_review: int
    jobs_completed: int = Field(description="Số tài liệu có job OCR mới nhất đã hoàn tất")
    jobs_failed: int = Field(description="Số tài liệu có job OCR mới nhất bị lỗi (Xử lý lại thành công thì không tính)")
    jobs_in_progress: int = Field(description="Số tài liệu có job OCR mới nhất đang chờ hoặc đang chạy")
    avg_confidence: float | None = Field(
        description="Điểm tin cậy trung bình (confidence) do model tự đánh giá, KHÔNG phải độ chính xác"
    )
    by_category: list[CountItem]
    by_job_status: list[CountItem] = Field(description="Số tài liệu theo trạng thái job OCR mới nhất")
    documents_expiring: int = Field(
        description="v1.2.0: số tài liệu sắp hết hiệu lực (0..VALIDITY_REMIND_DAYS ngày), hiện tại, không lọc thời gian"
    )
    extras: dict[str, int] = Field(description="Số liệu của tính năng P2 đang bật (hiện tại, không lọc theo thời gian)")
    date_from: date | None = Field(description="Khoảng thời gian đã lọc (ngày tải lên); null = từ đầu")
    date_to: date | None = Field(description="null = đến nay")


@router.get("", response_model=DashboardOut)
def dashboard(
    db: DbSession,
    principal: CurrentPrincipal,
    date_from: date | None = Query(None, description="Từ ngày tải lên (bao gồm), giờ Việt Nam"),
    date_to: date | None = Query(None, description="Đến ngày tải lên (bao gồm), giờ Việt Nam"),
) -> DashboardOut:
    return DashboardOut(**get_stats(db, principal, date_from, date_to))
