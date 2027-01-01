"""ORM: documents, document_pages (ERD file 3 v0.5, SDD mục 6).

Ba cột trạng thái tách riêng: lifecycle_status (ở đây), processing_jobs.status (module jobs),
approval_status (P2-01, cột có sẵn từ MVP). documents.storage_location_id do module
borrowing (P2-07) thêm bằng migration riêng. share_mode và document_shares: chia sẻ tài liệu đã xuất bản
(FR-13, D-09, migration 0108 - lõi).
"""

import uuid
from datetime import date, datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
    false,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.modules.documents.domain.lifecycle import (
    ApprovalStatus,
    CategorySource,
    LifecycleStatus,
    PageOcrStatus,
    ShareMode,
)
from app.modules.documents.domain.validity import ValidityStatus
from app.shared.db import Base, BigIntPK, str_enum, utcnow

FILE_TYPES = {"application/pdf": "PDF", "image/png": "PNG", "image/jpeg": "JPG"}


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id", ondelete="RESTRICT"), index=True)
    owner_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    department_id: Mapped[int | None] = mapped_column(ForeignKey("departments.id", ondelete="SET NULL"), index=True)
    title: Mapped[str] = mapped_column(String(255))
    document_code: Mapped[str | None] = mapped_column(String(100))
    file_name: Mapped[str] = mapped_column(String(255))
    storage_key: Mapped[str] = mapped_column(String(500))  # không bao giờ trả ra client
    file_sha256: Mapped[str | None] = mapped_column(String(64), index=True)  # v0.23: cảnh báo tài liệu trùng file
    mime_type: Mapped[str] = mapped_column(String(100))
    bytes: Mapped[int] = mapped_column(BigInteger)
    lifecycle_status: Mapped[LifecycleStatus] = mapped_column(
        str_enum(LifecycleStatus, "ck_documents_lifecycle_status"),
        default=LifecycleStatus.ACTIVE,
        server_default=LifecycleStatus.ACTIVE.value,
        index=True,
    )
    approval_status: Mapped[ApprovalStatus] = mapped_column(
        str_enum(ApprovalStatus, "ck_documents_approval_status"),
        default=ApprovalStatus.DRAFT,
        server_default=ApprovalStatus.DRAFT.value,
    )
    is_handwritten: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    category_source: Mapped[CategorySource] = mapped_column(
        str_enum(CategorySource, "ck_documents_category_source"),
        default=CategorySource.USER,
        server_default=CategorySource.USER.value,
    )
    share_mode: Mapped[ShareMode] = mapped_column(
        str_enum(ShareMode, "ck_documents_share_mode"),
        default=ShareMode.INTERNAL,
        server_default=ShareMode.INTERNAL.value,
    )
    # FR-19 (v0.14, migration 0116): hiệu lực tài liệu; API trả trạng thái đã tính theo ngày (domain/validity.py)
    validity_status: Mapped[ValidityStatus] = mapped_column(
        str_enum(ValidityStatus, "ck_documents_validity_status"),
        default=ValidityStatus.UNSPECIFIED,
        server_default=ValidityStatus.UNSPECIFIED.value,
    )
    valid_until: Mapped[date | None] = mapped_column(Date)
    validity_updated_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    validity_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    validity_reminded_on: Mapped[date | None] = mapped_column(Date)  # ngày hết hạn đã được nhắc
    validity_final_reminded_on: Mapped[date | None] = mapped_column(Date)  # v1.2.0: đã nhắc lần cuối (còn 1 ngày)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now(), index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, server_default=func.now()
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Chỉ đọc khi cần (tài liệu đã xuất bản); danh sách dùng selectinload để tránh N+1
    shares: Mapped[list["DocumentShare"]] = relationship(
        lazy="select", cascade="all, delete-orphan", passive_deletes=True
    )

    __table_args__ = (Index("ix_documents_validity", "validity_status", "valid_until"),)

    @property
    def file_type(self) -> str:
        return FILE_TYPES.get(self.mime_type, self.mime_type)


class DocumentShare(Base):
    """FR-13: người nhận chia sẻ - một phòng ban HOẶC một người dùng (đúng một cột khác NULL)."""

    __tablename__ = "document_shares"
    __table_args__ = (
        CheckConstraint("(department_id IS NULL) <> (user_id IS NULL)", name="ck_document_shares_target"),
        UniqueConstraint("document_id", "department_id", name="uq_document_shares_department"),
        UniqueConstraint("document_id", "user_id", name="uq_document_shares_user"),
    )

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"), index=True)
    department_id: Mapped[int | None] = mapped_column(ForeignKey("departments.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, server_default=func.now())


class DocumentPage(Base):
    __tablename__ = "document_pages"
    __table_args__ = (UniqueConstraint("document_id", "page_number", name="uq_document_page"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"), index=True)
    page_number: Mapped[int] = mapped_column(Integer)
    image_key: Mapped[str] = mapped_column(String(500))
    width: Mapped[int] = mapped_column(Integer)
    height: Mapped[int] = mapped_column(Integer)
    ocr_status: Mapped[PageOcrStatus] = mapped_column(
        str_enum(PageOcrStatus, "ck_document_pages_ocr_status"),
        default=PageOcrStatus.PENDING,
        server_default=PageOcrStatus.PENDING.value,
    )


class DocumentAttachment(Base):
    """FR-15 (SDD v0.13): tài liệu đi kèm của một tài liệu chính - không OCR, không tìm kiếm nội dung."""

    __tablename__ = "document_attachments"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"), index=True)
    file_name: Mapped[str] = mapped_column(String(255))
    storage_key: Mapped[str] = mapped_column(String(500))
    mime_type: Mapped[str] = mapped_column(String(100))
    bytes: Mapped[int] = mapped_column(BigInteger)
    uploaded_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, server_default=func.now())


class TrashEntry(Base):
    """v0.21: nhật ký tài liệu đã xóa vĩnh viễn khỏi thùng rác (quá hạn khôi phục, hoặc Admin "Xóa ngay").

    Tài liệu đã bị xóa hẳn nên không có khóa ngoại tới documents; giữ đủ thông tin để hiển thị trong Thùng rác và tự xóa
    sau TRASH_LOG_RETENTION_DAYS (Cấu hình hệ thống). owner_id / department_id dùng để lọc phạm vi xem như thùng rác.
    """

    __tablename__ = "trash_entries"
    __table_args__ = (CheckConstraint("reason IN ('expired', 'manual')", name="ck_trash_entries_reason"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    title: Mapped[str] = mapped_column(String(255))
    file_name: Mapped[str] = mapped_column(String(255))
    category_name: Mapped[str | None] = mapped_column(String(150))
    owner_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    department_id: Mapped[int | None] = mapped_column(ForeignKey("departments.id", ondelete="SET NULL"))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    restore_deadline: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    purged_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    reason: Mapped[str] = mapped_column(String(20))  # expired | manual
    purged_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
