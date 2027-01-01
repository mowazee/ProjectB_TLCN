"""API documents (SDD mục 7.1).

POST   /api/documents                       multipart -> 201 {document_id, job_id}; 400/413/415/422
GET    /api/documents                       phân trang; lọc danh mục/trạng thái; lifecycle_status=deleted = thùng rác
GET    /api/documents/{id}                  chi tiết (kiểm quyền)
PATCH  /api/documents/{id}                  sửa metadata; DELETE xóa mềm
PUT    /api/documents/{id}/validity         FR-19: đổi hiệu lực (lý do khi đã duyệt/xuất bản)
POST   /api/documents/{id}/restore          khôi phục trong hạn; quá hạn 410; đã purge 404
GET    /api/documents/{id}/pages            danh sách trang
GET    /api/documents/{id}/file             file gốc (người quản lý được tài liệu)
GET    /api/documents/{id}/pages/{p}/image  ảnh trang (người xem được tài liệu)
"""

import uuid
from datetime import date, datetime
from typing import Annotated, Literal
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, Path, Query, Response, UploadFile, status
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field

from app.modules.auth.presentation.deps import Ctx, CurrentPrincipal, DbSession
from app.modules.documents.application import attachments as attachments_app
from app.modules.documents.application import duplicates, files, manage, purge, sharing, upload
from app.modules.documents.application import validity as validity_app
from app.modules.documents.application.queries import ensure_can_view, list_pages
from app.modules.documents.domain.lifecycle import ApprovalStatus, LifecycleStatus
from app.modules.documents.presentation.schemas import (
    AttachmentOut,
    DocumentOut,
    DocumentPatch,
    DuplicateCheckIn,
    DuplicateOut,
    PageSummary,
    SharingIn,
    SharingOut,
    UploadOut,
    ValidityIn,
    document_out,
    sharing_out,
)
from app.shared.errors import UnprocessableError
from app.shared.http import page_params
from app.shared.pagination import Page, PageParams

router = APIRouter(prefix="/api/documents", tags=["documents"])


@router.post("", response_model=UploadOut, status_code=status.HTTP_201_CREATED)
def upload_document(
    db: DbSession,
    principal: CurrentPrincipal,
    ctx: Ctx,
    file: Annotated[UploadFile | None, File(description="PDF, PNG hoặc JPG")] = None,
    files: Annotated[
        list[UploadFile] | None,
        File(description="FR-16 (v0.13): nhiều ảnh/PDF theo thứ tự, gộp thành một PDF (thay cho file)"),
    ] = None,
    category_id: Annotated[int | None, Form(description="Bắt buộc khi category_mode = user")] = None,
    category_mode: Annotated[
        Literal["user", "auto"],
        Form(
            description="D-10 (v0.9): user = người dùng chọn; auto = Danh mục gợi ý (tự phân loại sau OCR, cần P2-05)"
        ),
    ] = "user",
    title: Annotated[str | None, Form(max_length=255)] = None,
    is_handwritten: Annotated[bool, Form(description="P2-03 (khi cờ handwriting bật)")] = False,
    attachments: Annotated[
        list[UploadFile] | None, File(description="FR-15 (v0.13): tài liệu đi kèm, không OCR")
    ] = None,
    keep_originals: Annotated[bool, Form(description="FR-16: giữ các file gốc khi gộp làm tài liệu đi kèm")] = False,
) -> UploadOut:
    extra = [attachments_app.read_upload(a.file, a.filename) for a in attachments or []]
    if files and file is not None:
        raise UnprocessableError("Chỉ gửi file hoặc files, không gửi cả hai", fields={"files": "conflict"})
    if files:
        doc, job = upload.upload_merged(
            db,
            principal,
            files=[(f.file, f.filename) for f in files],
            title=title,
            category_id=category_id,
            is_handwritten=is_handwritten,
            ctx=ctx,
            category_mode=category_mode,
            attachments=extra,
            keep_originals=keep_originals,
        )
    elif file is not None:
        doc, job = upload.upload_document(
            db,
            principal,
            stream=file.file,
            filename=file.filename,
            title=title,
            category_id=category_id,
            is_handwritten=is_handwritten,
            ctx=ctx,
            category_mode=category_mode,
            attachments=extra,
        )
    else:
        raise UnprocessableError("Hãy chọn file để tải lên", code="FILE_REQUIRED", fields={"file": "required"})
    return UploadOut(
        document_id=doc.id, job_id=job.id, lifecycle_status=str(doc.lifecycle_status), job_status=str(job.status)
    )


