"""UC-05 Quản lý tài liệu, UC-05b Thùng rác/khôi phục (FR-07, D-05)."""

import uuid
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from typing import Any

from sqlalchemy import and_, false, func, select
from sqlalchemy.orm import Session, selectinload

from app.modules.audit.application.recorder import record
from app.modules.categories.application import manage as categories
from app.modules.documents.application.queries import (
    _department_clause,
    _scope_clause,
    _view_clause,
    ensure_can_edit,
    ensure_can_view,
    ensure_permission,
    expired_clause,
    scope_of,
    shared_with_me_clause,
    validity_clause,
)
from app.modules.documents.application.validity import today
from app.modules.documents.domain import policies
from app.modules.documents.domain.events import DocumentDeleted, DocumentRestored
from app.modules.documents.domain.lifecycle import (
    ApprovalStatus,
    CategorySource,
    LifecycleStatus,
    PageOcrStatus,
    can_restore_at,
    restore_deadline,
)
from app.modules.documents.domain.titles import clean_title, document_code_problem
from app.modules.documents.infrastructure.models import Document, DocumentPage
from app.modules.jobs.application import queries as jobs
from app.modules.settings.application.retention import trash_retention_days
from app.modules.users.application.queries import display_names
from app.shared import delete_hooks, document_marks
from app.shared.config import settings
from app.shared.context import SYSTEM_CONTEXT, Principal, RequestContext
from app.shared.db import aware, utcnow
from app.shared.errors import ConflictError, GoneError, NotFoundError, PermissionDeniedError, UnprocessableError
from app.shared.events import publish
from app.shared.pagination import PageParams
from app.shared.text import contains_folded


@dataclass
class DocumentView:
    """Dữ liệu trả ra API: không có storage_key (SDD mục 7)."""

    doc: Document
    category_name: str | None
    owner_name: str | None
    total_pages: int = 0
    needs_review_pages: int = 0
    job_status: str | None = None
    can_edit: bool = False  # D-11 SỬA (giữ cho tương thích; xem permissions)
    job_id: uuid.UUID | None = None
    can_share: bool = False  # FR-13: chủ sở hữu, Kiểm duyệt viên phòng ban, Admin; tài liệu đã xuất bản
    permissions: list[str] = field(default_factory=list)  # D-11: thao tác người dùng được làm
    edit_lock_reason: str | None = None  # D-11: vì sao không sửa được (hiện cạnh nút mờ)
    retention_days: int = field(default_factory=lambda: settings.SOFT_DELETE_RETENTION_DAYS)  # FR-14
    marks: list[document_marks.Mark] = field(default_factory=list)  # v0.22: nhãn phụ do module P2 gắn

    @property
    def category_source(self) -> str:
        return str(self.doc.category_source)

    @property
    def share_mode(self) -> str:
        return str(self.doc.share_mode)

    @property
    def restore_deadline(self) -> datetime | None:
        return restore_deadline(aware(self.doc.deleted_at), self.retention_days)


def _snapshot(doc: Document) -> dict[str, Any]:
    return {
        "title": doc.title,
        "category_id": doc.category_id,
        "category_source": str(doc.category_source),
        "document_code": doc.document_code,
        "is_handwritten": doc.is_handwritten,
        "lifecycle_status": str(doc.lifecycle_status),
    }


def snapshot(db: Session, document_id: uuid.UUID) -> dict[str, Any]:
    doc = db.get(Document, document_id)
    if doc is None:
        raise NotFoundError("Không tìm thấy tài liệu")
    return _snapshot(doc)


def build_views(db: Session, principal: Principal, docs: list[Document]) -> list[DocumentView]:
    ids = [d.id for d in docs]
    cats = categories.names(db, {d.category_id for d in docs})
    owners = display_names(db, {d.owner_id for d in docs if d.owner_id})
    job_map = jobs.latest_job_map(db, ids)
    page_counts: dict[uuid.UUID, dict[str, int]] = {}
    if ids:
        for doc_id, st, n in db.execute(
            select(DocumentPage.document_id, DocumentPage.ocr_status, func.count(DocumentPage.id))
            .where(DocumentPage.document_id.in_(ids))
            .group_by(DocumentPage.document_id, DocumentPage.ocr_status)
        ).all():
            page_counts.setdefault(doc_id, {})[str(st)] = n
    views = []
    days = trash_retention_days(db)
    marks = document_marks.read(db, ids)
    for d in docs:
        counts = page_counts.get(d.id, {})
        views.append(
            DocumentView(
                doc=d,
                retention_days=days,
                category_name=cats.get(d.category_id),
                owner_name=owners.get(d.owner_id) if d.owner_id else None,
                total_pages=sum(counts.values()),
                needs_review_pages=counts.get(PageOcrStatus.NEEDS_REVIEW.value, 0),
                job_status=job_map[d.id][1] if d.id in job_map else None,
                can_edit=policies.can_edit(principal, scope := scope_of(d)),
                job_id=job_map[d.id][0] if d.id in job_map else None,
                can_share=policies.can_share(principal, scope),
                permissions=policies.permissions(principal, scope),
                edit_lock_reason=policies.edit_lock_reason(principal, scope),
                marks=marks.get(d.id, []),
            )
        )
    return views


