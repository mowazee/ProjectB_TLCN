"""API jobs (SDD mục 7.1): GET /api/jobs (v0.7, FR-11 hàng đợi xử lý); GET /api/jobs/{id}; POST /api/jobs/{id}/retry;
POST /api/jobs/{id}/cancel (v0.10).

Quyền theo tài liệu của job (xem để đọc, quản lý để retry). Job cấp lô (BULK_IMPORT, chưa có
document_id) chỉ người tạo hoặc Admin được xem. Retry/cancel chỉ áp dụng job OCR, EXTRACT, CLASSIFY (BR-25, v0.21.2).
Danh sách: Nghiệp vụ (theo phạm vi) và Admin.
"""

import uuid
from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.modules.auth.presentation.deps import Ctx, CurrentPrincipal, DbSession, require_roles
from app.modules.documents.application.queries import (
    department_document_ids,
    document_brief,
    ensure_can_cancel_job,
    ensure_can_edit,
    ensure_can_reprocess,
    ensure_can_view,
)
from app.modules.jobs.application import queries as jobs
from app.modules.jobs.domain.model import JobStatus, public_error_message
from app.shared.context import Principal
from app.shared.errors import PermissionDeniedError
from app.shared.http import page_params
from app.shared.pagination import Page, PageParams

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


class JobOut(BaseModel):
    id: uuid.UUID
    document_id: uuid.UUID | None
    kind: str
    status: str
    progress: int = Field(ge=0, le=100)
    attempt: int
    max_attempts: int
    error_code: str | None
    error_message: str | None = Field(description="Thông điệp an toàn theo error_code")
    result: dict[str, Any] | None
    queued_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


def job_out(job: Any) -> JobOut:
    return JobOut(
        id=job.id,
        document_id=job.document_id,
        kind=job.kind,
        status=str(job.status),
        progress=job.progress,
        attempt=job.attempt,
        max_attempts=job.max_attempts,
        error_code=job.error_code,
        error_message=public_error_message(job.error_code, job.error_detail),
        result=job.result,
        queued_at=job.queued_at,
        started_at=job.started_at,
        finished_at=job.finished_at,
    )


class JobListItem(JobOut):
    """FR-11: thêm tên tài liệu, hàng đợi và cờ chờ quá lâu cho trang Hàng đợi xử lý."""

    queue_name: str
    document_title: str | None
    stale: bool = Field(description="queued/processing quá ngưỡng: worker có thể chưa chạy")


def authorize(db: Session, principal: Principal, job: Any, *, action: str = "view") -> None:
    """D-11: chạy lại job OCR = chạy lại OCR (chủ sở hữu, Nháp); chạy lại job khác (trích xuất, phân loại) = SỬA;
    dừng job = người được chạy lại OCR hoặc Admin."""
    if job.document_id is not None:
        if action == "cancel":
            ensure_can_cancel_job(db, principal, job.document_id)
        elif action == "retry":
            (ensure_can_reprocess if job.kind == "OCR" else ensure_can_edit)(db, principal, job.document_id)
        else:
            ensure_can_view(db, principal, job.document_id)
        return
    owner = (job.payload or {}).get("user_id")
    if not principal.is_admin and owner != str(principal.id):
        raise PermissionDeniedError("Bạn không có quyền với job này")


@router.get("/{job_id}", response_model=JobOut)
def get_job(job_id: uuid.UUID, db: DbSession, principal: CurrentPrincipal) -> JobOut:
    job = jobs.get_job(db, job_id)
    authorize(db, principal, job)
    return job_out(job)


@router.post("/{job_id}/cancel", response_model=JobOut)
def cancel_job(job_id: uuid.UUID, db: DbSession, principal: CurrentPrincipal, ctx: Ctx) -> JobOut:
    """FR-04 (v0.10): dừng job đang chờ/đang xử lý; D-11: người được chạy lại OCR hoặc Admin."""
    job = jobs.get_job(db, job_id)
    authorize(db, principal, job, action="cancel")
    return job_out(jobs.cancel_job(db, principal, job_id, ctx))


@router.post("/{job_id}/retry", response_model=JobOut)
def retry_job(job_id: uuid.UUID, db: DbSession, principal: CurrentPrincipal, ctx: Ctx) -> JobOut:
    job = jobs.get_job(db, job_id)
    authorize(db, principal, job, action="retry")
    return job_out(jobs.retry_job(db, principal, job_id, ctx))


@router.get("", response_model=Page[JobListItem], dependencies=[Depends(require_roles("OFFICER"))])
def list_jobs(
    db: DbSession,
    principal: CurrentPrincipal,
    params: Annotated[PageParams, Depends(page_params)],
    status: JobStatus | None = None,
    kind: Annotated[str | None, Query(max_length=30)] = None,
) -> Page[JobListItem]:
    """FR-11: job của tài liệu đang dùng trong phạm vi + job nhập hàng loạt do mình tạo (Admin: tất cả). Tài liệu trong
    thùng rác không hiện (không chạy lại được); khôi phục thì job hiện lại."""
    rows, total = jobs.list_jobs(
        db,
        # job là việc xử lý của phòng ban quản lý tài liệu: chia sẻ (FR-13) không đưa job phòng khác vào đây
        document_ids_select=department_document_ids(principal),
        batch_owner=None if principal.is_admin else str(principal.id),
        params=params,
        status=status,
        kind=kind,
    )
    titles = document_brief(db, {j.document_id for j in rows if j.document_id})
    items = [
        JobListItem(
            **job_out(j).model_dump(),
            queue_name=j.queue_name,
            document_title=titles[j.document_id]["title"] if j.document_id in titles else None,
            stale=jobs.is_stale(j),
        )
        for j in rows
    ]
    return Page(items=items, total=total, page=params.page, page_size=params.page_size)
