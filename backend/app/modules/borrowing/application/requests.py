"""UC-11 Yêu cầu mượn hồ sơ, UC-16 Duyệt mượn và ghi nhận trả (P2-07).

Mọi chuyển trạng thái có audit và thông báo (notifications). Trùng thời gian với yêu cầu đã duyệt
của cùng hồ sơ -> 409 BORROW_OVERLAP; chuyển sai trạng thái -> 409 INVALID_TRANSITION.
"""

import uuid
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.modules.audit.application.recorder import record
from app.modules.borrowing.application.locations import location_labels, physical_state
from app.modules.borrowing.domain.rules import (
    APPROVED,
    PENDING,
    REJECTED,
    RETURNED,
    TRANSITIONS,
    BorrowAction,
    is_overdue,
)
from app.modules.borrowing.infrastructure.models import BorrowRequest
from app.modules.documents.application import queries as documents
from app.modules.documents.domain.validity import REASON_MIN
from app.modules.users.application.queries import display_names, reviewer_ids
from app.shared.config import settings
from app.shared.context import APPROVER, OFFICER, SYSTEM_CONTEXT, Principal, RequestContext
from app.shared.db import SessionLocal, aware, utcnow
from app.shared.errors import ConflictError, NotFoundError, PermissionDeniedError, UnprocessableError
from app.shared.notify import get_notifier
from app.shared.pagination import PageParams

DECIDERS = ("APPROVER", "ADMIN")


def today() -> date:
    return datetime.now(settings.tz).date()


@dataclass
class BorrowView:
    id: uuid.UUID
    document_id: uuid.UUID
    document_title: str | None
    storage_location: str | None
    requester_id: uuid.UUID | None
    requester_name: str | None
    approver_id: uuid.UUID | None
    approver_name: str | None
    status: str
    from_date: date
    to_date: date
    purpose: str | None
    created_at: datetime
    is_overdue: bool
    reject_reason: str | None = None
    decided_at: datetime | None = None  # v0.23: lúc duyệt/từ chối
    returned_at: datetime | None = None  # v0.23: lúc xác nhận trả hồ sơ
    returned_by_name: str | None = None


def _views(db: Session, rows: list[BorrowRequest]) -> list[BorrowView]:
    briefs = documents.document_brief(db, {r.document_id for r in rows})
    names = display_names(db, {u for r in rows for u in (r.requester_id, r.approver_id, r.returned_by) if u})
    locs = location_labels(db, {r.document_id for r in rows})
    t = today()
    return [
        BorrowView(
            r.id,
            r.document_id,
            briefs.get(r.document_id, {}).get("title"),
            # BUG-49: lượt đã quyết định giữ vị trí lúc đó; lượt chờ duyệt hiện vị trí hiện tại
            locs.get(r.document_id) if r.status == PENDING else (r.storage_location or locs.get(r.document_id)),
            r.requester_id,
            names.get(r.requester_id) if r.requester_id else None,
            r.approver_id,
            names.get(r.approver_id) if r.approver_id else None,
            r.status,
            r.from_date,
            r.to_date,
            r.purpose,
            r.created_at,
            is_overdue(r.status, r.to_date, t),
            r.reject_reason,
            aware(r.decided_at) if r.decided_at else None,
            aware(r.returned_at) if r.returned_at else None,
            names.get(r.returned_by) if r.returned_by else None,
        )
        for r in rows
    ]


def _overlapping_approved(db: Session, req_doc: uuid.UUID, f: date, t: date, exclude: uuid.UUID | None) -> bool:
    stmt = select(BorrowRequest.id).where(
        BorrowRequest.document_id == req_doc,
        BorrowRequest.status == APPROVED,
        BorrowRequest.from_date <= t,
        BorrowRequest.to_date >= f,
    )
    if exclude is not None:
        stmt = stmt.where(BorrowRequest.id != exclude)
    return db.scalar(stmt.limit(1)) is not None