def _local_midnight_utc(day: date) -> datetime:
    """0 giờ của ngày theo giờ hệ thống (settings.tz), đổi sang UTC để so với cột timestamptz."""
    return datetime.combine(day, time.min, tzinfo=settings.tz).astimezone(UTC)


MIN_FILTER_YEAR, MAX_FILTER_YEAR = 2000, 2100


def list_documents(
    db: Session,
    principal: Principal,
    params: PageParams,
    *,
    q: str | None = None,
    category_id: int | None = None,
    status: str | None = None,
    lifecycle_status: LifecycleStatus = LifecycleStatus.ACTIVE,
    approval_status: ApprovalStatus | None = None,
    shared_with_me: bool = False,
    include_expired: bool = True,
    validity: str | None = None,
    mark: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    owner_id: uuid.UUID | None = None,
    department_id: int | None = None,
) -> tuple[list[DocumentView], int]:
    """status: trạng thái job OCR mới nhất (queued/processing/completed/failed) hoặc
    'needs_review' (có trang cần xem lại). lifecycle_status=deleted là thùng rác. approval_status: FR-07 (v0.7).
    shared_with_me: tài liệu người khác chia sẻ tới mình (FR-13, v0.8)."""
    if lifecycle_status == LifecycleStatus.DELETED:
        # Thùng rác = phạm vi quản lý (phòng ban VÀ xem được): ai thấy ở đây thì khôi phục được; chia sẻ không mở
        scope = and_(_department_clause(principal), _view_clause(principal))
    else:
        scope = _scope_clause(principal)
    stmt = select(Document).where(scope, Document.lifecycle_status == lifecycle_status)
    if shared_with_me:
        stmt = stmt.where(shared_with_me_clause(principal))
    if q and q.strip():  # BUG-24: không phân biệt dấu ("hop dong" khớp "Hợp đồng"), giống trang Tìm kiếm
        rows = db.execute(stmt.with_only_columns(Document.id, Document.title)).all()
        stmt = stmt.where(Document.id.in_([doc_id for doc_id, title in rows if contains_folded(q, [title])]))
    if category_id is not None:
        stmt = stmt.where(Document.category_id == category_id)
    if approval_status is not None:
        stmt = stmt.where(Document.approval_status == approval_status)
    if owner_id is not None:  # v1.1.0: danh sách tài liệu theo người tải lên / phòng ban (trang Thống kê)
        stmt = stmt.where(Document.owner_id == owner_id)
    if department_id is not None:
        stmt = stmt.where(Document.department_id == department_id)
    for d, name in ((date_from, "date_from"), (date_to, "date_to")):  # v0.23: chặn năm gõ dở (vd. 0026)
        if d and not (MIN_FILTER_YEAR <= d.year <= MAX_FILTER_YEAR):
            raise UnprocessableError(
                f"Ngày không hợp lệ (năm từ {MIN_FILTER_YEAR} đến {MAX_FILTER_YEAR})", fields={name: "out_of_range"}
            )
    if date_from and date_to and date_from > date_to:
        raise UnprocessableError("Ngày bắt đầu phải trước hoặc bằng ngày kết thúc", fields={"date_from": "after_to"})
    if date_from:  # v0.22: lọc theo ngày tải lên (bao gồm cả hai ngày, giờ hệ thống) - như trang Tổng quan
        stmt = stmt.where(Document.created_at >= _local_midnight_utc(date_from))
    if date_to:
        stmt = stmt.where(Document.created_at < _local_midnight_utc(date_to + timedelta(days=1)))
    if mark:  # v0.22: lọc theo nhãn phụ (vd. returned_unpublished); module cung cấp nhãn đang tắt -> rỗng
        marked = document_marks.filter_ids(mark)
        stmt = stmt.where(Document.id.in_(marked) if marked is not None else false())
    if validity:  # FR-19: lọc theo trạng thái đã tính hết hạn
        stmt = stmt.where(validity_clause(validity, today()))
    elif not include_expired and lifecycle_status == LifecycleStatus.ACTIVE:
        stmt = stmt.where(~expired_clause(today()))
    if status == PageOcrStatus.NEEDS_REVIEW.value:
        stmt = stmt.where(
            select(DocumentPage.id)
            .where(DocumentPage.document_id == Document.id, DocumentPage.ocr_status == PageOcrStatus.NEEDS_REVIEW)
            .exists()
        )
    elif status:
        latest = jobs.latest_status_subquery()
        stmt = stmt.join(latest, latest.c.document_id == Document.id).where(latest.c.status == status)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    order = Document.deleted_at.desc() if lifecycle_status == LifecycleStatus.DELETED else Document.created_at.desc()
    docs = list(
        db.scalars(
            stmt.options(selectinload(Document.shares)).order_by(order).offset(params.offset).limit(params.page_size)
        ).all()
    )
    return build_views(db, principal, docs), total