@router.post("/duplicates", response_model=list[DuplicateOut])
def check_duplicates(body: DuplicateCheckIn, db: DbSession, principal: CurrentPrincipal) -> list[DuplicateOut]:
    """v0.23: tài liệu trùng file (SHA-256) hoặc trùng tiêu đề trong phạm vi được xem - chỉ để cảnh báo trước khi
    tải lên, không chặn. Tối đa 5 kết quả, mới nhất trước."""
    found = duplicates.find_duplicates(db, principal, sha256=body.sha256, title=body.title)
    return [DuplicateOut(**d.__dict__) for d in found]


@router.get("", response_model=Page[DocumentOut])
def list_documents(
    db: DbSession,
    principal: CurrentPrincipal,
    params: Annotated[PageParams, Depends(page_params)],
    q: Annotated[str | None, Query(max_length=200)] = None,
    category_id: int | None = None,
    status: Annotated[str | None, Query(pattern="^(queued|processing|completed|failed|needs_review)$")] = None,
    lifecycle_status: LifecycleStatus = LifecycleStatus.ACTIVE,
    approval_status: ApprovalStatus | None = None,
    shared: Annotated[str | None, Query(pattern="^with_me$")] = None,
    include_expired: bool = True,
    validity: Annotated[
        str | None,
        Query(
            pattern="^(unspecified|effective|effective_until|expired|expiring)$",
            description="expiring (v1.2.0): sắp hết hiệu lực, còn 0..VALIDITY_REMIND_DAYS ngày",
        ),
    ] = None,
    mark: Annotated[str | None, Query(pattern="^[a-z_]{1,40}$", description="v0.22: lọc theo nhãn phụ")] = None,
    date_from: Annotated[date | None, Query(description="v0.22: từ ngày tải lên (bao gồm), giờ Việt Nam")] = None,
    date_to: Annotated[date | None, Query(description="v0.22: đến ngày tải lên (bao gồm), giờ Việt Nam")] = None,
    owner_id: Annotated[uuid.UUID | None, Query(description="v1.1.0: người tải lên")] = None,
    department_id: Annotated[int | None, Query(description="v1.1.0: phòng ban của tài liệu")] = None,
) -> Page[DocumentOut]:
    views, total = manage.list_documents(
        db,
        principal,
        params,
        q=q,
        category_id=category_id,
        status=status,
        lifecycle_status=lifecycle_status,
        approval_status=approval_status,
        shared_with_me=shared == "with_me",
        include_expired=include_expired,
        validity=validity,
        mark=mark,
        date_from=date_from,
        date_to=date_to,
        owner_id=owner_id,
        department_id=department_id,
    )
    return Page(items=[document_out(v) for v in views], total=total, page=params.page, page_size=params.page_size)


@router.get("/{document_id}", response_model=DocumentOut)
def get_document(document_id: uuid.UUID, db: DbSession, principal: CurrentPrincipal) -> DocumentOut:
    return document_out(manage.get_document_view(db, principal, document_id))


@router.patch("/{document_id}", response_model=DocumentOut)
def update_document(
    document_id: uuid.UUID, data: DocumentPatch, db: DbSession, principal: CurrentPrincipal, ctx: Ctx
) -> DocumentOut:
    manage.update_document(db, principal, document_id, data.model_dump(exclude_unset=True), ctx)
    return document_out(manage.get_document_view(db, principal, document_id))


@router.put("/{document_id}/validity", response_model=DocumentOut)
def update_validity(
    document_id: uuid.UUID, data: ValidityIn, db: DbSession, principal: CurrentPrincipal, ctx: Ctx
) -> DocumentOut:
    """FR-19: đổi hiệu lực; đã duyệt/xuất bản bắt buộc lý do (422 REASON_REQUIRED)."""
    validity_app.change(
        db,
        principal,
        document_id,
        validity_status=data.validity_status,
        valid_until=data.valid_until,
        reason=data.reason,
        ctx=ctx,
    )
    return document_out(manage.get_document_view(db, principal, document_id))