def _audit(
    db: Session, actor: Principal, req: BorrowRequest, action: str, before: str | None, ctx: RequestContext
) -> None:
    record(
        db,
        action=action,
        module="borrowing",
        actor_id=actor.id,
        ctx=ctx,
        entity_type="borrow_request",
        entity_id=req.id,
        document_id=req.document_id,
        before={"status": before} if before else None,
        after={
            "status": req.status,
            "from_date": req.from_date.isoformat(),
            "to_date": req.to_date.isoformat(),
            "approver_id": str(req.approver_id) if req.approver_id else None,
        }
        | ({"reject_reason": req.reject_reason} if req.status == REJECTED and req.reject_reason else {}),
    )


def _physical_location(db: Session, document_id: uuid.UUID) -> Any:
    _, loc = physical_state(db, document_id)
    if loc is None or loc.is_virtual:
        raise UnprocessableError(
            "Tài liệu không có bản cứng ở kho/kệ lưu trữ nên không mượn được", code="NO_PHYSICAL_COPY"
        )
    return loc


def create_request(
    db: Session,
    principal: Principal,
    *,
    document_id: uuid.UUID,
    from_date: date,
    to_date: date,
    purpose: str | None,
    ctx: RequestContext,
) -> BorrowView:
    if not principal.has_any(OFFICER, APPROVER):  # FR-12: Người dùng thông thường chỉ xem, không mượn hồ sơ
        raise PermissionDeniedError("Vai trò của bạn không được tạo yêu cầu mượn hồ sơ")
    doc = documents.ensure_can_view(db, principal, document_id)
    if from_date > to_date:
        raise UnprocessableError("Ngày bắt đầu phải trước ngày kết thúc", fields={"to_date": "before_from_date"})
    if to_date < today():
        raise UnprocessableError("Thời gian mượn đã qua", fields={"to_date": "in_past"})
    if (to_date - from_date).days + 1 > settings.BORROW_MAX_DAYS:  # BUG-08
        raise UnprocessableError(
            f"Thời hạn mượn tối đa {settings.BORROW_MAX_DAYS} ngày", fields={"to_date": "range_too_long"}
        )
    # D-12 (v0.13): chỉ mượn tài liệu đã xuất bản (khi bật workflow) có bản cứng ở kho/kệ thật
    if "workflow" in settings.enabled_features and str(doc.approval_status) != "published":
        raise ConflictError("Chỉ mượn được tài liệu đã xuất bản", code="DOCUMENT_NOT_PUBLISHED")
    loc = _physical_location(db, doc.id)
    if _overlapping_approved(db, doc.id, from_date, to_date, None):
        raise ConflictError("Hồ sơ đã được duyệt cho mượn trong khoảng thời gian này", code="BORROW_OVERLAP")
    # BUG-09: cùng người, cùng hồ sơ, trùng thời gian với yêu cầu đang chờ duyệt -> không tạo thêm
    pending_dup = db.scalar(
        select(BorrowRequest.id)
        .where(
            BorrowRequest.document_id == doc.id,
            BorrowRequest.requester_id == principal.id,
            BorrowRequest.status == PENDING,
            BorrowRequest.from_date <= to_date,
            BorrowRequest.to_date >= from_date,
        )
        .limit(1)
    )
    if pending_dup is not None:
        raise ConflictError(
            "Bạn đã có yêu cầu mượn hồ sơ này đang chờ duyệt trong khoảng thời gian trùng",
            code="BORROW_PENDING_EXISTS",
        )
    req = BorrowRequest(
        document_id=doc.id,
        requester_id=principal.id,
        status=PENDING,
        from_date=from_date,
        to_date=to_date,
        purpose=(purpose or "").strip() or None,
        storage_location=f"{loc.code} - {loc.name}",
    )
    db.add(req)
    db.flush()
    _audit(db, principal, req, "create_borrow_request", None, ctx)
    recipients = [u for u in reviewer_ids(db, doc.department_id) if u != principal.id]
    if recipients:
        get_notifier().notify(
            db,
            recipients,
            title="Yêu cầu mượn hồ sơ mới",
            message=f"'{doc.title}' {from_date:%d/%m/%Y}-{to_date:%d/%m/%Y}",
            type="borrow.created",
            link_url="/borrow-requests",
            document_id=doc.id,
        )
    db.commit()
    return _views(db, [req])[0]


