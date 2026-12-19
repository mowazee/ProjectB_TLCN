"""v0.23: mã băm SHA-256 của file gốc (cảnh báo tài liệu trùng) + thời điểm duyệt/từ chối, trả hồ sơ của phiếu mượn.

Phiếu mượn cũ lấy lại thời điểm và người xác nhận trả từ nhật ký audit (borrow_approve/borrow_reject/borrow_return)
nếu còn; file cũ được tính mã băm dần bởi tác vụ định kỳ documents.backfill_file_hashes. Tiêu đề tài liệu đã lưu được
chuẩn hóa khoảng trắng (bỏ đầu/cuối, gộp khoảng trắng liên tiếp) như khi tạo/sửa từ v0.23; downgrade không khôi phục.

Revision ID: 0123
Revises: 0122
Create Date: 2026-12-20
"""

import uuid
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0123"
down_revision: str | None = "0122"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("documents") as batch:
        batch.add_column(sa.Column("file_sha256", sa.String(64), nullable=True))
        batch.create_index("ix_documents_file_sha256", ["file_sha256"])
    with op.batch_alter_table("borrow_requests") as batch:
        batch.add_column(sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column("returned_at", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column("returned_by", sa.Uuid(), nullable=True))
        batch.create_foreign_key(
            "fk_borrow_requests_returned_by", "users", ["returned_by"], ["id"], ondelete="SET NULL"
        )
    _backfill_borrow_timeline()
    _clean_titles()


def _clean_titles() -> None:
    bind = op.get_bind()
    docs = sa.table("documents", sa.column("id", sa.Uuid), sa.column("title", sa.String))
    for doc_id, title in bind.execute(sa.select(docs.c.id, docs.c.title)).all():
        cleaned = " ".join((title or "").split())[:255].rstrip()
        if cleaned and cleaned != title:
            bind.execute(sa.update(docs).where(docs.c.id == doc_id).values(title=cleaned))


def _backfill_borrow_timeline() -> None:
    """Đọc audit bằng Python rồi cập nhật theo tham số kiểu Uuid: entity_id trong audit là chuỗi UUID, còn cột id của
    borrow_requests khác kiểu giữa PostgreSQL (uuid) và SQLite (hex 32 ký tự) nên không so sánh trực tiếp bằng SQL."""
    bind = op.get_bind()
    audit = sa.table(
        "audit_logs",
        sa.column("action", sa.String),
        sa.column("entity_type", sa.String),
        sa.column("entity_id", sa.String),
        sa.column("user_id", sa.Uuid),
        sa.column("created_at", sa.DateTime(timezone=True)),
    )
    borrows = sa.table(
        "borrow_requests",
        sa.column("id", sa.Uuid),
        sa.column("decided_at", sa.DateTime(timezone=True)),
        sa.column("returned_at", sa.DateTime(timezone=True)),
        sa.column("returned_by", sa.Uuid),
    )
    rows = bind.execute(
        sa.select(audit.c.action, audit.c.entity_id, audit.c.user_id, audit.c.created_at)
        .where(
            audit.c.entity_type == "borrow_request",
            audit.c.action.in_(("borrow_approve", "borrow_reject", "borrow_return")),
        )
        .order_by(audit.c.created_at)
    ).all()
    decided: dict[uuid.UUID, object] = {}
    returned: dict[uuid.UUID, tuple[object, object]] = {}
    for action, entity_id, user_id, at in rows:  # theo thời gian tăng dần: dòng sau ghi đè -> lấy lần mới nhất
        try:
            rid = uuid.UUID(str(entity_id))
        except ValueError:
            continue
        if action == "borrow_return":
            returned[rid] = (at, user_id)
        else:
            decided[rid] = at
    for rid, at in decided.items():
        bind.execute(sa.update(borrows).where(borrows.c.id == rid).values(decided_at=at))
    for rid, (at, by) in returned.items():
        bind.execute(sa.update(borrows).where(borrows.c.id == rid).values(returned_at=at, returned_by=by))


def downgrade() -> None:
    with op.batch_alter_table("borrow_requests") as batch:
        batch.drop_constraint("fk_borrow_requests_returned_by", type_="foreignkey")
        for col in ("returned_by", "returned_at", "decided_at"):
            batch.drop_column(col)
    with op.batch_alter_table("documents") as batch:
        batch.drop_index("ix_documents_file_sha256")
        batch.drop_column("file_sha256")
