"""UC-05b bước 4-5: xóa cứng tài liệu quá hạn khôi phục (Celery beat, D-05) và nhật ký thùng rác (v0.21).

Bỏ qua tài liệu còn job queued/processing (FR-07); job đã treo quá JOB_STALE_SECONDS (worker chết giữa chừng) được
đánh lỗi để không chặn việc dọn mãi mãi (v0.21).

Thứ tự (v0.21.1): ghi mọi thay đổi CSDL rồi flush TRƯỚC - lỗi CSDL (trigger append-only, khóa ngoại...) lộ ra khi file
còn nguyên; sau đó mới xóa file trong storage (file gốc, ảnh trang, tài liệu đi kèm - cùng thư mục), lỗi thì rollback để
thử lại lượt sau; cuối cùng commit. Trước đây xóa file trước nên khi bước CSDL lỗi, tài liệu còn trong thùng rác nhưng
mất file (gặp trên production vì trigger chặn xóa nhật ký).
Xóa documents kéo theo document_pages, ocr_results, ocr_corrections, processing_jobs, document_attachments,
share_links, document_approvals (ON DELETE CASCADE). audit_logs của tài liệu bị xóa (v0.14, D-16).

v0.21 - Thùng rác là một danh sách gồm tài liệu CÒN HẠN khôi phục và NHẬT KÝ tài liệu đã xóa vĩnh viễn (trash_entries):
- Hết hạn khôi phục: hệ thống xóa vĩnh viễn, để lại dòng nhật ký reason="expired".
- Admin "Xóa ngay" (purge_now) trước hạn: xóa vĩnh viễn, dòng nhật ký reason="manual" ("đã xóa vĩnh viễn trước hạn").
- Nhật ký tự xóa sau trash_log_retention_days (Cấu hình hệ thống); Admin "Dọn sạch thùng rác" (empty_trash) xóa ngay
  mọi dòng nhật ký và tài liệu đã quá hạn còn sót - tài liệu còn hạn khôi phục được giữ nguyên.
"""

import logging
import uuid
from datetime import timedelta
from typing import Any

from sqlalchemy import Select, delete, false, func, or_, select, true
from sqlalchemy.orm import Session

from app.modules.audit.application.recorder import record
from app.modules.audit.application.retention import delete_for_document, delete_orphaned_document_logs
from app.modules.categories.application.manage import names as category_names
from app.modules.documents.domain import policies
from app.modules.documents.domain.events import DocumentPurged
from app.modules.documents.domain.lifecycle import LifecycleStatus
from app.modules.documents.infrastructure.models import Document, TrashEntry
from app.modules.jobs.application.queries import fail_stale_jobs, has_running_jobs
from app.modules.settings.application.retention import trash_log_retention_days, trash_retention_days
from app.modules.users.application.queries import display_names
from app.shared.config import settings
from app.shared.context import Principal, RequestContext
from app.shared.db import SessionLocal, aware, utcnow
from app.shared.errors import ConflictError, NotFoundError, PermissionDeniedError
from app.shared.events import publish
from app.shared.pagination import PageParams
from app.shared.storage import StoragePort, document_prefix, get_storage

logger = logging.getLogger(__name__)
EXPIRED, MANUAL = "expired", "manual"


def _purge_one(
    db: Session,
    storage: StoragePort,
    doc: Document,
    *,
    reason: str,
    retention_days: int,
    actor_id: uuid.UUID | None = None,
) -> bool:
    """Xóa cứng một tài liệu (bản ghi + nhật ký tài liệu, rồi file) và để lại dòng trash_entries.
    False nếu còn job đang chạy, bước CSDL lỗi hoặc xóa file lỗi - khi đó không có gì bị xóa (rollback)."""
    fail_stale_jobs(db, doc.id, utcnow() - timedelta(seconds=settings.JOB_STALE_SECONDS))
    if has_running_jobs(db, doc.id):
        db.commit()  # lưu việc đánh lỗi job treo (nếu có)
        return False
    doc_id = doc.id
    deleted_at = aware(doc.deleted_at)
    db.add(
        TrashEntry(
            document_id=doc.id,
            title=doc.title,
            file_name=doc.file_name,
            category_name=category_names(db, {doc.category_id}).get(doc.category_id),
            owner_id=doc.owner_id,
            department_id=doc.department_id,
            deleted_at=deleted_at,
            restore_deadline=deleted_at + timedelta(days=retention_days) if deleted_at else None,
            purged_at=utcnow(),
            reason=reason,
            purged_by=actor_id,
        )
    )
    try:
        delete_for_document(db, doc_id)
        db.delete(doc)
        db.flush()  # lỗi CSDL lộ ra ở đây, khi file còn nguyên
    except Exception:
        db.rollback()
        logger.exception("Không xóa được bản ghi của tài liệu %s (file giữ nguyên), thử lại lượt sau", doc_id)
        return False
    try:
        storage.delete_prefix(document_prefix(doc_id))
    except Exception:
        db.rollback()
        logger.exception("Không xóa được file của tài liệu %s, thử lại lượt sau", doc_id)
        return False
    publish(db, DocumentPurged(doc_id))
    db.commit()
    return True