def act(
    db: Session,
    principal: Principal,
    request_id: uuid.UUID,
    action: BorrowAction,
    ctx: RequestContext,
    *,
    reason: str | None = None,
) -> BorrowView:
    """Duyệt / từ chối / ghi nhận trả. v0.22: từ chối bắt buộc lý do (lưu reject_reason, báo người mượn)."""
    if not principal.has_any(*DECIDERS):
        raise PermissionDeniedError("Chỉ Kiểm duyệt viên hoặc Quản trị viên được thực hiện")
    req = db.scalar(select(BorrowRequest).where(BorrowRequest.id == request_id).with_for_update())
    if req is None:
        raise NotFoundError("Không tìm thấy yêu cầu mượn")
    # FR-13: Kiểm duyệt viên phòng ban của tài liệu; trả hồ sơ bản cứng vẫn ghi nhận được khi tài liệu đã xóa (v0.16)
    doc = documents.ensure_can_review(db, principal, req.document_id, allow_deleted=action == BorrowAction.RETURN)
    expected, target = TRANSITIONS[action]
    if req.status != expected:
        raise ConflictError(
            f"Không thể '{action.value}' yêu cầu đang ở trạng thái '{req.status}'",
            code="INVALID_TRANSITION",
            details={"current_status": req.status, "action": action.value},
        )
    # BUG-21: tài liệu bị hủy xuất bản sau khi tạo yêu cầu -> không duyệt được (từ chối hoặc chờ xuất bản lại)
    unpublished = "workflow" in settings.enabled_features and str(doc.approval_status) != "published"
    if action == BorrowAction.APPROVE and unpublished:
        raise ConflictError(
            "Tài liệu không còn ở trạng thái Đã xuất bản, không duyệt cho mượn được", code="DOCUMENT_NOT_PUBLISHED"
        )
    if action == BorrowAction.APPROVE:
        # BUG-46: vị trí bản cứng có thể đã đổi sang Kho chung sau khi tạo yêu cầu
        loc = _physical_location(db, req.document_id)
        req.storage_location = f"{loc.code} - {loc.name}"  # BUG-49: chụp vị trí lúc duyệt
    if action == BorrowAction.APPROVE and _overlapping_approved(
        db, req.document_id, req.from_date, req.to_date, req.id
    ):
        raise ConflictError("Đã có yêu cầu được duyệt trùng thời gian cho hồ sơ này", code="BORROW_OVERLAP")
    reason = (reason or "").strip() or None
    if action == BorrowAction.REJECT:
        if not reason:
            raise UnprocessableError("Từ chối cho mượn phải kèm lý do", fields={"reason": "required"})
        if len(reason) < REASON_MIN:  # BUG-59: cùng quy định độ dài lý do với đổi hiệu lực
            raise UnprocessableError(f"Lý do từ chối tối thiểu {REASON_MIN} ký tự", fields={"reason": "too_short"})
        req.reject_reason = reason
    before = req.status
    req.status = target
    if action == BorrowAction.RETURN:
        req.returned_at, req.returned_by = utcnow(), principal.id
    else:
        req.approver_id, req.decided_at = principal.id, utcnow()
    _audit(db, principal, req, f"borrow_{action.value}", before, ctx)
    if req.requester_id and req.requester_id != principal.id:
        title = {
            BorrowAction.APPROVE: "Yêu cầu mượn đã được duyệt",
            BorrowAction.REJECT: "Yêu cầu mượn bị từ chối",
            BorrowAction.RETURN: "Đã ghi nhận trả hồ sơ",
        }[action]
        brief = documents.document_brief(db, {req.document_id}).get(req.document_id, {})
        get_notifier().notify(
            db,
            [req.requester_id],
            title=title,
            message=f"'{brief.get('title', '')}'" + (f" - Lý do: {reason}" if action == BorrowAction.REJECT else ""),
            type=f"borrow.{action.value}",
            link_url="/borrow-requests",
            document_id=req.document_id,
        )
    db.commit()
    return _views(db, [req])[0]