class EmptyTrashOut(BaseModel):
    purged_expired: int = Field(description="Số tài liệu đã quá hạn khôi phục còn sót được xóa vĩnh viễn")
    cleared: int = Field(description="Số dòng nhật ký tài liệu đã xóa vĩnh viễn được dọn")


class TrashEntryOut(BaseModel):
    id: uuid.UUID
    title: str
    file_name: str
    category_name: str | None
    deleted_at: datetime | None
    restore_deadline: datetime | None
    purged_at: datetime
    reason: Literal["expired", "manual"] = Field(
        description="expired: đã quá hạn khôi phục; manual: Admin xóa vĩnh viễn trước hạn khôi phục"
    )
    purged_by: str | None = Field(description="Tên Admin đã Xóa ngay (manual)")


@router.get("/trash/entries", response_model=Page[TrashEntryOut])
def trash_entries(
    db: DbSession, principal: CurrentPrincipal, params: Annotated[PageParams, Depends(page_params)]
) -> Page[TrashEntryOut]:
    """v0.21: nhật ký tài liệu đã xóa vĩnh viễn khỏi thùng rác (không khôi phục được), cùng phạm vi xem thùng rác;
    tự xóa sau trash_log_retention_days."""
    rows, total = purge.list_entries(db, principal, params)
    names = purge.purged_by_names(db, rows)
    items = [
        TrashEntryOut(
            id=r.id,
            title=r.title,
            file_name=r.file_name,
            category_name=r.category_name,
            deleted_at=r.deleted_at,
            restore_deadline=r.restore_deadline,
            purged_at=r.purged_at,
            reason=r.reason,  # type: ignore[arg-type]
            purged_by=names.get(r.purged_by) if r.purged_by else None,
        )
        for r in rows
    ]
    return Page(items=items, total=total, page=params.page, page_size=params.page_size)


@router.post("/trash/empty", response_model=EmptyTrashOut)
def empty_trash(db: DbSession, principal: CurrentPrincipal, ctx: Ctx) -> EmptyTrashOut:
    """Admin dọn sạch thùng rác: xóa tài liệu đã quá hạn khôi phục còn sót và mọi dòng nhật ký tài liệu
    đã xóa vĩnh viễn.
    Tài liệu còn hạn khôi phục được giữ nguyên (v0.21)."""
    return EmptyTrashOut(**purge.empty_trash(db, principal, ctx))


@router.delete("/{document_id}/permanent", status_code=status.HTTP_204_NO_CONTENT)
def purge_document(document_id: uuid.UUID, db: DbSession, principal: CurrentPrincipal, ctx: Ctx) -> Response:
    """Admin "Xóa ngay": xóa vĩnh viễn trước hạn khôi phục một tài liệu trong thùng rác, để lại dòng nhật ký
    "đã xóa vĩnh viễn trước hạn khôi phục" (409 NOT_IN_TRASH nếu chưa xóa mềm)."""
    purge.purge_now(db, principal, document_id, ctx)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document_id: uuid.UUID,
    db: DbSession,
    principal: CurrentPrincipal,
    ctx: Ctx,
    confirm_borrows: Annotated[
        bool, Query(description="Đã xác nhận: ghi nhận trả hồ sơ đang mượn, từ chối yêu cầu mượn đang chờ (v0.17)")
    ] = False,
) -> Response:
    """Chuyển vào thùng rác. Có cờ borrowing: hồ sơ đang được mượn hoặc có yêu cầu mượn chờ duyệt mà chưa xác nhận
    -> 409 DOCUMENT_HAS_BORROWS (thông báo cần xác nhận); gửi lại với confirm_borrows=true để xóa."""
    manage.soft_delete(db, principal, document_id, ctx, {"confirm_borrows": confirm_borrows})
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{document_id}/restore", response_model=DocumentOut)
def restore_document(document_id: uuid.UUID, db: DbSession, principal: CurrentPrincipal, ctx: Ctx) -> DocumentOut:
    doc = manage.restore(db, principal, document_id, ctx)
    return document_out(manage.build_views(db, principal, [doc])[0])


@router.get("/{document_id}/sharing", response_model=SharingOut)
def get_sharing(document_id: uuid.UUID, db: DbSession, principal: CurrentPrincipal) -> SharingOut:
    """FR-13: cấu hình chia sẻ - chủ sở hữu, Admin."""
    return sharing_out(sharing.get_sharing(db, principal, document_id))


