"""UC-14 Gửi duyệt, UC-13 Duyệt/Từ chối, UC-15 Xuất bản/Hủy xuất bản (P2-01).

Mỗi lần chuyển: kiểm quyền (vai trò + phạm vi tài liệu) -> kiểm state machine (409) ->
compare-and-set documents.approval_status -> ghi document_approvals + audit + thông báo, cùng
một transaction. Sửa OCR không đổi approval_status (lõi không gọi module này).
"""

import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.audit.application.recorder import record
from app.modules.documents.application import manage as document_manage
from app.modules.documents.application import queries as documents
from app.modules.documents.application import validity
from app.modules.documents.domain.validity import effective_status, expires_in_days
from app.modules.ocr.application.queries import get_effective_text
from app.modules.users.application.queries import display_names, reviewer_ids
from app.modules.workflow.domain.state_machine import (
    ACTION_ROLES,
    APPROVED,
    OWNER_ACTIONS,
    PENDING,
    UNPUBLISHED,
    Action,
    InvalidTransition,
    allowed_actions,
    next_status,
)
from app.modules.workflow.infrastructure.models import DocumentApproval
from app.shared import submit_hooks
from app.shared.config import settings
from app.shared.context import Principal, RequestContext
from app.shared.db import SessionLocal, aware, utcnow
from app.shared.document_marks import Mark
from app.shared.errors import AppError, ConflictError, PermissionDeniedError, UnprocessableError
from app.shared.notify import get_notifier
from app.shared.pagination import PageParams

NOTIFY_TITLES = {
    Action.SUBMIT: "Tài liệu chờ duyệt",
    Action.APPROVE: "Tài liệu đã được duyệt",
    Action.REJECT: "Tài liệu bị từ chối",
    Action.PUBLISH: "Tài liệu đã xuất bản",
    Action.UNPUBLISH: "Tài liệu đã hủy xuất bản",
    Action.WITHDRAW: "Tài liệu đã được rút lại",
    Action.RETURN: "Tài liệu được trả lại để chỉnh sửa",
}


@dataclass
class ApprovalEntry:
    id: uuid.UUID
    action: str
    comments: str | None
    actor_id: uuid.UUID | None
    actor_name: str | None
    created_at: datetime


@dataclass
class ReviewItem:
    document_id: uuid.UUID
    title: str
    category_id: int
    submitted_by: str | None
    submitted_at: datetime | None
    validity_status: str = "unspecified"  # FR-19 (v0.14): đã tính hết hạn
    valid_until: date | None = None
    approval_status: str = PENDING
    approved_by: str | None = None  # v0.21.3: tab Chờ xuất bản
    approved_at: datetime | None = None
    needs_review_pages: int = 0  # v0.21.3: cảnh báo khi duyệt/xuất bản
    expires_in_days: int | None = None  # v1.2.0: sắp hết hiệu lực


# v0.21.3: trang Duyệt tài liệu có hai tab - Chờ duyệt (pending_review, xếp theo lúc gửi) và Chờ xuất bản (approved,
# xếp theo lúc duyệt) để Kiểm duyệt viên/Admin xuất bản tiếp tài liệu đã duyệt
QUEUE_ORDER: dict[str, Action] = {PENDING: Action.SUBMIT, APPROVED: Action.APPROVE}


def _last_event(db: Session, document_id: uuid.UUID, action: Action) -> tuple[uuid.UUID | None, datetime | None]:
    row = db.execute(
        select(DocumentApproval.approver_id, DocumentApproval.created_at)
        .where(DocumentApproval.document_id == document_id, DocumentApproval.action == action.value)
        .order_by(DocumentApproval.created_at.desc())
        .limit(1)
    ).first()
    return (row[0], row[1]) if row else (None, None)