class BorrowsOnDeleteError(ConflictError):
    code = "DOCUMENT_HAS_BORROWS"


def _names_text(names: list[str]) -> str:
    return ", ".join(names) if names else "người dùng khác"


def check_borrows_on_delete(
    db: Session, principal: Principal, document_id: uuid.UUID, options: dict[str, Any], ctx: RequestContext
) -> None:
    """Hook trước khi xóa tài liệu (v0.17). Hồ sơ đang được mượn (đã duyệt) hoặc có yêu cầu đang chờ:
    - chưa xác nhận -> 409 DOCUMENT_HAS_BORROWS, thông báo để người xóa xác nhận;
    - đã xác nhận (confirm_borrows) -> ghi nhận "Đã trả" cho lượt đang mượn, từ chối yêu cầu đang chờ, báo người mượn.
    Chạy trong transaction của thao tác xóa: xóa thất bại thì trạng thái mượn không đổi."""
    rows = list(
        db.scalars(
            select(BorrowRequest)
            .where(BorrowRequest.document_id == document_id, BorrowRequest.status.in_((APPROVED, PENDING)))
            .order_by(BorrowRequest.from_date)
            .with_for_update()
        ).all()
    )
    if not rows:
        return
    loans = [r for r in rows if r.status == APPROVED]
    pending = [r for r in rows if r.status == PENDING]
    names = display_names(db, {r.requester_id for r in rows if r.requester_id})
    borrowers = list(dict.fromkeys(names[r.requester_id] for r in loans if r.requester_id in names))
    if not options.get("confirm_borrows"):
        parts = []
        if loans:
            parts.append(
                f"Hồ sơ bản cứng đang được {_names_text(borrowers)} mượn, bạn có muốn cập nhật trạng thái thành "
                '"Đã trả" và xóa tài liệu không?'
            )
        if pending:
            parts.append(
                f"Tài liệu đang có {len(pending)} yêu cầu mượn, bạn có chắc chắn muốn từ chối yêu cầu mượn và xóa "
                "tài liệu?"
            )
        raise BorrowsOnDeleteError(
            "\n".join(parts),
            details={
                "borrowed_by": borrowers,
                "active_loans": len(loans),
                "pending_requests": len(pending),
            },
        )
    brief = documents.document_brief(db, {document_id}).get(document_id, {})
    for req in rows:
        before = req.status
        if req.status == APPROVED:
            req.status = RETURNED
            req.returned_at, req.returned_by = utcnow(), principal.id
            action, title = "borrow_return", "Đã ghi nhận trả hồ sơ"
            message = f"'{brief.get('title', '')}' bị xóa; hồ sơ bản cứng được ghi nhận đã trả"
        else:
            req.status = REJECTED
            req.approver_id, req.decided_at = principal.id, utcnow()
            req.reject_reason = "Tài liệu đã bị xóa"
            action, title = "borrow_reject", "Yêu cầu mượn bị từ chối"
            message = f"'{brief.get('title', '')}' đã bị xóa nên yêu cầu mượn bị từ chối"
        _audit(db, principal, req, action, before, ctx)
        if req.requester_id and req.requester_id != principal.id:
            get_notifier().notify(
                db,
                [req.requester_id],
                title=title,
                message=message,
                type=f"borrow.{'return' if req.status == RETURNED else 'reject'}",
                link_url="/borrow-requests",
            )


