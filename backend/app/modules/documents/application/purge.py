"""UC-05b bước 4-5: xóa cứng tài liệu quá hạn khôi phục (Celery beat, D-05).

Bỏ qua tài liệu còn job queued/processing (FR-07). Xóa toàn bộ file của tài liệu trong storage trước (file gốc, ảnh
trang, tài liệu đi kèm - cùng thư mục); lỗi xóa file thì giữ bản ghi để thử lại lượt sau (không để dữ liệu mồ côi).
Xóa documents kéo theo document_pages, ocr_results, ocr_corrections, processing_jobs, document_attachments,
share_links, document_approvals (ON DELETE CASCADE). Không giữ nhật ký của tài liệu đã xóa vĩnh viễn (v0.14): xóa
mọi audit_logs của tài liệu và không ghi dòng audit cho lượt xóa.

v0.20: Admin xóa vĩnh viễn ngay một tài liệu trong thùng rác (purge_now) hoặc dọn sạch thùng rác (empty_trash), không
đợi hết hạn. Cùng các bước như xóa tự động; ghi MỘT dòng audit tóm tắt (entity_type "trash", không gắn document_id)
để vẫn biết ai đã xóa vĩnh viễn gì - dòng này không bị dọn theo tài liệu (delete_for_document /
delete_orphaned_document_logs chỉ xóa dòng gắn tài liệu hoặc entity_type "document").
"""

import logging
import uuid
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.audit.application.recorder import record
from app.modules.audit.application.retention import delete_for_document, delete_orphaned_document_logs
from app.modules.documents.domain.events import DocumentPurged
from app.modules.documents.domain.lifecycle import LifecycleStatus
from app.modules.documents.infrastructure.models import Document
from app.modules.jobs.application.queries import has_running_jobs
from app.modules.settings.application.retention import trash_retention_days
from app.shared.context import Principal, RequestContext
from app.shared.db import SessionLocal, utcnow
from app.shared.errors import ConflictError, NotFoundError, PermissionDeniedError
from app.shared.events import publish
from app.shared.storage import StoragePort, document_prefix, get_storage

logger = logging.getLogger(__name__)


def _purge_one(db: Session, storage: StoragePort, doc: Document) -> bool:
    """Xóa cứng một tài liệu (file trước, rồi bản ghi + nhật ký). False nếu còn job chạy hoặc xóa file lỗi."""
    if has_running_jobs(db, doc.id):
        return False
    try:
        storage.delete_prefix(document_prefix(doc.id))
    except Exception:
        logger.exception("Không xóa được file của tài liệu %s, thử lại lượt sau", doc.id)
        return False
    delete_for_document(db, doc.id)
    publish(db, DocumentPurged(doc.id))
    db.delete(doc)
    db.commit()
    return True


def purge_expired() -> int:
    purged = 0
    storage = get_storage()
    with SessionLocal() as db:
        cutoff = utcnow() - timedelta(days=trash_retention_days(db))  # FR-14: Admin cấu hình
        candidates = db.scalars(
            select(Document).where(Document.lifecycle_status == LifecycleStatus.DELETED, Document.deleted_at < cutoff)
        ).all()
        for doc in candidates:
            if _purge_one(db, storage, doc):
                purged += 1
        delete_orphaned_document_logs(db)  # nhật ký sót của tài liệu đã xóa trước v0.15
        db.commit()
    return purged


def _require_admin(actor: Principal) -> None:
    if not actor.is_admin:
        raise PermissionDeniedError("Chỉ Quản trị viên được xóa vĩnh viễn tài liệu trong thùng rác")


def _summary(doc: Document) -> dict[str, str]:
    return {"id": str(doc.id), "title": doc.title, "file_name": doc.file_name}


def purge_now(db: Session, actor: Principal, document_id: uuid.UUID, ctx: RequestContext) -> None:
    """Xóa vĩnh viễn ngay một tài liệu đang trong thùng rác (không khôi phục được)."""
    _require_admin(actor)
    doc = db.get(Document, document_id)
    if doc is None:
        raise NotFoundError("Không tìm thấy tài liệu")
    if doc.lifecycle_status != LifecycleStatus.DELETED:
        raise ConflictError("Chỉ xóa vĩnh viễn được tài liệu đang trong thùng rác", code="NOT_IN_TRASH")
    info = _summary(doc)
    if not _purge_one(db, get_storage(), doc):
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
    """Xóa vĩnh viễn ngay mọi tài liệu trong thùng rác; bỏ qua tài liệu còn job chạy (trả số đã xóa / bỏ qua)."""
    _require_admin(actor)
    storage = get_storage()
    purged: list[dict[str, str]] = []
    skipped = 0
    for doc in db.scalars(select(Document).where(Document.lifecycle_status == LifecycleStatus.DELETED)).all():
        info = _summary(doc)
        if _purge_one(db, storage, doc):
            purged.append(info)
        else:
            skipped += 1
    record(
        db,
        action="empty_trash",
        module="documents",
        actor_id=actor.id,
        ctx=ctx,
        entity_type="trash",
        entity_id="all",
        after={"purged": len(purged), "skipped": skipped, "documents": purged[:200]},
    )
    db.commit()
    return {"purged": len(purged), "skipped": skipped}
