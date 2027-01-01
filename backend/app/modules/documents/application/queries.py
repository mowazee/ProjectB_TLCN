"""API truy vấn công khai của documents (Đặc tả đề tài v0.5 mục 4.3).

Mọi module (search, ocr, dashboard, P2, P3) dùng lại visible_document_ids() để lọc quyền và
các hàm ensure_* để kiểm quyền trên một tài liệu; không truy vấn bảng documents trực tiếp.
"""

import uuid
from datetime import date, datetime, timedelta
from typing import Any

from sqlalchemy import Select, and_, exists, false, func, or_, select, true
from sqlalchemy.orm import Session

from app.modules.documents.domain import policies
from app.modules.documents.domain.lifecycle import ApprovalStatus, LifecycleStatus, PageOcrStatus, ShareMode
from app.modules.documents.domain.validity import EXPIRING, ValidityStatus
from app.modules.documents.infrastructure.models import Document, DocumentPage, DocumentShare
from app.shared.config import settings
from app.shared.context import APPROVER, Principal
from app.shared.db import utcnow
from app.shared.errors import NotFoundError, PermissionDeniedError


def publication_required() -> bool:
    """D-02 (v0.7): VIEWER chỉ thấy tài liệu đã xuất bản khi có quy trình duyệt (cờ workflow bật)."""
    return "workflow" in settings.enabled_features


def scope_of(doc: Document) -> policies.DocScope:
    """Chỉ đọc document_shares khi tài liệu đã xuất bản (lúc đó chia sẻ mới có hiệu lực, D-09)."""
    required = publication_required()
    shares = doc.shares if required and doc.approval_status == ApprovalStatus.PUBLISHED else []
    return policies.DocScope(
        doc.owner_id,
        doc.department_id,
        str(doc.approval_status),
        required,
        str(doc.share_mode),
        frozenset(s.department_id for s in shares if s.department_id is not None),
        frozenset(s.user_id for s in shares if s.user_id is not None),
    )


def _department_clause(principal: Principal) -> Any:
    """Bản SQL của policies.in_department_scope (D-02): quản lý, duyệt, thùng rác, hàng đợi."""
    if principal.is_admin:
        return true()
    if policies.is_reader_only(principal) or principal.id is None:
        return false()
    own = Document.owner_id == principal.id
    if principal.department_id is not None:
        return or_(own, Document.department_id == principal.department_id)
    return own


def _shared_with(principal: Principal, *, department: bool) -> Any:
    target = (
        DocumentShare.department_id == principal.department_id if department else DocumentShare.user_id == principal.id
    )
    return exists().where(DocumentShare.document_id == Document.id, target)


def _audience_clause(principal: Principal) -> Any:
    """Bản SQL của policies.in_share_audience (D-09) - chỉ áp cho tài liệu đã xuất bản."""
    conds = [
        Document.owner_id == principal.id,
        Document.share_mode == ShareMode.PUBLIC,
        _shared_with(principal, department=False),
    ]
    dep = principal.department_id
    if dep is not None:
        if APPROVER in principal.roles:
            conds.append(Document.department_id == dep)
        conds.append(
            and_(
                Document.share_mode == ShareMode.INTERNAL,
                or_(Document.department_id == dep, _shared_with(principal, department=True)),
            )
        )
    return or_(*conds)


def _view_clause(principal: Principal) -> Any:
    """Bản SQL của policies.can_view (giữ hai bản khớp nhau; test_v08_sharing kiểm cả hai)."""
    if principal.is_admin:
        return true()
    reader = policies.is_reader_only(principal)
    if not publication_required():
        if reader:  # không có khái niệm xuất bản: VIEWER xem tài liệu cùng phòng ban
            if principal.department_id is None:
                return false()
            return Document.department_id == principal.department_id
        return _department_clause(principal)
    published = Document.approval_status == ApprovalStatus.PUBLISHED
    unpublished = false() if reader else _department_clause(principal)
    return or_(and_(published, _audience_clause(principal)), and_(~published, unpublished))


def _scope_clause(principal: Principal) -> Any:
    """Phạm vi xem; người chỉ đọc không thấy thùng rác (tài liệu đã xóa nằm ngoài phạm vi kể cả khi include_deleted)."""
    clause = _view_clause(principal)
    if policies.is_reader_only(principal):
        clause = and_(clause, Document.lifecycle_status == LifecycleStatus.ACTIVE)
    return clause


