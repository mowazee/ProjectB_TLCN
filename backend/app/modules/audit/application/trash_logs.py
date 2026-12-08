"""v0.20: Admin xóa nhật ký thao tác thùng rác (chuyển vào thùng rác, khôi phục, xóa vĩnh viễn ngay, dọn thùng rác).

Khác cấu hình "Giữ tài liệu trong thùng rác" (FR-14, xóa TÀI LIỆU quá hạn): ở đây chỉ xóa DÒNG NHẬT KÝ của các thao tác
đó, tùy chọn chỉ những dòng cũ hơn N ngày. Phải nhập lại mật khẩu Admin; lượt xóa tự ghi một dòng clear_trash_logs
(không thuộc nhóm bị xóa nên luôn còn dấu vết ai đã xóa nhật ký, lúc nào, bao nhiêu dòng).
Thống kê (analytics) không dùng các thao tác này nên không bị ảnh hưởng.
"""

from datetime import timedelta

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.modules.audit.application.recorder import record
from app.modules.audit.infrastructure.models import AuditLog
from app.modules.users.application.confirm import confirm_password
from app.shared.context import Principal, RequestContext
from app.shared.db import utcnow
from app.shared.errors import PermissionDeniedError, UnprocessableError

TRASH_ACTIONS = ("delete_document", "restore_document", "purge_document_manual", "empty_trash")
MAX_DAYS = 3650


def clear_trash_logs(
    db: Session, actor: Principal, older_than_days: int, current_password: str, ctx: RequestContext
) -> int:
    """Xóa nhật ký thao tác thùng rác cũ hơn older_than_days ngày (0 = tất cả); trả số dòng đã xóa."""
    if not actor.is_admin:
        raise PermissionDeniedError("Chỉ Quản trị viên được xóa nhật ký thùng rác")
    if not 0 <= older_than_days <= MAX_DAYS:
        raise UnprocessableError(f"Số ngày phải từ 0 đến {MAX_DAYS}", fields={"older_than_days": "out_of_range"})
    confirm_password(
        db,
        actor,
        current_password,
        ctx,
        action="clear_trash_logs",
        module="audit",
        entity_type="audit_logs",
        entity_id="trash",
    )
    stmt = delete(AuditLog).where(AuditLog.action.in_(TRASH_ACTIONS))
    if older_than_days:
        stmt = stmt.where(AuditLog.created_at < utcnow() - timedelta(days=older_than_days))
    result = db.execute(stmt.execution_options(synchronize_session=False))
    deleted = int(getattr(result, "rowcount", 0) or 0)
    record(
        db,
        action="clear_trash_logs",
        module="audit",
        actor_id=actor.id,
        ctx=ctx,
        entity_type="audit_logs",
        entity_id="trash",
        after={"deleted": deleted, "older_than_days": older_than_days, "actions": list(TRASH_ACTIONS)},
    )
    db.commit()
    return deleted
