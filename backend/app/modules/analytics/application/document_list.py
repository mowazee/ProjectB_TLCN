"""FR-17 (v1.1.0): xuất CSV danh sách tài liệu theo phòng ban, người tải lên, ngày tải lên - chỉ Admin.

Bảng trên trang Thống kê đọc GET /api/documents (owner_id, department_id, date_from, date_to); file CSV dùng đúng truy
vấn đó nên hai nơi luôn cùng một tập tài liệu (không gồm tài liệu trong thùng rác, ngày theo giờ hệ thống).
"""

import csv
import io
import uuid
from datetime import date

from sqlalchemy.orm import Session

from app.modules.audit.application.recorder import record
from app.modules.documents.application.manage import list_documents
from app.modules.users.application.queries import department_names
from app.shared.config import settings
from app.shared.context import Principal, RequestContext
from app.shared.db import aware
from app.shared.errors import PermissionDeniedError
from app.shared.pagination import PageParams

BATCH = 500
HEADER = (
    "Tên tài liệu",
    "Số hiệu",
    "Tên file",
    "Danh mục",
    "Người tải lên",
    "Phòng ban",
    "Số trang",
    "Trạng thái duyệt",
    "Ngày tải lên",
)
APPROVAL_LABELS = {
    "draft": "Nháp",
    "pending_review": "Chờ duyệt",
    "approved": "Đã duyệt",
    "rejected": "Bị từ chối",
    "published": "Đã xuất bản",
    "unpublished": "Đã hủy xuất bản",
}


def _cell(value: object) -> str:
    """Ô bắt đầu bằng = + - @ bị Excel hiểu là công thức: thêm dấu nháy đơn để luôn là chữ."""
    text = "" if value is None else str(value)
    return f"'{text}" if text.lstrip()[:1] in ("=", "+", "-", "@") else text


def export_csv(
    db: Session,
    actor: Principal,
    ctx: RequestContext,
    *,
    date_from: date,
    date_to: date,
    department_id: int | None = None,
    user_id: uuid.UUID | None = None,
) -> str:
    if not actor.is_admin:
        raise PermissionDeniedError("Chỉ Quản trị viên được xem thống kê")
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(HEADER)
    page, count = 1, 0
    while True:
        views, total = list_documents(
            db,
            actor,
            PageParams(page, BATCH),
            date_from=date_from,
            date_to=date_to,
            owner_id=user_id,
            department_id=department_id,
        )
        deps = department_names(db, {v.doc.department_id for v in views if v.doc.department_id is not None})
        for v in views:
            d = v.doc
            created = aware(d.created_at)
            row = (
                d.title,
                d.document_code,
                d.file_name,
                v.category_name,
                v.owner_name,
                deps.get(d.department_id) if d.department_id is not None else None,
                v.total_pages,
                APPROVAL_LABELS.get(str(d.approval_status), str(d.approval_status)),
                created.astimezone(settings.tz).strftime("%d/%m/%Y %H:%M") if created else None,
            )
            writer.writerow([_cell(x) for x in row])
        count += len(views)
        if not views or count >= total:
            break
        page += 1
    record(
        db,
        action="export_analytics",
        module="analytics",
        actor_id=actor.id,
        ctx=ctx,
        entity_type="analytics",
        entity_id=None,
        after={
            "report": "documents",
            "date_from": str(date_from),
            "date_to": str(date_to),
            "department_id": department_id,
            "user_id": str(user_id) if user_id else None,
            "rows": count,
        },
    )
    db.commit()
    return "\ufeff" + buf.getvalue()  # BOM để Excel đọc đúng tiếng Việt