@router.put("/{document_id}/sharing", response_model=SharingOut)
def update_sharing(
    document_id: uuid.UUID, data: SharingIn, db: DbSession, principal: CurrentPrincipal, ctx: Ctx
) -> SharingOut:
    """FR-13: thay toàn bộ cấu hình chia sẻ; 409 DOCUMENT_NOT_PUBLISHED khi chưa xuất bản."""
    view = sharing.update_sharing(
        db,
        principal,
        document_id,
        share_mode=data.share_mode,
        department_ids=data.department_ids,
        user_ids=data.user_ids,
        ctx=ctx,
    )
    return sharing_out(view)


@router.get("/{document_id}/pages", response_model=list[PageSummary])
def get_pages(document_id: uuid.UUID, db: DbSession, principal: CurrentPrincipal) -> list[PageSummary]:
    ensure_can_view(db, principal, document_id)
    return [
        PageSummary(page_number=p.page_number, width=p.width, height=p.height, ocr_status=str(p.ocr_status))
        for p in list_pages(db, document_id)
    ]


@router.get("/{document_id}/file", response_class=FileResponse)
def download_original(document_id: uuid.UUID, db: DbSession, principal: CurrentPrincipal, ctx: Ctx) -> FileResponse:
    path, name, mime = files.open_original(db, principal, document_id, ctx)
    return FileResponse(path, media_type=mime, filename=name)


@router.get("/{document_id}/pages/{page_number}/image", response_class=FileResponse)
def page_image(
    document_id: uuid.UUID,
    page_number: Annotated[int, Path(ge=1)],
    db: DbSession,
    principal: CurrentPrincipal,
) -> FileResponse:
    path = files.page_image_path(db, principal, document_id, page_number)
    return FileResponse(path, media_type="image/png", headers={"Cache-Control": "private, max-age=300"})


# ---------------------------------------------------------------- FR-15 tài liệu đi kèm (v0.13)
@router.get("/{document_id}/attachments", response_model=list[AttachmentOut])
def list_attachments(document_id: uuid.UUID, db: DbSession, principal: CurrentPrincipal) -> list[AttachmentOut]:
    return [
        AttachmentOut.model_validate(a, from_attributes=True)
        for a in attachments_app.list_attachments(db, principal, document_id)
    ]


@router.post("/{document_id}/attachments", response_model=list[AttachmentOut], status_code=status.HTTP_201_CREATED)
def add_attachments(
    document_id: uuid.UUID,
    db: DbSession,
    principal: CurrentPrincipal,
    ctx: Ctx,
    files: Annotated[list[UploadFile], File(description="Một hoặc nhiều file đi kèm")],
) -> list[AttachmentOut]:
    incoming = [attachments_app.read_upload(f.file, f.filename) for f in files]
    saved = attachments_app.add_attachments(db, principal, document_id, incoming, ctx)
    return [AttachmentOut.model_validate(a, from_attributes=True) for a in saved]


@router.delete("/{document_id}/attachments/{attachment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_attachment(
    document_id: uuid.UUID, attachment_id: uuid.UUID, db: DbSession, principal: CurrentPrincipal, ctx: Ctx
) -> Response:
    attachments_app.delete_attachment(db, principal, document_id, attachment_id, ctx)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{document_id}/attachments/{attachment_id}/file", response_class=FileResponse)
def download_attachment(
    document_id: uuid.UUID, attachment_id: uuid.UUID, db: DbSession, principal: CurrentPrincipal, ctx: Ctx
) -> FileResponse:
    path, name, mime = attachments_app.open_attachment(db, principal, document_id, attachment_id, ctx)
    return FileResponse(path, media_type=mime, filename=name, content_disposition_type="attachment")


@router.get("/{document_id}/bundle", response_class=StreamingResponse)
def download_bundle(document_id: uuid.UUID, db: DbSession, principal: CurrentPrincipal, ctx: Ctx) -> StreamingResponse:
    path, name = attachments_app.bundle(db, principal, document_id, ctx)
    return StreamingResponse(
        attachments_app.iter_and_remove(path),
        media_type="application/zip",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}"},
    )
