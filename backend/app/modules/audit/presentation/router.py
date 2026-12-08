"""GET /api/audit (UC-08): chỉ Admin; lọc theo ngày/người/tài liệu/hành động. Không có API sửa nhật ký.

v0.20: POST /api/audit/trash-logs/clear - Admin xóa nhật ký thao tác thùng rác (nhập lại mật khẩu; lượt xóa tự ghi
một dòng clear_trash_logs không bị xóa).
"""

import uuid
from datetime import date, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from app.modules.audit.application import trash_logs
from app.modules.audit.application.queries import AuditFilter, document_titles, list_logs
from app.modules.auth.presentation.deps import Ctx, CurrentPrincipal, DbSession, require_roles
from app.modules.users.application.queries import display_names
from app.shared.http import page_params
from app.shared.pagination import Page, PageParams

router = APIRouter(prefix="/api/audit", tags=["audit"])


class AuditLogOut(BaseModel):
    id: int
    created_at: datetime
    user_id: uuid.UUID | None
    user_name: str | None
    action: str
    module: str
    entity_type: str | None
    entity_id: str | None
    document_id: uuid.UUID | None
    document_title: str | None = None  # tên tài liệu (v0.15), None nếu tài liệu không còn
    result: str
    ip_address: str | None
    state_before: dict[str, Any] | None
    state_after: dict[str, Any] | None


@router.get("", response_model=Page[AuditLogOut], dependencies=[Depends(require_roles("ADMIN"))])
def get_audit(
    db: DbSession,
    principal: CurrentPrincipal,
    params: Annotated[PageParams, Depends(page_params)],
    date_from: date | None = None,
    date_to: date | None = None,
    user_id: uuid.UUID | None = None,
    document_id: uuid.UUID | None = None,
    action: Annotated[str | None, Query(max_length=100, description="Gần đúng, vd. share, ocr")] = None,
    user: Annotated[str | None, Query(max_length=100, description="Tên đăng nhập hoặc họ tên (gần đúng)")] = None,
    document: Annotated[str | None, Query(max_length=200, description="Tên tài liệu (gần đúng)")] = None,
) -> Page[AuditLogOut]:
    flt = AuditFilter(date_from, date_to, user_id, document_id, action, user, document)
    logs, total = list_logs(db, principal, flt, params)
    names = display_names(db, {x.user_id for x in logs if x.user_id})
    titles = document_titles(db, {x.document_id for x in logs if x.document_id})
    items = [
        AuditLogOut(
            id=x.id,
            created_at=x.created_at,
            user_id=x.user_id,
            user_name=names.get(x.user_id) if x.user_id else None,
            action=x.action,
            module=x.module,
            entity_type=x.entity_type,
            entity_id=x.entity_id,
            document_id=x.document_id,
            document_title=titles.get(x.document_id) if x.document_id else None,
            result=str(x.result),
            ip_address=x.ip_address,
            state_before=x.state_before,
            state_after=x.state_after,
        )
        for x in logs
    ]
    return Page(items=items, total=total, page=params.page, page_size=params.page_size)


class ClearTrashLogsIn(BaseModel):
    older_than_days: int = Field(0, ge=0, le=3650, description="Chỉ xóa nhật ký cũ hơn số ngày này; 0 = tất cả")
    current_password: str = Field(min_length=1, max_length=128, description="Mật khẩu của Admin đang đăng nhập")


class ClearTrashLogsOut(BaseModel):
    deleted: int = Field(description="Số dòng nhật ký đã xóa")


@router.post("/trash-logs/clear", response_model=ClearTrashLogsOut, dependencies=[Depends(require_roles("ADMIN"))])
def clear_trash_logs(data: ClearTrashLogsIn, db: DbSession, principal: CurrentPrincipal, ctx: Ctx) -> ClearTrashLogsOut:
    """Xóa nhật ký các thao tác thùng rác (chuyển vào thùng rác, khôi phục, xóa vĩnh viễn ngay, dọn thùng rác).
    400 WRONG_PASSWORD nếu sai mật khẩu xác nhận."""
    deleted = trash_logs.clear_trash_logs(db, principal, data.older_than_days, data.current_password, ctx)
    return ClearTrashLogsOut(deleted=deleted)