def _last_events(
    db: Session, ids: list[uuid.UUID], action: Action
) -> dict[uuid.UUID, tuple[uuid.UUID | None, datetime | None]]:
    """_last_event cho nhiều tài liệu trong 1 câu SQL (hàng chờ duyệt, tránh N+1)."""
    if not ids:
        return {}
    latest = (
        select(DocumentApproval.document_id, func.max(DocumentApproval.created_at).label("at"))
        .where(DocumentApproval.document_id.in_(ids), DocumentApproval.action == action.value)
        .group_by(DocumentApproval.document_id)
        .subquery()
    )
    rows = db.execute(
        select(DocumentApproval.document_id, DocumentApproval.approver_id, DocumentApproval.created_at)
        .join(
            latest,
            (latest.c.document_id == DocumentApproval.document_id) & (latest.c.at == DocumentApproval.created_at),
        )
        .where(DocumentApproval.action == action.value)
    ).all()
    return {r[0]: (r[1], r[2]) for r in rows}


def _last_submitter(db: Session, document_id: uuid.UUID) -> uuid.UUID | None:
    return _last_event(db, document_id, Action.SUBMIT)[0]


def _add_history(
    db: Session, document_id: uuid.UUID, actor_id: uuid.UUID | None, action: str, comments: str | None
) -> None:
    """created_at tăng nghiêm ngặt theo tài liệu: đồng hồ hệ thống có thể trùng giá trị giữa hai thao tác liên tiếp."""
    last = aware(
        db.scalar(select(func.max(DocumentApproval.created_at)).where(DocumentApproval.document_id == document_id))
    )
    now = utcnow()
    if last is not None and now <= last:
        now = last + timedelta(microseconds=1)
    db.add(
        DocumentApproval(
            document_id=document_id, approver_id=actor_id, action=action, comments=comments, created_at=now
        )
    )


RESTORED = "restore"  # dòng lịch sử do khôi phục từ thùng rác, không phải action của API
STATUS_LABELS = {
    "pending_review": "Chờ duyệt",
    "approved": "Đã duyệt",
    "rejected": "Bị từ chối",
    "published": "Đã xuất bản",
    "unpublished": "Đã hủy xuất bản",
}


def on_document_restored(evt: Any) -> None:
    """Event DocumentRestored (v1.1.0): khôi phục đưa tài liệu về Nháp; ghi Lịch sử duyệt để người xem biết vì sao
    trạng thái duyệt trước đó không còn. Tài liệu vốn là Nháp thì không có gì đổi. Session riêng, chạy sau commit."""
    label = STATUS_LABELS.get(evt.previous_approval)
    if label is None:
        return
    with SessionLocal() as db:
        _add_history(db, evt.document_id, evt.actor_id, RESTORED, f"Trạng thái trước khi xóa: {label}")
        db.commit()