def visible_document_ids(
    principal: Principal,
    *,
    include_deleted: bool = False,
    category_id: int | None = None,
    today: date | None = None,
    include_expired: bool = True,
    validity: str | None = None,
) -> Select[tuple[uuid.UUID]]:
    """SELECT id các tài liệu người dùng được XEM (mặc định chỉ tài liệu active) - mở rộng theo chia sẻ (D-09).

    FR-19 (cần today): include_expired=False loại tài liệu hết hiệu lực; validity lọc theo trạng thái đã tính."""
    clause = _scope_clause(principal)
    if today is not None and validity:
        clause = and_(clause, validity_clause(validity, today))
    elif today is not None and not include_expired:
        clause = and_(clause, ~expired_clause(today))
    if not include_deleted:
        clause = and_(clause, Document.lifecycle_status == LifecycleStatus.ACTIVE)
    if category_id is not None:
        clause = and_(clause, Document.category_id == category_id)
    return select(Document.id).where(clause)


def department_document_ids(principal: Principal, *, include_deleted: bool = False) -> Select[tuple[uuid.UUID]]:
    """SELECT id tài liệu thuộc phạm vi PHÒNG BAN (D-02) - không mở rộng theo chia sẻ: hàng đợi xử lý, duyệt mượn."""
    clause = _department_clause(principal)
    if not include_deleted:
        clause = and_(clause, Document.lifecycle_status == LifecycleStatus.ACTIVE)
    return select(Document.id).where(clause)


def shared_with_me_clause(principal: Principal) -> Any:
    """FR-13: tài liệu đã xuất bản người khác chia sẻ tới mình - được thêm đích danh (kể cả người cùng phòng ban),
    phòng ban mình được chọn ở chế độ Nội bộ, hoặc tài liệu Toàn hệ thống của phòng ban khác. Dùng kèm phạm vi xem."""
    if not publication_required() or principal.id is None:
        return false()
    not_mine = or_(Document.owner_id.is_(None), Document.owner_id != principal.id)
    reasons = [_shared_with(principal, department=False)]
    dep = principal.department_id
    if dep is not None:
        reasons.append(and_(Document.share_mode == ShareMode.INTERNAL, _shared_with(principal, department=True)))
        other_department = or_(Document.department_id.is_(None), Document.department_id != dep)
        reasons.append(and_(Document.share_mode == ShareMode.PUBLIC, other_department))
    else:
        reasons.append(Document.share_mode == ShareMode.PUBLIC)
    return and_(Document.approval_status == ApprovalStatus.PUBLISHED, not_mine, or_(*reasons))


def get_document(db: Session, document_id: uuid.UUID) -> Document | None:
    return db.get(Document, document_id)


def ensure_can_view(db: Session, principal: Principal, document_id: uuid.UUID) -> Document:
    """404 nếu không tồn tại / đã xóa; 403 nếu ngoài phạm vi (UC-05a 2a)."""
    doc = db.get(Document, document_id)
    if doc is None or doc.lifecycle_status != LifecycleStatus.ACTIVE:
        raise NotFoundError("Không tìm thấy tài liệu")
    if not policies.can_view(principal, scope_of(doc)):
        raise PermissionDeniedError("Bạn không có quyền truy cập tài liệu này")
    return doc


def ensure_permission(db: Session, principal: Principal, document_id: uuid.UUID, permission: str) -> Document:
    """D-11: tài liệu xem được VÀ người dùng có quyền permission (policies.EDIT, REPROCESS, ...); 403 kèm lý do."""
    doc = ensure_can_view(db, principal, document_id)
    scope = scope_of(doc)
    if not policies.allowed(principal, scope, permission):
        raise PermissionDeniedError(policies.denial_message(principal, scope, permission))
    return doc


def ensure_can_edit(db: Session, principal: Principal, document_id: uuid.UUID) -> Document:
    """SỬA (D-11): metadata, danh mục, OCR, trường trích xuất, vị trí lưu trữ."""
    return ensure_permission(db, principal, document_id, policies.EDIT)


def ensure_can_reprocess(db: Session, principal: Principal, document_id: uuid.UUID) -> Document:
    """Chạy lại OCR / chạy lại job OCR lỗi (D-11): chủ sở hữu khi Nháp / Bị từ chối."""
    return ensure_permission(db, principal, document_id, policies.REPROCESS)