def get_document_view(db: Session, principal: Principal, document_id: uuid.UUID) -> DocumentView:
    doc = ensure_can_view(db, principal, document_id)
    return build_views(db, principal, [doc])[0]


def update_document(
    db: Session,
    principal: Principal,
    document_id: uuid.UUID,
    changes: dict[str, Any],
    ctx: RequestContext,
    *,
    action: str = "update_document",
    extra_after: dict[str, Any] | None = None,
    check_permission: bool = True,
) -> Document:
    """Sửa metadata (tên, danh mục, số hiệu, chữ viết tay). Dùng lại cho P2-05 và P2-09.
    check_permission=False: rollback (P2-09) - công cụ khôi phục của Admin, không chịu giới hạn SỬA của D-11."""
    doc = (
        ensure_can_edit(db, principal, document_id) if check_permission else ensure_can_view(db, principal, document_id)
    )
    before = _snapshot(doc)
    if changes.get("title") is not None:
        title = clean_title(str(changes["title"]))  # v0.23: gộp khoảng trắng thừa
        if not title:
            raise UnprocessableError("Tiêu đề không được để trống", fields={"title": "required"})
        doc.title = title
    if changes.get("category_id") is not None and changes["category_id"] != doc.category_id:
        categories.require_active(db, int(changes["category_id"]))
        doc.category_id = int(changes["category_id"])
        doc.category_source = CategorySource.USER  # D-10: người dùng chọn/áp dụng -> không tự ghi đè nữa
    if "document_code" in changes:
        problem = document_code_problem(changes["document_code"])  # BUG-30
        if problem:
            raise UnprocessableError(problem, fields={"document_code": "invalid"})
        doc.document_code = " ".join((changes["document_code"] or "").split()) or None
    if changes.get("is_handwritten") is not None:
        doc.is_handwritten = bool(changes["is_handwritten"])
    after = _snapshot(doc)
    if before != after:
        record(
            db,
            action=action,
            module="documents",
            actor_id=principal.id,
            ctx=ctx,
            entity_type="document",
            entity_id=doc.id,
            document_id=doc.id,
            before=before,
            after={**after, **(extra_after or {})},
        )
        db.commit()
        db.refresh(doc)
    return doc


def apply_review_category(
    db: Session, principal: Principal, doc: Document, category_id: int, ctx: RequestContext
) -> None:
    """v0.22: Kiểm duyệt viên xác nhận/đổi danh mục khi duyệt (quyền duyệt đã kiểm ở workflow). Không commit: cùng
    transaction với bước duyệt nên duyệt lỗi thì danh mục không đổi."""
    if category_id == doc.category_id:
        return
    categories.require_active(db, category_id)
    before = _snapshot(doc)
    doc.category_id = category_id
    doc.category_source = CategorySource.USER  # D-10: người chọn -> không tự ghi đè
    record(
        db,
        action="update_document",
        module="documents",
        actor_id=principal.id,
        ctx=ctx,
        entity_type="document",
        entity_id=doc.id,
        document_id=doc.id,
        before=before,
        after={**_snapshot(doc), "via": "approve"},
    )