def transition(
    db: Session,
    principal: Principal,
    document_id: uuid.UUID,
    action: Action,
    *,
    comments: str | None,
    ctx: RequestContext,
    payload: dict[str, Any] | None = None,
    batch_id: str | None = None,
) -> str:
    """Thực hiện action; trả approval_status mới. batch_id: thao tác hàng loạt (FR-20), ghi vào audit."""
    if not principal.roles & ACTION_ROLES[action]:
        raise PermissionDeniedError("Vai trò của bạn không được thực hiện thao tác này")
    # Gửi duyệt, rút lại: chủ sở hữu (D-11); duyệt/xuất bản/hủy/trả lại: Kiểm duyệt viên phòng ban của tài liệu - chia
    # sẻ (FR-13, v0.8) chỉ mở quyền xem nên Kiểm duyệt viên phòng khác được chia sẻ không hủy xuất bản được
    if action in OWNER_ACTIONS:
        doc = documents.ensure_can_view(db, principal, document_id)
        if not documents.is_owner(principal, doc):
            raise PermissionDeniedError("Chỉ người tải lên tài liệu mới gửi duyệt / rút lại được")
    else:
        doc = documents.ensure_can_review(db, principal, document_id)
    comments = (comments or "").strip() or None
    if action == Action.REJECT and not comments:
        raise UnprocessableError("Từ chối phải kèm lý do", fields={"comments": "required"})
    if action == Action.RETURN and not comments:
        raise UnprocessableError("Trả lại phải kèm ghi chú cho người tải lên", fields={"comments": "required"})
    current = str(doc.approval_status)
    try:
        step = next_status(action, current)
    except InvalidTransition as exc:
        raise ConflictError(
            str(exc), code="INVALID_TRANSITION", details={"current_status": current, "action": action.value}
        ) from exc
    if action == Action.SUBMIT:  # D-12, FR-19: hiệu lực, bản cứng kiểm/ghi trong cùng transaction
        submit_hooks.run(db, principal, doc.id, payload or {}, ctx)
    elif action == Action.PUBLISH and edited_since_unpublish(db, doc):
        # BUG-47: đã sửa sau khi hủy xuất bản -> xuất bản lại phải xác nhận đủ mục kiểm tra như khi duyệt, và Lịch sử
        # duyệt ghi rõ việc xuất bản lại sau khi sửa
        if not set((payload or {}).get("confirmed_checks") or []) >= CHECKLIST:
            raise UnprocessableError(
                "Tài liệu đã được sửa sau khi hủy xuất bản: hãy xác nhận đã kiểm tra hiệu lực, vị trí bản cứng, "
                "kết quả OCR/trích xuất và danh mục trước khi xuất bản lại",
                code="CHECKLIST_REQUIRED",
                fields={"confirmed_checks": "required"},
            )
        comments = REPUBLISH_NOTE + (f": {comments}" if comments else "")
    elif action == Action.APPROVE:  # FR-19: Kiểm duyệt viên xác nhận/sửa hiệu lực khi duyệt
        validity.apply_review(db, principal, doc, {**(payload or {}), "comments": comments}, ctx)
        if (payload or {}).get("category_id") is not None:  # v0.22: đổi danh mục cùng lúc với duyệt
            document_manage.apply_review_category(db, principal, doc, int((payload or {})["category_id"]), ctx)
    if not documents.set_approval_status(db, doc.id, step.to_status, expected=step.from_status):
        raise ConflictError("Trạng thái tài liệu vừa được người khác thay đổi", code="INVALID_TRANSITION")
    _add_history(db, doc.id, principal.id, action.value, comments)
    record(
        db,
        action=f"approval_{action.value}",
        module="workflow",
        actor_id=principal.id,
        ctx=ctx,
        entity_type="document",
        entity_id=doc.id,
        document_id=doc.id,
        before={"approval_status": step.from_status},
        after={"approval_status": step.to_status, "comments": comments} | ({"batch_id": batch_id} if batch_id else {}),
    )
    if action in OWNER_ACTIONS:  # gửi duyệt / rút lại: báo Kiểm duyệt viên phòng ban của tài liệu
        recipients = [u for u in reviewer_ids(db, doc.department_id) if u != principal.id]
    else:
        submitter = _last_submitter(db, doc.id) or doc.owner_id
        recipients = [submitter] if submitter and submitter != principal.id else []
    if recipients:
        message = f"'{doc.title}'" + (f" - {comments}" if comments else "")
        link = "/reviews" if action == Action.SUBMIT else f"/documents/{doc.id}"  # trả lại: chủ sở hữu mở tài liệu
        get_notifier().notify(
            db,
            recipients,
            title=NOTIFY_TITLES[action],
            message=message,
            type=f"approval.{action.value}",
            link_url=link,
            document_id=doc.id,
        )
    db.commit()
    return step.to_status


REPUBLISH_NOTE = "Xuất bản lại sau khi sửa nội dung"


def edited_since_unpublish(db: Session, doc: Any) -> bool:
    """BUG-47: tài liệu Đã hủy xuất bản và được sửa (updated_at) sau lần hủy xuất bản gần nhất."""
    if str(doc.approval_status) != UNPUBLISHED:
        return False
    _, at = _last_event(db, doc.id, Action.UNPUBLISH)
    unpublished_at = aware(at) if at else None
    updated = aware(doc.updated_at) if doc.updated_at else None
    return unpublished_at is not None and updated is not None and updated > unpublished_at