def _expired_documents(db: Session, retention_days: int) -> list[Document]:
    cutoff = utcnow() - timedelta(days=retention_days)
    return list(
        db.scalars(
            select(Document).where(Document.lifecycle_status == LifecycleStatus.DELETED, Document.deleted_at < cutoff)
        ).all()
    )


def purge_expired() -> int:
    """Celery beat: xóa vĩnh viễn tài liệu quá hạn khôi phục và nhật ký thùng rác quá hạn lưu."""
    purged = 0
    storage = get_storage()
    with SessionLocal() as db:
        days = trash_retention_days(db)  # FR-14: Admin cấu hình
        for doc in _expired_documents(db, days):
            try:
                if _purge_one(db, storage, doc, reason=EXPIRED, retention_days=days):
                    purged += 1
            except Exception:  # một tài liệu lỗi không chặn cả lượt dọn (trước đây cả lượt dừng ở tài liệu đầu)
                db.rollback()
                logger.exception("Xóa vĩnh viễn tài liệu %s lỗi, thử lại lượt sau", doc.id)
        log_cutoff = utcnow() - timedelta(days=trash_log_retention_days(db))
        db.execute(
            delete(TrashEntry).where(TrashEntry.purged_at < log_cutoff).execution_options(synchronize_session=False)
        )
        delete_orphaned_document_logs(db)  # nhật ký sót của tài liệu đã xóa trước v0.15
        db.commit()
    return purged


def _require_admin(actor: Principal) -> None:
    if not actor.is_admin:
        raise PermissionDeniedError("Chỉ Quản trị viên được xóa vĩnh viễn tài liệu trong thùng rác")


def purge_now(db: Session, actor: Principal, document_id: uuid.UUID, ctx: RequestContext) -> None:
    """Admin "Xóa ngay": xóa vĩnh viễn trước hạn khôi phục một tài liệu đang trong thùng rác."""
    _require_admin(actor)
    doc = db.get(Document, document_id)
    if doc is None:
        raise NotFoundError("Không tìm thấy tài liệu")
    if doc.lifecycle_status != LifecycleStatus.DELETED:
        raise ConflictError("Chỉ xóa vĩnh viễn được tài liệu đang trong thùng rác", code="NOT_IN_TRASH")
    info = {"id": str(doc.id), "title": doc.title, "file_name": doc.file_name}
    if not _purge_one(
        db, get_storage(), doc, reason=MANUAL, retention_days=trash_retention_days(db), actor_id=actor.id
    ):
        raise ConflictError(
            "Tài liệu còn job đang chạy hoặc chưa xóa được file, vui lòng thử lại sau", code="PURGE_NOT_POSSIBLE"
        )
    record(
        db,
        action="purge_document_manual",
        module="documents",
        actor_id=actor.id,
        ctx=ctx,
        entity_type="trash",
        entity_id=info["id"],
        after=info,
    )
    db.commit()


def empty_trash(db: Session, actor: Principal, ctx: RequestContext) -> dict[str, int]:
    """Admin "Dọn sạch thùng rác": xóa ngay tài liệu đã QUÁ HẠN khôi phục còn sót và mọi dòng nhật ký tài liệu đã xóa
    vĩnh viễn. Tài liệu còn hạn khôi phục được giữ nguyên."""
    _require_admin(actor)
    storage = get_storage()
    days = trash_retention_days(db)
    expired = sum(
        _purge_one(db, storage, doc, reason=EXPIRED, retention_days=days) for doc in _expired_documents(db, days)
    )
    result = db.execute(delete(TrashEntry).execution_options(synchronize_session=False))
    cleared = int(getattr(result, "rowcount", 0) or 0)
    record(
        db,
        action="empty_trash",
        module="documents",
        actor_id=actor.id,
        ctx=ctx,
        entity_type="trash",
        entity_id="all",
        after={"purged_expired": expired, "cleared_entries": cleared},
    )
    db.commit()
    return {"purged_expired": expired, "cleared": cleared}


# ---------------------------------------------------------------- danh sách nhật ký trong trang Thùng rác
def _scope(principal: Principal) -> Any:
    """Cùng phạm vi thùng rác (D-02): Admin tất cả; người tải lên và cùng phòng ban; người chỉ đọc không thấy."""
    if principal.is_admin:
        return true()
    if policies.is_reader_only(principal) or principal.id is None:
        return false()
    own = TrashEntry.owner_id == principal.id
    if principal.department_id is not None:
        return or_(own, TrashEntry.department_id == principal.department_id)
    return own


def list_entries(db: Session, principal: Principal, params: PageParams) -> tuple[list[TrashEntry], int]:
    stmt: Select[tuple[TrashEntry]] = select(TrashEntry).where(_scope(principal))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.order_by(TrashEntry.purged_at.desc()).offset(params.offset).limit(params.page_size)).all()
    return list(rows), int(total)


def purged_by_names(db: Session, rows: list[TrashEntry]) -> dict[uuid.UUID, str]:
    return display_names(db, {r.purged_by for r in rows if r.purged_by})