def apply_auto_category(
    db: Session, document_id: uuid.UUID, category_id: int, *, extra: dict[str, Any] | None = None
) -> bool:
    """D-10 (v0.9): job CLASSIFY tự áp dụng gợi ý cho tài liệu đang chờ phân loại (category_source = pending).

    Không commit (job runner commit khi xong). Trả False nếu tài liệu không còn chờ (người dùng đã tự chọn danh mục
    trong lúc chờ OCR) hoặc đã xóa - không bao giờ ghi đè danh mục người dùng chọn (P2-05)."""
    doc = db.get(Document, document_id)
    if doc is None or doc.lifecycle_status != LifecycleStatus.ACTIVE or doc.category_source != CategorySource.PENDING:
        return False
    before = _snapshot(doc)
    doc.category_id = category_id
    doc.category_source = CategorySource.AUTO
    record(
        db,
        action="auto_classify",
        module="documents",
        actor_id=None,
        ctx=SYSTEM_CONTEXT,
        entity_type="document",
        entity_id=doc.id,
        document_id=doc.id,
        before=before,
        after={**_snapshot(doc), **(extra or {})},
    )
    return True


def soft_delete(
    db: Session,
    principal: Principal,
    document_id: uuid.UUID,
    ctx: RequestContext,
    options: dict[str, Any] | None = None,
) -> None:
    """Xóa mềm: lifecycle_status=deleted + deleted_at; job đang chờ kết thúc; vào thùng rác. Quyền: D-11.

    v0.17: chạy delete_hooks trước (borrowing: hồ sơ đang mượn / yêu cầu mượn chờ duyệt cần người xóa xác nhận,
    options["confirm_borrows"]). v0.19: tài liệu đang xuất bản không xóa được (kể cả Admin) - phải Hủy xuất bản
    trước (409 DOCUMENT_PUBLISHED), tránh người đang xem/được chia sẻ mất tài liệu mà không qua bước nào.
    v1.1.0: tài liệu Chờ duyệt / Đã duyệt cũng không xóa được, kể cả Admin (403, policies.can_delete)."""
    doc = ensure_permission(db, principal, document_id, policies.DELETE)
    if policies.is_shared_publication(scope_of(doc)):
        raise ConflictError("Tài liệu đang xuất bản: hãy Hủy xuất bản trước khi xóa", code="DOCUMENT_PUBLISHED")
    delete_hooks.run(db, principal, doc.id, options or {}, ctx)
    before = _snapshot(doc)
    doc.lifecycle_status = LifecycleStatus.DELETED
    doc.deleted_at = utcnow()
    stopped = jobs.fail_pending_jobs(db, doc.id, "DOCUMENT_DELETED")
    record(
        db,
        action="delete_document",
        module="documents",
        actor_id=principal.id,
        ctx=ctx,
        entity_type="document",
        entity_id=doc.id,
        document_id=doc.id,
        before=before,
        after={**_snapshot(doc), "stopped_jobs": stopped},
    )
    publish(db, DocumentDeleted(doc.id))
    db.commit()


def restore(db: Session, principal: Principal, document_id: uuid.UUID, ctx: RequestContext) -> Document:
    """UC-05b: khôi phục trong hạn SOFT_DELETE_RETENTION_DAYS; quá hạn 410; đã purge 404.

    v1.1.0: tài liệu luôn về Nháp - đã rời quy trình duyệt khi bị xóa nên phải gửi duyệt lại (kể cả tài liệu nằm
    trong thùng rác từ bản cũ khi còn Chờ duyệt / Đã duyệt)."""
    doc = db.get(Document, document_id)
    if doc is None:
        raise NotFoundError("Không tìm thấy tài liệu (có thể đã bị xóa cứng)")
    scope = scope_of(doc)
    if not policies.can_view(principal, scope) or not policies.can_restore(principal, scope):
        raise PermissionDeniedError(policies.denial_message(principal, scope, policies.RESTORE))
    if doc.lifecycle_status != LifecycleStatus.DELETED:
        return doc
    if not can_restore_at(aware(doc.deleted_at), trash_retention_days(db), utcnow()):
        raise GoneError("Đã quá thời hạn khôi phục", code="RESTORE_EXPIRED")
    previous = str(doc.approval_status)
    before = {**_snapshot(doc), "approval_status": previous}
    doc.lifecycle_status = LifecycleStatus.ACTIVE
    doc.deleted_at = None
    doc.approval_status = ApprovalStatus.DRAFT
    record(
        db,
        action="restore_document",
        module="documents",
        actor_id=principal.id,
        ctx=ctx,
        entity_type="document",
        entity_id=doc.id,
        document_id=doc.id,
        before=before,
        after={**_snapshot(doc), "approval_status": str(doc.approval_status)},
    )
    publish(db, DocumentRestored(doc.id, principal.id, previous))
    db.commit()
    return doc