def ensure_can_cancel_job(db: Session, principal: Principal, document_id: uuid.UUID) -> Document:
    return ensure_permission(db, principal, document_id, policies.CANCEL_JOB)


def ensure_can_review(
    db: Session, principal: Principal, document_id: uuid.UUID, *, allow_deleted: bool = False
) -> Document:
    """Duyệt, xuất bản, hủy xuất bản, duyệt mượn: Kiểm duyệt viên phòng ban của tài liệu (chia sẻ không mở).

    allow_deleted: ghi nhận trả hồ sơ bản cứng vẫn làm được khi tài liệu số đã vào thùng rác (P2-07, v0.16)."""
    doc = db.get(Document, document_id)
    if doc is None or (doc.lifecycle_status != LifecycleStatus.ACTIVE and not allow_deleted):
        raise NotFoundError("Không tìm thấy tài liệu")
    if not policies.can_review(principal, scope_of(doc)):
        raise PermissionDeniedError("Chỉ Kiểm duyệt viên phòng ban của tài liệu được thực hiện thao tác này")
    return doc


def can_edit(principal: Principal, doc: Document) -> bool:
    return policies.can_edit(principal, scope_of(doc))


def permissions(principal: Principal, doc: Document) -> list[str]:
    return policies.permissions(principal, scope_of(doc))


def is_owner(principal: Principal, doc: Document) -> bool:
    return policies.is_owner(principal, scope_of(doc))


def can_submit(principal: Principal, doc: Document) -> bool:
    return policies.can_submit(principal, scope_of(doc))


def can_withdraw(principal: Principal, doc: Document) -> bool:
    return policies.can_withdraw(principal, scope_of(doc))


def can_review(principal: Principal, doc: Document) -> bool:
    return policies.can_review(principal, scope_of(doc))


def is_active(db: Session, document_id: uuid.UUID) -> bool:
    doc = db.get(Document, document_id)
    return doc is not None and doc.lifecycle_status == LifecycleStatus.ACTIVE


# ---------------------------------------------------------------- trang (dùng bởi ocr, search, P2)
def get_page(db: Session, document_id: uuid.UUID, page_number: int) -> DocumentPage:
    page = db.scalar(
        select(DocumentPage).where(DocumentPage.document_id == document_id, DocumentPage.page_number == page_number)
    )
    if page is None:
        raise NotFoundError("Không tìm thấy trang")
    return page


def get_page_for_update(db: Session, document_id: uuid.UUID, page_number: int) -> DocumentPage:
    page = db.scalar(
        select(DocumentPage)
        .where(DocumentPage.document_id == document_id, DocumentPage.page_number == page_number)
        .with_for_update()
    )
    if page is None:
        raise NotFoundError("Không tìm thấy trang")
    return page


def list_pages(db: Session, document_id: uuid.UUID) -> list[DocumentPage]:
    return list(
        db.scalars(
            select(DocumentPage).where(DocumentPage.document_id == document_id).order_by(DocumentPage.page_number)
        ).all()
    )


def page_count(db: Session, document_id: uuid.UUID) -> int:
    return len(list_pages(db, document_id))


def upsert_page(
    db: Session, document_id: uuid.UUID, page_number: int, *, image_key: str, width: int, height: int
) -> DocumentPage:
    """Worker OCR tạo/cập nhật trang (idempotent theo UNIQUE(document_id, page_number))."""
    page = db.scalar(
        select(DocumentPage).where(DocumentPage.document_id == document_id, DocumentPage.page_number == page_number)
    )
    if page is None:
        page = DocumentPage(document_id=document_id, page_number=page_number)
        db.add(page)
    page.image_key, page.width, page.height = image_key, width, height
    db.flush()
    return page


def set_page_status(page: DocumentPage, status: PageOcrStatus) -> None:
    page.ocr_status = status


def touch(doc: Document) -> None:
    """BUG-38: nội dung của tài liệu đổi ở module khác (sửa OCR, xác nhận trường trích xuất) -> cập nhật mốc "Cập nhật"
    (updated_at chỉ tự đổi khi chính hàng documents đổi)."""
    doc.updated_at = utcnow()