BULK_ACTIONS: dict[str, tuple[Action, ...]] = {
    "approve": (Action.APPROVE,),
    "approve_publish": (Action.APPROVE, Action.PUBLISH),
    "publish": (Action.PUBLISH,),
    "reject": (Action.REJECT,),
}
CHECKLIST = frozenset({"validity", "physical_copy", "extraction", "metadata"})


@dataclass
class BulkResult:
    document_id: uuid.UUID
    ok: bool
    approval_status: str | None = None
    error_code: str | None = None
    error_message: str | None = None


def bulk(
    db: Session,
    principal: Principal,
    *,
    action: str,
    document_ids: list[uuid.UUID],
    comments: str | None,
    confirmed_checks: list[str],
    ctx: RequestContext,
) -> tuple[str, list[BulkResult]]:
    """FR-20 (SDD v0.14): duyệt / duyệt và xuất bản / xuất bản / từ chối tối đa BULK_REVIEW_MAX tài liệu.

    Mỗi tài liệu đi qua đúng transition() như thao tác lẻ (quyền phòng ban, state machine, lý do từ chối) trong giao
    dịch riêng: tài liệu lỗi bị rollback và báo lý do, không ảnh hưởng tài liệu khác. Duyệt/xuất bản bắt buộc xác nhận
    đủ checklist. Audit từng tài liệu mang batch_id; thêm một dòng bulk_review tổng hợp.
    """
    if not principal.has_any("APPROVER", "ADMIN"):
        raise PermissionDeniedError("Chỉ Kiểm duyệt viên hoặc Quản trị viên được duyệt hàng loạt")
    if action not in BULK_ACTIONS:
        raise UnprocessableError("Thao tác không hợp lệ", fields={"action": "invalid"})
    ids = list(dict.fromkeys(document_ids))
    if not ids:
        raise UnprocessableError("Hãy chọn ít nhất một tài liệu", fields={"document_ids": "required"})
    if len(ids) > settings.BULK_REVIEW_MAX:
        raise UnprocessableError(
            f"Mỗi lần xử lý tối đa {settings.BULK_REVIEW_MAX} tài liệu",
            code="BULK_LIMIT",
            fields={"document_ids": "too_many"},
        )
    comments = (comments or "").strip() or None
    if action == "reject" and not comments:
        raise UnprocessableError("Từ chối phải kèm lý do", fields={"comments": "required"})
    if action != "reject" and not set(confirmed_checks) >= CHECKLIST:
        raise UnprocessableError(
            "Hãy xác nhận đã kiểm tra hiệu lực, vị trí bản cứng, kết quả OCR/trích xuất và danh mục",
            code="CHECKLIST_REQUIRED",
            fields={"confirmed_checks": "required"},
        )
    batch_id = uuid.uuid4().hex
    results: list[BulkResult] = []
    for doc_id in ids:
        status: str | None = None
        try:
            for step in BULK_ACTIONS[action]:
                status = transition(db, principal, doc_id, step, comments=comments, ctx=ctx, batch_id=batch_id)
        except AppError as exc:
            db.rollback()
            results.append(BulkResult(doc_id, False, status, exc.code, exc.message))
        else:
            results.append(BulkResult(doc_id, True, status))
    record(
        db,
        action="bulk_review",
        module="workflow",
        actor_id=principal.id,
        ctx=ctx,
        entity_type="batch",
        entity_id=batch_id,
        after={
            "action": action,
            "batch_id": batch_id,
            "succeeded": sum(r.ok for r in results),
            "failed": sum(not r.ok for r in results),
            "confirmed_checks": sorted(set(confirmed_checks) & CHECKLIST),
        },
    )
    db.commit()
    return batch_id, results


def history(db: Session, principal: Principal, document_id: uuid.UUID) -> list[ApprovalEntry]:
    documents.ensure_can_view(db, principal, document_id)
    rows = list(
        db.scalars(
            select(DocumentApproval)
            .where(DocumentApproval.document_id == document_id)
            .order_by(DocumentApproval.created_at, DocumentApproval.id)
        ).all()
    )
    names = display_names(db, {r.approver_id for r in rows if r.approver_id})
    return [
        ApprovalEntry(
            r.id, r.action, r.comments, r.approver_id, names.get(r.approver_id) if r.approver_id else None, r.created_at
        )
        for r in rows
    ]