def reject_pending_of_deleted(evt: Any) -> None:
    """Event DocumentDeleted (P2-07, v0.16): tự từ chối yêu cầu mượn đang chờ duyệt của tài liệu vừa bị xóa, báo người
    mượn. Yêu cầu đã duyệt (đang mượn bản cứng) giữ nguyên để còn ghi nhận trả. Session riêng, chạy sau commit."""
    with SessionLocal() as db:
        rows = list(
            db.scalars(
                select(BorrowRequest).where(
                    BorrowRequest.document_id == evt.document_id, BorrowRequest.status == PENDING
                )
            ).all()
        )
        if not rows:
            return
        brief = documents.document_brief(db, {evt.document_id}).get(evt.document_id, {})
        for req in rows:
            req.status = REJECTED
            req.reject_reason = "Tài liệu đã bị xóa"
            req.decided_at = utcnow()
            record(
                db,
                action="borrow_auto_reject",
                module="borrowing",
                actor_id=None,
                ctx=SYSTEM_CONTEXT,
                entity_type="borrow_request",
                entity_id=req.id,
                document_id=req.document_id,
                before={"status": PENDING},
                after={"status": REJECTED, "reason": "Tài liệu đã bị xóa"},
            )
            if req.requester_id:
                get_notifier().notify(
                    db,
                    [req.requester_id],
                    title="Yêu cầu mượn đã bị hủy",
                    message=f"'{brief.get('title', '')}' đã bị xóa nên yêu cầu mượn không còn hiệu lực",
                    type="borrow.reject",
                    link_url="/borrow-requests",
                )
        db.commit()


def list_requests(
    db: Session,
    principal: Principal,
    params: PageParams,
    *,
    status: str | None = None,
    document_id: uuid.UUID | None = None,
    overdue: bool = False,
    mine: bool = False,
) -> tuple[list[BorrowView], int]:
    """Kiểm duyệt/Admin: yêu cầu của hồ sơ trong phạm vi quyền; người khác: yêu cầu của mình."""
    stmt = select(BorrowRequest)
    if mine or not principal.has_any(*DECIDERS):
        stmt = stmt.where(BorrowRequest.requester_id == principal.id)
    else:
        stmt = stmt.where(
            or_(
                # yêu cầu mình duyệt được: phạm vi phòng ban, không mở theo chia sẻ (FR-13)
                # gồm cả tài liệu trong thùng rác: yêu cầu đang mượn vẫn phải ghi nhận trả được (v0.16)
                BorrowRequest.document_id.in_(documents.department_document_ids(principal, include_deleted=True)),
                BorrowRequest.requester_id == principal.id,
            )
        )
    if status:
        stmt = stmt.where(BorrowRequest.status == status)
    if document_id:
        stmt = stmt.where(BorrowRequest.document_id == document_id)
    if overdue:
        stmt = stmt.where(and_(BorrowRequest.status == APPROVED, BorrowRequest.to_date < today()))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = list(
        db.scalars(stmt.order_by(BorrowRequest.created_at.desc()).offset(params.offset).limit(params.page_size)).all()
    )
    return _views(db, rows), total


def remind_overdue() -> int:
    """Celery beat: nhắc người mượn khi quá to_date mà chưa trả (P2-07)."""
    with SessionLocal() as db:
        rows = list(
            db.scalars(
                select(BorrowRequest).where(BorrowRequest.status == APPROVED, BorrowRequest.to_date < today())
            ).all()
        )
        briefs = documents.document_brief(db, {r.document_id for r in rows})
        for r in rows:
            if r.requester_id:
                get_notifier().notify(
                    db,
                    [r.requester_id],
                    title="Hồ sơ mượn đã quá hạn",
                    message=f"'{briefs.get(r.document_id, {}).get('title', '')}' hạn trả {r.to_date:%d/%m/%Y}",
                    type="borrow.overdue",
                    link_url="/borrow-requests",
                )
        db.commit()
        return len(rows)


def dashboard_counts(db: Session, principal: Principal) -> dict[str, int]:
    base = select(func.count(BorrowRequest.id)).where(
        BorrowRequest.document_id.in_(documents.department_document_ids(principal))
    )
    return {
        "borrow_pending": db.scalar(base.where(BorrowRequest.status == PENDING)) or 0,
        "borrow_overdue": db.scalar(base.where(BorrowRequest.status == APPROVED, BorrowRequest.to_date < today())) or 0,
    }