def set_approval_status(
    db: Session, document_id: uuid.UUID, status: ApprovalStatus | str, *, expected: str | None = None
) -> bool:
    """Dùng bởi workflow (P2-01): approval_status là cột của lõi, chỉ đổi qua hàm này.

    expected: compare-and-set - chỉ đổi khi trạng thái hiện tại đúng bằng expected (hai người duyệt
    cùng lúc thì một người nhận False). Trả True nếu đã đổi.
    """
    from sqlalchemy import update

    stmt = update(Document).where(Document.id == document_id)
    if expected is not None:
        stmt = stmt.where(Document.approval_status == expected)
    result = db.execute(
        stmt.values(approval_status=ApprovalStatus(status)).execution_options(synchronize_session="fetch")
    )
    return bool(getattr(result, "rowcount", 0))


def document_search_keys(db: Session, allowed: Select[Any]) -> list[tuple[uuid.UUID, str, str | None]]:
    """(id, title, document_code) của các tài liệu trong tập allowed (thường là visible_document_ids) — FR-06 v0.13 tìm
    theo tên; BUG-55: cả số, ký hiệu (gồm số hiệu đã xác nhận từ trường trích xuất, được đồng bộ vào document_code)."""
    return [
        (r[0], r[1], r[2])
        for r in db.execute(
            select(Document.id, Document.title, Document.document_code).where(Document.id.in_(allowed))
        ).all()
    ]


def document_brief(db: Session, ids: set[uuid.UUID]) -> dict[uuid.UUID, dict[str, Any]]:
    if not ids:
        return {}
    rows = db.execute(
        select(
            Document.id,
            Document.title,
            Document.owner_id,
            Document.department_id,
            Document.approval_status,
            Document.category_id,
            Document.category_source,
            Document.created_at,
            Document.validity_status,
            Document.valid_until,
        ).where(Document.id.in_(ids))
    ).all()
    review_pages: dict[uuid.UUID, int] = {  # v0.21.3: cảnh báo trang cần xem lại khi duyệt/xuất bản hàng loạt
        doc_id: int(n)
        for doc_id, n in db.execute(
            select(DocumentPage.document_id, func.count(DocumentPage.id))
            .where(DocumentPage.document_id.in_(ids), DocumentPage.ocr_status == PageOcrStatus.NEEDS_REVIEW)
            .group_by(DocumentPage.document_id)
        ).all()
    }
    return {
        r.id: {
            "title": r.title,
            "owner_id": r.owner_id,
            "department_id": r.department_id,
            "approval_status": str(r.approval_status),
            "category_id": r.category_id,
            "category_source": str(r.category_source),
            "created_at": r.created_at.isoformat() if r.created_at else "",
            "validity_status": str(r.validity_status),
            "valid_until": r.valid_until,
            "needs_review_pages": int(review_pages.get(r.id, 0)),
        }
        for r in rows
    }


def created_between(
    ids: Select[tuple[uuid.UUID]], start: datetime | None, end: datetime | None
) -> Select[tuple[uuid.UUID]]:
    """Thu hẹp một SELECT id tài liệu theo ngày tải lên [start, end) (v0.18: lọc thời gian trang Tổng quan)."""
    if start is not None:
        ids = ids.where(Document.created_at >= start)
    if end is not None:
        ids = ids.where(Document.created_at < end)
    return ids


def dashboard_counts(db: Session, principal: Principal, ids: Select[tuple[uuid.UUID]] | None = None) -> dict[str, Any]:
    """Số liệu cho dashboard trong phạm vi quyền (FR-08); ids: tập tài liệu đã lọc (mặc định mọi tài liệu xem được)."""
    from sqlalchemy import distinct, func

    if ids is None:
        ids = visible_document_ids(principal)
    documents = db.scalar(select(func.count()).select_from(ids.subquery())) or 0
    pages = {
        str(s): n
        for s, n in db.execute(
            select(DocumentPage.ocr_status, func.count(DocumentPage.id))
            .where(DocumentPage.document_id.in_(ids))
            .group_by(DocumentPage.ocr_status)
        ).all()
    }
    by_category = {
        c: n
        for c, n in db.execute(
            select(Document.category_id, func.count(Document.id))
            .where(Document.id.in_(ids))
            .group_by(Document.category_id)
        ).all()
    }
    review_docs = (
        db.scalar(
            select(func.count(distinct(DocumentPage.document_id))).where(
                DocumentPage.document_id.in_(ids), DocumentPage.ocr_status == PageOcrStatus.NEEDS_REVIEW
            )
        )
        or 0
    )
    return {
        "documents": documents,
        "pages_by_status": pages,
        "by_category": by_category,
        "documents_needs_review": review_docs,
    }