def state(db: Session, principal: Principal, document_id: uuid.UUID) -> dict[str, Any]:
    doc = documents.ensure_can_view(db, principal, document_id)
    current = str(doc.approval_status)
    owner = documents.is_owner(principal, doc)
    reviewer = documents.can_review(principal, doc)  # FR-13: người được chia sẻ không duyệt/xuất bản
    actions = [
        a for a in allowed_actions(current, principal.roles) if (owner if Action(a) in OWNER_ACTIONS else reviewer)
    ]
    out: dict[str, Any] = {"approval_status": current, "allowed_actions": actions}
    if {"submit", "approve", "publish"} & set(actions):
        out |= submit_warnings(db, doc.id)
    if "publish" in actions:
        out["edited_since_unpublish"] = edited_since_unpublish(db, doc)
    return out


def submit_warnings(db: Session, document_id: uuid.UUID) -> dict[str, Any]:
    """BUG-42: cảnh báo (không chặn) khi gửi duyệt / duyệt / xuất bản: trang chưa có nội dung (OCR trống hoặc đã xóa hết
    khi sửa) và trường trích xuất chưa xác nhận."""
    empty = [p.page_number for p in documents.list_pages(db, document_id) if not get_effective_text(db, p.id).strip()]
    unverified = 0
    if "extraction" in settings.enabled_features:
        from app.modules.extraction.application.fields import unverified_count

        unverified = unverified_count(db, document_id)
    return {"empty_text_pages": empty, "unverified_fields": unverified}


def review_queue(
    db: Session,
    principal: Principal,
    params: PageParams,
    *,
    include_expired: bool = True,
    status: str = PENDING,
) -> tuple[list[ReviewItem], int]:
    """GET /api/reviews: tài liệu pending_review (mặc định) hoặc approved (v0.21.3, chờ xuất bản) trong phạm vi quyền
    (Kiểm duyệt/Admin); FR-19: include_expired=False ẩn tài liệu hết hiệu lực (v0.21.3: mặc định hiện)."""
    if not principal.has_any("APPROVER", "ADMIN"):
        raise PermissionDeniedError("Chỉ Kiểm duyệt viên hoặc Quản trị viên xem hàng chờ duyệt")
    if status not in QUEUE_ORDER:
        raise UnprocessableError("Trạng thái hàng chờ không hợp lệ", fields={"status": "invalid"})
    ids_stmt = documents.documents_with_approval(principal, status)  # type: ignore[arg-type]
    if not include_expired:
        ids_stmt = ids_stmt.where(~documents.expired_clause(validity.today()))
    ids_sq = ids_stmt.subquery()
    total = db.scalar(select(func.count()).select_from(ids_sq)) or 0
    last = (
        select(DocumentApproval.document_id, func.max(DocumentApproval.created_at).label("at"))
        .where(DocumentApproval.action == QUEUE_ORDER[status].value)
        .group_by(DocumentApproval.document_id)
        .subquery()
    )
    # outer join: tài liệu thiếu dòng lịch sử (dữ liệu cũ) vẫn hiện, khớp với total
    rows = db.execute(
        select(ids_sq.c.id)
        .outerjoin(last, last.c.document_id == ids_sq.c.id)
        .order_by(last.c.at, ids_sq.c.id)
        .offset(params.offset)
        .limit(params.page_size)
    ).all()
    ids = [r.id for r in rows]
    briefs = documents.document_brief(db, set(ids))
    submits = _last_events(db, ids, Action.SUBMIT)
    approves = _last_events(db, ids, Action.APPROVE) if status == APPROVED else {}
    actors = {u for u, _ in (*submits.values(), *approves.values()) if u}
    names = display_names(db, actors)
    items = []
    for doc_id in ids:
        b = briefs.get(doc_id)
        if b is None:
            continue
        sub, sub_at = submits.get(doc_id, (None, None))
        appr, appr_at = approves.get(doc_id, (None, None))
        items.append(
            ReviewItem(
                doc_id,
                b["title"],
                b["category_id"],
                names.get(sub) if sub else None,
                sub_at,
                effective_status(b["validity_status"], b["valid_until"], validity.today()).value,
                b["valid_until"],
                status,
                names.get(appr) if appr else None,
                appr_at,
                b["needs_review_pages"],
                expires_in_days(
                    b["validity_status"], b["valid_until"], validity.today(), settings.VALIDITY_REMIND_DAYS
                ),
            )
        )
    return items, total