def documents_with_approval(principal: Principal, status: ApprovalStatus) -> Select[tuple[uuid.UUID]]:
    return visible_document_ids(principal).where(Document.approval_status == status)


def count_by_department(db: Session) -> dict[int, int]:
    """FR-10: số tài liệu (kể cả trong thùng rác) của từng phòng ban - phòng ban còn tài liệu thì không xóa được."""
    rows = db.execute(
        select(Document.department_id, func.count(Document.id))
        .where(Document.department_id.isnot(None))
        .group_by(Document.department_id)
    ).all()
    return {int(dep): int(n) for dep, n in rows}


# ---------------------------------------------------------------- FR-18 chia sẻ ra ngoài (v0.13)
def ensure_can_share(db: Session, principal: Principal, document_id: uuid.UUID) -> Document:
    """Chủ sở hữu, Kiểm duyệt viên phòng ban của tài liệu, Admin; chỉ tài liệu đã xuất bản (như FR-13)."""
    doc = ensure_can_view(db, principal, document_id)
    scope = scope_of(doc)
    if str(doc.approval_status) != ApprovalStatus.PUBLISHED.value:
        from app.shared.errors import ConflictError

        raise ConflictError("Chỉ chia sẻ được tài liệu đã xuất bản", code="DOCUMENT_NOT_PUBLISHED")
    if not policies.can_share(principal, scope):
        raise PermissionDeniedError(policies.denial_message(principal, scope, policies.SHARE))
    return doc


def shareable_document(db: Session, document_id: uuid.UUID) -> Document | None:
    """Tài liệu còn hiệu lực cho link chia sẻ ra ngoài: chưa xóa và đang xuất bản (D-13)."""
    doc = db.get(Document, document_id)
    if doc is None or doc.lifecycle_status != LifecycleStatus.ACTIVE:
        return None
    if str(doc.approval_status) != ApprovalStatus.PUBLISHED.value:
        return None
    return doc


def page_numbers(db: Session, document_id: uuid.UUID) -> list[tuple[int, int, int]]:
    """[(số trang, rộng, cao)] của các trang đã có ảnh."""
    return [
        (r[0], r[1], r[2])
        for r in db.execute(
            select(DocumentPage.page_number, DocumentPage.width, DocumentPage.height)
            .where(DocumentPage.document_id == document_id, DocumentPage.image_key != "")
            .order_by(DocumentPage.page_number)
        ).all()
    ]


# ---------------------------------------------------------------- FR-19 hiệu lực (v0.14)


def expired_clause(today: date) -> Any:
    """Tài liệu hết hiệu lực (đã chuyển expired hoặc effective_until đã qua ngày) - SQL khớp domain/validity."""
    return or_(
        Document.validity_status == ValidityStatus.EXPIRED,
        and_(Document.validity_status == ValidityStatus.EFFECTIVE_UNTIL, Document.valid_until < today),
    )


def validity_clause(status: str, today: date) -> Any:
    if status == EXPIRING:  # v1.2.0: còn 0..VALIDITY_REMIND_DAYS ngày - khớp domain expires_in_days
        return and_(
            Document.validity_status == ValidityStatus.EFFECTIVE_UNTIL,
            Document.valid_until >= today,
            Document.valid_until <= today + timedelta(days=settings.VALIDITY_REMIND_DAYS),
        )
    st = ValidityStatus(status)
    if st == ValidityStatus.EXPIRED:
        return expired_clause(today)
    if st == ValidityStatus.EFFECTIVE_UNTIL:
        return and_(Document.validity_status == st, or_(Document.valid_until.is_(None), Document.valid_until >= today))
    return Document.validity_status == st


def expiring_count(db: Session, principal: Principal) -> int:
    """v1.2.0 (FR-19): số tài liệu xem được đang sắp hết hiệu lực - khớp danh sách lọc validity=expiring."""
    today = datetime.now(settings.tz).date()
    ids = visible_document_ids(principal, validity=EXPIRING, today=today)
    return db.scalar(select(func.count()).select_from(ids.subquery())) or 0