RETURNED_MARK = "returned_unpublished"
REJECTED_MARK = "rejected_reason"  # v0.23: lý do từ chối duyệt, hiện dưới Trạng thái duyệt ở trang chi tiết


def _latest_rows(*actions: Action) -> Any:
    """Dòng lịch sử mới nhất của mỗi tài liệu, chỉ giữ tài liệu có thao tác mới nhất thuộc actions (Trả lại:
    unpublished -> draft; Từ chối). Gửi duyệt lại thì thao tác mới nhất là submit nên nhãn tự mất."""
    latest = (
        select(DocumentApproval.document_id, func.max(DocumentApproval.created_at).label("at"))
        .group_by(DocumentApproval.document_id)
        .subquery()
    )
    return (
        select(DocumentApproval.document_id, DocumentApproval.action, DocumentApproval.comments)
        .join(
            latest,
            (latest.c.document_id == DocumentApproval.document_id) & (latest.c.at == DocumentApproval.created_at),
        )
        .where(DocumentApproval.action.in_([a.value for a in actions]))
    )


def approval_marks(db: Session, ids: list[uuid.UUID]) -> dict[uuid.UUID, list[Mark]]:
    """v0.22: nhãn "Trả lại – Hủy xuất bản" (kèm ghi chú của Kiểm duyệt viên); v0.23: "Lý do từ chối" (kèm lý do);
    v1.1.0: "Trả lại – Chưa xuất bản" khi trả lại từ Đã duyệt (cùng mã nhãn nên bộ lọc gồm cả hai)."""
    rows = db.execute(_latest_rows(Action.RETURN, Action.REJECT).where(DocumentApproval.document_id.in_(ids))).all()
    returned = [r.document_id for r in rows if r.action == Action.RETURN.value]
    approved = _last_events(db, returned, Action.APPROVE) if returned else {}
    unpublished = _last_events(db, returned, Action.UNPUBLISH) if returned else {}

    def label(doc_id: uuid.UUID) -> str:
        ok_at, un_at = approved.get(doc_id, (None, None))[1], unpublished.get(doc_id, (None, None))[1]
        after_unpublish = un_at is not None and (ok_at is None or un_at > ok_at)
        return "Trả lại – Hủy xuất bản" if after_unpublish else "Trả lại – Chưa xuất bản"

    return {
        r.document_id: [
            Mark(RETURNED_MARK, label(r.document_id), r.comments)
            if r.action == Action.RETURN.value
            else Mark(REJECTED_MARK, "Lý do từ chối", r.comments)
        ]
        for r in rows
    }


def returned_document_ids() -> Any:
    return _latest_rows(Action.RETURN).with_only_columns(DocumentApproval.document_id)


def _queue_count(db: Session, principal: Principal, status: str) -> int:
    stmt = documents.documents_with_approval(principal, status)  # type: ignore[arg-type]
    return db.scalar(select(func.count()).select_from(stmt.subquery())) or 0


def pending_count(db: Session, principal: Principal) -> dict[str, int]:
    """Dashboard contributor: số tài liệu chờ duyệt / chờ xuất bản (v0.21.3) trong phạm vi quyền, kể cả tài liệu hết
    hiệu lực - như trang Duyệt tài liệu (mặc định hiện cả tài liệu hết hiệu lực)."""
    out = {"documents_pending_review": _queue_count(db, principal, PENDING)}
    if principal.has_any("APPROVER", "ADMIN"):
        out["documents_pending_publish"] = _queue_count(db, principal, APPROVED)
    return out
